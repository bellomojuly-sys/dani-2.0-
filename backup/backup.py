"""Weekly backup of Dani's data from Supabase into this private repository.

Run by .github/workflows/backup.yml every Sunday night (and by hand from the
Actions tab). It reads the four tables of Dani's memory (docs/memory.sql in
dani-2.0-) through the Supabase REST interface, with the standard library only,
and writes them here as readable files. Git keeps every week's version.

Secrets never go into the backup: a kv key containing "token", "secret" or
"password" (e.g. the Fitbit refresh token) is left out.

A backup that would replace a good one with an empty one is refused (the job
fails and GitHub sends an e-mail), so a broken read never looks like a backup.
"""

import json
import os
import sys
from pathlib import Path
from urllib import error, parse, request

TABLES = {  # table -> its order, so the files change only when the data changes
    "kv": "key.asc",
    "measures": "day.asc,name.asc,source.asc",
    "conversations": "id.asc",
    "events": "id.asc",
}
SECRET_WORDS = ("token", "secret", "password")
PAGES = {"page:life": "chi-sono-e-come-pianifico.md", "page:character": "chi-e-dani.md"}
PAGE_SIZE = 1000


def headers(key):
    """The same headers Dani uses: a legacy JWT key also goes in Authorization."""
    sent = {"apikey": key, "Accept": "application/json"}
    if not key.startswith("sb_"):
        sent["Authorization"] = f"Bearer {key}"
    return sent


def base_url(url):
    root = url.strip().rstrip("/")
    if root.endswith("/rest/v1"):
        root = root[: -len("/rest/v1")]
    return root + "/rest/v1"


def read_table(base, key, table, order, opener=request.urlopen):
    """Every row of a table, page by page."""
    rows, offset = [], 0
    while True:
        query = parse.urlencode({"select": "*", "order": order, "limit": PAGE_SIZE, "offset": offset})
        req = request.Request(f"{base}/{table}?{query}", headers=headers(key))
        try:
            with opener(req, timeout=60) as response:
                page = json.loads(response.read())
        except error.HTTPError as failure:
            detail = failure.read().decode(errors="replace")[:200]
            raise SystemExit(f"{table}: Supabase answered HTTP {failure.code}: {detail}")
        except error.URLError as failure:
            raise SystemExit(f"{table}: Supabase could not be reached: {failure.reason}")
        rows += page
        if len(page) < PAGE_SIZE:
            return rows
        offset += PAGE_SIZE


def is_secret(key):
    return any(word in key.lower() for word in SECRET_WORDS)


def previous_count(path):
    try:
        return len(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return 0


def write(folder, tables):
    """Write the files; refuse to replace a non-empty table with an empty one."""
    data = folder / "data"
    data.mkdir(parents=True, exist_ok=True)
    for table, rows in tables.items():
        path = data / f"{table}.json"
        if not rows and previous_count(path):
            raise SystemExit(f"{table}: Supabase gave 0 rows, the last backup had some: refused")
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    pages = folder / "pagine"
    pages.mkdir(exist_ok=True)
    kv = {row["key"]: row["value"] for row in tables["kv"]}
    for key, name in PAGES.items():
        if kv.get(key):
            (pages / name).write_text(kv[key].rstrip() + "\n", encoding="utf-8")
    return {table: len(rows) for table, rows in tables.items()}


def main(env=os.environ, folder=Path("."), opener=request.urlopen):
    url, key = env.get("SUPABASE_URL"), env.get("SUPABASE_SERVICE_KEY")
    if not url or not key:
        raise SystemExit("SUPABASE_URL and SUPABASE_SERVICE_KEY must be set (repository secrets)")
    base = base_url(url)
    tables = {table: read_table(base, key, table, order, opener) for table, order in TABLES.items()}
    tables["kv"] = [row for row in tables["kv"] if not is_secret(row["key"])]
    counts = write(folder, tables)
    print("backup: " + ", ".join(f"{table} {count}" for table, count in counts.items()))
    return counts


if __name__ == "__main__":
    main()
    sys.exit(0)
