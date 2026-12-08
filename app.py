"""Live Translator — синхронный перевод того, что звучит в наушниках или в микрофон."""
import os
import queue
import sys
import tkinter as tk

# в .exe без консоли stdout/stderr = None, а библиотеки пишут туда прогресс — подставляем «пустоту»
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

import customtkinter as ctk

import replies
from engine import LANGS, Translator, list_sources

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

ACCENT = "#3B82F6"
FLAGS = {"en": "EN", "es": "ES", "ru": "RU"}


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Live Translator — Call Assistant")
        self.geometry("800x720")
        self.minsize(560, 420)
        self.ui_q = queue.Queue()
        self.tr = Translator(on_text=lambda *a: self.ui_q.put(("text", a)),
                             on_status=lambda s: self.ui_q.put(("status", s)))
        self.tr.on_heard = lambda *a: self.ui_q.put(("heard", a))
        self.sources = []
        self.replies = replies.load()
        self._build()
        self._refresh_sources()
        self.after(100, self._poll)

    # ---------- интерфейс ----------
    def _build(self):
        top = ctk.CTkFrame(self, corner_radius=14)
        top.pack(fill="x", padx=14, pady=(14, 8))

        ctk.CTkLabel(top, text="Live Translator", font=ctk.CTkFont(size=20, weight="bold")
                     ).grid(row=0, column=0, columnspan=4, sticky="w", padx=14, pady=(12, 6))

        ctk.CTkLabel(top, text="Источник").grid(row=1, column=0, sticky="w", padx=(14, 6))
        self.src_var = tk.StringVar()
        self.src_menu = ctk.CTkOptionMenu(top, variable=self.src_var, values=["…"], width=300)
        self.src_menu.grid(row=1, column=1, columnspan=2, sticky="w", pady=4)
        ctk.CTkButton(top, text="↻", width=36, command=self._refresh_sources
                      ).grid(row=1, column=3, sticky="w", padx=6)

        ctk.CTkLabel(top, text="Говорят на").grid(row=2, column=0, sticky="w", padx=(14, 6))
        self.from_var = tk.StringVar(value="Авто")
        ctk.CTkOptionMenu(top, variable=self.from_var, values=["Авто", *LANGS], width=140,
                          command=lambda _: self._apply_langs()).grid(row=2, column=1, sticky="w", pady=4)

        ctk.CTkLabel(top, text="Переводить на").grid(row=2, column=2, sticky="e", padx=6)
        self.to_var = tk.StringVar(value="Русский")
        ctk.CTkOptionMenu(top, variable=self.to_var, values=list(LANGS), width=140,
                          command=lambda _: self._apply_langs()).grid(row=2, column=3, sticky="w", pady=4)

        ctk.CTkLabel(top, text="Точность").grid(row=3, column=0, sticky="w", padx=(14, 6))
        self.model_var = tk.StringVar(value="small")
        ctk.CTkSegmentedButton(top, values=["base", "small", "medium"], variable=self.model_var
                               ).grid(row=3, column=1, sticky="w", pady=(4, 12))
        ctk.CTkLabel(top, text="base — быстро · medium — точно, но медленно",
                     text_color="gray60", font=ctk.CTkFont(size=11)
                     ).grid(row=3, column=2, columnspan=2, sticky="w", padx=6, pady=(4, 12))

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=14)
        self.btn = ctk.CTkButton(bar, text="▶  Старт", width=140, height=38, fg_color="#16A34A",
                                 hover_color="#15803D", font=ctk.CTkFont(size=14, weight="bold"),
                                 command=self._toggle)
        self.btn.pack(side="left")
        self.orig_var = tk.BooleanVar(value=True)
        ctk.CTkSwitch(bar, text="Оригинал", variable=self.orig_var).pack(side="left", padx=16)
        self.hint_var = tk.BooleanVar(value=True)
        ctk.CTkSwitch(bar, text="Подсказки", variable=self.hint_var,
                      command=self._toggle_hints).pack(side="left", padx=(0, 16))
        self.top_var = tk.BooleanVar(value=False)
        ctk.CTkSwitch(bar, text="Поверх окон", variable=self.top_var,
                      command=lambda: self.attributes("-topmost", self.top_var.get())
                      ).pack(side="left")
        ctk.CTkButton(bar, text="Очистить", width=90, fg_color="gray30", hover_color="gray25",
                      command=lambda: self.box.delete("1.0", "end")).pack(side="right")
        self.size_slider = ctk.CTkSlider(bar, from_=12, to=26, width=110, command=self._font)
        self.size_slider.set(16)
        self.size_slider.pack(side="right", padx=10)
        ctk.CTkLabel(bar, text="Aa").pack(side="right")

        self.hint = ctk.CTkFrame(self, corner_radius=14, fg_color="#1E3A5F")
        self.hint.pack(fill="x", padx=14, pady=(10, 0))
        self.hint_title = ctk.CTkLabel(self.hint, text="Подсказка появится, когда клиент что-то скажет",
                                       text_color="#93C5FD", anchor="w",
                                       font=ctk.CTkFont(size=12, weight="bold"))
        self.hint_title.pack(fill="x", padx=14, pady=(10, 0))
        self.hint_en = ctk.CTkLabel(self.hint, text="", anchor="w", justify="left", wraplength=700,
                                    font=ctk.CTkFont(size=17, weight="bold"))
        self.hint_en.pack(fill="x", padx=14, pady=(2, 0))
        self.hint_ru = ctk.CTkLabel(self.hint, text="", anchor="w", justify="left", wraplength=700,
                                    text_color="gray75", font=ctk.CTkFont(size=13))
        self.hint_ru.pack(fill="x", padx=14, pady=(0, 6))
        btns = ctk.CTkScrollableFrame(self.hint, orientation="horizontal", height=36,
                                      fg_color="transparent")
        btns.pack(fill="x", padx=8, pady=(0, 8))
        for it in self.replies:
            ctk.CTkButton(btns, text=it["name"], width=10, height=28, fg_color="#2563EB",
                          command=lambda it=it: self._show_hint(it, manual=True)
                          ).pack(side="left", padx=3)
        self.hint.bind("<Configure>", lambda e: self._wrap(e.width))

        self.box = ctk.CTkTextbox(self, corner_radius=14, wrap="word",
                                  font=ctk.CTkFont(size=16))
        self.box.pack(fill="both", expand=True, padx=14, pady=10)
        self.box.tag_config("orig", foreground="gray60")
        self.box.tag_config("tr", foreground="white")

        self.status = ctk.CTkLabel(self, text="Готово", anchor="w", text_color="gray60")
        self.status.pack(fill="x", padx=18, pady=(0, 10))

    def _wrap(self, width):
        # width из события — в реальных пикселях, а CTk сам умножает wraplength на масштаб экрана
        try:
            scale = self.hint._get_widget_scaling()
        except Exception:
            scale = 1.0
        w = max(250, int(width / scale) - 60)
        for lbl in (self.hint_en, self.hint_ru):
            lbl.configure(wraplength=w)

    def _toggle_hints(self):
        if self.hint_var.get():
            self.hint.pack(fill="x", padx=14, pady=(10, 0), before=self.box)
        else:
            self.hint.pack_forget()

    def _show_hint(self, it, manual=False):
        self.hint_title.configure(text=("Вручную: " if manual else "Клиент: ") + it["name"])
        self.hint_en.configure(text=it["reply"])
        self.hint_ru.configure(text=it.get("ru", ""))

    def _font(self, v):
        self.box.configure(font=ctk.CTkFont(size=int(v)))

    def _refresh_sources(self):
        try:
            self.sources = list_sources()
        except Exception as e:
            self.sources = []
            self.status.configure(text=f"Нет доступа к звуку: {e}")
        names = [n for n, _ in self.sources] or ["(нет источников)"]
        self.src_menu.configure(values=names)
        self.src_var.set(names[0])

    def _apply_langs(self):
        f = self.from_var.get()
        self.tr.src_lang = None if f == "Авто" else LANGS[f]
        self.tr.dst_lang = LANGS[self.to_var.get()]

    def _toggle(self):
        if self.tr.running:
            self.tr.stop()
            self.btn.configure(text="▶  Старт", fg_color="#16A34A", hover_color="#15803D")
            return
        src = dict(self.sources).get(self.src_var.get())
        if not src:
            self.status.configure(text="Выбери источник звука")
            return
        self._apply_langs()
        self.tr.start(src, self.model_var.get())
        self.btn.configure(text="■  Стоп", fg_color="#DC2626", hover_color="#B91C1C")

    # ---------- события из фоновых потоков ----------
    def _poll(self):
        while not self.ui_q.empty():
            kind, data = self.ui_q.get()
            if kind == "status":
                self.status.configure(text=data)
            elif kind == "heard":
                orig, lang = data
                if self.hint_var.get() and lang == "en":
                    it = replies.match(orig, self.replies)
                    if it:
                        self._show_hint(it)
            else:
                orig, tr, lang = data
                flag = FLAGS.get(lang, lang.upper())
                if self.orig_var.get() or not tr:
                    self.box.insert("end", f"[{flag}] {orig}\n", "orig")
                if tr:
                    self.box.insert("end", f"[{FLAGS.get(self.tr.dst_lang, '')}] {tr}\n", "tr")
                self.box.insert("end", "\n")
                self.box.see("end")
        self.after(100, self._poll)


if __name__ == "__main__":
    App().mainloop()
