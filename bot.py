"""
Telegram бот для сокращения ссылок с помощью TinyURL API.
Сохраняет историю ссылок каждого пользователя в SQLite базе данных.

Команды:
    /start   — приветственное сообщение
    /history — последние 10 коротких ссылок
    /clear   — очистить историю

Просто отправьте длинный URL — бот вернёт короткую ссылку.
"""

import os
import re
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

# Загружаем переменные окружения
load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")

# Файл базы данных SQLite
DB_FILE = Path("links.db")

# TinyURL API endpoint
TINYURL_API = "https://tinyurl.com/api-create.php"

# Настраиваем логирование
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Регулярное выражение для проверки URL
URL_PATTERN = re.compile(
    r"^https?://"                          # протокол
    r"(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|"  # домен
    r"localhost|"                           # или localhost
    r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})"  # или IP
    r"(?::\d+)?"                           # опциональный порт
    r"(?:/?|[/?]\S+)$",
    re.IGNORECASE,
)


def init_db() -> None:
    """Создаёт таблицу в базе данных, если её ещё нет."""
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS links (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL,
                username    TEXT,
                original    TEXT NOT NULL,
                short       TEXT NOT NULL,
                created_at  TEXT NOT NULL
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_user_id ON links (user_id)")
        conn.commit()


def save_link(user_id: int, username: str, original: str, short: str) -> None:
    """Сохраняет пару оригинальная/короткая ссылка в базу данных."""
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            "INSERT INTO links (user_id, username, original, short, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, username, original, short, datetime.now().isoformat()),
        )
        conn.commit()


def get_user_history(user_id: int, limit: int = 10) -> list[tuple]:
    """
    Возвращает последние N ссылок пользователя.
    Каждая запись: (original, short, created_at)
    """
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.execute(
            "SELECT original, short, created_at FROM links "
            "WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        )
        return cursor.fetchall()


def clear_user_history(user_id: int) -> int:
    """Удаляет всю историю ссылок пользователя. Возвращает количество удалённых записей."""
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.execute("DELETE FROM links WHERE user_id = ?", (user_id,))
        conn.commit()
        return cursor.rowcount


async def shorten_url(long_url: str) -> str | None:
    """
    Сокращает URL через TinyURL API.
    Возвращает короткую ссылку или None при ошибке.
    """
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(TINYURL_API, params={"url": long_url})
            if resp.status_code == 200:
                short = resp.text.strip()
                # Проверяем, что получили именно ссылку
                if short.startswith("http"):
                    return short
        return None
    except httpx.RequestError as e:
        logger.error(f"Ошибка запроса к TinyURL: {e}")
        return None


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик /start."""
    text = (
        "🔗 *Бот для сокращения ссылок*\n\n"
        "Просто отправьте мне длинный URL,\n"
        "и я верну вам короткую ссылку через TinyURL\\.\n\n"
        "📋 *Команды:*\n"
        "/history — последние 10 ссылок\n"
        "/clear — очистить историю\n\n"
        "📌 *Пример:*\n"
        "Отправьте: `https://www.example.com/very/long/path?with=params`\n"
        "Получите: `https://tinyurl.com/abc123`"
    )
    await update.message.reply_text(text, parse_mode="MarkdownV2")


async def cmd_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Обработчик /history.
    Показывает последние 10 коротких ссылок пользователя.
    """
    user_id = update.effective_user.id
    records = get_user_history(user_id)

    if not records:
        await update.message.reply_text(
            "📭 У вас нет сохранённых ссылок.\n"
            "Отправьте мне URL, чтобы сократить его!"
        )
        return

    lines = [f"📚 *Ваши последние {len(records)} ссылок:*\n"]

    for i, (original, short, created_at) in enumerate(records, 1):
        # Обрезаем длинные URL для отображения
        display_url = original[:50] + "..." if len(original) > 50 else original
        dt = datetime.fromisoformat(created_at).strftime("%d.%m %H:%M")

        lines.append(
            f"*{i}.* [{display_url}]({short})\n"
            f"   🔗 `{short}`\n"
            f"   📅 {dt}\n"
        )

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Обработчик /clear.
    Удаляет всю историю ссылок пользователя.
    """
    user_id = update.effective_user.id
    deleted = clear_user_history(user_id)

    if deleted == 0:
        await update.message.reply_text("📭 История уже пуста.")
    else:
        await update.message.reply_text(
            f"✅ История очищена!\n"
            f"Удалено записей: {deleted}"
        )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Обработчик текстовых сообщений.
    Если сообщение содержит URL — сокращает его и сохраняет в историю.
    """
    user = update.effective_user
    text = update.message.text.strip()

    # Добавляем протокол, если отсутствует
    if text.startswith("www."):
        text = "https://" + text

    # Проверяем, является ли текст URL
    if not URL_PATTERN.match(text):
        await update.message.reply_text(
            "❌ Это не похоже на URL.\n"
            "Пример корректного URL:\n"
            "`https://example.com/path`",
            parse_mode="Markdown",
        )
        return

    # Показываем индикатор загрузки
    await update.message.reply_text("⏳ Сокращаю ссылку...")

    # Сокращаем URL
    short_url = await shorten_url(text)

    if not short_url:
        await update.message.reply_text(
            "❌ Не удалось сократить ссылку.\n"
            "Попробуйте позже или проверьте URL."
        )
        return

    # Сохраняем в базу данных
    username = user.username or user.first_name or "unknown"
    save_link(user.id, username, text, short_url)

    # Отправляем результат
    display_original = text[:60] + "..." if len(text) > 60 else text

    await update.message.reply_text(
        f"✅ *Ссылка сокращена!*\n\n"
        f"📎 Оригинал:\n`{display_original}`\n\n"
        f"🔗 Короткая ссылка:\n`{short_url}`\n\n"
        f"_Сохранено в историю /history_",
        parse_mode="Markdown",
    )

    logger.info(f"Сокращена ссылка для user_id={user.id}: {text[:50]}... -> {short_url}")


def main() -> None:
    """Точка входа — инициализирует БД и запускает бота."""
    if not TELEGRAM_TOKEN:
        raise ValueError("Не задан TELEGRAM_TOKEN в .env файле")

    # Инициализируем базу данных
    init_db()
    logger.info(f"База данных инициализирована: {DB_FILE}")

    app = Application.builder().token(TELEGRAM_TOKEN).build()

    # Регистрируем обработчики
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("history", cmd_history))
    app.add_handler(CommandHandler("clear", cmd_clear))

    # Обработчик текстовых сообщений (для URL)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("🔗 Бот для сокращения ссылок запущен. Ctrl+C для остановки.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
