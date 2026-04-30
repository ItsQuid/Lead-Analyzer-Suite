"""Fetch lead emails from Gmail and create qualified-lead drafts."""
import base64
from email.message import EmailMessage
from typing import Any

from googleapiclient.discovery import build

from .google_auth import get_credentials


def _gmail_service():
    return build("gmail", "v1", credentials=get_credentials())


def _decode_part(part: dict[str, Any]) -> str:
    data = part.get("body", {}).get("data")
    if not data:
        return ""
    return base64.urlsafe_b64decode(data.encode("utf-8")).decode("utf-8", errors="ignore")


def _extract_body(payload: dict[str, Any]) -> str:
    if payload.get("body", {}).get("data"):
        return _decode_part(payload)

    parts = payload.get("parts", []) or []
    for part in parts:
        if part.get("mimeType") == "text/plain":
            return _decode_part(part)
    for part in parts:
        if part.get("mimeType") == "text/html":
            return _decode_part(part)
        if part.get("parts"):
            nested = _extract_body(part)
            if nested:
                return nested
    return ""


def fetch_new_leads(max_results: int = 20) -> list[dict[str, Any]]:
    """Return recent emails whose subject is 'New Lead'."""
    service = _gmail_service()
    response = (
        service.users()
        .messages()
        .list(userId="me", q='subject:"New Lead"', maxResults=max_results)
        .execute()
    )

    leads: list[dict[str, Any]] = []
    for msg_ref in response.get("messages", []) or []:
        msg = (
            service.users()
            .messages()
            .get(userId="me", id=msg_ref["id"], format="full")
            .execute()
        )
        headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
        leads.append(
            {
                "id": msg["id"],
                "thread_id": msg.get("threadId"),
                "subject": headers.get("subject", ""),
                "from": headers.get("from", ""),
                "date": headers.get("date", ""),
                "body": _extract_body(msg["payload"]),
            }
        )
    return leads


def create_gmail_draft(lead: dict, draft: dict) -> str:
    """Create a Gmail draft and return its draft id."""
    message = EmailMessage()
    message["To"] = lead.get("from", "")
    message["Subject"] = draft.get("subject") or f"Re: {lead.get('subject', 'Your project')}"
    if lead.get("thread_id"):
        message["In-Reply-To"] = lead["thread_id"]
    message.set_content(draft.get("body", ""))

    encoded = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
    created = (
        _gmail_service()
        .users()
        .drafts()
        .create(
            userId="me",
            body={"message": {"raw": encoded, "threadId": lead.get("thread_id")}},
        )
        .execute()
    )
    return created["id"]
