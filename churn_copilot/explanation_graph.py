"""Database-free explanation workflow for the individual customer check."""
import json
import os
from typing import TypedDict

from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableLambda
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from .gemini import call_gemini, retrieve_playbook


class ExplanationState(TypedDict, total=False):
    probability: float
    recency: int
    frequency: int
    tenure: int
    spend_trend: float
    drivers: list[dict[str, str]]
    allow_gemini: bool
    guidance: str
    generated_text: str
    result: dict[str, str | None]


prompt = PromptTemplate.from_template(
    "Explain the supplied 90-day churn estimate in two short sentences. "
    "Keep the risk percentage unchanged and describe model drivers as associations. "
    "Use only the facts supplied. The interface shows suggested actions separately.\n"
    "Model facts: {facts}\nPlaybook context: {guidance}"
)
gemini_chain = prompt | RunnableLambda(call_gemini)


def retrieve(state: ExplanationState):
    probability = state["probability"]
    recency = state["recency"]
    source, action, guidance = retrieve_playbook(
        probability, recency, state["frequency"], state["tenure"], state["spend_trend"]
    )
    return {
        "guidance": guidance,
        "result": {
            "text": f"The model estimates a {probability:.1%} chance of no purchase in the next 90 days. "
                    f"The last purchase was {recency} days ago.",
            "source": source,
            "action": action,
            "engine": "local",
        },
    }


def next_step(state: ExplanationState):
    if not state["allow_gemini"]:
        return "local"
    if state["probability"] < 0.4 and state["recency"] < 90:
        return "local"
    if not state["guidance"] or not os.getenv("GEMINI_API_KEY", "").strip():
        return "local"
    return "generate"


def local(state: ExplanationState):
    result = state["result"]
    if state["allow_gemini"] and state["guidance"] and not os.getenv("GEMINI_API_KEY", "").strip():
        result = {**result, "note": "Set GEMINI_API_KEY on the server to enable Gemini for flagged customers."}
    return {"result": result}


def generate(state: ExplanationState):
    facts = {
        "risk_percent": round(state["probability"] * 100, 1),
        "days_since_purchase": state["recency"],
        "purchases_in_last_90_days": state["frequency"],
        "top_model_drivers": state["drivers"],
    }
    text = gemini_chain.invoke({"facts": json.dumps(facts), "guidance": state["guidance"]})
    return {"generated_text": text}


def finish(state: ExplanationState):
    result = state["result"]
    if state["generated_text"]:
        return {"result": {**result, "text": state["generated_text"], "engine": "gemini"}}
    return {"result": {**result, "note": "Gemini was unavailable. Showing the local explanation."}}


workflow = (
    StateGraph(ExplanationState)
    .add_node("retrieve", retrieve)
    .add_node("local", local)
    .add_node("generate", generate)
    .add_node("finish", finish)
    .add_edge(START, "retrieve")
    .add_conditional_edges("retrieve", next_step, {"local": "local", "generate": "generate"})
    .add_edge("generate", "finish")
    .add_edge("local", END)
    .add_edge("finish", END)
    .compile()
)


def explain_score(probability, recency, frequency, tenure, spend_trend, drivers, *, allow_gemini=True):
    # Disable external LangSmith tracing for this customer-derived workflow.
    with tracing_context(enabled=False):
        state = workflow.invoke({
            "probability": probability,
            "recency": recency,
            "frequency": frequency,
            "tenure": tenure,
            "spend_trend": spend_trend,
            "drivers": drivers,
            "allow_gemini": allow_gemini,
        })
    return state["result"]
