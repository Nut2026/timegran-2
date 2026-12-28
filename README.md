## timegran
meet another Telegram schedule time-tracker granny bot

#### watch the lowkey demo on YT!

[![Timegran's v1.1.0 demo](https://i.ytimg.com/vi/LMQchuER-bg/hqdefault.jpg)](https://youtu.be/LMQchuER-bg?si=ecWPmwj1JnXPpspc)

### what's it used for?
nagging how much time you've spent within your healthy budget - on a daily basis

### and how's it used?
#### commands:
1. `/summary` (sends a Summary so far according to the messages you've logged)
2. `/summarys` (sends a Summary so far even if you're mid-activity, taking into account the time passed in that mid-activity)
3. `/store [current_summary]` (where `current_summary`'s your 'Summary so far' without the bot)
4. `/end` aliased by `/e` and `/c` (the bot replies to your ongoing activity with 'END (duration)')
5. `/add` (reply to a missed activity with this command; useful when the bot was offline)
6. `/undo` (does as it says: undoes the last tracked action)
7. `/redo` (also does as it says: redoes the most recently undone action)
8. `/show` (outputs that chat's JSON activity raw from `activity_and_details.json`)
9. `/edit [json]` (replaces that chat's JSON activity in `activity_and_details.json` with your JSON) - be *very* careful! (though, becus of this, /undo is designed to work here too!)
10. `/set [day] [hours]` (change your daily target hours directly in the chat)
11. `/last` aliased by `/left` (reports the time in HH:MM you're expected to finish your daily target if you (*finally*) decide to finish it in one go!)

**new**

12. `/until [duration]` aliased by `/u` (reports the time in HH:MM of your duration plus your replied-to-message's timestamp. with an option to send a helpful alert when it arrives. so you can work in peace!)
13. `/cleara` (clears all entries in `activity_and_details.json` for that specific chat - be *VERY* careful: it really is all. **ALL** of them!)
14. `/clearu` (clears all content in `activity_state.json` - which houses all your undo/redo data - for that specific chat)

#### aesthetic commands:
1. `/start` (let the bot let you know that it's ready)
2. `/online` (let the bot let you know if it's offline)
3. `/react` (reply to message a with this for the bot to react to message a with a '⚡' emoji)
4. `/unreact` (reply to message a with this for the bot to unreact its reaction, if any, from message a)

#### some things that make it different from other bots
1. it's chat-specific, i.e. logs in one group will not melt into your logs in that other group, great if you have one group for actual logging, and the other for a bunch of trial and errors.
2. it's considerably strict on casing and spacing. just like grandma, this helps to prevent typos and reinforce perfectly consistent formatting (and consents to much more loopholes - e.g., sending 'Much needed respite !! Minecraft' perfectly evades detection). 

### but first, how do I start!
1. copy .env.example to a new .env file and fill in your bot token and chat/group ids
2. copy config.example.json to a new config.json file and fill in your hours per day.

`main_activities` are the ones labelled numerically in Summary so far, whereas
`extra_activites` are the miscelleanous ones listed without numerical labelling.

if you'd like to start an activity but don't like it to be included in your target hours, log the activity in a format other than `activity: details` or `activity - details`. the bot is deliberately space-sensitive, so messages like `activity:details` will do the trick.

3. when you're done with your very own copy of both files (`.env` and `config.json`), run your very own `main.py` to wake your very own bot!

4. and log your time! reply to the start message with `END (duration)` or use `/end` (or any of its aliases) for the bot to auto-log it for you. 

that's basically it! feel free to customise the bot's Summary format or the log message format in `commands.py` and `handlers.py`. feel free to add new fancy commands, too, in `commands.py` - just remember to register it in `main.py`!

#### expected Summary format, both in and out:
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
