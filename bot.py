
import os
import re
import sqlite3
import logging
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
OWNER_ID = os.getenv("OWNER_USER_ID", "").strip()

DB_PATH = BASE_DIR / "database" / "posts.db"

logging.basicConfig(
    filename=BASE_DIR / "logs" / "bot.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


def initialize_database():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_url TEXT UNIQUE NOT NULL,
                published_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def valid_instagram_url(text):
    urls = re.findall(r'https?://[^\s]+', text)

    for url in urls:
        url = url.rstrip(".,);]")
        parsed = urlparse(url)

        if parsed.hostname in (
            "instagram.com",
            "www.instagram.com",
        ):
            return url

    return None


def already_published(url):
    with sqlite3.connect(DB_PATH) as conn:
        result = conn.execute(
            "SELECT id FROM posts WHERE post_url = ?",
            (url,)
        ).fetchone()

    return result is not None


def register_publication(url):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO posts (post_url) VALUES (?)",
            (url,)
        )


def authorized(update):
    user = update.effective_user

    return (
        user is not None
        and OWNER_ID.isdigit()
        and str(user.id) == OWNER_ID
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return

    await update.message.reply_text(
        "BOT DE VAGAS ATIVO\n\n"
        "/me - Consultar seu ID\n"
        "/publicar - Publicar uma vaga\n"
        "/status - Verificar configuração"
    )


async def me(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return

    await update.message.reply_text(
        f"Seu Telegram ID: {update.effective_user.id}"
    )


async def group_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return

    await update.message.reply_text(
        f"ID deste grupo: {update.effective_chat.id}"
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return

    await update.message.reply_text(
        "BOT: OPERACIONAL\n"
        f"Destino configurado: {'SIM' if CHAT_ID else 'NÃO'}\n"
        f"Token configurado: {'SIM' if TOKEN else 'NÃO'}"
    )


async def publicar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return

    message = update.message

    if message.chat.type != "private":
        await message.reply_text(
            "Utilize o comando no privado do bot."
        )
        return

    if not CHAT_ID:
        await message.reply_text("Configure o ID do grupo no .env.")
        return

    if not message.photo:
        await message.reply_text(
            "Envie a imagem da vaga com a legenda neste formato:\n\n"
            "/publicar\n"
            "Descrição da vaga\n"
            "https://www.instagram.com/p/..."
        )
        return

    caption = message.caption or ""
    caption = re.sub(
        r"^/publicar(?:@\w+)?\s*",
        "",
        caption,
        count=1
    ).strip()

    post_url = valid_instagram_url(caption)

    if not post_url:
        await message.reply_text(
            "Não encontrei um link válido do Instagram na legenda."
        )
        return

    if already_published(post_url):
        await message.reply_text(
            "Esta publicação já foi encaminhada anteriormente."
        )
        return

    final_caption = (
        "📢 OPORTUNIDADE DE EMPREGO\n\n"
        f"{caption}\n\n"
        "🔗 Publicação original no Instagram"
    )

    try:
        if len(final_caption) <= 1024:
            await context.bot.send_photo(
                chat_id=CHAT_ID,
                photo=message.photo[-1].file_id,
                caption=final_caption,
            )
        else:
            await context.bot.send_photo(
                chat_id=CHAT_ID,
                photo=message.photo[-1].file_id,
            )
            await context.bot.send_message(
                chat_id=CHAT_ID,
                text=final_caption,
            )

        register_publication(post_url)

        await message.reply_text(
            "✅ Vaga publicada com sucesso no grupo!"
        )

        logger.info("Publicação realizada: %s", post_url)

    except Exception:
        logger.exception("Erro ao publicar")
        await message.reply_text(
            "Não foi possível publicar. Consulte o log do sistema."
        )


async def error_handler(update, context):
    logger.error(
        "Erro durante processamento",
        exc_info=context.error
    )


def main():
    if not TOKEN:
        raise RuntimeError("Token não configurado no .env")

    if not OWNER_ID.isdigit():
        raise RuntimeError("OWNER_USER_ID inválido")

    initialize_database()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("me", me))
    app.add_handler(CommandHandler("id", group_id))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("publicar", publicar))
    app.add_handler(
    MessageHandler(filters.PHOTO, publicar)
)

    app.add_error_handler(error_handler)

    logger.info("Bot iniciado")

    print("BOT DE VAGAS INICIADO")
    print("Aguardando comandos do Telegram...")

    app.run_polling()


if __name__ == "__main__":
    main()
