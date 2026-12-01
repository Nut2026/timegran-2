## timegran
meet another Telegram schedule time-tracker granny bot

### what's it used for?
nagging how much time you've spent within your healthy budget - on a daily basis

### and how's it used?
#### commands:
1. `/summary` (sends a Summary so far according to the messages you've logged)
2. `/summarys` (sends a Summary so far even if you're mid-activity, taking into account the time passed in that mid-activity)
3. `/store [current_summary]` (where `current_summary`'s your 'Summary so far' without the bot)
4. `/end` aliased by `/e` and `/c` (the bot replies to your ongoing activity with 'END (duration)')
5. `/set [day_of_the_week]` (sets your 'daily target' or 'maximum hours' for one or each day of the week)

#### aesthetic commands:
1. `/react` (reply to message a with this for the bot to react to message a with a '⚡' emoji)
2. `/unreact` (reply to message a with this for the bot to unreact its reaction, if any, from message a)

#### some things that makes it different from other bots
1. it's chat-specific, i.e. logs in one group will not melt into your logs in that other group, great if you have one group for actual logging, and the other for a bunch of trial and errors.

#### expected format, both in and out:
```
Summary so far (29/11 Sun)

1. Programming 2h 10min
1327-1330 (3min)
1742-1754 (12min)
1849-2044 (1h 55min)

2. Japanese 1h 11min
1331-1442 (1h 11min)

1442-1459 (17min) cooki- nah, culinary research

Time left: 22min
```
