# [DL] Where are the daily values of the "Oggi" page saved?
Date: 2026-12-15 · Microphase: D2-133 (rows D2-134 to D2-139) · Study objective: —

**Context.** The "Oggi" page gets selectors for sleep, energy, pages read and
supplements, and each value must be kept with the day's cycle phase, so the
"Salute" page can chart them by week, month or period.

**Options.**
- A. The Notion database "Dani — diario" (D2-064), which already has one row a
  day with energy and sleep. Everything in one place she can read and correct
  from the phone. But a save depends on Notion answering, and the charts read
  many rows through a slow API.
- B. The Supabase table `measures` (day, name, value, source; one value per
  day, a second write replaces the first), already used by Dani. Fast to read
  for charts, independent of Notion. She cannot see the table directly.

**Decision.** B, her words: "la voglio su Supabase, perché Notion può non
funzionare, può non rispondere."

**Why.** A selector must save even when Notion is down; Supabase already holds
Dani's memory and is read by the server on every request.

**Consequences.** The cycle phase is a word, `measures.value` is a number: how
the phase is kept is decided in D2-134. The books archive stays in Notion
(D2-136, her choice: "così rimane fisso"); today's pages are saved in Supabase
first, so a Notion failure loses nothing. The mood diary in Notion is not
removed by this decision.

**Evidence.** Roadmap rows D2-134 to D2-139, Changes table of 2026-12-15.
