"""Summarize lead emails and score complexity using Google Gemini."""
import json
import os
import re

import google.generativeai as genai

_INSTRUCTION = (
    "Analyze this lead for a construction company. Summarize the project and "
    "provide a Complexity Score from 1-10 based on the work described."
)

_PROMPT = _INSTRUCTION + """

Respond ONLY with JSON in this exact shape:
{{"summary": "<3-5 sentence project summary>", "score": <integer 1-10>, "reason": "<one sentence justifying the score>"}}

EMAIL:
\"\"\"
{body}
\"\"\"
"""


def _strip_code_fences(text: str) -> str:
    """Remove ```json ... ``` (or plain ```...```) wrappers Gemini sometimes adds."""
    fenced = re.match(r"^```(?:json|JSON)?\s*(.*?)\s*```$", text, re.DOTALL)
    if fenced:
        return fenced.group(1).strip()
    return text


def _parse_json_response(raw: str) -> dict:
    """Best-effort parse of Gemini's response into a dict."""
    cleaned = _strip_code_fences(raw)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    # Fall back to grabbing the first {...} block we can find.
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return {}
    return {}


def analyze_lead(body: str) -> dict:
    """Return {'summary': str, 'score': int, 'reason': str} for a lead email."""
    api_key = os.environ["GEMINI_API_KEY"]
    # Pin to the stable production endpoint (REST transport) so we don't get
    # 404s from the v1beta service when a model has graduated to v1.
    genai.configure(
        api_key=api_key,
        transport="rest",
        client_options={"api_endpoint": "generativelanguage.googleapis.com"},
    )
    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content(_PROMPT.format(body=body))
    raw = (response.text or "").strip()

    data = _parse_json_response(raw)
    if not isinstance(data, dict):
        data = {}

    summary = data.get("summary") or raw or "Summary unavailable."
    reason = data.get("reason") or "No reason provided."

    try:
        score = int(data.get("score", 0) or 0)
    except (TypeError, ValueError):
        score = 0
    score = max(1, min(10, score)) if score else 0

    return {
        "summary": str(summary).strip(),
        "score": score,
        "reason": str(reason).strip(),
    }
