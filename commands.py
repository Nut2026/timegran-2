import json

from datetime import datetime
from telegram import Update
from telegram.ext import ContextTypes

DATA_FILE = "activity_and_details.json"
CONFIG_FILE = "config.json"

TIME_FORMAT = "%d/%m/%Y %H:%M:%S"


def load_data():
    """Read saved activities and details, creating the JSON file if needed."""
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

    return data if isinstance(data, dict) else {}


def load_config():
    """Read the bot's config settings from config.json."""
    with open(CONFIG_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def format_duration(duration):
    """Format a stored duration as hours and minutes, without seconds."""
    hours, minutes = divmod(duration, 60)

    if hours == 0:
        return f"{minutes}min"

    return f"{hours}h {minutes}min"


def format_clock(timestamp):
    """Format a stored timestamp as a four-digit clock time."""
    time = datetime.strptime(timestamp, TIME_FORMAT)
    return time.strftime("%H%M")


def get_today_entries(entries):
    """Get completed activity entries that started today."""
    today = datetime.now().strftime("%d/%m/%Y")

    return [
        entry
        for entry in entries
        if entry.get("start_time", "").startswith(today)
        and entry.get("end_time")
        and entry.get("duration")
    ]


def sort_entries(entries):
    """Sort completed entries by the time they started."""
    return sorted(
        entries,
        key=lambda entry: datetime.strptime(
            entry["start_time"], TIME_FORMAT
        ),
    )


def build_summary(chat_entries):
    """Build the summary text from today's completed activity entries."""
    config = load_config()
    entries = sort_entries(get_today_entries(chat_entries))

    now = datetime.now()
    weekday = now.strftime("%A")
    date = now.strftime("%d/%m")

    daily_target = config["daily_targets"][weekday]
    main_activities = config["main_activities"]
    extra_activities = config["extra_activities"]

    summary_lines = [f"Summary so far ({date} {weekday[:3]})"]
    activity_number = 1
    total_minutes = 0

    for category in main_activities:
        category_entries = [
            entry for entry in entries if entry["activity"] == category
        ]

        if not category_entries:
            continue

        category_duration = sum(
            parse_duration(entry["duration"])
            for entry in category_entries
        )

        total_minutes += category_duration

        summary_lines.append("")
        summary_lines.append(
            f"{activity_number}. {category} "
            f"{format_duration(category_duration)}"
        )

        for entry in category_entries:
            start_time = format_clock(entry["start_time"])
            end_time = format_clock(entry["end_time"])

            summary_lines.append(
                f"{start_time}-{end_time} ({entry['duration']})"
            )

        activity_number += 1

    extra_entries = [
        entry for entry in entries if entry["activity"] == extra_activities
    ]

    if extra_entries:
        summary_lines.append("")

        for entry in extra_entries:
            start_time = format_clock(entry["start_time"])
            end_time = format_clock(entry["end_time"])
            duration = entry["duration"]

            summary_lines.append(
                f"{start_time}-{end_time} ({duration}) {entry['details']}"
            )

            total_minutes += parse_duration(entry["duration"])

    time_left = max(daily_target * 60 - total_minutes, 0)

    summary_lines.append("")
    summary_lines.append(f"Time left: {format_duration(time_left)}")

    return "\n".join(summary_lines)


def parse_duration(duration):
    """Convert a formatted duration into minutes."""
    parts = duration.split()

    if len(parts) == 1:
        return int(parts[0].replace("min", ""))

    hours = int(parts[0].replace("h", ""))
    minutes = int(parts[1].replace("min", ""))

    return hours * 60 + minutes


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


async def summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Shows a summary of today's completed activities and time left."""
    message = update.effective_message
    chat_id = str(update.effective_chat.id)

    data = load_data()
    chat_entries = data.get(chat_id, {}).get("entries", [])

    await message.reply_text(build_summary(chat_entries))
