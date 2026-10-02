from slowapi import Limiter
from slowapi.util import get_remote_address
from fastapi import Request
import os

def user_based_key(request: Request):
    if hasattr(request.state, "user"):
        return str(request.state.user.id)
    return get_remote_address(request)

redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"], storage_uri=redis_url)
