# [DL] When I say I finished something, does Dani mark it Done by itself, or ask first?
Date: 2026-11-30 · Microphase: D2-079 · Study objective: D-F (safe writes)

**Context.** On 30 Nov I sent Dani a 17-second voice message: I had closed the whole G00 theory. I expected Notion to be updated "anche senza che io glielo dico". The project rule since M08 is that Dani writes to my calendars and Notion only after my explicit yes (preview → Conferma → write → read-back). With that rule, telling Dani "ho finito" would still need a second step, and the point of an assistant is that I do not have to.

**Options.**
- (a) Dani answers "Segno come fatti G00, BT-007, BT-008? [Sì]" — one tap, nothing marked by mistake; but one more step every time.
- (b) Dani marks them Done at once and answers with what it marked and an "Annulla" button that puts every task back to its old status. Fewer steps; a wrong guess is visible and undone with one tap.

**Decision.** (b), my choice on 30 Nov.

**Why.** Marking a task Done is the safest write Dani has: one field (Status), on a task that is already mine, read back after the write, and fully reversible because the old status is kept. The risk of (b) is a wrong guess about which tasks I meant; the answer lists them by name and "Annulla" undoes them, so a mistake costs one tap, the same as the "Sì" of option (a) — but only when Dani is wrong.

**Consequences.** This is the only write that does not wait for a Conferma; moves, deletions, new blocks and new tasks still do. The model can name only my open tasks, by the references it was shown (t1, t2, …); code refuses any other reference and keeps the old status for the undo. The undo is kept in memory: after a restart of Render it is lost (Notion's page history still has it).

**Does Dani choose the right tasks? (measured 30 Nov).** Code guarantees only that Dani marks my open tasks; which ones is the model's judgement, and my own question was exactly this. `python3 evals.py --done` asks deepseek-flash seven sentences like mine, with the right tasks fixed before the run ("ho chiuso tutta la teoria di G01" → the two theory tasks, not G01 itself; "oggi ho finito con AMEXIO" and "sono stanca morta" → nothing marked), three runs each: 20/21; the one miss marked tasks for the vague AMEXIO sentence. With one more line in the rule — a sentence that names only a project or the day means she stopped working, so ask which tasks — 21/21. Seven sentences are a small sample: the real check is my own messages, with "Annulla" as the net.

**Evidence.** `done_tasks.py`, `notion_client.set_status`, `/api/undo`; tests in `test_done_tasks.py`, `test_notion_client.py`, `test_server.py` (marked at once, Annulla restores the old status, an unknown reference marks nothing, Telegram has the Annulla button).
