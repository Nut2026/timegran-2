import json
import os
import re
from datetime import datetime

from telegram import Update
from telegram.ext import ContextTypes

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


async def record_activity(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
            "message_id": update.message.message_id,
            "timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        }
    )

    save_data(data)

    await update.message.set_reaction("⚡")
