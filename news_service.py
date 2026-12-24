"""GNews integration with a small in-memory cache and synthetic fallback."""
import os
import time
from typing import Any

import requests

from news_data import generate_news

GNEWS_URL = "https://gnews.io/api/v4/top-headlines"
CACHE_TTL_SECONDS = int(os.getenv("NEWS_CACHE_TTL_SECONDS", "900"))  # 15 minutes
_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}

GNEWS_CATEGORIES = {
    "Technology": "technology",
    "Business": "business",
    "Science": "science",
    "Sports": "sports",
    "World": "world",
    "All": "general",
}


def _synthetic_articles(category: str, count: int = 10) -> list[dict[str, Any]]:
    """Return sample articles in the same shape as normalized GNews articles."""
    articles = []
    seen = set()
    for _ in range(count * 6):
        item = generate_news(category)
        if item["headline"] in seen:
            continue
        seen.add(item["headline"])
        articles.append({
            "title": item["headline"],
            "description": item["summary"],
            "source": item["source"],
            "published_at": item["published_at"],
            "url": None,
            "image": None,
            "category": item["category"],
            "is_synthetic": True,
        })
        if len(articles) >= count:
            break
    return articles


def get_news(category: str, count: int = 10) -> dict[str, Any]:
    """Fetch category headlines from GNews, using cache and synthetic fallback."""
    api_key = os.getenv("GNEWS_API_KEY", "").strip()
    cache_key = f"{category}:{count}"
    now = time.monotonic()

    cached = _cache.get(cache_key)
    if cached and now - cached[0] < CACHE_TTL_SECONDS:
        return {"articles": cached[1], "data_source": "gnews_cache" if not cached[1][0].get("is_synthetic") else "synthetic_cache",
                "cached": True, "notice": None}

    if not api_key:
        articles = _synthetic_articles(category, count)
        return {"articles": articles, "data_source": "synthetic", "cached": False,
                "notice": "GNews API key is not configured. Showing synthetic sample news."}

    params = {
        "category": GNEWS_CATEGORIES[category],
        "lang": "en",
        "country": "in",
        "max": min(count, 10),
    }
    try:
        response = requests.get(
            GNEWS_URL,
            params=params,
            headers={"X-Api-Key": api_key},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        raw_articles = payload.get("articles", [])
        articles = []
        for article in raw_articles:
            source = article.get("source") or {}
            articles.append({
                "title": article.get("title") or "Untitled article",
                "description": article.get("description") or "No description was provided by the publisher.",
                "source": source.get("name") or "Unknown source",
                "published_at": article.get("publishedAt"),
                "url": article.get("url"),
                "image": article.get("image"),
                "category": category if category != "All" else "World",
                "is_synthetic": False,
            })
        if not articles:
            raise ValueError("GNews returned no articles for this category.")
        _cache[cache_key] = (now, articles)
        return {"articles": articles, "data_source": "gnews", "cached": False, "notice": None}
    except (requests.RequestException, ValueError, KeyError) as exc:
        # Keep an existing cached response available if an upstream request fails.
        if cached:
            return {"articles": cached[1], "data_source": "gnews_cache" if not cached[1][0].get("is_synthetic") else "synthetic_cache",
                    "cached": True, "notice": f"GNews is temporarily unavailable; showing cached headlines. ({type(exc).__name__})"}
        articles = _synthetic_articles(category, count)
        return {"articles": articles, "data_source": "synthetic_fallback", "cached": False,
                "notice": f"GNews could not be reached; showing synthetic sample news. ({type(exc).__name__})"}
