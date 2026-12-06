# [DL] How does a plan talk about the portfolio reviews?
Date: 2026-12-06 · Microphase: D2-128 · Study objective: none (fix after her check)

Context — Sunday 6 Dec, 18:08: the first real Sunday plan opened with
"⚠️ Attenta: entro il 18/12 (Betsy · G03 Measure…) mancano 37.5 h". Her answer:
"se questa settimana è G02, perché mi parla di G03?" and the deadlines are hers,
an order for her head, not a rule to respect at all costs. Asked whether the
portfolio reviews (18 Dec, 15 Jan) become soft too: "No, le review portfolio
sono ufficiali".

Options —
1. Keep the alarm on top for a review at risk (D2-065/D2-116 as built).
   Pro: hard to miss. Con: it names a task of a later week, opens the message
   with anxiety, and says "mancano 37.5 h" as if all of it were due.
2. Make the reviews soft as well (no line at all). Con: she said they are official.
3. Reviews stay real deadlines, but they leave the top line: one calm line at the
   end, "📌 Review portfolio 18/12: si va in ordine, ci arrivi con quello che entra;
   di G03 restano fuori circa 37,5 h." The top line speaks only of the plan's own
   blocks (a block on a shift, after 16:00…), and "Tranquilla" is said only when
   the reviews fit too.

Decision — option 3.

Why — it keeps the review official (she still reads what stays out, by its
code) and matches D2-116 ("before a review as much as possible is ready,
within her physiological limits"): the work goes in roadmap order, the note
informs, it does not alarm.

Consequences — `plan_message.verdict` no longer turns a review into "⚠️ Attenta";
`plan_message.review_note` writes the line, used by the Sunday plan and by a plan
from the chat. Soft deadlines still never reach a plan message.

Evidence — `test_plan_message.py` (review tests), `test_server.py` (Sunday plan).
