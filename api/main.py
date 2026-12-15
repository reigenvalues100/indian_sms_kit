"""SMSKit REST API.

Run:  uvicorn api.main:app --port 8000
Env:  SMSKIT_RATE_LIMIT (requests/hour/IP, default 100; 0 disables)
      SMSKIT_TRUST_PROXY=1  use X-Forwarded-For for client IP (only behind a trusted proxy)
      SMSKIT_CORS_ORIGINS   comma-separated allowed origins (default "*")
"""
from __future__ import annotations

import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, List, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from indian_smskit import SMSKit
from indian_smskit import __version__ as sdk_version

from .ratelimit import RateLimiter

log = logging.getLogger("smskit.api")
MAX_BATCH = 100
MAX_SENDER_LEN = 40
RATE_LIMIT = int(os.environ.get("SMSKIT_RATE_LIMIT", "100"))
TRUST_PROXY = os.environ.get("SMSKIT_TRUST_PROXY") == "1"
CORS = [o.strip() for o in os.environ.get("SMSKIT_CORS_ORIGINS", "*").split(",") if o.strip()]
EXEMPT = {"/health", "/docs", "/openapi.json", "/redoc"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.kit = SMSKit()
    app.state.limiter = RateLimiter(RATE_LIMIT) if RATE_LIMIT > 0 else None
    log.info("Loaded %s headers (dataset %s)", app.state.kit.row_count, app.state.kit.version)
    yield


app = FastAPI(
    title="SMSKit API",
    version=sdk_version,
    description="Look up Indian SMS sender IDs (TRAI DLT headers) and get the registered entity, category and flags.",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=CORS, allow_methods=["GET", "POST"], allow_headers=["*"])


def _ts() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ok(data: Any, **extra) -> dict:
    return {"status": "success", "data": data, "timestamp": _ts(), **extra}


def err(code: int, message: str, headers: Optional[dict] = None) -> JSONResponse:
    return JSONResponse(
        {"status": "error", "error": {"code": code, "message": message}, "timestamp": _ts()},
        status_code=code, headers=headers,
    )


def client_ip(request: Request) -> str:
    if TRUST_PROXY:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@app.middleware("http")
async def rate_limit_and_log(request: Request, call_next):
    start = time.perf_counter()
    limiter: Optional[RateLimiter] = getattr(request.app.state, "limiter", None)
    headers = {}
    if limiter and request.url.path not in EXEMPT and request.method != "OPTIONS":
        allowed, remaining, retry = limiter.check(client_ip(request))
        headers = {"X-RateLimit-Limit": str(limiter.limit), "X-RateLimit-Remaining": str(remaining)}
        if not allowed:
            return err(429, "Rate limit exceeded", {**headers, "Retry-After": str(retry)})
    response = await call_next(request)
    for k, v in headers.items():
        response.headers[k] = v
    log.info("%s %s -> %s (%.1f ms)", request.method, request.url.path, response.status_code, (time.perf_counter() - start) * 1000)
    return response


@app.exception_handler(StarletteHTTPException)
async def http_exc(_: Request, exc: StarletteHTTPException):
    return err(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_exc(_: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(x) for x in first.get("loc", []) if x != "body")
    return err(422, f"Invalid request{': ' + loc if loc else ''}: {first.get('msg', 'validation error')}")


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    log.exception("Unhandled error")
    return err(500, "Internal server error")


def kit(request: Request) -> SMSKit:
    return request.app.state.kit


class BatchRequest(BaseModel):
    senders: List[str] = Field(..., min_length=1, max_length=MAX_BATCH, description=f"Up to {MAX_BATCH} sender IDs")
    fuzzy: bool = False


@app.get("/health", tags=["meta"])
def health(request: Request):
    k = kit(request)
    return {"status": "ok" if k.is_loaded else "degraded", "service": "SMSKit API", "dataset_loaded": k.is_loaded}


@app.get("/version", tags=["meta"])
def version(request: Request):
    k = kit(request)
    return ok({"api_version": sdk_version, "dataset_version": k.version, "rows": k.row_count,
               "sha256": (k.metadata or {}).get("sha256")})


@app.get("/entity/{sender}", tags=["lookup"])
def entity(sender: str, request: Request, fuzzy: bool = False):
    """Look up one sender ID. Accepts ``HDFCBK`` or the handset form ``VM-HDFCBK-S``."""
    if len(sender) > MAX_SENDER_LEN:
        raise HTTPException(422, "Sender ID too long")
    result = kit(request).lookup(sender, use_fuzzy=fuzzy)
    if not result:
        raise HTTPException(404, f"Sender ID '{sender}' not found")
    return ok(result)


@app.post("/batch", tags=["lookup"])
def batch(body: BatchRequest, request: Request):
    """Look up up to 100 sender IDs. Results keep input order; unknown senders have ``found: false``."""
    k = kit(request)
    results = []
    for s in body.senders:
        r = k.lookup(s[:MAX_SENDER_LEN], use_fuzzy=body.fuzzy) if s else {}
        results.append({"input": s, "found": True, **r} if r else {"input": s, "found": False})
    found = sum(1 for r in results if r["found"])
    return ok(results, count=len(results), found=found)


@app.get("/search", tags=["search"])
def search(
    request: Request,
    entity: Optional[str] = Query(None, max_length=100, description="Partial entity name"),
    category: Optional[str] = Query(None, max_length=30),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=1_000_000),
):
    if not entity and not category:
        raise HTTPException(422, "Provide at least one of 'entity' or 'category'")
    k = kit(request)
    if category and category.lower() not in {c.lower() for c in k.categories}:
        raise HTTPException(422, f"Unknown category '{category}'. See /categories")
    rows = k.search(entity_name=entity, category=category, limit=limit, offset=offset)
    return ok(rows, count=len(rows), total=k.count(entity_name=entity, category=category), limit=limit, offset=offset)


@app.get("/categories", tags=["meta"])
def categories(request: Request):
    return ok(kit(request).get_stats()["categories"])


@app.get("/stats", tags=["meta"])
def stats(request: Request):
    return ok(kit(request).get_stats())
