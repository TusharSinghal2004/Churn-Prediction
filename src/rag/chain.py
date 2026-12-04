"""LangChain RAG chain: churn score + SHAP drivers -> explanation + playbook."""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any, Dict, List

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_community.chat_models import ChatOllama
from langchain.output_parsers import OutputFixingParser

from .vectorstore import get_retriever

SYSTEM_PROMPT = """You are a retention strategist for a D2C e-commerce brand.
You are given a customer's churn prediction, their top SHAP churn drivers, and
retrieved retention playbooks. Explain the churn risk in plain business language
and recommend ONE specific action, citing the playbook name you used.

Return STRICT JSON with this schema:
{{
  "summary": "1-2 sentence plain-English explanation of why this customer is at risk",
  "top_reasons": ["reason 1", "reason 2", "reason 3"],
  "recommended_playbook": "playbook filename or title",
  "recommended_action": "concrete next step with timing and offer",
  "expected_lift": "expected outcome range if action is taken",
  "confidence": "high | medium | low"
}}

Do not invent numbers. Base everything on the provided prediction and drivers.
"""

USER_TEMPLATE = """Customer churn probability: {churn_prob}
Risk tier: {risk_tier}

Top SHAP churn drivers (positive = increases churn risk):
{drivers}

Customer profile:
{profile}

Retrieved retention playbooks:
{playbooks}
"""


def _format_drivers(drivers: List[Dict[str, Any]]) -> str:
    if not drivers:
        return "No driver data available."
    lines = []
    for d in drivers[:5]:
        name = d.get("feature", "unknown")
        val = d.get("shap_value", 0.0)
        fval = d.get("feature_value", "n/a")
        direction = "increases" if val > 0 else "decreases"
        lines.append(f"- {name} (value={fval}) {direction} churn risk by {abs(val):.3f}")
    return "\n".join(lines)


def _format_profile(profile: Dict[str, Any]) -> str:
    keys = [
        "recency", "freq_90d", "freq_180d", "freq_365d",
        "total_spend", "aov", "spend_trend", "interval_var",
        "discount_dependency_ratio", "category_diversity",
        "tenure", "recency_vs_avg_interval", "channel",
    ]
    parts = [f"{k}={profile.get(k)}" for k in keys if k in profile]
    return ", ".join(parts) if parts else "No profile data."


def _risk_tier(prob: float) -> str:
    if prob >= 0.7:
        return "high"
    if prob >= 0.4:
        return "medium"
    return "low"


@lru_cache(maxsize=1)
def _llm() -> ChatOllama:
    return ChatOllama(
        model=os.getenv("LLM_MODEL", "llama3.2:3b"),
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        temperature=0.2,
        format="json",
    )


@lru_cache(maxsize=1)
def get_rag_chain():
    """Build the RAG chain once and cache it."""
    retriever = get_retriever(k=3)
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("user", USER_TEMPLATE),
    ])
    parser = OutputFixingParser.from_llm(parser=JsonOutputParser(), llm=_llm())

    def _retrieve(inputs):
        # Use the churn context to fetch relevant playbooks
        query = (
            f"Churn probability {inputs['churn_prob']}. "
            f"Drivers: {inputs['drivers_text']}. "
            f"Risk tier: {inputs['risk_tier']}."
        )
        docs = retriever.invoke(query)
        return "\n\n---\n\n".join(
            f"[{d.metadata.get('source', 'playbook')}] {d.page_content}" for d in docs
        )

    chain = (
        RunnablePassthrough.assign(playbooks=_retrieve)
        | prompt
        | _llm()
        | parser
    )
    return chain


def explain_customer(
    profile: Dict[str, Any],
    churn_prob: float,
    shap_drivers: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    """Public entry point used by FastAPI."""
    shap_drivers = shap_drivers or []
    drivers_text = _format_drivers(shap_drivers)
    inputs = {
        "churn_prob": round(float(churn_prob), 4),
        "risk_tier": _risk_tier(churn_prob),
        "drivers_text": drivers_text,
        "drivers": drivers_text,
        "profile": _format_profile(profile),
    }
    chain = get_rag_chain()
    result = chain.invoke(inputs)
    result["risk_tier"] = inputs["risk_tier"]
    result["churn_prob"] = inputs["churn_prob"]
    return result
