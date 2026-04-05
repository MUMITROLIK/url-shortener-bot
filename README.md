# 🔗 URL Shortener Bot — Telegram бот для коротких ссылок

## Описание

Telegram-бот, который сокращает длинные URL через TinyURL API.
История ссылок каждого пользователя сохраняется в SQLite базе данных.

## Технологии

- **Python 3.11+**
- `python-telegram-bot 20.x`
- `httpx` — HTTP-запросы к TinyURL API
- `sqlite3` — встроенная БД Python (история ссылок)
- `python-dotenv`

## Установка

```bash
cd url_shortener_bot
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Настройка

```env
TELEGRAM_TOKEN=123456789:ABCdef...
```

TinyURL не требует API-ключа — работает бесплатно без регистрации.

## Запуск

```bash
python bot.py
```

## Примеры использования

```
Пользователь: https://www.example.com/very/long/path?with=many&params=here

Бот:
✅ Ссылка сокращена!

📎 Оригинал:
https://www.example.com/very/long/path?with=many&params=here

🔗 Короткая ссылка:
https://tinyurl.com/2p9h8z5t

/history
📚 Ваши последние 3 ссылки:

1. [https://www.example.com/very/lon...](https://tinyurl.com/2p9h8z5t)
   🔗 https://tinyurl.com/2p9h8z5t
   📅 04.04 15:23
```

> **Скриншот:** `[screenshot placeholder]`
