"""Persistent lead storage backed by Vercel-managed Postgres/Neon."""
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

import psycopg
from psycopg.rows import dict_row


def _database_url() -> str | None:
    return os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")


def is_configured() -> bool:
    return bool(_database_url())


@contextmanager
def _connect():
    url = _database_url()
    if not url:
        raise RuntimeError("DATABASE_URL is not configured.")
    with psycopg.connect(url, row_factory=dict_row) as conn:
        yield conn


def ensure_schema() -> None:
    if not is_configured():
        return
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS leads (
                id BIGSERIAL PRIMARY KEY,
                email_id TEXT UNIQUE NOT NULL,
                thread_id TEXT,
                sender TEXT,
                subject TEXT,
                email_date TEXT,
                body TEXT,
                summary TEXT,
                score INTEGER,
                reason TEXT,
                draft_id TEXT,
                draft_subject TEXT,
                draft_body TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS google_oauth_tokens (
                id TEXT PRIMARY KEY,
                token_json TEXT NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
        conn.commit()


def get_lead(email_id: str) -> dict[str, Any] | None:
    if not is_configured():
        return None
    ensure_schema()
    with _connect() as conn:
        row = conn.execute("SELECT * FROM leads WHERE email_id = %s", (email_id,)).fetchone()
        return dict(row) if row else None


def upsert_lead(lead: dict, summary: str, score: dict, draft: dict | None = None) -> None:
    if not is_configured():
        return
    ensure_schema()
    draft = draft or {}
    now = datetime.now(timezone.utc)
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO leads (
                email_id, thread_id, sender, subject, email_date, body,
                summary, score, reason, draft_id, draft_subject, draft_body,
                created_at, updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (email_id) DO UPDATE SET
                thread_id = EXCLUDED.thread_id,
                sender = EXCLUDED.sender,
                subject = EXCLUDED.subject,
                email_date = EXCLUDED.email_date,
                body = EXCLUDED.body,
                summary = EXCLUDED.summary,
                score = EXCLUDED.score,
                reason = EXCLUDED.reason,
                draft_id = COALESCE(EXCLUDED.draft_id, leads.draft_id),
                draft_subject = COALESCE(EXCLUDED.draft_subject, leads.draft_subject),
                draft_body = COALESCE(EXCLUDED.draft_body, leads.draft_body),
                updated_at = EXCLUDED.updated_at
            """,
            (
                lead.get("id", ""),
                lead.get("thread_id", ""),
                lead.get("from", ""),
                lead.get("subject", ""),
                lead.get("date", ""),
                lead.get("body", ""),
                summary,
                score.get("score", 0),
                score.get("reason", ""),
                draft.get("id"),
                draft.get("subject"),
                draft.get("body"),
                now,
                now,
            ),
        )
        conn.commit()


def recent_leads(limit: int = 20) -> list[dict[str, Any]]:
    if not is_configured():
        return []
    ensure_schema()
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM leads
            ORDER BY COALESCE(email_date, ''::text) DESC, updated_at DESC
            LIMIT %s
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def save_google_token(token_json: str) -> None:
    if not is_configured():
        return
    ensure_schema()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO google_oauth_tokens (id, token_json, updated_at)
            VALUES ('default', %s, NOW())
            ON CONFLICT (id) DO UPDATE SET
                token_json = EXCLUDED.token_json,
                updated_at = EXCLUDED.updated_at
            """,
            (token_json,),
        )
        conn.commit()


def load_google_token() -> str | None:
    if not is_configured():
        return None
    ensure_schema()
    with _connect() as conn:
        row = conn.execute(
            "SELECT token_json FROM google_oauth_tokens WHERE id = 'default'"
        ).fetchone()
        return row["token_json"] if row else None
