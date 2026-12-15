# [DL] Where does the daily motivational sentence come from?
Date: 2026-12-15 · Microphase: D2-132 · Study objective: none (Stabilizzazione, personal project)

Context — Her 15 Dec: "vorrei anche una frase motivazionale", first on WhatsApp,
then (same day) on Telegram: "ogni giorno deve essere una pillola motivazionale
che mi arriva insieme al messaggio del buongiorno con il piano della giornata",
and "non sempre la stessa". The morning message (`briefing.py`) is a pure
function of the dashboard state, without the model (D2-078).

Options —
- A. A fixed list in the code, one sentence per day chosen from the date.
  Pro: free, deterministic, testable, the briefing stays without the model.
  Con: the sentence does not know her day; a new sentence needs a commit.
- B. The model writes one every morning from her day (deadlines, cycle, energy).
  Pro: tied to her day, always new. Con: tokens every day, a pydantic check and
  a fallback when the model fails; the text changes at every call.
- C. A Notion page of hers, one line per day.
  Pro: she edits it from the phone. Con: the page must be filled first; a
  Notion failure means no sentence (or a fallback).
- (Channel) WhatsApp was dropped by her: the official API is paid per message,
  the free routes break its terms and risk her number.

Decision — A, with 100 sentences (her choice: "più di 60, facciamo 100").
On Telegram, as the last line of the morning message, every day.

Why — One new concept (choosing by the date), no new dependency, no tokens,
no new failure point in the morning. `day.toordinal() % 100` gives the same
sentence for the same day and a different one the next day; a sentence comes
back only after 100 days (tests).

Consequences — The sentences are generic, in Dani's voice ("Chief" for work,
"July" for personal). Changing them is an edit of `motivation.py`; a broken
edit (empty, two lines, over 140 characters, a duplicate) stops the app at
start, not on a morning. Moving to C later is possible.

Evidence — `motivation.py`, `test_motivation.py`, the last test of
`test_briefing.py`; each check was broken on purpose and its test failed.
