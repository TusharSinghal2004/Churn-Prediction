"""Optional explanation of a locally calculated churn score."""
import os
from pathlib import Path
import re

import httpx

PLAYBOOKS = Path(__file__).resolve().parents[1] / "playbooks"


def retrieve_playbook(probability, recency, frequency, tenure, spend_trend):
    action = "Review this score alongside the customer's usual buying schedule."
    source = None
    guidance = ""
    if probability >= 0.7 and tenure < 90 and frequency == 1 and recency > 30:
        source = "new_customer_at_risk.md"
        action = "Review an onboarding follow-up."
    elif probability < 0.4 and recency < 30 and frequency >= 2 and spend_trend >= 0:
        source = "healthy_repeat.md"
        action = "Consider inviting the customer to your loyalty program."
    if source:
        guidance = (PLAYBOOKS / source).read_text(encoding="utf-8")

    return source, action, guidance


def call_gemini(prompt):
    key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if not key or not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", model):
        return ""
    try:
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": key},
            json={
                "contents": [{"parts": [{"text": prompt.to_string()}]}],
                "generationConfig": {"maxOutputTokens": 300, "thinkingConfig": {"thinkingLevel": "minimal"}},
            },
            timeout=15,
        )
        response.raise_for_status()
        parts = response.json()["candidates"][0]["content"]["parts"]
        message = " ".join(part.get("text", "") for part in parts if not part.get("thought")).strip()
        if not message:
            raise ValueError("Empty explanation")
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        return ""
    return message
