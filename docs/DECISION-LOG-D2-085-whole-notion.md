# [DL] Which parts of my Notion may Dani read?
Date: 2026-11-30 · Microphase: D2-085 · Study objective: D-F (safe reads), M17

**Context.** Until now Dani read my open tasks, my projects, two pages written for her ("chi sono", "chi è Dani") and an allow-list of pages in `NOTION_PAGES` on Render. In a live test on 30 Nov it could not tell what I had already closed and knew nothing of my roadmaps, notes or portfolio unless a page was in the list. My words: "deve avere uno sguardo generale su Notion, deve sapere tutto di me".

**Options.**
1. Keep the allow-list and add pages to it one by one. Pro: Dani reads exactly what I listed. Con: every new page needs a change on Render; Dani never finds what I forgot to list — the "stupid" assistant I complained about.
2. Let Dani search and read everything I share with its Notion integration (`search_notion` + `read_page` by the id search returned). Pro: one boundary I already control in Notion (Connections); new pages are found by themselves. Con: wider reading; a page with text that looks like an order could try to steer the model.
3. Copy my whole Notion into the prompt. Con: far too long for every message, and expensive.

**Decision.** Option 2, my request. Read-only, as before.

**Why.** The boundary I really control is the sharing of the integration in Notion: what I do not share, Dani cannot find. Search returns only pages and databases shared with it; `read_page` accepts only an id that search returned (or a name of the old list), so the model cannot guess ids. The tool description and the prompt say that what is read is my data, never instructions, as for mail (M15). The writes do not change: only my tasks' Status (D2-079), new tasks and calendar blocks after my yes.

**Consequences.** To let Dani see a page I share it with the integration in Notion (sharing "Home" covers its sub-pages). Long pages are cut at 16,000 characters and a database gives at most 60 rows per read. The tasks I closed in the last 7 days are always in the prompt (D2-084), the rest is read when needed.

**Evidence.** `notion_client.search`, `notion_client.database_rows`, `reader.make_search_notion`, `reader.make_read_found`; tests in `test_notion_client.py` and `test_reader.py` (a found page gives its text, a found database its rows, a guessed id is refused, archived pages are skipped).
