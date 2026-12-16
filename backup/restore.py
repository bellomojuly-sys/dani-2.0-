"""Put entries of the backup back into Supabase's kv table (her pages, diary, focus, settings…).

    python restore.py page:life                 # one entry
    python restore.py "mood:2026-12-*"          # every entry matching a pattern
    python restore.py --all                     # every kv entry of the backup

It first prints what it would write and asks "sì" before writing. Run it from a
copy of this repository at the version to restore (git checkout <commit>), with
SUPABASE_URL and SUPABASE_SERVICE_KEY set. Only the kv table is restored: the
other tables are kept here to be read, never written back by this script.
"""

import fnmatch
import json
import os
import sys
from pathlib import Path
from urllib import error, request

from backup import base_url, headers


def chosen(rows, patterns):
    if patterns == ["--all"]:
        return rows
    return [row for row in rows if any(fnmatch.fnmatchcase(row["key"], p) for p in patterns)]


def upsert(base, key, rows, opener=request.urlopen):
    body = json.dumps([{"key": r["key"], "value": r["value"]} for r in rows]).encode()
    sent = {**headers(key), "Content-Type": "application/json", "Prefer": "resolution=merge-duplicates"}
    req = request.Request(f"{base}/kv?on_conflict=key", data=body, headers=sent, method="POST")
    try:
        with opener(req, timeout=60):
            pass
    except (error.HTTPError, error.URLError) as failure:
        raise SystemExit(f"not restored: {failure}")


def main(args, env=os.environ, folder=Path("."), ask=input, opener=request.urlopen):
    if not args:
        raise SystemExit(__doc__)
    rows = json.loads((folder / "data" / "kv.json").read_text(encoding="utf-8"))
    picked = chosen(rows, args)
    if not picked:
        raise SystemExit("nothing in the backup matches")
    for row in picked:
        print(f"{row['key']}: {len(row['value'])} caratteri")
    if ask(f"Riscrivo {len(picked)} voci su Supabase? (sì/no) ").strip().lower() not in ("sì", "si"):
        print("niente scritto")
        return 0
    upsert(base_url(env["SUPABASE_URL"]), env["SUPABASE_SERVICE_KEY"], picked, opener)
    print(f"{len(picked)} voci rimesse su Supabase")
    return len(picked)


if __name__ == "__main__":
    main(sys.argv[1:])
