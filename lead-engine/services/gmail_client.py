"""Fetch 'New Lead' emails from Gmail."""
import base64
from typing import Any

from googleapiclient.discovery import build

from .google_auth import get_credentials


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
        mime = part.get("mimeType", "")
        if mime == "text/plain":
            return _decode_part(part)
    for part in parts:
        if part.get("mimeType") == "text/html":
            return _decode_part(part)
        if part.get("parts"):
            nested = _extract_body(part)
            if nested:
                return nested
    return ""


def fetch_new_leads(max_results: int = 10) -> list[dict[str, Any]]:
    """Return a list of recent emails whose subject is 'New Lead'."""
    service = build("gmail", "v1", credentials=get_credentials())
    query = 'subject:"New Lead"'
    response = (
        service.users()
        .messages()
        .list(userId="me", q=query, maxResults=max_results)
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
