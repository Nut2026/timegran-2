import asyncio
import html
import json
import os
import re
import uuid
from datetime import datetime, timedelta

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationHandlerStop, ContextTypes


DATA_FILE = "activity_and_details.json"
CONFIG_FILE = "config.json"
ACTIVITY_STATE_FILE = "activity_state.json"

TIME_FORMAT = "%d/%m/%Y %H:%M:%S"
KNOWN_TIME_FORMAT = "%d/%m/%Y %H:%M"

ENTRY_PATTERN = re.compile(
    r"^(?P<activity>.+?)\s*(?::\s+|\s+-\s+)(?P<details>.+)$",
    re.IGNORECASE,
)

END_PATTERN = re.compile(r"^END \(.+\)$")

SUMMARY_HEADER_PATTERN = re.compile(
    r"Summary so far\s*\(",
)

SUMMARY_ENTRY_PATTERN = re.compile(
    r"^(?P<start_time>\d{4})-(?P<end_time>\d{4})\s+"
    r"\((?P<duration>.+?)\)"
    r"(?:\s+(?P<extra_details>.+))?$"
)

DAY_ALIASES = {
    "monday": "Monday",
    "tuesday": "Tuesday",
    "wednesday": "Wednesday",
    "thursday": "Thursday",
    "friday": "Friday",
    "saturday": "Saturday",
    "sunday": "Sunday",
    "mon": "Monday",
    "tue": "Tuesday",
    "wed": "Wednesday",
    "thu": "Thursday",
    "fri": "Friday",
    "sat": "Saturday",
    "sun": "Sunday",
}

DEFAULT_CONFIG = {
    "daily_targets": {
        "Monday": 7,
        "Tuesday": 7,
        "Wednesday": 7,
        "Thursday": 7,
        "Friday": 7,
        "Saturday": 7,
        "Sunday": 4,
    },
    "main_activities": [
        "Programming",
        "Japanese",
        "Computer Science",
        "Writing",
    ],
    "extra_activities": "Extra",
}


def load_data():
    """Read saved activities and details, creating the JSON file if needed."""
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

    return data if isinstance(data, dict) else {}


def save_data(data):
    """Save activities and details, creating the JSON file if needed."""
    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def load_config():
    """Read the bot's config settings from config.json."""
    with open(CONFIG_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def save_config(config):
    """Write config settings to config.json."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as file:
        json.dump(config, file, ensure_ascii=False, indent=2)


def get_chat_data(data, chat_id):
    """Get or create the saved entries for one Telegram chat."""
    chat_id = str(chat_id)

    if chat_id not in data:
        data[chat_id] = {"entries": []}

    return data[chat_id]


def load_activity_state():
    """Read transient activity state, such as the latest undo action."""
    try:
        with open(ACTIVITY_STATE_FILE, "r", encoding="utf-8") as file:
            state = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

    return state if isinstance(state, dict) else {}


def save_activity_state(state):
    """Save transient activity state, creating the JSON file if needed."""
    with open(ACTIVITY_STATE_FILE, "w", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)


def get_chat_state(state, chat_id):
    """Get or create the undo/redo state for one chat."""
    chat_id = str(chat_id)

    if chat_id not in state:
        state[chat_id] = {
            "undo_stack": [],
            "redo_stack": [],
        }

    chat_state = state[chat_id]
    chat_state.setdefault("undo_stack", [])
    chat_state.setdefault("redo_stack", [])

    return chat_state


def record_undoable_action(chat_state, action):
    """Save an action that /undo can reverse."""
    chat_state["undo_stack"].append(action)
    chat_state["redo_stack"] = []


def find_entry_by_id(entries, entry_id):
    """Find an activity entry by its unique ID."""
    for entry in entries:
        if entry.get("entry_id") == entry_id:
            return entry

    return None


def remove_entry_by_identity(entries, entry):
    """Remove an exact activity entry object from a list of entries."""
    for index, current_entry in enumerate(entries):
        if current_entry is entry:
            del entries[index]
            return True

    return False


def is_today(start_time):
    """Check whether a stored activity start time is from today."""
    try:
        entry_date = datetime.strptime(
            start_time[:16],
            KNOWN_TIME_FORMAT,
        ).date()
    except (TypeError, ValueError):
        return False

    return entry_date == datetime.now().date()


def clear_previous_activity_data(chat_data, chat_state):
    """
    Clear a chat's previous activity entries (activity_and_details.json)
    and undo/redo stack (activity_state.json).
    """
    chat_data["entries"] = [
        entry
        for entry in chat_data["entries"]
        if is_today(entry.get("start_time", ""))
    ]

    chat_state["undo_stack"] = []
    chat_state["redo_stack"] = []


def format_duration(duration):
    """Format a stored duration as hours and minutes, without seconds."""
    hours, minutes = divmod(duration, 60)

    if hours == 0:
        return f"{minutes}min"

    return f"{hours}h {minutes}min"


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
    hours, minutes = divmod(total_minutes, 60)

    if hours == 0:
        return f"{minutes}min"

    return f"{hours}h {minutes}min"


def format_clock(timestamp):
    """Format a stored timestamp as a four-digit clock time."""
    time = datetime.strptime(
        timestamp[:16],
        KNOWN_TIME_FORMAT,
    )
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
            entry["start_time"][:16],
            KNOWN_TIME_FORMAT,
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

    daily_target_minutes = daily_target * 60

    summary_lines.append("")

    if total_minutes >= daily_target_minutes:
        summary_lines.append(
            f"Total time spent: {format_duration(total_minutes)}"
        )
    else:
        time_left = daily_target_minutes - total_minutes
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


def extract_current_summary(command_text):
    """Extract the Summary so far text that follows a /store command."""
    match = SUMMARY_HEADER_PATTERN.search(command_text)

    if not match:
        return None

    return command_text[match.start():]


def get_summary_date(summary_text):
    """Get the date written in a Summary so far heading."""
    match = re.search(
        r"\((\d{2}/\d{2})\s+\w+\)",
        summary_text,
        re.IGNORECASE,
    )

    if not match:
        return None

    return f"{match.group(1)}/{datetime.now().year}"


def parse_summary_entries(summary_text, main_activities, extra_activities):
    """Turn the time lines in a summary into activity entries."""
    current_activity = None
    entries = []

    for line in summary_text.splitlines():
        line = line.strip()

        if not line:
            continue

        for activity in main_activities:
            if re.match(rf"^\d+\.\s+{re.escape(activity)}\s", line):
                current_activity = activity
                break

        if re.match(
            rf"^\d+\.\s+{re.escape(extra_activities)}\s",
            line,
        ):
            current_activity = extra_activities

        entry_match = SUMMARY_ENTRY_PATTERN.match(line)

        if not entry_match or current_activity is None:
            continue

        activity = current_activity
        extra_details = entry_match.group("extra_details")

        if activity != extra_activities or not extra_details:
            extra_details = "N/A"

        entries.append(
            {
                "activity": activity,
                "extra_details": extra_details,
                "start_time": entry_match.group("start_time"),
                "end_time": entry_match.group("end_time"),
            }
        )

    return entries


def entry_already_exists(entries, new_entry):
    """Check whether an entry with the same activity and times already exists."""
    new_start_time = datetime.strptime(
        new_entry["start_time"][:16],
        KNOWN_TIME_FORMAT,
    ).strftime("%H:%M")

    new_end_time = datetime.strptime(
        new_entry["end_time"][:16],
        KNOWN_TIME_FORMAT,
    ).strftime("%H:%M")

    for entry in entries:
        if entry.get("activity") != new_entry["activity"]:
            continue

        if not entry.get("start_time") or not entry.get("end_time"):
            continue

        stored_start_time = datetime.strptime(
            entry["start_time"][:16],
            KNOWN_TIME_FORMAT,
        ).strftime("%H:%M")

        stored_end_time = datetime.strptime(
            entry["end_time"][:16],
            KNOWN_TIME_FORMAT,
        ).strftime("%H:%M")

        if (
            stored_start_time == new_start_time
            and stored_end_time == new_end_time
        ):
            return True

    return False


def calculate_store_duration(start_time, end_time):
    """Calculate the duration between two summary times, without seconds."""
    start = datetime.strptime(start_time, "%H%M")
    end = datetime.strptime(end_time, "%H%M")

    total_minutes = int((end - start).total_seconds() // 60)
    hours, minutes = divmod(total_minutes, 60)

    if hours == 0:
        return f"{minutes}min"

    return f"{hours}h {minutes}min"


def get_start_minutes(entry):
    """Get an entry's start time as minutes since midnight."""
    start_time = datetime.strptime(
        entry["start_time"][:16],
        KNOWN_TIME_FORMAT,
    )

    return start_time.hour * 60 + start_time.minute


def insert_entry_in_time_order(entries, new_entry):
    """Insert an entry so entries remain ordered by start time."""
    new_start_minutes = get_start_minutes(new_entry)
    insertion_index = len(entries)

    for index, entry in enumerate(entries):
        if get_start_minutes(entry) > new_start_minutes:
            insertion_index = index
            break

    entries.insert(insertion_index, new_entry)

    return insertion_index


def find_active_entry(entries):
    """Find the most recent activity that has started but not ended."""
    active_entries = [
        entry
        for entry in entries
        if entry.get("start_time")
        and not entry.get("end_time")
    ]

    if not active_entries:
        return None

    return max(
        active_entries,
        key=get_start_minutes,
    )


def calculate_duration_from_start(start_time):
    """Calculate duration from a stored start time until now, using HH:MM only."""
    start = datetime.strptime(
        start_time[:16],
        KNOWN_TIME_FORMAT,
    )

    now = datetime.strptime(
        datetime.now().strftime(KNOWN_TIME_FORMAT),
        KNOWN_TIME_FORMAT,
    )

    total_minutes = max(
        int((now - start).total_seconds() // 60),
        0,
    )

    return format_duration(total_minutes)


def create_preview_entries(entries):
    """
    Return temporary copies of entries with ongoing activities treated as
    ended at the time the command message was sent. The JSON file is not modified.
    """
    now = datetime.now()
    preview_entries = []

    for entry in entries:
        preview_entry = dict(entry)

        if (
            preview_entry.get("start_time")
            and not preview_entry.get("end_time")
        ):
            end_time = now.strftime(TIME_FORMAT)
            duration = calculate_duration_from_start(
                preview_entry["start_time"]
            )

            preview_entry["end_time"] = end_time
            preview_entry["duration"] = duration

        preview_entries.append(preview_entry)

    return preview_entries


async def delete_command_after_delay(message):
    """Waits one second, then deletes the command message."""
    await asyncio.sleep(1)
    await message.delete()


async def set_activity_reaction(context, chat_id, message_id, react):
    """Unreact or re-react that message from the given message_id"""
    if message_id in (None, "N/A", ""):
        return

    try:
        await context.bot.set_message_reaction(
            chat_id=int(chat_id),
            message_id=int(message_id),
            reaction="⚡" if react else None,
        )
    except Exception:
        pass


def schedule_reminder_job(
    job_queue,
    *,
    job_id: str,
    chat_id: int | str,
    reminder_end: str,
    duration: str,
) -> None:
    """Job that schedules a reminder job for /until"""
    reminder_end = datetime.strptime(reminder_end, TIME_FORMAT).astimezone()
    formatted_time = reminder_end.strftime("%H:%M")
    # for 1h 0min or 2h 0min cases to be sent(/copied - mono's great for copying in Telegram) as 1h, 2h, etc.
    # a Python ><=3.9 compatible version:
    if duration.endswith(" 0min"):
        duration = duration[:-5]

    got_it_keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton("Got it!", callback_data="got_it")]]
    )

    async def send_reminder(ctx: ContextTypes.DEFAULT_TYPE):
        header = html.escape(f"It's {formatted_time}. Your time has arrived!")
        mono_end = html.escape(f"END ({duration})")
        await ctx.bot.send_message(
            chat_id=chat_id,
            text=f"{header}\n<code>{mono_end}</code>",
            parse_mode="HTML",
            reply_markup=got_it_keyboard,
        )

    job_queue.run_once(send_reminder, when=reminder_end, name=job_id)


async def got_it_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Deletes the bot message when 'Got it!' is clicked."""
    query = update.callback_query
    if query is None:
        return

    await query.answer()
    if query.message is not None:
        try:
            await query.message.delete()
        except Exception:
            pass


async def remind_me_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Schedules the end-time reminder when 'Remind me' is clicked."""
    query = update.callback_query
    if query is None or not query.data:
        return

    parts = query.data.split("|", maxsplit=2)
    if len(parts) != 3:
        return

    _, mins_text, reminder_end = parts
    try:
        target_end = datetime.strptime(reminder_end, TIME_FORMAT).astimezone()
    except ValueError:
        await query.answer()
        return

    if target_end <= datetime.now().astimezone():
        await query.answer()
        return

    duration = format_duration(int(mins_text))

    chat_id = query.message.chat_id if query.message else update.effective_chat.id

    state = load_activity_state()
    chat_state = get_chat_state(state, chat_id)

    already_in_state = any(
        entry.get("type") == "schedule_reminder"
        and entry.get("end_time") == reminder_end
        for entry in chat_state.get("undo_stack", [])
    )
    if already_in_state:
        await query.answer()
        return

    if context.job_queue is not None:
        job_id = f"reminder_{uuid.uuid4().hex}"
        schedule_reminder_job(
            context.job_queue,
            job_id=job_id,
            chat_id=chat_id,
            reminder_end=reminder_end,
            duration=duration,
        )

        record_undoable_action(
            chat_state,
            {
                "type": "schedule_reminder",
                "job_id": job_id,
                "chat_id": chat_id,
                "end_time": reminder_end,
                "duration": duration,
            },
        )
        save_activity_state(state)

        await query.answer()
    else:
        await query.answer()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Supports the standard `/start` command.
    Note: Have it refer to `/help` in the future.
    """
    message = update.effective_message
    chat_id = update.effective_chat.id

    await context.bot.send_message(
        chat_id=chat_id,
        text="I'm here!",
    )

    await delete_command_after_delay(message)


async def online(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tells the user that it's online."""
    message = update.effective_message
    chat_id = update.effective_chat.id

    await context.bot.send_message(
        chat_id=chat_id,
        text="I'm online!",
    )

    await delete_command_after_delay(message)


async def react(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Reacts to the message the user replied to with '⚡'"""
    message = update.effective_message
    target_message = message.reply_to_message

    if target_message is not None:
        try:
            await target_message.set_reaction(reaction="⚡")
        except Exception:
            pass

    await delete_command_after_delay(message)


async def unreact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Removes the bot's reaction from a message the user replied to.
    Note: currently uses 'trial and error' and always unreacts because the bot
    couldn't read reaction details. A future alternative would be to record in
    memory the messages' IDs as soon as the bot reacts.
    """
    message = update.effective_message
    target_message = message.reply_to_message

    if target_message is not None:
        try:
            await target_message.set_reaction(reaction=None)
        except Exception:
            pass

    await delete_command_after_delay(message)


async def summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Shows a summary of today's completed activities and time left."""
    message = update.effective_message
    chat_id = update.effective_chat.id

    data = load_data()
    chat_entries = data.get(str(chat_id), {}).get("entries", [])

    summary_text = html.escape(build_summary(chat_entries))

    await context.bot.send_message(
        chat_id=chat_id,
        text=f"<blockquote>{summary_text}</blockquote>",
        parse_mode="HTML",
    )

    await delete_command_after_delay(message)


async def summarys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Shows a preview summary that treats ongoing activities as ended now.
    Unlike `/summary`, this does not modify activity_and_details.json.
    """
    message = update.effective_message
    chat_id = update.effective_chat.id

    data = load_data()
    chat_entries = data.get(str(chat_id), {}).get("entries", [])

    preview_entries = create_preview_entries(chat_entries)
    summary_text = html.escape(build_summary(preview_entries))

    preview_text = f"[PREVIEW]\n{summary_text}"

    await context.bot.send_message(
        chat_id=chat_id,
        text=f"<blockquote>{preview_text}</blockquote>",
        parse_mode="HTML",
    )

    await delete_command_after_delay(message)


async def end(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Bot-substitute the user and replies to the last active/ongoing activity
    with 'END (duration)'.
    """
    message = update.effective_message
    chat_id = str(update.effective_chat.id)

    data = load_data()
    chat_data = get_chat_data(data, chat_id)

    state = load_activity_state()
    chat_state = get_chat_state(state, chat_id)

    clear_previous_activity_data(chat_data, chat_state)

    active_entry = find_active_entry(chat_data["entries"])

    if active_entry is not None:
        end_time = datetime.now().strftime(TIME_FORMAT)
        duration = calculate_duration_from_start(active_entry["start_time"])

        start_message_id = active_entry.get("start_message_id")
        end_message_id = None

        if start_message_id not in (None, "N/A"):
            try:
                sent_message = await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=f"END ({duration})",
                    reply_to_message_id=int(start_message_id),
                )
                end_message_id = sent_message.message_id
            except Exception:
                pass

        active_entry["end_message_id"] = end_message_id
        active_entry["end_time"] = end_time
        active_entry["duration"] = duration

        save_data(data)

        if active_entry.get("entry_id"):
            record_undoable_action(
                chat_state,
                {
                    "type": "end_added",
                    "entry_id": active_entry["entry_id"],
                    "end_message_id": end_message_id,
                    "end_time": end_time,
                    "duration": duration,
                },
            )

            save_activity_state(state)

    await delete_command_after_delay(message)

    raise ApplicationHandlerStop


async def store(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Adds missing activities from a pasted Summary so far."""
    message = update.effective_message
    command_text = message.text

    current_summary = extract_current_summary(command_text)

    if current_summary is None:
        await delete_command_after_delay(message)
        return

    summary_date = get_summary_date(current_summary)

    if summary_date is None:
        await delete_command_after_delay(message)
        return

    config = load_config()
    parsed_entries = parse_summary_entries(
        current_summary,
        config["main_activities"],
        config["extra_activities"],
    )

    data = load_data()
    chat_data = get_chat_data(data, update.effective_chat.id)

    state = load_activity_state()
    chat_state = get_chat_state(state, update.effective_chat.id)

    stored_new_entries = 0

    for parsed_entry in parsed_entries:
        start_time = (
            f"{summary_date} "
            f"{parsed_entry['start_time'][:2]}:"
            f"{parsed_entry['start_time'][2:]}:xx"
        )
        end_time = (
            f"{summary_date} "
            f"{parsed_entry['end_time'][:2]}:"
            f"{parsed_entry['end_time'][2:]}:xx"
        )

        new_entry = {
            "activity": parsed_entry["activity"],
            "start_time": start_time,
            "end_time": end_time,
        }

        if entry_already_exists(chat_data["entries"], new_entry):
            continue

        entry_id = uuid.uuid4().hex

        manual_entry = {
            "entry_id": entry_id,
            "activity": parsed_entry["activity"],
            "details": parsed_entry["extra_details"],
            "full_message": "N/A",
            "start_message_id": "N/A",
            "start_time": start_time,
            "end_message_id": "N/A",
            "end_time": end_time,
            "duration": calculate_store_duration(
                parsed_entry["start_time"],
                parsed_entry["end_time"],
            ),
            "obtained_from": "manual",
        }

        insertion_index = insert_entry_in_time_order(
            chat_data["entries"],
            manual_entry,
        )

        record_undoable_action(
            chat_state,
            {
                "type": "start_added",
                "entry_id": entry_id,
                "entry_index": insertion_index,
                "entry": manual_entry,
            },
        )

        stored_new_entries += 1

    if stored_new_entries > 0:
        save_data(data)
        save_activity_state(state)
        await message.set_reaction("⚡")

    await delete_command_after_delay(message)


async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Adds a missed activity (i.e., when the bot's offline) start or END action
    from a message the user replies to.

    For END actions, it closes the most recent activity that has started but
    not ended. Direct message-by-message comparison isn't an approach because
    Telegram's Bot API only provides one level of reply_to_message, i.e. the bot
    cannot see the activity message that the END message itself replied to.
    """
    message = update.effective_message
    chat_id = str(update.effective_chat.id)
    target_message = message.reply_to_message

    if target_message is None or not target_message.text:
        await delete_command_after_delay(message)
        return

    text = target_message.text.strip()
    local_time = target_message.date.astimezone().strftime(TIME_FORMAT)

    data = load_data()
    chat_data = get_chat_data(data, chat_id)

    state = load_activity_state()
    chat_state = get_chat_state(state, chat_id)

    if is_today(local_time) and any(not is_today(entry.get("start_time", "")) for entry in chat_data["entries"]):
        clear_previous_activity_data(chat_data, chat_state)

    entries = chat_data["entries"]
    action_added = False

    activity_match = ENTRY_PATTERN.match(text)
    end_match = END_PATTERN.match(text)

    if activity_match and not text.startswith("/"):
        open_entries = [
            entry
            for entry in entries
            if entry.get("start_time")
            and "end_time" not in entry
        ]

        if open_entries:
            await delete_command_after_delay(message)
            return

        activity = activity_match.group("activity").strip()
        details = activity_match.group("details").strip()

        if activity and details:
            entry_id = uuid.uuid4().hex

            entry = {
                "entry_id": entry_id,
                "activity": activity,
                "details": details,
                "full_message": text,
                "start_message_id": target_message.message_id,
                "start_time": local_time,
            }

            insertion_index = insert_entry_in_time_order(entries, entry)

            record_undoable_action(
                chat_state,
                {
                    "type": "start_added",
                    "entry_id": entry_id,
                    "entry_index": insertion_index,
                    "entry": entry,
                },
            )

            action_added = True

    elif end_match:
        open_entries = [
            entry
            for entry in entries
            if entry.get("start_time")
            and "end_time" not in entry
        ]

        if open_entries:
            target_entry = max(
                open_entries,
                key=lambda entry: datetime.strptime(
                    entry["start_time"][:16],
                    KNOWN_TIME_FORMAT,
                ),
            )

            target_entry["end_message_id"] = target_message.message_id
            target_entry["end_time"] = local_time
            target_entry["duration"] = calculate_duration(
                target_entry["start_time"],
                local_time,
            )

            if target_entry.get("entry_id"):
                record_undoable_action(
                    chat_state,
                    {
                        "type": "end_added",
                        "entry_id": target_entry["entry_id"],
                        "end_message_id": target_message.message_id,
                        "end_time": local_time,
                        "duration": target_entry["duration"],
                    },
                )

            action_added = True

    if action_added:
        save_data(data)
        save_activity_state(state)
        await message.set_reaction("⚡")

    await delete_command_after_delay(message)


async def undo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Undoes the last tracked action, either
    1. an activity start or an activity END, as well as scheduled reminders
    2. a full chat-specific JSON replacement via /edit
    Moves that action onto the redo stack for unlimited undos and redos.
    """
    message = update.effective_message
    chat_id = str(update.effective_chat.id)

    state = load_activity_state()
    chat_state = get_chat_state(state, chat_id)
    undo_stack = chat_state["undo_stack"]

    if not undo_stack:
        await delete_command_after_delay(message)
        return

    action = undo_stack.pop()
    action_type = action.get("type")

    if action_type == "json_replaced":
        data = load_data()
        before = action.get("before")

        if before is None:
            data.pop(chat_id, None)
        else:
            data[chat_id] = before

        save_data(data)

        chat_state["redo_stack"].append(action)
        save_activity_state(state)

        await message.set_reaction("⚡")
        await delete_command_after_delay(message)
        return

    data = load_data()
    chat_data = get_chat_data(data, chat_id)
    entries = chat_data["entries"]

    if action_type == "start_added":
        entry = find_entry_by_id(entries, action["entry_id"])

        if entry is not None:
            await set_activity_reaction(
                context,
                chat_id,
                entry.get("start_message_id"),
                react=False,
            )
            remove_entry_by_identity(entries, entry)

    elif action_type == "end_added":
        entry = find_entry_by_id(entries, action["entry_id"])

        if entry is not None:
            entry.pop("end_message_id", None)
            entry.pop("end_time", None)
            entry.pop("duration", None)

            end_message_id = action.get("end_message_id")

            await set_activity_reaction(
                context,
                chat_id,
                end_message_id,
                react=False,
            )

    elif action_type == "schedule_reminder":
        job_id = action.get("job_id")
        if context.job_queue is not None and job_id:
            for job in context.job_queue.get_jobs_by_name(job_id):
                job.schedule_removal()

        chat_state["redo_stack"].append(action)
        save_activity_state(state)

        await message.set_reaction("⚡")
        await delete_command_after_delay(message)
        return

    chat_state["redo_stack"].append(action)

    save_data(data)
    save_activity_state(state)

    await delete_command_after_delay(message)


async def redo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Redoes the most recently undoed activity or /edit action, if any.
    Moves that action back onto the undo stack, allowing unlimited undos and redos.
    """
    message = update.effective_message
    chat_id = str(update.effective_chat.id)

    state = load_activity_state()
    chat_state = get_chat_state(state, chat_id)
    redo_stack = chat_state["redo_stack"]

    if not redo_stack:
        await delete_command_after_delay(message)
        return

    action = redo_stack.pop()
    action_type = action.get("type")

    if action_type == "json_replaced":
        after = action.get("after")

        if after is None:
            await delete_command_after_delay(message)
            return

        data = load_data()
        data[chat_id] = after
        save_data(data)

        chat_state["undo_stack"].append(action)
        save_activity_state(state)

        await message.set_reaction("⚡")
        await delete_command_after_delay(message)
        return

    data = load_data()
    chat_data = get_chat_data(data, chat_id)
    entries = chat_data["entries"]
    redo_successful = False

    if action_type == "start_added":
        entry = action.get("entry")

        if entry and find_entry_by_id(entries, action["entry_id"]) is None:
            insert_entry_in_time_order(entries, entry)
            redo_successful = True

            await set_activity_reaction(
                context,
                chat_id,
                entry.get("start_message_id"),
                react=True,
            )

    elif action_type == "end_added":
        entry = find_entry_by_id(entries, action["entry_id"])

        if (
            entry is not None
            and "end_time" not in entry
            and "duration" not in entry
        ):
            end_message_id = action.get("end_message_id")

            entry["end_message_id"] = end_message_id
            entry["end_time"] = action["end_time"]
            entry["duration"] = action["duration"]

            redo_successful = True

            await set_activity_reaction(
                context,
                chat_id,
                end_message_id,
                react=True,
            )

    elif action_type == "schedule_reminder":
        job_id = action.get("job_id")
        reminder_chat_id = action.get("chat_id", chat_id)
        reminder_end = action.get("end_time")
        duration = action.get("duration")

        if context.job_queue is not None and job_id and reminder_end and duration:
            try:
                target_end = datetime.strptime(reminder_end, TIME_FORMAT).astimezone()
            except ValueError:
                target_end = None

            if target_end is not None and target_end > datetime.now().astimezone():
                schedule_reminder_job(
                    context.job_queue,
                    job_id=job_id,
                    chat_id=reminder_chat_id,
                    reminder_end=reminder_end,
                    duration=duration,
                )
                redo_successful = True

    if redo_successful:
        chat_state["undo_stack"].append(action)
        save_data(data)

    save_activity_state(state)

    await delete_command_after_delay(message)


async def show(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Pastes the direct activity_and_details.json content in the chat the command was sent in,
    i.e. activities recorded for the chat that day
    """
    message = update.effective_message
    chat_id = str(update.effective_chat.id)

    data = load_data()
    chat_data = data.get(chat_id, {"entries": []})

    formatted = json.dumps(
        chat_data,
        ensure_ascii=False,
        indent=2,
    )

    escaped = html.escape(formatted)

    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=f"<pre><code class=\"language-json\">{escaped}</code></pre>",
        parse_mode="HTML",
    )

    await delete_command_after_delay(message)


async def edit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /edit x command. Replaces the current chat's JSON in activity_and_details.json
    with the supplied JSON (x)
    """
    message = update.effective_message
    chat_id = str(update.effective_chat.id)
    command_text = message.text or ""

    parts = command_text.split(maxsplit=1)
    raw_json = parts[1].strip() if len(parts) == 2 else ""

    if not raw_json:
        await delete_command_after_delay(message)
        return

    try:
        parsed = json.loads(raw_json)
    except (json.JSONDecodeError, TypeError):
        await delete_command_after_delay(message)
        return

    if not isinstance(parsed, dict):
        await delete_command_after_delay(message)
        return

    if not isinstance(parsed.get("entries"), list):
        await delete_command_after_delay(message)
        return

    data = load_data()
    previous_chat_data = data.get(chat_id)
    data[chat_id] = parsed
    save_data(data)

    state = load_activity_state()
    chat_state = get_chat_state(state, chat_id)

    record_undoable_action(
        chat_state,
        {
            "type": "json_replaced",
            "before": previous_chat_data,
            "after": parsed,
        },
    )

    save_activity_state(state)

    await message.set_reaction("⚡")
    await delete_command_after_delay(message)


async def set_hour(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/set x y where x is the day of week and y is its target hour(s)"""
    message = update.effective_message
    parts = (message.text or "").split(maxsplit=1)

    if len(parts) != 2:
        await delete_command_after_delay(message)
        return

    match = re.fullmatch(r"([A-Za-z]+)\s*(\d+)", parts[1])
    if match is None:
        await delete_command_after_delay(message)
        return

    day = DAY_ALIASES.get(match.group(1).lower())
    if day is None:
        await delete_command_after_delay(message)
        return

    if not os.path.exists(CONFIG_FILE):
        example = html.escape(
            json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2)
        )

        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=(
                "I couldn't find <code>config.json</code>! "
                "Please create one from <code>config.example.json</code>, "
                "for example, with this:\n\n"
                f"<pre><code class=\"language-json\">{example}</code></pre>"
            ),
            parse_mode="HTML",
        )

        await delete_command_after_delay(message)
        return

    value = int(match.group(2))
    config = load_config()

    config.setdefault("daily_targets", {})
    config["daily_targets"][day] = value

    save_config(config)

    await message.set_reaction("⚡")
    await delete_command_after_delay(message)


async def last(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Reports the timestamp when today's target is hit"""
    message = update.effective_message
    chat_id = str(update.effective_chat.id)

    data = load_data()
    chat_entries = data.get(chat_id, {}).get("entries", [])

    active_entry = find_active_entry(chat_entries)

    if active_entry is None:
        await delete_command_after_delay(message)
        return

    config = load_config()
    weekday = datetime.now().strftime("%A")
    target_minutes = config["daily_targets"][weekday] * 60

    completed_minutes = sum(
        parse_duration(entry["duration"])
        for entry in get_today_entries(chat_entries)
    )

    start = datetime.strptime(
        active_entry["start_time"][:16],
        KNOWN_TIME_FORMAT,
    )
    now = datetime.strptime(
        datetime.now().strftime(KNOWN_TIME_FORMAT),
        KNOWN_TIME_FORMAT,
    )

    ongoing_minutes = max(
        int((now - start).total_seconds() // 60),
        0,
    )

    total_minutes = completed_minutes + ongoing_minutes

    if total_minutes > target_minutes:
        overshoot = total_minutes - target_minutes
        text = (
            "You're past your daily target by "
            f"{format_duration(overshoot)}!"
        )
    elif total_minutes == target_minutes:
        text = "The time is <i>just right</i>!"
    else:
        remaining = target_minutes - total_minutes
        finish_time = now + timedelta(minutes=remaining)
        text = f"Your last leg is {finish_time.strftime('%H:%M')}!"

    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=text,
        parse_mode="HTML",
    )

    await delete_command_after_delay(message)


async def until(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Accepts [duration] as a compulsory parameter, where time can be xh or xh ymin.
    Sends the time the session ends, plus sends an alert when the time arrives.
    So you can work in peace 'until' your bot rings.
    """
    message = update.effective_message
    chat_id = update.effective_chat.id
    target = message.reply_to_message if message else None

    hours = 0
    minutes = 0
    valid = bool(context.args)

    for part in context.args or []:
        token = part.lower()
        if token.endswith("h") and token[:-1].isdigit():
            hours += int(token[:-1])
        elif token.endswith("min") and token[:-3].isdigit():
            minutes += int(token[:-3])
        elif token.endswith("m") and token[:-1].isdigit():
            minutes += int(token[:-1])
        else:
            valid = False
            break

    if not valid or target is None or target.date is None or (hours == 0 and minutes == 0):
        await delete_command_after_delay(message)
        return

    total_minutes = hours * 60 + minutes
    end_datetime = (target.date.astimezone() + timedelta(minutes=total_minutes)).replace(second=0, microsecond=0)
    formatted_time = end_datetime.strftime("%H:%M")
    reminder_end = end_datetime.strftime(TIME_FORMAT)

    callback_payload = f"remind_me|{total_minutes}|{reminder_end}"
    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Got it!", callback_data="got_it"),
                InlineKeyboardButton("Remind me", callback_data=callback_payload),
            ]
        ]
    )

    await context.bot.send_message(
        chat_id=chat_id,
        text=f"Your end time is {formatted_time}!",
        reply_markup=keyboard,
    )

    await delete_command_after_delay(message)


async def cleara(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Clears activity_and_details.json entries for that specific chat"""
    message = update.effective_message
    chat_id = str(update.effective_chat.id)

    data = load_data()
    chat_data = data.get(chat_id)
    contains_entries = bool(chat_data and chat_data.get("entries"))

    if contains_entries:
        data[chat_id] = {"entries": []}
        save_data(data)
        await message.set_reaction("⚡")

    await delete_command_after_delay(message)


async def clearu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Clears activity_state.json (undo/redo stack) for that specific chat"""
    message = update.effective_message
    chat_id = str(update.effective_chat.id)

    state = load_activity_state()
    chat_state = state.get(chat_id)
    contains_data = bool(chat_state and (chat_state.get("undo_stack") or chat_state.get("redo_stack")))

    if contains_data:
        state[chat_id] = {"undo_stack": [], "redo_stack": []}
        save_activity_state(state)
        await message.set_reaction("⚡")

    await delete_command_after_delay(message)
