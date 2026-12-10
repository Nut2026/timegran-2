import json
import os
import re
import uuid
from datetime import datetime

from telegram import Update
from telegram.ext import ContextTypes

from commands import (
    clear_previous_activity_data,
    get_chat_state,
    load_activity_state,
    record_undoable_action,
    save_activity_state,
)


DATA_FILE = "activity_and_details.json"

ENTRY_PATTERN = re.compile(
    r"^(?P<activity>.+?)\s*(?::\s+|\s+-\s+)(?P<details>.+)$",
    re.IGNORECASE,
)

END_PATTERN = re.compile(r"^END \(.+\)$")

TIME_FORMAT = "%d/%m/%Y %H:%M:%S"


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


def calculate_duration(start_time, end_time):
    """
    Calculate the time between two saved timestamps, taking only hours and minutes (HH:MM).
    Seconds are ignored. 19:49:59 is taken as 1949 hour.
    """
    start = datetime.strptime(start_time, TIME_FORMAT).replace(
        second=0,
        microsecond=0,
    )
    end = datetime.strptime(end_time, TIME_FORMAT).replace(
        second=0,
        microsecond=0,
    )

    total_minutes = int((end - start).total_seconds() // 60)

    hours = total_minutes // 60
    minutes = total_minutes % 60

    if hours == 0:
        return f"{minutes}min"

    return f"{hours}h {minutes}min"


async def record_activity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Detect and save an activity, its details, full message, and start time."""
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

    state = load_activity_state()
    chat_state = get_chat_state(state, chat_id)

    clear_previous_activity_data(chat_data, chat_state)

    entry_id = uuid.uuid4().hex

    chat_data["entries"].append(
        {
            "entry_id": entry_id,
            "activity": activity,
            "details": details,
            "full_message": text,
            "start_message_id": update.message.message_id,
            "start_time": datetime.now().strftime(TIME_FORMAT),
        }
    )

    save_data(data)

    record_undoable_action(
        chat_state,
        {
            "type": "start_added",
            "entry_id": entry_id,
            "entry_index": len(chat_data["entries"]) - 1,
            "entry": chat_data["entries"][-1],
        },
    )

    save_activity_state(state)

    await update.message.set_reaction("⚡")


async def record_end(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Detect a reply formatted as 'END (any_value)' and save the end time and duration."""
    if not update.message or not update.message.text:
        return

    text = update.message.text.strip()

    if not END_PATTERN.match(text):
        return

    target_message = update.message.reply_to_message

    if target_message is None:
        return

    data = load_data()
    chat_data = get_chat_data(data, update.effective_chat.id)

    state = load_activity_state()
    chat_state = get_chat_state(state, update.effective_chat.id)

    clear_previous_activity_data(chat_data, chat_state)

    for entry in chat_data["entries"]:
        if entry.get("start_message_id") != target_message.message_id:
            continue

        if "end_time" in entry:
            return

        end_time = datetime.now().strftime(TIME_FORMAT)
        entry["end_message_id"] = update.message.message_id
        entry["end_time"] = end_time
        entry["duration"] = calculate_duration(entry["start_time"], end_time)

        save_data(data)

        if entry.get("entry_id"):
            record_undoable_action(
                chat_state,
                {
                    "type": "end_added",
                    "entry_id": entry["entry_id"],
                    "end_message_id": update.message.message_id,
                    "end_time": end_time,
                    "duration": entry["duration"],
                },
            )

            save_activity_state(state)

        await update.message.set_reaction("⚡")

        return
