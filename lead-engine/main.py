"""Lead Processing Engine — Flask dashboard.

Fetches 'New Lead' emails via Gmail, then uses Google Gemini to both summarize
the project and assign a 1-10 complexity score, and logs the result to Google
Sheets. OAuth is handled in-app so it works inside the Replit environment.
"""
import logging
import os

# Replit terminates SSL at the proxy and forwards plain HTTP to the app, so
# oauthlib sees an http:// authorization response and refuses to exchange the
# token. Allow it to proceed since the public-facing URL is still HTTPS.
os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

from dotenv import load_dotenv
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.middleware.proxy_fix import ProxyFix

from services.gemini_client import analyze_lead
from services.gmail_client import fetch_new_leads
from services.google_auth import (
    build_flow,
    get_redirect_uri,
    is_connected,
    save_credentials,
)
from services.sheets_client import append_lead

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("lead-engine")

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-me")

# Trust the X-Forwarded-* headers from the Replit proxy so url_for() builds
# https:// URLs against the public host rather than http://localhost.
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)


@app.get("/")
def dashboard():
    return render_template(
        "dashboard.html",
        results=None,
        connected=is_connected(),
        redirect_uri=get_redirect_uri(),
    )


@app.get("/authorize")
def authorize():
    """Kick off the Google OAuth consent flow."""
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
    """Google redirects the user back here after consent."""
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

    try:
        leads = fetch_new_leads(max_results=10)
    except Exception as e:  # noqa: BLE001
        log.exception("Failed to fetch leads")
        flash(f"Failed to fetch leads from Gmail: {e}", "error")
        return redirect(url_for("dashboard"))

    if not leads:
        flash("No new leads found.", "")
        return render_template(
            "dashboard.html", results=[], connected=True, redirect_uri=get_redirect_uri()
        )

    results = []
    for lead in leads:
        try:
            analysis = analyze_lead(lead["body"])
            summary = analysis["summary"]
            score = {"score": analysis["score"], "reason": analysis["reason"]}
            append_lead(lead, summary, score)
            results.append({"lead": lead, "summary": summary, "score": score})
        except Exception as e:  # noqa: BLE001
            log.exception("Failed to process lead %s", lead.get("id"))
            results.append(
                {
                    "lead": lead,
                    "summary": f"[error] {e}",
                    "score": {"score": 0, "reason": "processing failed"},
                }
            )

    flash(f"Processed {len(results)} lead(s).", "")
    return render_template(
        "dashboard.html",
        results=results,
        connected=True,
        redirect_uri=get_redirect_uri(),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
