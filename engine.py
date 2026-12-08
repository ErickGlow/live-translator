"""Захват звука, распознавание речи (faster-whisper) и перевод. Без интерфейса."""
import os
import queue
import threading
import time
from pathlib import Path

import numpy as np

# soundcard на Windows читает звук через numpy.fromstring, который в numpy 2 сломан
# для двоичных данных — подменяем на рабочий аналог
np.fromstring = lambda s, dtype=float, count=-1, sep="": np.frombuffer(s, dtype=dtype, count=count).copy()

SR = 16000
APP_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "LiveTranslator"
MODELS_DIR = APP_DIR / "models"

LANGS = {"English": "en", "Español": "es", "Русский": "ru"}


def _nvidia_dirs():
    """Где лежат библиотеки NVIDIA: в текущем Python или в установленном Python (для .exe)."""
    roots = []
    try:
        import nvidia  # noqa
        roots += [Path(p) for p in nvidia.__path__]
    except Exception:
        pass
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    roots += list(local.glob("Programs/Python/Python3*/Lib/site-packages/nvidia"))
    return roots


def _enable_cuda_dlls() -> bool:
    """Подключить библиотеки CUDA из pip-пакетов nvidia-cublas-cu12 / nvidia-cudnn-cu12."""
    found = False
    for base in _nvidia_dirs():
        for sub in ("cublas", "cudnn", "cuda_runtime", "cuda_nvrtc"):
            for d in (base / sub / "bin", base / sub / "lib"):
                if d.exists():
                    try:
                        os.add_dll_directory(str(d))
                    except Exception:
                        pass
                    os.environ["PATH"] = str(d) + os.pathsep + os.environ["PATH"]
                    found = True
    return found


def list_sources():
    """Источники звука: звук компьютера (то, что в наушниках) + микрофоны."""
    import soundcard as sc
    out = []
    try:
        spk = sc.default_speaker()
        out.append(("Звук компьютера (наушники/колонки)", ("loopback", spk.name)))
    except Exception:
        pass
    for m in sc.all_microphones(include_loopback=False):
        out.append((f"Микрофон: {m.name}", ("mic", m.name)))
    return out


class Translator:
    def __init__(self, on_text, on_status):
        self.on_text = on_text          # (original, translation, lang)
        self.on_status = on_status      # (str)
        self.on_heard = None            # (original, lang) — сразу после распознавания, до перевода
        self.model = None
        self.model_name = None
        self.running = False
        self.audio_q = queue.Queue()
        self.text_q = queue.Queue()
        self.src_lang = None            # None = автоопределение
        self.dst_lang = "ru"

    # ---------- модель ----------
    def load_model(self, name="small"):
        if self.model and self.model_name == name:
            return
        from faster_whisper import WhisperModel
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        self.on_status(f"Загружаю модель {name} (первый раз скачивается, ~0.5 ГБ)…")
        self.model, dev = None, "процессор"
        if _enable_cuda_dlls():                    # есть библиотеки NVIDIA — пробуем видеокарту
            try:
                m = WhisperModel(name, device="cuda", compute_type="int8_float16",
                                 download_root=str(MODELS_DIR))
                list(m.transcribe(np.zeros(SR, dtype=np.float32), language="en")[0])  # проверка
                self.model, dev = m, "видеокарта"
            except Exception as e:
                self.model = None
                self.on_status(f"Видеокарта не подошла ({str(e)[:60]}), беру процессор…")
        if self.model is None:
            self.model = WhisperModel(name, device="cpu", compute_type="int8",
                                      cpu_threads=max(4, (os.cpu_count() or 8) // 2),
                                      download_root=str(MODELS_DIR))
        self.on_status(f"Модель {name} готова ({dev})")

    # ---------- запуск ----------
    def start(self, source, model_name):
        if self.running:
            return
        self.running = True
        threading.Thread(target=self._run, args=(source, model_name), daemon=True).start()

    def stop(self):
        self.running = False

    def _run(self, source, model_name):
        try:
            self.load_model(model_name)
        except Exception as e:
            self.on_status(f"Ошибка модели: {e}")
            self.running = False
            return
        threading.Thread(target=self._capture, args=(source,), daemon=True).start()
        threading.Thread(target=self._translate_loop, daemon=True).start()
        self.on_status("Слушаю…")
        while self.running:
            try:
                chunk = self.audio_q.get(timeout=0.5)
            except queue.Empty:
                continue
            self._process(chunk)
        self.on_status("Остановлено")

    def _capture(self, source):
        try:  # Windows: звук через COM, в фоновом потоке его нужно инициализировать
            import ctypes
            ctypes.windll.ole32.CoInitializeEx(None, 0)
        except Exception:
            pass
        import warnings
        warnings.filterwarnings("ignore")
        import soundcard as sc
        kind, name = source
        try:
            mic = sc.get_microphone(id=name, include_loopback=(kind == "loopback"))
        except Exception as e:
            self.on_status(f"Не нашёл источник звука: {e}")
            self.running = False
            return
        block = int(SR * 0.25)               # читаем по 0,25 с
        buf, silent, voiced, n = [], 0, 0, 0
        self.on_status(f"Слушаю: {mic.name}")
        try:
            rec_ctx = mic.recorder(samplerate=SR, channels=1, blocksize=block)
            rec = rec_ctx.__enter__()
        except Exception as e:
            self.on_status(f"Не удалось открыть звук: {e}")
            self.running = False
            return
        try:
            while self.running:
                data = rec.record(numframes=block).reshape(-1).astype(np.float32)
                level = float(np.sqrt(np.mean(data ** 2))) if data.size else 0.0
                n += 1
                if n % 4 == 0 and not buf:        # раз в секунду показываем громкость
                    bars = "▮" * min(10, int(level * 400))
                    self.on_status(f"Слушаю… громкость {bars or '— тишина'}")
                loud = level > 0.003
                if loud:
                    buf.append(data); voiced += 1; silent = 0
                elif buf:
                    buf.append(data); silent += 1
                seconds = len(buf) * 0.25
                # фраза закончилась (пауза 0,5 с) или стала длинной (5 с) — отдаём на распознавание
                if buf and (silent >= 2 or seconds >= 5):
                    if voiced >= 2:
                        self.audio_q.put(np.concatenate(buf))
                        self.on_status("Распознаю фразу…")
                    buf, silent, voiced = [], 0, 0
        except Exception as e:
            self.on_status(f"Ошибка записи звука: {e}")
            self.running = False
        finally:
            try:
                rec_ctx.__exit__(None, None, None)
            except Exception:
                pass

    def _process(self, audio):
        try:
            segs, info = self.model.transcribe(
                audio, language=self.src_lang, beam_size=1, vad_filter=False,
                condition_on_previous_text=False, without_timestamps=True)
            t0 = time.time()
            text = " ".join(s.text.strip() for s in segs).strip()
            self.on_status(f"Слушаю… (распознано за {time.time() - t0:.1f} с)")
        except Exception as e:
            self.on_status(f"Ошибка распознавания: {e}")
            return
        if not text:
            return
        lang = self.src_lang or info.language
        if self.on_heard:
            self.on_heard(text, lang)             # подсказка — сразу, не ждём перевода
        self.text_q.put((text, lang))             # перевод — в отдельном потоке, не тормозит распознавание

    def _translate_loop(self):
        while self.running or not self.text_q.empty():
            try:
                text, lang = self.text_q.get(timeout=0.5)
            except queue.Empty:
                continue
            self.on_text(text, self.translate(text, lang), lang)

    def translate(self, text, lang):
        if lang == self.dst_lang:
            return ""
        src = lang if lang in ("en", "es", "ru") else "auto"
        errors = []
        for fn in (self._google_api, self._mymemory, self._deep_google):
            try:
                out = fn(text, src, self.dst_lang)
                if out:
                    return out
            except Exception as e:
                errors.append(str(e)[:40])
        return "(нет перевода: " + "; ".join(errors) + ")"

    # ---------- переводчики, по очереди ----------
    _session = None

    def _http(self):
        if Translator._session is None:
            import requests
            Translator._session = requests.Session()
            Translator._session.headers["User-Agent"] = "Mozilla/5.0"
        return Translator._session

    def _google_api(self, text, src, dst):
        r = self._http().get("https://translate.googleapis.com/translate_a/single",
                             params={"client": "gtx", "sl": src, "tl": dst, "dt": "t", "q": text},
                             timeout=8)
        r.raise_for_status()
        return "".join(part[0] for part in r.json()[0] if part and part[0])

    def _mymemory(self, text, src, dst):
        if src == "auto":
            src = "en"
        r = self._http().get("https://api.mymemory.translated.net/get",
                             params={"q": text[:500], "langpair": f"{src}|{dst}"}, timeout=8)
        r.raise_for_status()
        data = r.json()
        if data.get("responseStatus") not in (200, "200"):
            raise RuntimeError(data.get("responseDetails", "mymemory error"))
        return data["responseData"]["translatedText"]

    def _deep_google(self, text, src, dst):
        from deep_translator import GoogleTranslator
        return GoogleTranslator(source=src, target=dst).translate(text)
