import json
import os
import re

from datetime import datetime
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from commands import start, online, unreact

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
AUTHORISED_CHAT_IDS = {
    int(chat_id.strip())
    for chat_id in os.getenv("AUTHORISED_CHAT_IDS", "").split(",")
    if chat_id.strip()
}

DATA_FILE = "activity_and_details.json"

ENTRY_PATTERN = re.compile(
    r"^(?P<activity>.+?)\s*(?::\s+|\s+-\s+)(?P<details>.+)$",
    re.IGNORECASE,
)


def load_data():
    """Read saved activities and details, creating the JSON file if needed."""
    if not os.path.exists(DATA_FILE):
        return {}

    with open(DATA_FILE, "r", encoding="utf-8") as file:
        try:
            data = json.load(file)
        except json.JSONDecodeError:
            return {}

    return data if isinstance(data, dict) else {}


def save_data(data):
    """Save activities and details, creating the JSON file if needed."""
    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def get_chat_data(data, chat_id):
    """Get or create the saved entries for one Telegram chat."""
    chat_id = str(chat_id)

    if chat_id not in data:
        data[chat_id] = {"entries": []}

    return data[chat_id]


async def handle_entry(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Detect and save an activity, its details, full message, and timestamp."""
    if not update.message or not update.message.text:
        return

    chat_id = update.effective_chat.id
    text = update.message.text.strip()

    if text.startswith("/"):
        return

    match = ENTRY_PATTERN.match(text)

    if not match:
        return

    activity = match.group("activity").strip()
    details = match.group("details").strip()

    if not activity or not details:
        return

    data = load_data()
    chat_data = get_chat_data(data, chat_id)

    chat_data["entries"].append(
        {
            "activity": activity,
            "details": details,
            "full_message": text,
            "timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        }
    )

    save_data(data)

    await update.message.set_reaction("⚡")


def main():
    """Start the bot and keep it listening for authorised Telegram chats."""
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN is missing from .env")

    if not AUTHORISED_CHAT_IDS:
        raise ValueError("AUTHORISED_CHAT_IDS is missing from .env")

    application = Application.builder().token(BOT_TOKEN).build()

    authorised_group_filter = (
        filters.Chat(chat_id=AUTHORISED_CHAT_IDS) & filters.ChatType.GROUPS
    )

    application.add_handler(
        CommandHandler("start", start, filters=authorised_group_filter)
    )
    application.add_handler(
        CommandHandler("online", online, filters=authorised_group_filter)
    )
    application.add_handler(
        CommandHandler("unreact", unreact, filters=authorised_group_filter)
    )

    application.add_handler(
        MessageHandler(authorised_group_filter, handle_entry)
    )

    application.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
