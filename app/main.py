from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import os
import logging
from app.routers import auth, api_v1, shopify, ui_endpoints
import time
from app.database import engine, Base
from app.auth import get_current_tenant
from sqlalchemy import text

# Create tables if they don't exist (useful for tests/local dev)
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Churn Predictor API", version="1.1.0")

import uuid
import json
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from slowapi.errors import RateLimitExceeded
from app.rate_limit import limiter

def custom_rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "rate_limit_exceeded",
                "message": "Too many requests",
                "details": f"Rate limit exceeded: {exc.detail}"
            }
        }
    )

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, custom_rate_limit_exceeded_handler)

ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "http://localhost:3000").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger = logging.getLogger("churn_api")
logger.setLevel(logging.INFO)

app.include_router(auth.router, prefix="/api/v1/auth", tags=["Auth"])
app.include_router(api_v1.router, prefix="/api/v1", tags=["API v1"])
app.include_router(ui_endpoints.router, prefix="/api/v1", tags=["API UI"])
app.include_router(shopify.router, prefix="/integrations/shopify", tags=["Shopify Integrations"])

MAX_BODY_SIZE = 5 * 1024 * 1024 # 5 MB

@app.middleware("http")
async def security_and_logging_middleware(request: Request, call_next):
    req_id = str(uuid.uuid4())
    request.state.req_id = req_id
    start_time = time.time()
    
    # Body size limit
    if request.headers.get("content-length"):
        try:
            content_length = int(request.headers["content-length"])
        except ValueError:
            return JSONResponse(status_code=400, content={"error": "Invalid Content-Length"})
        if content_length > MAX_BODY_SIZE:
            return JSONResponse(status_code=413, content={"error": "Payload too large"})
            
    try:
        response = await call_next(request)
    except Exception as e:
        logger.exception("Request failed: %s", req_id)
        return JSONResponse(status_code=500, content={"error": "Internal server error", "request_id": req_id})
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    response.headers["X-Request-ID"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/") or request.url.path == "/explain":
        response.headers["Cache-Control"] = "no-store"
    
    log_data = {
        "req_id": req_id,
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "duration": process_time
    }
    logger.info(json.dumps(log_data))
    return response

@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.get("/ready")
def readiness_check():
    from app.database import SessionLocal
    import redis
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "database_error"})
    finally:
        db.close()
        
    try:
        r = redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"))
        r.ping()
    except Exception:
        return JSONResponse(status_code=503, content={"status": "redis_error"})
        
    return {"status": "ready"}

class ExplainRequest(BaseModel):
    profile: Dict[str, Any] = Field(..., description="Customer feature dict")
    churn_prob: Optional[float] = Field(
        None, ge=0.0, le=1.0, description="If omitted, model will be called"
    )
    shap_drivers: Optional[List[Dict[str, Any]]] = None

class ExplainResponse(BaseModel):
    churn_prob: float
    risk_tier: str
    summary: str
    top_reasons: List[str]
    recommended_playbook: str
    recommended_action: str
    expected_lift: str
    confidence: str
    top_drivers: List[Dict[str, Any]]

@app.post("/explain", response_model=ExplainResponse, dependencies=[Depends(get_current_tenant)])
def explain(req: ExplainRequest) -> ExplainResponse:
    """
    Explain a churn prediction and recommend a retention playbook.
    """
    try:
        from src.explain import top_drivers, predict_single
        from src.rag import explain_customer
        prob = req.churn_prob
        if prob is None:
            prob = predict_single(req.profile)

        drivers = req.shap_drivers or top_drivers(req.profile, top_k=5)
        rag_out = explain_customer(req.profile, prob, drivers)
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=f"Model artifacts missing: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Explain failed: {e}")

    return ExplainResponse(
        churn_prob=rag_out["churn_prob"],
        risk_tier=rag_out["risk_tier"],
        summary=rag_out.get("summary", ""),
        top_reasons=rag_out.get("top_reasons", []),
        recommended_playbook=rag_out.get("recommended_playbook", ""),
        recommended_action=rag_out.get("recommended_action", ""),
        expected_lift=rag_out.get("expected_lift", ""),
        confidence=rag_out.get("confidence", "low"),
        top_drivers=drivers,
    )

@app.post("/rag/reindex", dependencies=[Depends(get_current_tenant)])
def rag_reindex() -> Dict[str, str]:
    """Rebuild the Chroma index from playbooks/."""
    from src.rag.vectorstore import build_vectorstore
    build_vectorstore(force_rebuild=True)
    return {"status": "reindexed"}

@app.get("/")
def redirect_to_dashboard():
    return RedirectResponse(url="/static/index.html")

os.makedirs(os.path.join(os.path.dirname(__file__), "static"), exist_ok=True)
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
