"""D2-153: the MCP server, through the MCP protocol and over HTTP with OAuth.

Everything runs in this process with fake sources: no network, no real Notion.
"""

import asyncio
import base64
import hashlib
import json
import re
from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from mcp import Client

import mcp_server
from models import AMSTERDAM, Event, Task

PAGE = "11111111-1111-1111-1111-111111111111"
PASSPHRASE = "una frase lunga e segreta"
HASH = mcp_server.hash_passphrase(PASSPHRASE, rounds=1000)  # few rounds: fast tests
BASE = "https://dani.example"
CLAUDE = "https://claude.ai/api/mcp/auth_callback"


class Sources:
    def __init__(self):
        self.status = "Not Started"
        self.writes = []
        self.down = False

    def tasks_due(self, day):
        if self.down:
            raise RuntimeError("Notion answered HTTP 503")
        return [Task(id=PAGE, title="Scrivi report", status=self.status, deadline=day)]

    def events(self, start, end):
        return [Event(calendar="Lavoro", title="Turno", uid="s1",
                      start=datetime(2026, 12, 16, 17, tzinfo=AMSTERDAM), end=datetime(2026, 12, 16, 23, tzinfo=AMSTERDAM))]

    def read_status(self, page_id):
        return self.status

    def write_status(self, page_id, status):
        self.writes.append(status)
        self.status = status


def server_for(sources, oauth=None):
    return mcp_server.build_server(sources.tasks_due, sources.events, sources.read_status, sources.write_status,
                                   oauth=oauth, base_url=BASE if oauth else None)


def run(coro):
    return asyncio.run(coro)


# --- the tools through the protocol -------------------------------------------------

def test_the_two_tools_and_their_annotations():
    async def go():
        async with Client(server_for(Sources())) as client:
            return {tool.name: tool for tool in (await client.list_tools()).tools}

    tools = run(go())
    assert sorted(tools) == ["complete_task", "get_today"]
    read = tools["get_today"].annotations
    assert read.read_only_hint is True
    write = tools["complete_task"].annotations
    assert (write.read_only_hint, write.destructive_hint, write.idempotent_hint) == (False, False, True)
    assert set(tools["get_today"].input_schema["properties"]) == {"date", "timeZone"}
    assert set(tools["complete_task"].input_schema["properties"]) == {"id", "done"}


def test_get_today_answers_json_with_the_items():
    async def go():
        async with Client(server_for(Sources())) as client:
            return await client.call_tool("get_today", {"date": "2026-12-16", "timeZone": "Europe/Amsterdam"})

    result = run(go())
    assert result.is_error is False
    data = json.loads(result.content[0].text)
    assert data["date"] == "2026-12-16"
    assert [(i["type"], i["title"]) for i in data["items"]] == [("task", "Scrivi report"), ("shift", "Turno")]
    assert result.structured_content == data


def test_get_today_with_a_source_down_is_a_tool_error():
    sources = Sources()
    sources.down = True

    async def go():
        async with Client(server_for(sources)) as client:
            return await client.call_tool("get_today", {"date": "2026-12-16", "timeZone": "Europe/Amsterdam"})

    result = run(go())
    assert result.is_error is True
    assert "Notion non ha risposto" in result.content[0].text


def test_complete_task_through_the_protocol_is_idempotent():
    sources = Sources()

    async def go():
        async with Client(server_for(sources)) as client:
            first = await client.call_tool("complete_task", {"id": f"task:{PAGE}", "done": True})
            second = await client.call_tool("complete_task", {"id": f"task:{PAGE}", "done": True})
            refused = await client.call_tool("complete_task", {"id": "shift:abc", "done": True})
            return first, second, refused

    first, second, refused = run(go())
    assert first.structured_content == {"id": f"task:{PAGE}", "done": True, "changed": True}
    assert second.structured_content["changed"] is False
    assert sources.writes == ["Done"]
    assert refused.is_error is True and "not a task id" in refused.content[0].text


# --- the passphrase -----------------------------------------------------------------

def test_passphrase_hash_checks_only_the_right_one():
    assert mcp_server.check_passphrase(PASSPHRASE, HASH) is True
    assert mcp_server.check_passphrase("sbagliata", HASH) is False
    assert mcp_server.check_passphrase(PASSPHRASE, "not-a-hash") is False
    assert mcp_server.check_passphrase(PASSPHRASE, "md5$1$00$00") is False
    assert PASSPHRASE not in HASH


@pytest.mark.parametrize("uri,ok", [
    (CLAUDE, True), ("https://claude.com/api/mcp/auth_callback", True),
    ("http://localhost:6274/oauth/callback", True), ("http://127.0.0.1:6274/oauth/callback/debug", True),
    ("https://evil.example/callback", False), ("https://claude.ai.evil.example/api/mcp/auth_callback", False),
    ("https://localhost/callback", False),
])
def test_only_claude_and_a_local_inspector_may_be_redirected_to(uri, ok):
    assert mcp_server.allowed_redirect(uri) is ok


# --- OAuth over HTTP ------------------------------------------------------------------

class Saved:
    """Stands in for the Supabase kv row."""

    def __init__(self):
        self.value = None

    def load(self):
        return self.value

    def save(self, data):
        self.value = json.loads(json.dumps(data))


@pytest.fixture
def web():
    sources, saved = Sources(), Saved()
    oauth = mcp_server.DaniOAuth(HASH, mcp_server.Vault(saved.load, saved.save))
    server = server_for(sources, oauth)
    other = FastAPI()
    other.get("/healthz")(lambda: {"ok": True})
    app = mcp_server.with_mcp(other, mcp_server.http_app(server))
    with TestClient(app, base_url=BASE) as client:
        yield client, oauth, sources, saved


def pkce():
    verifier = "v" * 64
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def register(client, redirect=CLAUDE):
    return client.post("/register", json={"redirect_uris": [redirect], "token_endpoint_auth_method": "none",
                                          "grant_types": ["authorization_code", "refresh_token"],
                                          "response_types": ["code"], "client_name": "Claude"})


def start_login(client, client_id, challenge):
    answer = client.get("/authorize", params={
        "response_type": "code", "client_id": client_id, "redirect_uri": CLAUDE, "state": "s1",
        "code_challenge": challenge, "code_challenge_method": "S256"}, follow_redirects=False)
    assert answer.status_code == 302
    return re.search(r"request=([\w-]+)", answer.headers["location"]).group(1)


def sign_in(client, passphrase=PASSPHRASE):
    """The whole flow Claude runs: register, authorize, login, token."""
    client_id = register(client).json()["client_id"]
    verifier, challenge = pkce()
    request_id = start_login(client, client_id, challenge)
    page = client.post(mcp_server.LOGIN_PATH, data={"request": request_id, "passphrase": passphrase},
                       follow_redirects=False)
    if page.status_code != 302:
        return page, None
    assert page.headers["location"].startswith(CLAUDE) and "state=s1" in page.headers["location"]
    code = re.search(r"code=([\w-]+)", page.headers["location"]).group(1)
    token = client.post("/token", data={"grant_type": "authorization_code", "code": code, "client_id": client_id,
                                        "redirect_uri": CLAUDE, "code_verifier": verifier})
    return token, client_id


MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
               "MCP-Protocol-Version": "2025-06-18"}


def call(client, token, name, arguments):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    headers = {**MCP_HEADERS, **({"Authorization": f"Bearer {token}"} if token else {})}
    return client.post("/mcp", json=body, headers=headers)


def test_metadata_points_claude_to_the_login(web):
    client, *_ = web
    resource = client.get("/.well-known/oauth-protected-resource/mcp").json()
    assert resource["resource"] == f"{BASE}/mcp" and resource["authorization_servers"] == [f"{BASE}/"]
    server = client.get("/.well-known/oauth-authorization-server").json()
    assert server["registration_endpoint"] == f"{BASE}/register"
    assert "S256" in server["code_challenge_methods_supported"]


def test_mcp_without_a_token_is_401_and_names_the_metadata(web):
    client, *_ = web
    answer = call(client, None, "get_today", {"date": "2026-12-16", "timeZone": "Europe/Amsterdam"})
    assert answer.status_code == 401
    assert "oauth-protected-resource" in answer.headers["www-authenticate"]
    assert call(client, "made-up", "get_today", {"date": "2026-12-16"}).status_code == 401


def test_the_whole_sign_in_then_the_tools_over_http(web):
    client, oauth, sources, saved = web
    token, _ = sign_in(client)
    assert token.status_code == 200
    access = token.json()["access_token"]
    answer = call(client, access, "get_today", {"date": "2026-12-16", "timeZone": "Europe/Amsterdam"})
    assert answer.status_code == 200
    data = answer.json()["result"]["structuredContent"]
    assert [i["type"] for i in data["items"]] == ["task", "shift"]
    done = call(client, access, "complete_task", {"id": f"task:{PAGE}", "done": True})
    assert done.json()["result"]["structuredContent"]["changed"] is True
    # Only hashes are kept: the token itself is nowhere in the saved row.
    assert access not in json.dumps(saved.value)


def test_the_other_paths_still_reach_the_app(web):
    client, *_ = web
    assert client.get("/healthz").json() == {"ok": True}


def test_a_wrong_passphrase_gives_no_code(web):
    client, *_ = web
    page, _ = sign_in(client, passphrase="sbagliata")
    assert page.status_code == 400 and "Passphrase sbagliata" in page.text


def test_five_wrong_passphrases_lock_the_login(web):
    client, *_ = web
    for _ in range(mcp_server.MAX_FAILURES):
        sign_in(client, passphrase="sbagliata")
    page, _ = sign_in(client)  # the right one, but too late
    assert page.status_code == 400 and "Troppi tentativi" in page.text


def test_a_login_request_is_used_once(web):
    client, *_ = web
    client_id = register(client).json()["client_id"]
    request_id = start_login(client, client_id, pkce()[1])
    form = {"request": request_id, "passphrase": PASSPHRASE}
    assert client.post(mcp_server.LOGIN_PATH, data=form, follow_redirects=False).status_code == 302
    again = client.post(mcp_server.LOGIN_PATH, data=form, follow_redirects=False)
    assert again.status_code == 400 and "scaduta" in again.text


def test_the_login_page_shows_the_form(web):
    client, *_ = web
    page = client.get(mcp_server.LOGIN_PATH, params={"request": "<x>"})
    assert page.status_code == 200 and 'type="password"' in page.text and "&lt;x&gt;" in page.text


def test_a_client_with_another_redirect_cannot_register(web):
    client, *_ = web
    answer = register(client, redirect="https://evil.example/callback")
    assert answer.status_code == 400 and answer.json()["error"] == "invalid_redirect_uri"


def test_a_code_works_once_and_a_wrong_verifier_fails(web):
    client, *_ = web
    client_id = register(client).json()["client_id"]
    verifier, challenge = pkce()
    request_id = start_login(client, client_id, challenge)
    location = client.post(mcp_server.LOGIN_PATH, data={"request": request_id, "passphrase": PASSPHRASE},
                           follow_redirects=False).headers["location"]
    code = re.search(r"code=([\w-]+)", location).group(1)
    form = {"grant_type": "authorization_code", "code": code, "client_id": client_id, "redirect_uri": CLAUDE}
    assert client.post("/token", data={**form, "code_verifier": "w" * 64}).status_code == 400
    assert client.post("/token", data={**form, "code_verifier": verifier}).status_code == 200
    assert client.post("/token", data={**form, "code_verifier": verifier}).status_code == 400


def test_refresh_rotates_and_survives_a_restart(web):
    client, oauth, sources, saved = web
    token, client_id = sign_in(client)
    refresh = token.json()["refresh_token"]
    # A restart of Render: a new provider reads the same saved row.
    restarted = mcp_server.DaniOAuth(HASH, mcp_server.Vault(saved.load, saved.save))
    oauth.vault.data = restarted.vault.get()
    new = client.post("/token", data={"grant_type": "refresh_token", "refresh_token": refresh, "client_id": client_id})
    assert new.status_code == 200 and new.json()["refresh_token"] != refresh
    reused = client.post("/token", data={"grant_type": "refresh_token", "refresh_token": refresh,
                                         "client_id": client_id})
    assert reused.status_code == 400  # the old one works once


def test_an_expired_access_token_is_refused():
    now = [1000.0]
    oauth = mcp_server.DaniOAuth(HASH, mcp_server.Vault(), clock=lambda: now[0])
    token = oauth._issue("c1", ["dani"], None).access_token
    assert run(oauth.load_access_token(token)) is not None
    now[0] += mcp_server.ACCESS_SECONDS + 1
    assert run(oauth.load_access_token(token)) is None


def test_without_a_stored_hash_nobody_can_sign_in():
    oauth = mcp_server.DaniOAuth("", mcp_server.Vault())
    oauth.pending["r"] = ("c", None, 10**12)
    with pytest.raises(ValueError, match="Passphrase sbagliata"):
        oauth.login("r", "")


def test_each_mcp_request_is_logged_without_secrets():
    lines = []
    sources, saved = Sources(), Saved()
    oauth = mcp_server.DaniOAuth(HASH, mcp_server.Vault(saved.load, saved.save))
    other = FastAPI()
    other.get("/healthz")(lambda: {"ok": True})
    app = mcp_server.with_mcp(other, mcp_server.http_app(server_for(sources, oauth)), log=lines.append)
    with TestClient(app, base_url=BASE) as client:
        client.get("/healthz")
        token, _ = sign_in(client)
        client.post("/token", data={"grant_type": "authorization_code", "code": "nope", "client_id": "nobody"})
        client.get("/authorize", params={"response_type": "code", "client_id": register(client).json()["client_id"],
                                         "redirect_uri": CLAUDE, "code_challenge": "x" * 43,
                                         "code_challenge_method": "S256", "scope": "other"}, follow_redirects=False)
    assert not any("/healthz" in line for line in lines)  # only the MCP side is logged
    assert any(line.startswith("mcp: POST /register -> 201") for line in lines)
    assert any(line.startswith("mcp: POST /token -> 200") for line in lines)
    assert any("/token -> 401" in line and "invalid_client" in line for line in lines)
    assert any("/authorize -> 302" in line and line.endswith("invalid_scope") for line in lines)
    secret = token.json()["access_token"]
    assert not any(secret in line or "code=" in line or PASSPHRASE in line for line in lines)


def test_server_py_does_not_replace_app_with_the_wrapper():
    """16 Dec on Render: ``app = with_mcp(app, ...)`` broke the refresh loop
    ('function' object has no attribute 'state'): after_refresh reads app.state.
    The wrapper must get its own name in server.py's start-up code."""
    with open("server.py") as handle:
        source = handle.read()
    assert "served = mcp_server.with_mcp(app," in source
    assert not re.search(r"\n\s*app = mcp_server\.with_mcp", source)
    assert "uvicorn.run(served," in source
