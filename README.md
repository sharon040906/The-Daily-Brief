# The Daily Brief

A Basic API Request Limiting and Input Validation Gateway on AWS, with a live news application as its use case.

## Problem
Public endpoints can be overwhelmed by excessive requests or disrupted by malformed input. This gateway checks each news request before serving it.

## Features
- Per-user API keys, stored as hashes
- JSON and category validation
- 5 requests per user in each fixed 60-second window
- Allowed and blocked requests logged to CloudWatch and DynamoDB
- Dashboard with activity log, CSV export and analytics

## Architecture
```mermaid
flowchart LR
  U[User] --> D[Streamlit dashboard on EC2]
  D --> L[Lambda Function URL: FastAPI]
  C[API client] --> L
  L --> DB[(DynamoDB)]
  L --> G[GNews API]
  L --> W[CloudWatch]
  D -->|read only| DB
```

| Service | Use |
|---|---|
| EC2 | Hosts the dashboard |
| Lambda | Runs the gateway |
| DynamoDB | Keys, counters and logs |
| IAM | Least-privilege roles |
| CloudWatch | Request logs |

## API
| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/api-keys` | Create a key: `{"username": "demo"}` |
| POST | `/news` | Fetch news; needs the `X-API-Key` header |

```bash
curl -X POST "$FUNCTION_URL/news" \
  -H "X-API-Key: YOUR_KEY" -H "Content-Type: application/json" \
  -d '{"category": "Technology"}'
```

Categories: All, Technology, Business, Science, Sports, World.

| Status | Meaning |
|---|---|
| 200 | Success |
| 400 | Invalid input |
| 401 | Missing or invalid key |
| 429 | Limit exceeded |

## Deployment (ap-south-1)
1. **DynamoDB:** create table `daily-brief` with partition key `pk` (String), sort key `sk` (String), and TTL attribute `expires_at`.
2. **IAM:** give the Lambda role basic execution plus `GetItem`, `PutItem`, `UpdateItem` on the table. Give the EC2 role `Query` only.
3. **Lambda:** Python 3.13, x86_64, handler `main.handler`, timeout 15 s. Set `TABLE_NAME` and `GNEWS_API_KEY`, then create a Function URL.

Build the Lambda package:
```bash
pip install -t build --platform manylinux2014_x86_64 --python-version 3.13 --only-binary=:all: fastapi mangum python-dotenv requests
cp main.py database.py news_service.py news_data.py build/
cd build && zip -r ../lambda.zip .
```

4. **EC2:** on Ubuntu 24.04, open port 8501, restrict SSH to your IP, then run:
```bash
sudo apt update && sudo apt install -y python3-venv
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export AWS_DEFAULT_REGION=ap-south-1
export GATEWAY_URL=https://YOUR-FUNCTION-URL/news
streamlit run dashboard.py --server.address 0.0.0.0
```

## Limitations
- The dashboard uses HTTP and has no sign-in.

  ## Screenshots

### 1. Dashboard — Initial View
### Dashboard — News Feed
The dashboard displays live headlines after a valid API key is generated, with category filters and a refresh option.
![Dashboard showing news headlines](screenshots/01-dashboard.png)

### 2. API Control Room — Generate Key
A user enters a username to generate a user-specific API key for the gateway.
![API key generation](screenshots/02-generate-key.png)

### 3. Valid Request — 200 OK
A request with a valid API key and supported category returns news data successfully.
![Successful request](screenshots/03-valid-request.png)

### 4. Missing API Key — 401 Unauthorized
A request without an API key is rejected as unauthorized.
![Missing API key](screenshots/04-missing-key.png)

### 5. Invalid JSON Body — 400 Bad Request
A request with malformed JSON is rejected because the body cannot be parsed.
![Invalid JSON](screenshots/05-invalid-json.png)

### 6. Rate Limit Exceeded — 429 Too Many Requests
The gateway rejects a request after the user exceeds five requests within a 60-second window.
![Rate limit response](screenshots/06-rate-limit.png)

### 7. Activity Log
The activity log displays recent requests and registered users, with CSV export options for both tables.
![Activity log](screenshots/07-activity-log.png)

### 8. Analytics
The user-wise table and bar graph summarize successful, invalid, unauthorized and rate-limited requests.
![User activity analytics](screenshots/08-analytics.png)


  Demo Video: https://drive.google.com/file/d/18bh3Uhd3LMA4q9JwU2NotkgQIDpt5mcZ/view?usp=drive_link
- Anyone can request a key; key creation is rate limited by IP.

## Security
Never commit `.env`, `.pem` files or API keys.
