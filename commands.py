from telegram import Update
from telegram.ext import ContextTypes


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Supports the standard `/start` command. Note: Have it refer to `/help` soon."""
    message = update.effective_message
    await message.reply_text("I'm here!")


async def online(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tells the user that it's online."""
    message = update.effective_message
    await message.reply_text("I'm online!")
