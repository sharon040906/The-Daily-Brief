import os

import pandas as pd
import requests
import streamlit as st

import database
from datetime import datetime, timezone

from news_data import generate_news

CATEGORIES = ["All", "Technology", "Business", "Science", "Sports", "World"]

st.set_page_config(page_title="The Daily Brief", page_icon="📰", layout="wide")
database.init_db()

DEFAULT_GATEWAY_URL = os.getenv("GATEWAY_URL", "http://127.0.0.1:8001/news")
st.session_state.setdefault("gateway_url", DEFAULT_GATEWAY_URL)

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Abril+Fatface&family=Old+Standard+TT:ital,wght@0,400;0,700;1,400&display=swap');
.stApp{background:radial-gradient(ellipse at center,#F3EAD3 0%,#E6D6B3 100%);color:#2B2118}
.block-container{max-width:100%;padding:2.5rem 3rem 2rem}
h1,h2,h3,h4,p,li,label,span,div{font-family:'Old Standard TT',Georgia,serif}
.mast{text-align:center;border-top:5px solid #2B2118;border-bottom:5px double #2B2118;padding:14px 0 10px}
.mast h1{font-family:'Abril Fatface',serif;font-weight:400;letter-spacing:2px;text-transform:uppercase;font-size:clamp(34px,8vw,76px);margin:0;padding:0;line-height:1.1;color:#2B2118}
.mast p{font-style:italic;margin:4px 0 0;color:#5A3A22}
.edition{display:flex;justify-content:space-between;border-bottom:2px solid #2B2118;padding:5px 2px;font-size:13px;font-variant:small-caps;letter-spacing:1px}
.ticker{border-bottom:1px solid #2B2118;padding:8px 0;margin-bottom:12px}
.ticker b{background:#8B3A1E;color:#F3EAD3;padding:2px 10px;margin-right:8px;letter-spacing:1px}
.story{border-top:2px solid #2B2118;padding:10px 0 18px}
.story h3{font-family:'Abril Fatface',serif;font-weight:400;font-size:22px;line-height:1.25;margin:4px 0;padding:0}
.lead h3{font-size:clamp(28px,5vw,46px)}
.lead p::first-letter{float:left;font-family:'Abril Fatface',serif;font-size:3.2em;line-height:.85;padding:4px 8px 0 0;color:#8B3A1E}
.meta{color:#5A3A22;font-size:13px;font-style:italic}
.kicker{color:#8B3A1E;font-weight:700;font-size:14px;letter-spacing:2px;text-transform:uppercase}
div[data-testid="stMetric"]{border:1px solid #2B2118;padding:8px 12px;background:rgba(255,250,235,.55)}
button[kind="secondary"],button[kind="secondaryFormSubmit"]{border:1px solid #2B2118;background:#F3EAD3;color:#2B2118;border-radius:2px}
button[kind="secondary"]:hover,button[kind="secondaryFormSubmit"]:hover{background:#8B3A1E;color:#F3EAD3;border-color:#8B3A1E}
.story h3,.story p,.lead h3{color:#2B2118 !important}
.story .kicker{color:#8B3A1E !important}
.story .meta{color:#5A3A22 !important}
div[data-testid="stDialog"]{align-items:center !important;justify-content:center !important}
div[data-testid="stDialog"] div[role="dialog"]{margin:auto !important;max-width:380px;background:#F3EAD3;border:2px solid #2B2118;color:#2B2118}
div[data-testid="stDialog"] div[role="dialog"] *{color:#2B2118}
div[data-testid="stDialog"] button[aria-label="Close"] svg{color:#2B2118;fill:#2B2118}
</style>""", unsafe_allow_html=True)

st.markdown(
    '<div class="mast"><h1>The Daily Brief</h1><p>A protected news feed, with every request checked at the gate</p></div>'
    f'<div class="edition"><span>Vol. XII</span><span>{datetime.now().strftime("%A, %d %B %Y")}</span><span>Price: Two Cents</span></div>'
    '<div class="ticker"><b>LIVE</b>Keys verified, input validated, 5 requests per user each minute</div>',
    unsafe_allow_html=True)

counters = st.empty()  # filled at the end, so it includes the latest request


def time_ago(iso):
    if not iso:
        return "Publication time unavailable"
    try:
        published = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        minutes = max(0, int((datetime.now(timezone.utc) - published).total_seconds() // 60))
        return f"{minutes} min ago" if minutes < 60 else f"{minutes // 60} h ago"
    except (TypeError, ValueError):
        return str(iso)


def fetch_feed(category, api_key):
    """Call our gateway; the gateway, not Streamlit, calls GNews."""
    api_url = st.session_state.get("gateway_url", DEFAULT_GATEWAY_URL)
    response = requests.post(
        api_url,
        json={"category": category},
        headers={"X-API-Key": api_key},
        timeout=15,
    )
    try:
        payload = response.json()
    except ValueError:
        payload = {"error": "The API returned a non-JSON response."}
    if response.status_code != 200:
        raise RuntimeError(f"HTTP {response.status_code}: {payload.get('error', 'Request failed')}")
    return payload


def story(item, lead=False):
    import html
    title = html.escape(str(item.get("title", "Untitled article")))
    description = html.escape(str(item.get("description", "")))
    source = html.escape(str(item.get("source", "Unknown source")))
    category = html.escape(str(item.get("category", "News")))
    published = html.escape(time_ago(item.get("published_at")))
    article_url = item.get("url")
    link = ""
    if isinstance(article_url, str) and article_url.startswith(("https://", "http://")):
        safe_url = html.escape(article_url, quote=True)
        link = f'<p><a href="{safe_url}" target="_blank" rel="noopener noreferrer">Read full article ↗</a></p>'
    st.markdown(
        f'<div class="story {"lead" if lead else ""}"><div class="kicker">{category}</div>'
        f'<h3>{title}</h3><p>{description}</p>'
        f'<div class="meta">{source} | {published}</div>{link}</div>',
        unsafe_allow_html=True,
    )


@st.dialog("Status")
def show_result(code, payload):
    if code == 200:
        used = payload.get("rate_limit", {}).get("requests_used_in_current_window")
        st.success(f"HTTP {code}")
        st.write("Request accepted." + (f" {used} of 5 requests used." if used else ""))
    elif code == 429:
        st.warning(f"HTTP {code}")
        st.write("Rate limit hit. Please wait before sending more requests.")
    else:
        st.error(f"HTTP {code}")
        st.write(payload.get("error", "Request rejected."))


def run_gateway_test():
    """New key -> news call -> bad inputs -> missing/wrong key -> rate limit."""
    news_url = st.session_state.get("gateway_url", DEFAULT_GATEWAY_URL)
    user = "demo-" + datetime.now().strftime("%H%M%S%f")
    r = requests.post(news_url.rsplit("/", 1)[0] + "/api-keys", json={"username": user}, timeout=10)
    r.raise_for_status()
    key = r.json()["api_key"]
    rows = [{"Check": "Generate API key", "Expected": 200, "Got": r.status_code, "Reply": f"Key created for {user}"}]

    def send(label, expected, body='{"category": "Technology"}', api_key=key):
        res = requests.post(news_url, data=body, timeout=15,
                            headers={"X-API-Key": api_key, "Content-Type": "application/json"})
        data = res.json()
        reply = data.get("error") or f"News from {data.get('data_source')}"
        rows.append({"Check": label, "Expected": expected, "Got": res.status_code, "Reply": reply})
        return res.status_code

    send("Fetch news", 200)
    send("Wrong type: category = 123", 400, '{"category": 123}')
    send("Broken JSON", 400, '{"category": ')
    send("Missing API key", 401, api_key="")
    send("Wrong API key", 401, api_key="news_wrong")
    # The 3 requests above that used the valid key count toward the limit
    send("Valid request (4th)", 200)
    send("Valid request (5th)", 200)
    send("6th request: over the limit", 429)
    return rows


front, desk, log, analytics = st.tabs(["Front page", "API control room", "Activity log", "Analytics"])

with front:
    category = st.radio("Section", CATEGORIES, horizontal=True, label_visibility="collapsed")
    api_key_for_feed = st.session_state.get("dashboard_api_key", "") or st.session_state.get("new_api_key", "")
    refresh = st.button("Refresh headlines")
    if not api_key_for_feed:
        st.info("To load protected headlines, open API Control Room, generate an API key, then return here.")
    else:
        feed_cache = st.session_state.setdefault("feeds", {})
        cache_key = category
        if refresh or cache_key not in feed_cache:
            try:
                feed_cache[cache_key] = fetch_feed(category, api_key_for_feed)
            except (requests.RequestException, RuntimeError) as exc:
                st.error(f"Could not load headlines: {exc}")
        result = feed_cache.get(cache_key)
        if result:
            source_label = result.get("data_source", "unknown").replace("_", " ").title()
            if result.get("notice"):
                st.warning(result["notice"])
            st.caption(f"News source: {source_label}" + (" · Cached response" if result.get("cached") else ""))
            articles = result.get("articles", [])
            if articles:
                import html
                for item in articles[:3]:
                    st.markdown(f'<div class="ticker"><b>BREAKING</b>{html.escape(str(item.get("title", "")))}</div>',
                                unsafe_allow_html=True)
                first, *rest = articles
                story(first, lead=True)
                columns = st.columns(3)
                for i, item in enumerate(rest):
                    with columns[i % 3]:
                        story(item)
            else:
                st.info("No articles were returned for this section. Try refreshing later.")

with desk:
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Get an API key")
        with st.form("create_key_form"):
            username = st.text_input("User name", placeholder="e.g. User 1")
            create = st.form_submit_button("Generate API key")
        if create:
            if not username.strip():
                st.error("Enter a user name first.")
            else:
                # Always create the key through FastAPI, so it is stored in
                # the exact database used by the gateway to authenticate it.
                gateway_base = st.session_state.get("gateway_url", DEFAULT_GATEWAY_URL)
                key_url = gateway_base.rsplit("/", 1)[0] + "/api-keys"
                try:
                    key_response = requests.post(key_url, json={"username": username.strip()}, timeout=10)
                    key_payload = key_response.json()
                    if key_response.status_code != 200:
                        st.error(key_payload.get("error", "Could not generate an API key."))
                    else:
                        raw_key = key_payload["api_key"]
                        st.session_state["new_api_key"] = raw_key
                        st.session_state["dashboard_api_key"] = raw_key
                        st.session_state["feeds"] = {}
                        st.rerun()
                except (requests.RequestException, ValueError, KeyError) as exc:
                    st.error(f"Could not generate an API key. Make sure FastAPI is running. {exc}")
        if st.session_state.get("new_api_key"):
            st.code(st.session_state["new_api_key"])
            st.success("This key is also active for the front-page news feed in this browser session.")
            st.warning("Copy this key somewhere safe. It is shown only in this session.")
        st.divider()
        st.subheader("Front-page API key")
        st.text_input("Use an existing API key", type="password", key="dashboard_api_key_input", on_change=lambda: st.session_state.update(dashboard_api_key=st.session_state.dashboard_api_key_input))
        if st.session_state.get("dashboard_api_key"):
            st.caption("A key is configured for this browser session.")
    with right:
        st.subheader("Send a test request")
        with st.form("api_test_form"):
            api_url = st.text_input("API URL", key="gateway_url")
            api_key = st.text_input("API key", type="password")
            body = st.text_area("Request body (JSON)", '{"category": "Technology"}')
            send = st.form_submit_button("Send request")
        st.caption('To test a 400 error, send {"category": 123} or broken JSON.')
        if send:
            try:
                response = requests.post(
                    api_url, data=body.encode("utf-8"), timeout=10,
                    headers={"X-API-Key": api_key, "Content-Type": "application/json"})
                show_result(response.status_code, response.json())
            except (requests.RequestException, ValueError) as exc:
                st.error(f"Could not get a reply. Check that the API is running. {exc}")
    st.divider()
    st.subheader("Full gateway test")
    st.caption("One click: creates a key, fetches news, then checks invalid input, bad keys and the rate limit.")
    if st.button("Run full test"):
        try:
            st.session_state["test_rows"] = run_gateway_test()
        except (requests.RequestException, ValueError, KeyError) as exc:
            st.error(f"Test could not run. Make sure FastAPI is running. {exc}")
    if st.session_state.get("test_rows"):
        rows = st.session_state["test_rows"]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        st.write(f"{sum(r['Expected'] == r['Got'] for r in rows)} of {len(rows)} checks passed.")

with log:
    for title, rows, empty in [
        ("Recent requests", database.get_logs(100), "No requests yet. Send one from the control room."),
        ("API users", database.list_api_keys(), "No users yet. Generate a key in the control room."),
    ]:
        st.subheader(title)
        if rows:
            st.dataframe(pd.DataFrame([dict(r) for r in rows]), use_container_width=True, hide_index=True)
        else:
            st.info(empty)

with analytics:
    st.subheader("User-wise activity")
    activity = [dict(r) for r in database.get_user_activity()]
    if activity:
        table = pd.DataFrame(activity)
        st.dataframe(table, use_container_width=True, hide_index=True)
        st.bar_chart(table.set_index("user")[["successful", "invalid", "unauthorized", "rate_limited"]],
                     color=["#2B2118", "#B5832F", "#5A3A22", "#8B3A1E"])
    else:
        st.info("No requests yet.")

stats = database.get_stats()
with counters.container():
    for col, (label, key) in zip(st.columns(6), [
            ("Total requests", "total"), ("Successful", "successful"), ("Invalid", "invalid"),
            ("Unauthorized", "unauthorized"),
            ("Rate limited", "limited"), ("Active users", "users")]):
        col.metric(label, stats[key])
