# [DL] How does Dani read the messages of the days before?
Date: 2026-12-10 · Microphase: D2-132 · Study objective: none (fix after real use)

Context — Thursday 10 Dec: Dani told Giulia she had "la review con Ruud domani
pomeriggio". Friday has no Ruud: the review was on Tuesday 8 Dec. Neither the
calendar, the Tasks database nor her context page mention it. On Telegram the
server reads the last 12 messages back from the memory store (Supabase,
`conversations`) to keep the thread across Render's restarts, but
`recent_messages` returned only role and text. Monday's "domani pomeriggio ho
la review con Ruud" reached the model on Thursday with nothing to say it was
three days old.

Options —
1. **Each remembered turn keeps its time.** The turn reaches the model as
   "[lun 7/12 18:30] …", and the system prompt says that "oggi/domani" inside a
   turn mean that day, and that only the calendar says what she has tomorrow.
   Pro: Dani keeps the thread across days ("come mi sentivo ieri?"). Con: a
   longer prompt; the model could copy the bracket into its answer (the prompt
   forbids it; not seen in the runs below).
2. **Only today's turns are read back.** Pro: simplest, no old "domani" can
   ever arrive. Con: every morning Dani forgets yesterday's conversation, and a
   message sent just before midnight is lost at 00:01.

Decision — option 1, together with the weekday next to every date in the
prompt ("2026-12-11 (ven)"), so the model never has to work out a weekday.

Why — measured on the real model (DeepSeek `deepseek-flash`), the same
Thursday-morning state with Friday's real calendar and Monday's two messages,
question "cosa ho domani pomeriggio?", three runs each: without the time, 3/3
answers bring up the Ruud review ("non c'è nel calendario… forse è dentro uno
dei blocchi"); with the time, 0/3 mention it and all list Friday's real blocks.
No answer started with a bracket.

Consequences — `memory_store.recent_messages` selects `at`; `chat.build_chat_messages`
puts the Amsterdam day and time in front of a turn that has `at` and adds the
rule; a broken or zone-less time is refused with a ValueError (the chat answers
"Non riesco a risponderti adesso" instead of guessing a day). The page's own
history has no `at` and is unchanged. The proactive messages (morning briefing,
Sunday plan, "quanto ci hai messo?") are still not in `conversations`: Dani does
not see them when she answers them. That is a separate row if it causes a bug.

Evidence — commit `9fa76c7`, tests `-k "remembered or weekday or domani_is_not_today
or carry_their_time or recent_messages"`; five deliberate breaks (no bracket,
UTC not converted, `at` dropped by the memory, no time in the fallback, no rule)
each fail a test.
