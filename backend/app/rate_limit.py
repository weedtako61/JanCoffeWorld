from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.config import settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.windows: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        limits = (
            ("/api/auth/login", 10),
            ("/api/auth/register", 10),
            ("/api/orders", 10),
            ("/api/catalog/search", settings.rate_limit_per_minute),
            ("/api/integrations/company/suggest", 10),
            ("/api/integrations/delivery", 20),
        )
        limit = next((value for prefix, value in limits if path == prefix or path.startswith(prefix + "/")), None)
        if limit is None:
            return await call_next(request)
        ip = request.client.host if request.client else "unknown"
        key = (ip, path)
        now = time.monotonic()
        queue = self.windows[key]
        while queue and queue[0] <= now - 60:
            queue.popleft()
        if len(queue) >= limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "Слишком много запросов. Повторите попытку позже."},
                headers={"Retry-After": "60"},
            )
        queue.append(now)
        return await call_next(request)
