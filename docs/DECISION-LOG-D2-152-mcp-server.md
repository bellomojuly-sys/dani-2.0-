# [DL] Where does Dani's MCP server run, and how does only Giulia get in?
Date: 2026-12-16 · Microphase: D2-152 · Study objective: D-F (tools and safe writes)

**Context.** She wants a remote MCP server (Streamable HTTP) to add in Claude as the custom connector "Dani", so that an iPhone widget shows her day as tasks. Her request named Cloudflare Workers "if it is compatible with the current architecture", OAuth allowed only to her, no secret in the code, a source that does not answer must be an error, answers under 256 KB and 15 seconds.

**Options — where it runs.**
- (a) Cloudflare Workers. Free and always on. But a Worker runs JavaScript: either the Notion read, the iCal parsing with repeating events and the Google service-account signing are written a second time in another language, or the Worker only forwards to Render — then the secrets live in two places, and on Render's free plan the first call after a sleep takes about 50 seconds, over the 15-second limit.
- (b) An `/mcp` path in the Python server already on Render, with the official `mcp` SDK. It reuses `notion_client`, `ical_client`, `gcal_client` and `planner.is_work_event` (how a shift is recognised), with one back-end and one set of secrets. Needs Render's paid plan (no sleep), already planned for D2-150.

**Options — how only she gets in.**
- (a) A passphrase page in Dani's own small OAuth server: few moving parts, nothing to set up at Google; the strength is the passphrase.
- (b) "Sign in with Google" limited to her address: no passphrase to remember, but a Google OAuth client to create and one more secret.

**Decision.** Where: (b), her ok on 16 Dec ("Render e mcp vanno bene"). Login: (a), the default of the plan (she did not choose otherwise).

**Why.** One back-end and one copy of each secret are easier to explain and to keep safe; the code that reads her day is already tested. The passphrase is never stored: Render keeps only a PBKDF2-SHA256 hash (600,000 rounds), five wrong tries lock the page for 15 minutes, only Claude's callback and a local Inspector may register, and tokens are random and kept only as SHA-256 hashes in Supabase (D2-150: nothing on Render's disk).

**Also decided here.** `complete_task` writes at once, without the "Conferma" of M08: the tap in the widget is her yes, and it is the same safe write as D2-079 (one field, read back, reversible). Unticking a Done task puts it back to "Not Started" (the plan's default; the old status is not kept). Only pages of her Tasks database can be changed.

**Consequences.** The server is on only when `DANI_MCP_PASSPHRASE_HASH` is set on Render. A free Render plan would make the first call after a sleep too slow for the widget. If she ever wants the connector without Render, the reads must be rewritten for the Worker.

**Evidence.** `today.py`, `mcp_server.py`, `notion_client.query_tasks_due` and `task_status`; `test_today.py`, `test_mcp_server.py` (1002 tests green; 15 deliberate breaks, 15 caught); MCP Inspector CLI on the local demo server: `tools/list`, `get_today`, `complete_task`, an error.
