"""Analyze leads and draft replies using OpenAI."""
import json
import os
import re

from openai import OpenAI

MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

_ANALYSIS_PROMPT = """Analyze this lead for a construction company.

Respond ONLY with JSON in this exact shape:
{"summary": "<3-5 sentence project summary>", "score": <integer 1-10>, "reason": "<one sentence justifying the score>"}

Score 1-3 for vague or low-fit requests, 4-6 for credible standard jobs, 7-10 for urgent, high-value, complex, or highly qualified construction opportunities.

EMAIL:
\"\"\"
{body}
\"\"\"
"""

_DRAFT_PROMPT = """Write a professional Gmail draft reply to this construction lead.

Goals:
- Thank them for reaching out.
- Briefly acknowledge the project using the supplied summary.
- Ask for the next practical details needed to scope the work.
- Suggest a short call or site visit.
- Keep it concise, warm, and sales-ready.

Return ONLY JSON:
{"subject": "<reply subject>", "body": "<plain text email body>"}

Lead from: {sender}
Original subject: {subject}
Lead summary: {summary}
Complexity score: {score}
Score reason: {reason}
"""


def _strip_code_fences(text: str) -> str:
    fenced = re.match(r"^```(?:json|JSON)?\s*(.*?)\s*```$", text, re.DOTALL)
    return fenced.group(1).strip() if fenced else text


def _parse_json_response(raw: str) -> dict:
    cleaned = _strip_code_fences(raw.strip())
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return {}
    return {}


def _json_completion(prompt: str) -> dict:
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are a precise construction lead qualification and sales drafting assistant.",
            },
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
    )
    raw = response.choices[0].message.content or "{}"
    return _parse_json_response(raw)


def analyze_lead(body: str) -> dict:
    """Return {'summary': str, 'score': int, 'reason': str} for a lead email."""
    data = _json_completion(_ANALYSIS_PROMPT.format(body=body))

    summary = data.get("summary") or "Summary unavailable."
    reason = data.get("reason") or "No reason provided."
    try:
        score = int(data.get("score", 0) or 0)
    except (TypeError, ValueError):
        score = 0

    return {
        "summary": str(summary).strip(),
        "score": max(1, min(10, score)) if score else 0,
        "reason": str(reason).strip(),
    }


def draft_reply(lead: dict, summary: str, score: dict) -> dict:
    """Return {'subject': str, 'body': str} for a qualified lead reply."""
    data = _json_completion(
        _DRAFT_PROMPT.format(
            sender=lead.get("from", ""),
            subject=lead.get("subject", ""),
            summary=summary,
            score=score.get("score", ""),
            reason=score.get("reason", ""),
        )
    )

    subject = data.get("subject") or f"Re: {lead.get('subject', 'Your project')}"
    body = data.get("body") or (
        "Thanks for reaching out. I would be happy to learn more about the project "
        "and discuss the next steps. Could you share your preferred timeline, site "
        "address, and a good time for a quick call?"
    )
    return {"subject": str(subject).strip(), "body": str(body).strip()}
