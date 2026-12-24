# The Daily Brief — API Rate Limiting & Input Validation Gateway

A local news dashboard demonstrating a protected API gateway. FastAPI authenticates each user with an individual API key, validates requests, enforces a per-user rolling request limit, logs activity in SQLite, and fetches news from GNews on the server side. Synthetic news remains available as a fallback.

## Features
- Individual API keys; only SHA-256 hashes are stored in SQLite
- JSON request validation and HTTP 400/401/429 responses
- 5 requests per user in a rolling 60-second window by default
- GNews Top Headlines integration (Technology, Business, Science, Sports, World, All)
- 15-minute in-memory news cache by default
- Synthetic sample news if the GNews key is missing or the upstream API is unavailable
- SQLite request logging and Streamlit activity dashboard
- GNews API key stays on the backend; it is not sent to the browser

## 1. Install dependencies
Open a terminal in this folder:

```bash
python -m pip install -r requirements.txt
```

## 2. Configure GNews
1. Create and verify a free account at https://gnews.io/.
2. Copy your API key from the GNews dashboard.
3. Copy `.env.example` to a new file named `.env` in this project folder.
4. Open `.env` and replace the placeholder with your key:

```env
GNEWS_API_KEY=your_actual_key_here
```

Do not commit `.env` or share your API key. `.gitignore` excludes it.

## 3. Start the API
In terminal 1, from this folder:

```bash
python -m uvicorn main:app --reload --port 8001
```

Health check: http://127.0.0.1:8001/health
Interactive API docs: http://127.0.0.1:8001/docs

## 4. Start the dashboard
In terminal 2, from the same folder:

```bash
python -m streamlit run dashboard.py
```

Dashboard: http://localhost:8501

## 5. Load the real news feed
1. Open **API Control Room**.
2. Enter a username and click **Generate API key**.
3. The generated key is automatically selected for the front-page feed in that browser session.
4. Open **Front page** and choose a news category.
5. The dashboard sends the request to FastAPI. FastAPI checks the user's key and request limit, then obtains cached or fresh news from GNews.

The dashboard can also use an existing gateway API key in the API Control Room. Its default gateway URL is `http://127.0.0.1:8001/news`, so it can run alongside the earlier project on port 8000.

## 6. Test the gateway
- Valid request body: `{"category": "Technology"}`
- Invalid category: `{"category": 123}` → HTTP 400
- Missing/invalid gateway key → HTTP 401
- More than 5 requests inside 60 seconds for one key → HTTP 429
- Repeat a category within 15 minutes: the gateway serves cached news and avoids another GNews request.

The GNews free plan currently provides up to 10 articles per request, 100 requests per day and a 12-hour delay. GNews may return HTTP 403 when the daily quota is exhausted. The app then uses synthetic fallback data. Check https://gnews.io/pricing and https://docs.gnews.io/ for current plan details.

## Architecture note
Streamlit does not call GNews directly. It calls the FastAPI gateway using a user API key. The gateway performs authentication, validation and rate limiting before the backend news service contacts GNews. GNews's API key is stored only in the backend `.env` file.

The in-memory cache is suitable for this local demonstration. A multi-instance deployment should use a shared cache such as Redis or an appropriate AWS-managed solution. SQLite and the in-memory cache are local-development choices; AWS services are a later deployment phase.


### API key generation

The Streamlit control room creates user API keys through the FastAPI `POST /api-keys` endpoint. This ensures keys are stored in the same SQLite database used by the gateway for authentication, even if Streamlit and FastAPI were launched from different working directories.

## Quick start
Run `python start.py`. It asks for your GNews key once, then starts the API on port 8001 and the dashboard. Use **API control room → Run full test** for the demo. This lets your original project continue using port 8000.
