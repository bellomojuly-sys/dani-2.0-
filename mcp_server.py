"""D2-153: Dani as a remote MCP server (Streamable HTTP), for a custom
connector in Claude and the iPhone widget.

What is here:
  - two tools, ``get_today`` and ``complete_task`` (the logic is in today.py);
  - a small OAuth 2.1 authorization server for one person, built on the
    ``mcp`` SDK: Claude registers itself (dynamic client registration), sends
    her browser to a login page, and gets a token only after the passphrase.
    The passphrase is never stored: Render keeps only its PBKDF2 hash
    (``DANI_MCP_PASSPHRASE_HASH``, made with ``python3 mcp_server.py hash``);
  - ``with_mcp(app, mcp_app)``: the paths of the MCP server go to it, every
    other path to the existing FastAPI app, so nothing of the app changes.

Tokens are random, kept only as SHA-256 hashes, in Supabase when it is set
(kv ``mcp_oauth``, D2-150: nothing on Render's disk), otherwise in memory.
"""

import hashlib
import hmac
import html
import re
import secrets
import sys
import threading
import time
from urllib.parse import urlparse

from pydantic import AnyHttpUrl
from starlette.requests import Request
from starlette.responses import HTMLResponse, RedirectResponse

from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    RefreshToken,
    RegistrationError,
    TokenError,
    construct_redirect_uri,
)
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from mcp.types import ToolAnnotations

import today

SCOPE = "dani"
SUBJECT = "giulia"
ACCESS_SECONDS = 60 * 60
REFRESH_SECONDS = 90 * 24 * 60 * 60
CODE_SECONDS = 5 * 60
LOGIN_SECONDS = 10 * 60
MAX_FAILURES = 5
LOCK_SECONDS = 15 * 60
PBKDF2_ROUNDS = 600_000
LOGIN_PATH = "/mcp/login"
# Who may register as a client: Claude (web, desktop and mobile apps go through
# claude.ai) and a local MCP Inspector. Any other redirect is refused.
ALLOWED_REDIRECTS = ("https://claude.ai/api/mcp/auth_callback", "https://claude.com/api/mcp/auth_callback")
LOCAL_HOSTS = ("localhost", "127.0.0.1")
# The paths the MCP side answers; everything else is the FastAPI app.
MCP_PATHS = ("/mcp", LOGIN_PATH, "/authorize", "/token", "/register", "/revoke")


# --- the passphrase ---------------------------------------------------------------

def hash_passphrase(passphrase, salt=None, rounds=PBKDF2_ROUNDS):
    """``pbkdf2_sha256$rounds$salt$hash``: what goes in DANI_MCP_PASSPHRASE_HASH."""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", passphrase.encode(), bytes.fromhex(salt), rounds).hex()
    return f"pbkdf2_sha256${rounds}${salt}${digest}"


def check_passphrase(passphrase, stored):
    """True only for the right passphrase; a broken stored value is False."""
    try:
        kind, rounds, salt, digest = stored.split("$")
        if kind != "pbkdf2_sha256":
            return False
        mine = hashlib.pbkdf2_hmac("sha256", passphrase.encode(), bytes.fromhex(salt), int(rounds)).hex()
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(mine, digest)


def allowed_redirect(uri):
    uri = str(uri)
    if uri in ALLOWED_REDIRECTS:
        return True
    parsed = urlparse(uri)
    return parsed.scheme == "http" and parsed.hostname in LOCAL_HOSTS


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


# --- where clients and tokens are kept ----------------------------------------------

class Vault:
    """Clients and token hashes, as one JSON dict. ``load``/``save`` are the
    Supabase kv read and write (or None: memory only)."""

    def __init__(self, load=None, save=None):
        self._load, self._save = load, save
        self.data = None
        self.lock = threading.Lock()

    def get(self):
        with self.lock:
            if self.data is None:
                stored = self._load() if self._load else None
                self.data = {"clients": {}, "access": {}, "refresh": {}, **(stored or {})}
            return self.data

    def changed(self, now):
        with self.lock:
            for kind in ("access", "refresh"):  # expired tokens are dropped on every write
                self.data[kind] = {key: row for key, row in self.data[kind].items()
                                   if row.get("expires_at") is None or row["expires_at"] > now}
            if self._save:
                self._save(self.data)


class DaniOAuth:
    """The OAuthAuthorizationServerProvider of the ``mcp`` SDK, for one person."""

    def __init__(self, passphrase_hash, vault, clock=time.time):
        self.passphrase_hash = passphrase_hash
        self.vault = vault
        self.clock = clock
        self.pending = {}  # login request id -> (client_id, AuthorizationParams, expires)
        self.codes = {}  # authorization code -> AuthorizationCode (one use, 5 minutes)
        self.failures = []  # times of wrong passphrases, for the lock

    # clients
    async def get_client(self, client_id):
        row = self.vault.get()["clients"].get(client_id)
        return OAuthClientInformationFull.model_validate(row) if row else None

    async def register_client(self, client_info):
        uris = client_info.redirect_uris or []
        if not uris or not all(allowed_redirect(uri) for uri in uris):
            raise RegistrationError("invalid_redirect_uri", "only Claude or a local MCP Inspector may connect")
        self.vault.get()["clients"][client_info.client_id] = client_info.model_dump(mode="json")
        self.vault.changed(self.clock())

    # authorization: her browser goes to the login page first
    async def authorize(self, client, params):
        if not allowed_redirect(params.redirect_uri):
            raise AuthorizeError("invalid_request", "redirect not allowed")
        request_id = secrets.token_urlsafe(24)
        self.pending[request_id] = (client.client_id, params, self.clock() + LOGIN_SECONDS)
        return f"{LOGIN_PATH}?request={request_id}"

    def locked(self):
        now = self.clock()
        self.failures = [at for at in self.failures if at > now - LOCK_SECONDS]
        return len(self.failures) >= MAX_FAILURES

    def login(self, request_id, passphrase):
        """The login form was sent. Returns the redirect back to Claude, or
        raises ValueError with what she sees on the page."""
        entry = self.pending.get(request_id)
        if entry is None or entry[2] < self.clock():
            self.pending.pop(request_id, None)
            raise ValueError("Richiesta scaduta: ricollega Dani da Claude.")
        if self.locked():
            raise ValueError("Troppi tentativi sbagliati: riprova tra 15 minuti.")
        if not self.passphrase_hash or not check_passphrase(passphrase, self.passphrase_hash):
            self.failures.append(self.clock())
            raise ValueError("Passphrase sbagliata.")
        del self.pending[request_id]
        client_id, params, _ = entry
        code = secrets.token_urlsafe(32)
        self.codes[code] = AuthorizationCode(
            code=code, scopes=params.scopes or [SCOPE], expires_at=self.clock() + CODE_SECONDS,
            client_id=client_id, code_challenge=params.code_challenge, redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
            resource=params.resource, subject=SUBJECT)
        return construct_redirect_uri(str(params.redirect_uri), code=code, state=params.state)

    # codes and tokens
    async def load_authorization_code(self, client, authorization_code):
        code = self.codes.get(authorization_code)
        if code is None or code.client_id != client.client_id or code.expires_at < self.clock():
            return None
        return code

    def _issue(self, client_id, scopes, resource):
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        now = int(self.clock())
        data = self.vault.get()
        data["access"][_hash(access)] = {"client_id": client_id, "scopes": scopes, "resource": resource,
                                         "expires_at": now + ACCESS_SECONDS}
        data["refresh"][_hash(refresh)] = {"client_id": client_id, "scopes": scopes, "resource": resource,
                                           "expires_at": now + REFRESH_SECONDS}
        self.vault.changed(self.clock())
        return OAuthToken(access_token=access, token_type="Bearer", expires_in=ACCESS_SECONDS,
                          refresh_token=refresh, scope=" ".join(scopes))

    async def exchange_authorization_code(self, client, authorization_code):
        if self.codes.pop(authorization_code.code, None) is None:
            raise TokenError("invalid_grant", "code already used")
        return self._issue(client.client_id, authorization_code.scopes, authorization_code.resource)

    async def load_refresh_token(self, client, refresh_token):
        row = self.vault.get()["refresh"].get(_hash(refresh_token))
        if row is None or row["client_id"] != client.client_id or row["expires_at"] < self.clock():
            return None
        return RefreshToken(token=refresh_token, client_id=row["client_id"], scopes=row["scopes"],
                            expires_at=row["expires_at"], resource=row.get("resource"), subject=SUBJECT)

    async def exchange_refresh_token(self, client, refresh_token, scopes):
        # Rotation: the old refresh token works once.
        if self.vault.get()["refresh"].pop(_hash(refresh_token.token), None) is None:
            raise TokenError("invalid_grant", "refresh token already used")
        return self._issue(client.client_id, scopes or refresh_token.scopes, refresh_token.resource)

    async def load_access_token(self, token):
        row = self.vault.get()["access"].get(_hash(token))
        if row is None or row["expires_at"] < self.clock():
            return None
        return AccessToken(token=token, client_id=row["client_id"], scopes=row["scopes"],
                           expires_at=row["expires_at"], resource=row.get("resource"), subject=SUBJECT)

    async def revoke_token(self, token):
        data = self.vault.get()
        data["access"].pop(_hash(token.token), None)
        data["refresh"].pop(_hash(token.token), None)
        self.vault.changed(self.clock())


# --- the login page ---------------------------------------------------------------

PAGE = """<!doctype html><html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Dani · accesso</title>
<style>body{{font-family:system-ui;max-width:22rem;margin:4rem auto;padding:0 1rem}}
input,button{{font-size:1rem;width:100%;padding:.6rem;margin:.4rem 0;box-sizing:border-box}}
.e{{color:#b00020}}</style></head><body><h1>Dani</h1>
<p>Claude chiede di leggere la tua giornata e di spuntare i task.</p>
<p class="e">{error}</p>
<form method="post"><input type="hidden" name="request" value="{request}">
<input type="password" name="passphrase" placeholder="Passphrase" autocomplete="current-password" autofocus>
<button type="submit">Consenti</button></form></body></html>"""


def add_login_page(server, oauth):
    @server.custom_route(LOGIN_PATH, methods=["GET", "POST"], include_in_schema=False)
    async def page(request: Request):
        request_id = request.query_params.get("request", "")
        if request.method == "GET":
            return HTMLResponse(PAGE.format(error="", request=html.escape(request_id)))
        form = await request.form()
        request_id = str(form.get("request", ""))
        try:
            target = oauth.login(request_id, str(form.get("passphrase", "")))
        except ValueError as problem:
            return HTMLResponse(PAGE.format(error=html.escape(str(problem)), request=html.escape(request_id)),
                                status_code=400)
        return RedirectResponse(target, status_code=302)


# --- the server -------------------------------------------------------------------

GET_TODAY_TEXT = (
    "Giulia's day: the Notion tasks due that day, her calendar events and her restaurant shifts, "
    "in time order (all-day items first). start and end are ISO 8601 with the offset of timeZone, "
    "null for all-day items. Fails with an error, never an empty list, when a source does not answer."
)
COMPLETE_TEXT = (
    "Tick (done=true) or untick (done=false) one task of get_today, by its id ('task:...'). "
    "Idempotent: a task already in that state is not written again. Events and shifts cannot be ticked."
)


def build_server(fetch_tasks_due, fetch_events, read_status, write_status, oauth=None, base_url=None):
    """The MCPServer with the two tools. With ``oauth`` and ``base_url`` it
    asks for a token on /mcp and serves the OAuth endpoints."""
    auth = None
    if oauth is not None:
        auth = AuthSettings(
            issuer_url=AnyHttpUrl(base_url), resource_server_url=AnyHttpUrl(f"{base_url}/mcp"),
            validate_token_resource=False, required_scopes=[SCOPE],
            client_registration_options=ClientRegistrationOptions(
                enabled=True, valid_scopes=[SCOPE], default_scopes=[SCOPE]),
            revocation_options=RevocationOptions(enabled=True))
    server = MCPServer(
        name="Dani", instructions="Giulia's day (tasks, events, shifts) and ticking her tasks.",
        auth_server_provider=oauth, auth=auth)  # the SDK builds the token check from the provider

    @server.tool(description=GET_TODAY_TEXT, annotations=ToolAnnotations(
        title="La mia giornata", readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False))
    def get_today(date: str, timeZone: str = "Europe/Amsterdam") -> today.Today:
        try:
            return today.Today.model_validate(today.get_today(date, timeZone, fetch_tasks_due, fetch_events))
        except (ValueError, today.SourceError) as problem:
            raise ToolError(str(problem)) from None

    @server.tool(description=COMPLETE_TEXT, annotations=ToolAnnotations(
        title="Spunta un task", readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False))
    def complete_task(id: str, done: bool) -> today.Completed:
        try:
            return today.Completed.model_validate(today.complete_task(id, done, read_status, write_status))
        except (ValueError, today.SourceError) as problem:
            raise ToolError(str(problem)) from None

    if oauth is not None:
        add_login_page(server, oauth)
    return server


def http_app(server):
    """The Starlette app of the server: stateless JSON answers on /mcp."""
    return server.streamable_http_app(
        streamable_http_path="/mcp", stateless_http=True, json_response=True,
        # A public HTTPS server behind OAuth: the DNS-rebinding check is for
        # servers on localhost, and it would refuse Render's own host name.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))


def is_mcp_path(path):
    return path in MCP_PATHS or path.startswith("/.well-known/oauth-")


def with_mcp(app, mcp_app, log=print):
    """One ASGI app: MCP and OAuth paths to ``mcp_app``, the rest to ``app``.
    The lifespan (start and stop of the MCP session manager) goes to mcp_app.

    Each MCP or OAuth request is logged as method, path, status and time, so
    Render's Logs show where a connection from Claude stops. Never the query
    string or a header: codes, state and tokens stay out of the logs."""

    async def dispatch(scope, receive, send):
        if scope["type"] == "lifespan":
            return await mcp_app(scope, receive, send)
        if scope["type"] != "http" or not is_mcp_path(scope["path"]):
            return await app(scope, receive, send)
        started, status, why = time.monotonic(), [None], []

        async def send_and_note(message):
            if message["type"] == "http.response.start":
                status[0] = message["status"]
                location = dict(message.get("headers") or []).get(b"location", b"").decode(errors="replace")
                # An /authorize refusal goes back to Claude as ?error=...: keep only that word.
                found = re.search(r"[?&]error=([\w.-]+)", location)
                if found:
                    why.append(found.group(1))
            elif message["type"] == "http.response.body" and (status[0] or 0) >= 400 \
                    and scope["path"] in ("/token", "/register", "/authorize", "/revoke"):
                # OAuth errors are JSON like {"error": "invalid_client", ...}: no secret in them.
                why.append(message.get("body", b"")[:200].decode(errors="replace"))
            await send(message)

        try:
            await mcp_app(scope, receive, send_and_note)
        finally:
            elapsed = int((time.monotonic() - started) * 1000)
            log(f"mcp: {scope['method']} {scope['path']} -> {status[0]} in {elapsed} ms" + (f" {why[0]}" if why else ""))

    return dispatch


if __name__ == "__main__" and sys.argv[1:] == ["hash"]:  # pragma: no cover - prints a hash for Render
    from getpass import getpass

    first = getpass("Passphrase (at least 16 characters): ")
    if len(first) < 16 or getpass("Again: ") != first:
        sys.exit("Too short, or the two do not match.")
    print(hash_passphrase(first))
