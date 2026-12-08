# Live Translator

A Windows desktop app that listens to your headphones (or microphone) and shows a live translation between **English, Spanish and Russian** — plus an optional **call-hint panel** that suggests a ready reply as soon as the other person says a known phrase.

Built for real use: following English/Spanish calls and videos, and handling objections on outbound sales calls.

![Screenshot](docs/screenshot.png)

## Features

- **System audio capture** (WASAPI loopback) — translates whatever plays in your headphones: Zoom, WhatsApp, a browser softphone, YouTube. Microphone input is supported too.
- **Speech recognition on GPU** with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (CUDA int8 / float16), automatic CPU fallback. About 0.2 s per phrase on a GTX 1650.
- **Low latency pipeline**: short audio chunks cut on silence, recognition and translation run in separate threads.
- **Translation with fallbacks**: Google Translate endpoint → MyMemory → deep-translator, so one provider's rate limit doesn't stop the app.
- **Call hints**: recognized text is matched against keywords; the matching reply (EN + RU) appears instantly, before translation finishes. Buttons let you open any hint manually. Hints live in an editable `replies.json`.
- **Desktop app**: CustomTkinter dark UI, "always on top" mode, font size slider, packaged into an `.exe` with PyInstaller and a desktop shortcut.

## How it works

```
headphones / mic ──► soundcard (WASAPI) ──► 0.25 s blocks, cut on 0.5 s silence
                                              │
                                              ▼
                                   faster-whisper (GPU/CPU)
                                     │                 │
                                     ▼                 ▼
                         keyword match → hint    translation thread → text box
```

| File | What it does |
| --- | --- |
| `engine.py` | Audio capture, speech recognition, translation providers, CUDA DLL loading |
| `app.py` | UI: source/language pickers, hint panel, transcript |
| `replies.py` | Default hints, loading `replies.json`, keyword matching |
| `build.bat` | Installs dependencies, builds the `.exe`, creates a desktop shortcut |

## Setup (Windows)

1. Install Python 3.11+.
2. Optional, for GPU: `pip install nvidia-cublas-cu12 nvidia-cudnn-cu12`.
3. Run `build.bat` (3–10 minutes). A **Live Translator** shortcut appears on the desktop.
4. On first start the Whisper model is downloaded to `%LOCALAPPDATA%\LiveTranslator\models`.

Run from source instead: `pip install -r requirements.txt` then `python app.py`.

## Your own call script

On first launch with hints enabled, the app writes `replies.json` next to the executable. Each hint looks like this:

```json
{"name": "How much", "keys": ["how much", "price", "cost"],
 "reply": "Good question — first just see if you like it...",
 "ru": "Хороший вопрос — сначала посмотрите..."}
```

Edit it in any text editor and restart the app. The first matching hint wins, so put specific phrases above general ones. `replies.json` is in `.gitignore`, so a company script stays private.

## Notes

- Translation needs internet; speech recognition runs locally.
- Debugging notes from building it: numpy 2 removed `fromstring` (used by `soundcard`) — patched with a shim; WASAPI needs COM initialized per thread; CTk label wrapping must account for Windows display scaling.
