"""Подсказки для холодных звонков: распознанная фраза клиента → готовый ответ.
Ответы лежат в replies.json рядом с программой — их можно править в Блокноте."""
import json
import re
import sys
from pathlib import Path

DEFAULT = [
    # Example call hints. Edit replies.json next to the program to use your own script.
    {"name": "Busy", "keys": ["busy", "driving", "bad time", "not a good time", "in the middle", "on a job", "can't talk"], "reply": "Totally get it — I'll keep it short. Can I just text you the link so you can check it when you have a minute?", "ru": "Понимаю — коротко. Можно просто прислать ссылку, посмотрите, когда будет минутка?"},
    {"name": "Not interested", "keys": ["not interested", "no thanks", "no thank you", "don't need", "do not need"], "reply": "No problem. It's already put together, so it costs you nothing to look. Want me to just send it over?", "ru": "Без проблем. Всё уже готово, посмотреть бесплатно. Просто прислать?"},
    {"name": "How much", "keys": ["how much", "price", "cost", "charge", "pay for", "expensive"], "reply": "Good question — first just see if you like it. If you do, I'll walk you through the options, it takes two minutes.", "ru": "Хороший вопрос — сначала посмотрите, нравится ли. Если да, за пару минут расскажу варианты."},
    {"name": "Who are you", "keys": ["who is this", "who are you", "what is this about", "what's this about", "what company", "who's calling"], "reply": "Sorry — I'm Alex with Example Studio. I put something together for your business and wanted to send it over. Can I text you the link?", "ru": "Я Алекс из Example Studio. Подготовил кое-что для вашего бизнеса. Прислать ссылку?"},
    {"name": "Where did you get my number", "keys": ["get my number", "where did you get", "how did you get", "scam", "is this real"], "reply": "Fair question — it's from your public Google listing. I'm not asking for any payment or info, just sending a link.", "ru": "Справедливо — номер из открытой карточки в Google. Ничего не прошу, только ссылку отправить."},
    {"name": "Email me", "keys": ["my email", "email is", "gmail", "dot com", "send it to"], "reply": "Got it, sending it over right now. I'll give you a quick call tomorrow to hear what you think. Works for you?", "ru": "Понял, отправляю. Завтра наберу узнать мнение. Удобно?"},
    {"name": "Call me back", "keys": ["call me back", "call back", "call later", "next week"], "reply": "Of course. I'll text you the link now so it's there — what time works best for a quick call?", "ru": "Конечно. Скину ссылку сейчас — во сколько удобно созвониться?"},
    {"name": "Ask my partner", "keys": ["my partner", "my wife", "business partner", "my boss", "talk to my"], "reply": "Makes sense. I'll send the link so you can both look at it together.", "ru": "Логично. Пришлю ссылку, посмотрите вместе."},
    {"name": "Yes, send it", "keys": ["sure", "go ahead", "send it", "sounds good", "why not", "that works"], "reply": "Awesome — sending it now. Take a look whenever you have a minute, and I'll call you tomorrow. Have a great day!", "ru": "Отлично — отправляю. Посмотрите, когда будет минутка, завтра наберу. Хорошего дня!"},
]


def _path() -> Path:
    base = Path(sys.argv[0]).resolve().parent
    return base / "replies.json"


def load() -> list:
    p = _path()
    if not p.exists():
        try:
            p.write_text(json.dumps(DEFAULT, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            return DEFAULT
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return DEFAULT


def match(text: str, items: list):
    """Первая подходящая подсказка. Короткие слова (ok, sure) ищем целым словом."""
    t = " " + re.sub(r"[^a-z' ]", " ", text.lower()) + " "
    for it in items:
        for k in it["keys"]:
            if f" {k.lower()} " in t:
                return it
    return None
