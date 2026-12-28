import os

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from handlers import record_activity, record_end
from commands import (
    online,
    start,
    react,
    unreact,
    store,
    summary,
    summarys,
    end,
    undo,
    redo,
    add,
    show,
    edit,
    set_hour,
    last,
    until,
    clearu,
    cleara,
)
from commands import (
    got_it_callback,
    remind_me_callback,
)


load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
AUTHORISED_CHAT_IDS = {
    int(chat_id.strip())
    for chat_id in os.getenv("AUTHORISED_CHAT_IDS", "").split(",")
    if chat_id.strip()
}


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
    authorised_chat_filter = filters.Chat(chat_id=AUTHORISED_CHAT_IDS)

    # handlers
    application.add_handler(
        MessageHandler(authorised_group_filter, record_end),
        group=0,
    )
    application.add_handler(
        MessageHandler(authorised_group_filter, record_activity),
        group=1,
    )

    # commands
    application.add_handler(
        CommandHandler("start", start, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("online", online, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("react", react, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("unreact", unreact, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("summary", summary, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("summarys", summarys, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler(
            ["end", "e", "c"],
            end,
            filters=authorised_group_filter,
        ),
        group=-1,
    )
    application.add_handler(
        CommandHandler("store", store, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("undo", undo, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("redo", redo, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("add", add, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("show", show, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("edit", edit, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("set", set_hour, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler(
            ["last", "left"],
            last,
            filters=authorised_group_filter,
        ),
        group=-1,
    )
    application.add_handler(
        CommandHandler(
            ["u", "until"],
            until,
            filters=authorised_group_filter,
        ),
        group=-1,
    )
    application.add_handler(
        CommandHandler("cleara", set_hour, filters=authorised_group_filter),
        group=-1,
    )
    application.add_handler(
        CommandHandler("clearu", set_hour, filters=authorised_group_filter),
        group=-1,
    )

    # for message buttons
    application.add_handler(
        CallbackQueryHandler(
            got_it_callback,
            pattern="^got_it$",
        ),
        group=-1,
    )
    application.add_handler(
        CallbackQueryHandler(
            remind_me_callback,
            pattern=r"^remind_me\|\d+\|\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}$",
        ),
        group=-1,
    )


    # polling
    application.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
