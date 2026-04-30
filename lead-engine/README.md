# Lead Processing Engine

A Flask dashboard that pulls construction project leads from Gmail, summarizes them
with Google Gemini, scores complexity (1–10) with OpenAI, and logs results to
Google Sheets.

## File structure

```
lead-engine/
├── main.py                       # Flask app + dashboard route
├── requirements.txt              # Python dependencies
├── .env.example                  # Copy to .env and fill in
├── templates/
│   └── dashboard.html            # Single-page UI
└── services/
    ├── google_auth.py            # Shared Google OAuth (Gmail + Sheets)
    ├── gmail_client.py           # Fetch emails with subject "New Lead"
    ├── gemini_client.py          # Summarize lead text with Gemini
    ├── openai_client.py          # Score complexity (replaces deprecated Codex)
    └── sheets_client.py          # Append rows to the Google Sheet
```

## Setup

```bash
cd lead-engine
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then edit
python main.py
```

Open http://localhost:5000 and click **Process New Leads**.

## Required secrets

Add these in the Replit **Secrets** tab (or your `.env`):

| Secret | What it is | Where to get it |
| --- | --- | --- |
| `FLASK_SECRET_KEY` | Random string for Flask sessions/flash messages | Generate any random string |
| `GEMINI_API_KEY` | Google Gemini API key | https://aistudio.google.com/app/apikey |
| `OPENAI_API_KEY` | OpenAI API key (Codex was deprecated; we use the modern Chat Completions API) | https://platform.openai.com/api-keys |
| `OPENAI_MODEL` | *(optional)* OpenAI model id, defaults to `gpt-4o-mini` | — |
| `GOOGLE_OAUTH_CLIENT_SECRETS` | Path to your OAuth `client_secret.json` | Google Cloud Console → APIs & Services → Credentials → OAuth client ID (Desktop app) |
| `GOOGLE_TOKEN_PATH` | Where to cache the user OAuth token | Defaults to `./credentials/token.json` |
| `GOOGLE_SHEET_ID` | The target spreadsheet ID (from its URL) | Open your sheet → copy the long ID in the URL |
| `GOOGLE_SHEET_TAB` | *(optional)* Worksheet/tab name | Defaults to `Leads` |

### One-time Google setup

1. In Google Cloud Console, enable the **Gmail API** and **Google Sheets API**.
2. Create an **OAuth 2.0 Client ID** of type *Desktop app*, download the JSON, and
   save it to `lead-engine/credentials/client_secret.json` (or wherever
   `GOOGLE_OAUTH_CLIENT_SECRETS` points).
3. Add yourself as a **Test user** on the OAuth consent screen.
4. The first time you click **Process New Leads**, a browser window will open to
   authorize Gmail + Sheets access. The token is cached at `GOOGLE_TOKEN_PATH`.
