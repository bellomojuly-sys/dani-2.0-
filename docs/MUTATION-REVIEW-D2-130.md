# Mutation review — D2-130

Her request (6 Dec): *"ricontrolla tutto da capo… ogni riga di codice sia
essenziale… hai rotto ogni riga di codice e ti sei assicurato che funzioni"*.
This note is the visible output of D2-130: how every line was broken on
purpose, what that found, and why the mutants that still survive are harmless.

## Method

1. **Dead code.** Coverage plus `vulture` listed code that nothing calls. It was
   removed: `forecast.at_risk`, `mail_client.morning_section`,
   `Memory.measures` and `Live.split_problems`.
2. **Mutation testing on every module.** `mutmut` 3.10 now runs on all 45
   product modules (`setup.cfg`), not only the first five. It changes one
   thing at a time (`<` into `<=`, `True` into `False`, a value into `None`, a
   line removed, a string changed) and runs the suite. A mutant that
   *survives* is a break that no test catches.
3. **Each survivor got one of three answers:**
   - a new test that kills it (the line mattered and nothing checked it);
   - the line was simplified or removed (the mutant showed it was not needed);
   - it was accepted as **equivalent or harmless**, with a reason below.
4. **Manual breaks.** Every new test was checked by breaking its line by hand
   and seeing that test fail (`pytest -x`, run without bytecode caches: a
   stale `.pyc` once gave a false "caught").

`server.py` (1,900 lines) is too large to mutate together with the others in
this container (the run was killed for memory), so it ran on its own.

## Numbers

| | Mutants | Survived |
|---|---|---|
| First full run, 44 modules (server.py apart) | 10,052 | 1,937 |
| After the first round of tests | | 1,506 |
| After the second round | | 1,199 (822 only change a message's text) |
| **Final run, 6 Dec** | **10,038** | **1,213** (843 change only text; 8,811 killed, 14 timed out) |
| `server.py` | could not be generated | see below |

The 370 survivors that are not text, by module: `render` 68, `notion_client`
72 (66 after the last test), `evals` 35, `planner` 21, `dashboard` 20, the
network clients about 70 together, and 1 to 12 in each other module. Each one
belongs to a kind in the table "Survivors accepted".

The suite grew from 774 tests (D2-129) to 950.

### server.py

mutmut cannot build the mutants of `server.py` in this container: even alone,
generation used more than 14 GB and the system stopped it. So `server.py` was
checked the other way: line and branch coverage (96%) listed the lines no test
reaches. These were all failure paths, and each one that matters now has a
test (`test_server_failures.py`), checked by breaking its line by hand:

- a calendar delete that fails half-way while she postpones a task, or while a
  new plan removes the old blocks: no day is saved, and her second yes does not
  write anything twice;
- a move whose calendar cannot be read again is never called "read back";
- an "Annulla" that Notion refuses names the task;
- a Sunday plan that cannot be sent is tried again after ten minutes, not
  before; a Sunday with nothing to plan says so;
- a time she gives that Notion does not save is said, on the button and in the
  chat;
- a Fitbit failure leaves the chat working.

What is still not covered is defensive code that should never run
(`pragma: no cover`) and a few `print` lines in failure paths.

## Bugs found

1. **A task without an estimate disappeared from the whole plan**
   (`planner._still_to_plan`, `555beca`). If a later week's calendar already
   named the task, it was dropped from every week, because the check looked at
   the events of all weeks together. Its rule is per week. Now it is always
   kept, and `plan_week` skips it only in the weeks that name it.
2. **The cut plan message could be one character over Telegram's limit**
   (`plan_message.describe_plan`, `ee60e77`). The room left for the days
   counted two line breaks, but the message joins three. For 109 reasoning
   lengths the message was 3,801 characters. A test now tries 1,500 lengths.

## Code simplified

A surviving mutant that changes nothing often means the line does more than
needed. These were simplified:

- `mail_client`: a message without parts already walks over itself, so the
  separate branch went. The date check keeps only the parse and its error.
- `reader.build_read_tools`: one schema call instead of two.
- `week_review`: one union instead of two loops.
- `propose`: `task_id` was set twice.
- `briefing`: whole-day lines are one list comprehension.
- `forecast`: a `max()` whose first term could never win.

## Survivors accepted, and why

| Kind | Why it is harmless |
|---|---|
| **Message text** (most of them) | The mutant changes the wording of an Italian message, a log line or an error. Tests check what matters in a message (names, numbers, limits), not every word, or the wording could never change. |
| **`.get(key, default)` defaults** | The key is always there in the data the code receives (checked by pydantic or by Notion's schema), so the default is never used. |
| **Timeout values** | Every client is tested to *have* a timeout (`test_client_wire.py`); its exact number is a choice, not a behaviour. |
| **`// 60` vs `/ 60`, `indent`, `encoding`** | Same result for whole minutes, same JSON for her files. |
| **`method="POST"` with a body** | `urllib` already sends POST when there is a body. |
| **Initial values** overwritten before use | e.g. `monday = None` vs `""` in `split`: both are replaced in the first loop round. |
| **Planner bounds that cannot be reached** | `range(SATURDAY + 2)`: Sunday has no free slot anyway. `elif room < left` vs `<=`: the equal case is handled by the branch above. `float("inf")` vs any number over 1.0 in `forecast`: the ratio is compared with 1.0. The `8 * n` filter in `planning_days` and `earliest_start < day` in `postpone`: no input makes the two sides differ. |
| **`replace(…, 1)` in `chat`** | The marker appears once. |
| **`evals.py` harness** | The code that runs the evals against the real model (`run_*_evals`, `range(10**6)`) is not product behaviour; the checks themselves are tested. |
| **Rendering of pages** (`render`, `dashboard`) | HTML layout and CSS classes: checked by eye on the page, not by tests. `live.py` still uses `dashboard.week_from` and `order_tasks`, which are tested. `planner.plan_study_blocks` is used only by the static dashboard: it goes if she decides to remove that page. |
| **`[:10]` vs `[:11]` on a date the code itself wrote** | `briefing`, `postpone`, `split`: the text is a plain `YYYY-MM-DD`, so one more character changes nothing. Dates that come from Notion can carry a time, and those are now tested (`test_a_notion_date_with_a_time_is_read_as_its_day`). |
| **Flags set to `None` instead of `False`** (`wake_call`, `planner`) | Only ever read as true or false. |

## What this does not prove

Mutation testing shows that the tests notice a change. It does not show that
the code does what she wants. That is what the Verify check of each
microphase, and her use of Dani, are for.
