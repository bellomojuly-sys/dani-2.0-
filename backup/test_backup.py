"""The backup and the restore, with a fake Supabase (no network)."""

import io
import json
from urllib.parse import parse_qs, urlparse

import pytest

import backup
import restore


class FakeSupabase:
    def __init__(self, tables):
        self.tables, self.calls, self.written = tables, [], []

    def __call__(self, req, timeout=None):
        self.calls.append(req)
        url = urlparse(req.full_url)
        if req.get_method() == "POST":
            self.written += json.loads(req.data)
            return io.BytesIO(b"")
        query = parse_qs(url.query)
        rows = self.tables[url.path.rsplit("/", 1)[-1]]
        start, size = int(query["offset"][0]), int(query["limit"][0])
        return io.BytesIO(json.dumps(rows[start:start + size]).encode())


ENV = {"SUPABASE_URL": "https://x.supabase.co/rest/v1/", "SUPABASE_SERVICE_KEY": "sb_secret_K"}
TABLES = {
    "kv": [{"key": "page:life", "value": "Niente studio la domenica."},
           {"key": "page:character", "value": "Dani è diretta."},
           {"key": "fitbit_refresh_token", "value": "SECRET"},
           {"key": "mood:2026-12-16", "value": "{\"energy\": 2}"}],
    "measures": [{"day": "2026-12-16", "name": "sleep_hours", "value": 6.5, "source": "app"}],
    "conversations": [{"id": 1, "role": "user", "content": "ciao"}],
    "events": [],
}


def test_the_backup_writes_every_table_and_her_pages(tmp_path):
    counts = backup.main(ENV, tmp_path, FakeSupabase(TABLES))
    assert counts == {"kv": 3, "measures": 1, "conversations": 1, "events": 0}
    assert (tmp_path / "pagine" / "chi-sono-e-come-pianifico.md").read_text() == "Niente studio la domenica.\n"
    assert (tmp_path / "pagine" / "chi-e-dani.md").read_text() == "Dani è diretta.\n"
    assert json.loads((tmp_path / "data" / "measures.json").read_text())[0]["value"] == 6.5


def test_secrets_never_go_into_the_backup(tmp_path):
    backup.main(ENV, tmp_path, FakeSupabase(TABLES))
    assert "SECRET" not in (tmp_path / "data" / "kv.json").read_text()
    assert backup.is_secret("fitbit_refresh_token") and backup.is_secret("x_PASSWORD")
    assert not backup.is_secret("page:life")


def test_a_new_secret_key_is_sent_only_as_apikey(tmp_path):
    fake = FakeSupabase(TABLES)
    backup.main(ENV, tmp_path, fake)
    sent = dict(fake.calls[0].header_items())
    assert sent["Apikey"] == "sb_secret_K" and "Authorization" not in sent
    assert fake.calls[0].full_url.startswith("https://x.supabase.co/rest/v1/kv?")  # /rest/v1 not doubled
    assert backup.headers("eyJ.jwt")["Authorization"] == "Bearer eyJ.jwt"


def test_a_big_table_is_read_page_by_page(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "PAGE_SIZE", 2)
    many = dict(TABLES, conversations=[{"id": n} for n in range(5)])
    assert backup.main(ENV, tmp_path, FakeSupabase(many))["conversations"] == 5


def test_an_empty_read_never_replaces_a_good_backup(tmp_path):
    backup.main(ENV, tmp_path, FakeSupabase(TABLES))
    with pytest.raises(SystemExit, match="refused"):
        backup.main(ENV, tmp_path, FakeSupabase(dict(TABLES, measures=[])))
    assert json.loads((tmp_path / "data" / "measures.json").read_text())  # still the good copy


def test_missing_secrets_stop_the_job():
    with pytest.raises(SystemExit, match="SUPABASE_URL"):
        backup.main({}, None, None)


def test_restore_writes_only_the_chosen_entries_after_her_yes(tmp_path):
    backup.main(ENV, tmp_path, FakeSupabase(TABLES))
    fake = FakeSupabase(TABLES)
    assert restore.main(["page:*"], ENV, tmp_path, ask=lambda q: "sì", opener=fake) == 2
    assert {row["key"] for row in fake.written} == {"page:life", "page:character"}
    assert "on_conflict=key" in fake.calls[0].full_url


def test_restore_without_her_yes_writes_nothing(tmp_path):
    backup.main(ENV, tmp_path, FakeSupabase(TABLES))
    fake = FakeSupabase(TABLES)
    assert restore.main(["--all"], ENV, tmp_path, ask=lambda q: "no", opener=fake) == 0
    assert fake.written == []
