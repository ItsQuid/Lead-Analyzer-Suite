"""Shared Google OAuth helper for Gmail + Sheets APIs.

Implements a web-style OAuth flow (authorization URL + redirect callback)
suitable for hosted environments where the local-server flow cannot open
a browser. Credentials are persisted to disk so subsequent requests can
reuse them without re-prompting the user.
"""
import json
import os

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
]

# Hardcoded to match the exact value registered in Google Cloud Console.
# Any drift (trailing slash, http vs https, host suffix) causes Google to
# return "400 Malformed Request" after consent.
REDIRECT_URI = (
    "https://c51a676c-ad63-477b-b1be-7ad20c90517c-00-xhspi0jkx7qw"
    ".riker.replit.dev/oauth2callback"
)


def get_redirect_uri() -> str:
    """The OAuth redirect URI that must be registered in Google Cloud Console."""
    return REDIRECT_URI


def _token_path() -> str:
    return os.environ.get("GOOGLE_TOKEN_PATH", "./credentials/token.json")


def save_credentials(creds: Credentials) -> None:
    path = _token_path()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(creds.to_json())


def load_credentials() -> Credentials | None:
    """Return cached credentials (refreshing if needed), or None if not authorized."""
    path = _token_path()
    if not os.path.exists(path):
        return None

    creds = Credentials.from_authorized_user_file(path, SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        save_credentials(creds)
    return creds if creds and creds.valid else None


def build_flow(state: str | None = None) -> Flow:
    """Construct an OAuth Flow using the registered web-app client secrets.

    `GOOGLE_OAUTH_CLIENT_SECRETS` holds the JSON contents of the client
    secrets file (not a path), so we parse it and hand a dict to
    `Flow.from_client_config`.
    """
    raw = os.environ["GOOGLE_OAUTH_CLIENT_SECRETS"]
    client_config = json.loads(raw)
    flow = Flow.from_client_config(client_config, scopes=SCOPES, state=state)
    flow.redirect_uri = get_redirect_uri()
    return flow


def get_credentials() -> Credentials:
    """Return valid credentials, or raise if the user hasn't connected yet."""
    creds = load_credentials()
    if not creds:
        raise RuntimeError(
            "Google account not connected. Open the dashboard and click "
            "'Connect Google account' to authorize Gmail + Sheets access."
        )
    return creds


def is_connected() -> bool:
    return load_credentials() is not None
