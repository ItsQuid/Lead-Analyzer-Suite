"""Lead Processing Engine - Flask dashboard for Vercel serverless."""
import logging
import os

os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.middleware.proxy_fix import ProxyFix

from services.gmail_client import create_gmail_draft, fetch_new_leads
from services.google_auth import build_flow, get_redirect_uri, is_connected, save_credentials
from services.leads_db import get_lead, is_configured, recent_leads, upsert_lead
from services.openai_client import analyze_lead, draft_reply

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("lead-engine")

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-me")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)


@app.get("/")
def dashboard():
    return render_template(
        "dashboard.html",
        results=recent_leads(20),
        connected=is_connected(),
        db_configured=is_configured(),
        redirect_uri=get_redirect_uri(),
    )


@app.get("/authorize")
def authorize():
    flow = build_flow()
    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    session["oauth_state"] = state
    return redirect(auth_url)


@app.get("/oauth2callback")
def oauth2callback():
    state = session.get("oauth_state")
    flow = build_flow(state=state)
    flow.fetch_token(authorization_response=request.url)
    save_credentials(flow.credentials)
    flash("Google account connected.", "")
    return redirect(url_for("dashboard"))


@app.post("/process")
def process_leads():
    if not is_connected():
        flash("Connect your Google account first.", "error")
        return redirect(url_for("dashboard"))
    if not is_configured():
        flash("DATABASE_URL is required before processing leads.", "error")
        return redirect(url_for("dashboard"))

    try:
        leads = fetch_new_leads(max_results=20)
    except Exception as e:  # noqa: BLE001
        log.exception("Failed to fetch leads")
        flash(f"Failed to fetch leads from Gmail: {e}", "error")
        return redirect(url_for("dashboard"))

    processed = 0
    drafts_created = 0
    for lead in leads:
        try:
            existing = get_lead(lead["id"])
            if existing and existing.get("summary"):
                score = {"score": existing.get("score") or 0, "reason": existing.get("reason") or ""}
                summary = existing["summary"]
                draft = {
                    "id": existing.get("draft_id"),
                    "subject": existing.get("draft_subject"),
                    "body": existing.get("draft_body"),
                }
            else:
                analysis = analyze_lead(lead["body"])
                summary = analysis["summary"]
                score = {"score": analysis["score"], "reason": analysis["reason"]}
                draft = {}

            if int(score.get("score") or 0) >= 4 and not draft.get("id"):
                draft_content = draft_reply(lead, summary, score)
                draft_id = create_gmail_draft(lead, draft_content)
                draft = {"id": draft_id, **draft_content}
                drafts_created += 1

            upsert_lead(lead, summary, score, draft)
            processed += 1
        except Exception as e:  # noqa: BLE001
            log.exception("Failed to process lead %s", lead.get("id"))
            upsert_lead(
                lead,
                f"[error] {e}",
                {"score": 0, "reason": "processing failed"},
            )

    flash(f"Processed {processed} lead(s); created {drafts_created} Gmail draft(s).", "")
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
