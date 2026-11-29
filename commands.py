from telegram import Update
from telegram.ext import ContextTypes


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Supports the standard `/start` command.
    Note: Refer to `/help` in the future.
    """
    message = update.effective_message
    await message.reply_text("I'm here!")


async def online(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tells the user that it's online."""
    message = update.effective_message
    await message.reply_text("I'm online!")


async def unreact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Removes the bot's reaction from a message the user replied to.
    Note: currently uses 'trial and error' and always unreacts because the bot
    couldn't read reaction details. A future alternative would be to record in
    memory the messages' IDs as soon as the bot reacts.
    """
    message = update.effective_message
    target_message = message.reply_to_message

    if target_message is None:
        return

    try:
        await target_message.set_reaction(reaction=None)
    except Exception:
        return
