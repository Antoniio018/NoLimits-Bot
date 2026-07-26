import os

from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

if not TOKEN:
    raise RuntimeError("Define la variable de entorno TELEGRAM_BOT_TOKEN antes de ejecutar el bot.")


# Funciones aquí son /x en Telegram
async def say_hello(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Hello World")


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(update.message.text)


application = ApplicationBuilder().token(TOKEN).build()

application.add_handler(CommandHandler("start", say_hello))
# application.add_handler(CommandHandler("echo", echo))

application.run_polling(allowed_updates=Update.ALL_TYPES)