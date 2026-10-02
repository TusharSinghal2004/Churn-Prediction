from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import os
import logging
from app.routers import auth, api_v1, shopify, ui_endpoints
import time
from app.database import engine, Base

# Create tables if they don't exist (useful for tests/local dev)
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Churn Predictor API", version="1.1.0")

import uuid
import json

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

ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "http://localhost:5173").split(",")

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
        if int(request.headers.get("content-length")) > MAX_BODY_SIZE:
            return JSONResponse(status_code=413, content={"error": "Payload too large"})
            
    try:
        response = await call_next(request)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e)})
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    response.headers["X-Request-ID"] = req_id
    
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
        db.execute("SELECT 1")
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

@app.get("/")
def redirect_to_dashboard():
    return RedirectResponse(url="/static/index.html")

os.makedirs(os.path.join(os.path.dirname(__file__), "static"), exist_ok=True)
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
