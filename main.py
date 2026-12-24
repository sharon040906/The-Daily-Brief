import hashlib
import json
import logging
import os
import secrets
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from mangum import Mangum

load_dotenv()

import database
from news_service import get_news

app = FastAPI(title="The Daily Brief API Gateway", version="1.1.0")
database.init_db()
logger = logging.getLogger()
logger.setLevel(logging.INFO)

REQUEST_LIMIT = int(os.getenv("REQUEST_LIMIT", "5"))
WINDOW_SECONDS = int(os.getenv("WINDOW_SECONDS", "60"))
ALLOWED_CATEGORIES = ["Technology", "Business", "Science", "Sports", "World", "All"]


def hash_key(api_key):
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def error(status, message, username=None):
    logger.warning("BLOCKED status=%s user=%s reason=%s", status, username, message)
    database.log_request(username, "/news", status, message)
    return JSONResponse(status_code=status, content={"error": message})


@app.get("/health")
def health():
    return {"status": "ok", "service": "The Daily Brief API Gateway"}


@app.post("/api-keys")
async def create_api_key(request: Request):
    """Create a demo user key in the gateway's own database.

    The dashboard calls this endpoint instead of writing to its own SQLite
    connection, ensuring the key is created where it will be validated.
    """
    ip = request.client.host if request.client else "unknown"
    if database.take_slot(f"ip:{ip}", REQUEST_LIMIT, WINDOW_SECONDS) is None:
        logger.warning("BLOCKED status=429 ip=%s path=/api-keys", ip)
        return JSONResponse(status_code=429, content={"error": "Too many key requests. Try again shortly."})

    try:
        payload = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        return JSONResponse(status_code=400, content={"error": "Request body must contain valid JSON."})

    if not isinstance(payload, dict):
        return JSONResponse(status_code=400, content={"error": "JSON body must be an object."})

    username = payload.get("username")
    if not isinstance(username, str) or not 0 < len(username.strip()) <= 50:
        return JSONResponse(status_code=400, content={"error": "A username of 1 to 50 characters is required."})

    raw_key = "news_" + secrets.token_urlsafe(24)
    database.add_api_key(username.strip(), hash_key(raw_key))
    logger.info("KEY_CREATED user=%s ip=%s", username.strip(), ip)
    return {"status": "success", "username": username.strip(), "api_key": raw_key}


@app.post("/news")
async def get_news_endpoint(request: Request, x_api_key: str = Header(default="")):
    if not x_api_key:
        return error(401, "Missing API key")

    user = database.get_user_by_hash(hash_key(x_api_key))
    if not user:
        return error(401, "Invalid API key")

    username = user["username"]
    used = database.take_slot(f"user:{username}", REQUEST_LIMIT, WINDOW_SECONDS)
    if used is None:
        return error(429, f"Request limit exceeded. Maximum {REQUEST_LIMIT} requests per {WINDOW_SECONDS}-second window.", username)

    try:
        payload = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        return error(400, "Request body must contain valid JSON.", username)

    if not isinstance(payload, dict):
        return error(400, "JSON body must be an object.", username)

    category = payload.get("category")
    if not isinstance(category, str) or category not in ALLOWED_CATEGORIES:
        return error(400, "Required field 'category' must be one of: " + ", ".join(ALLOWED_CATEGORIES), username)

    result = get_news(category)
    articles = result["articles"]
    message = f"News delivered from {result['data_source']}"
    logger.info("ALLOWED status=200 user=%s category=%s", username, category)
    database.log_request(username, "/news", 200, message)
    return {
        "status": "success",
        "requested_category": category,
        "articles": articles,
        "article": articles[0] if articles else None,  # keeps the original single-article response field
        "data_source": result["data_source"],
        "cached": result["cached"],
        "notice": result["notice"],
        "rate_limit": {
            "limit": REQUEST_LIMIT,
            "window_seconds": WINDOW_SECONDS,
            "requests_used_in_current_window": used,
        },
    }


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    logger.error("Unhandled error", exc_info=exc)
    return JSONResponse(status_code=500, content={"error": "Internal server error"})


handler = Mangum(app, lifespan="off")
