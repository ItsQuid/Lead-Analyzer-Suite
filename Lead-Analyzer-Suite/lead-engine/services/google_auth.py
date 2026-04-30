"""Shared Google OAuth helper for Gmail read and draft access."""
import json
import os
import tempfile

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow

from . import leads_db

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
]


def get_redirect_uri() -> str:
    explicit = os.environ.get("GOOGLE_REDIRECT_URI")
    if explicit:
        return explicit.rstrip("/") + "/oauth2callback" if explicit.endswith(".app") else explicit

    host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") or os.environ.get("VERCEL_URL")
    if host:
        return f"https://{host.rstrip('/')}/oauth2callback"

    return os.environ.get("LOCAL_REDIRECT_URI", "http://localhost:8080/oauth2callback")


def _token_path() -> str:
    return os.environ.get(
        "GOOGLE_TOKEN_PATH",
        os.path.join(tempfile.gettempdir(), "lead-engine-google-token.json"),
    )


def save_credentials(creds: Credentials) -> None:
    token_json = creds.to_json()
    leads_db.save_google_token(token_json)
    path = _token_path()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(token_json)


def _load_token_json() -> str | None:
    token_json = leads_db.load_google_token()
    if token_json:
        return token_json
    if os.environ.get("GOOGLE_TOKEN_JSON"):
        return os.environ["GOOGLE_TOKEN_JSON"]
    path = _token_path()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    return None


def load_credentials() -> Credentials | None:
    token_json = _load_token_json()
    if not token_json:
        return None

    creds = Credentials.from_authorized_user_info(json.loads(token_json), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        save_credentials(creds)
    return creds if creds and creds.valid else None


def build_flow(state: str | None = None) -> Flow:
    raw = os.environ["GOOGLE_OAUTH_CLIENT_SECRETS"]
    client_config = json.loads(raw)
    flow = Flow.from_client_config(client_config, scopes=SCOPES, state=state)
    flow.redirect_uri = get_redirect_uri()
    return flow


def get_credentials() -> Credentials:
    creds = load_credentials()
    if not creds:
        raise RuntimeError("Google account not connected.")
    return creds


def is_connected() -> bool:
    return load_credentials() is not None
