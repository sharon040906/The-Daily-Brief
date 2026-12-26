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

  ## Project Screenshots

### 1. Dashboard
The front page displays live news headlines, category filters, and request statistics.

![Dashboard](Dashboard.png)

### 2. API Control Room
Generate a unique API key and submit requests to the gateway for validation.

![API Control Room](API%20Control%20Room.png)

### 3. Valid API Key and Input
A valid API key and supported category are accepted, returning a successful 200 OK response.

![Valid API and Input](Valid%20API%20and%20Input.png)

### 4. Missing API Key
Requests without an API key are rejected with a 401 Unauthorized response.

![No API Key](No%20API%20Key.png)

### 5. Invalid JSON Input
An invalid request body is rejected with a 400 Bad Request response.

![Invalid JSON](Invalid%20JSON.png)

### 6. Rate Limiting
Requests exceeding the permitted limit receive a 429 Too Many Requests response.

![Rate Limit](Rate%20Limit.png)

### 7. Activity Log
The activity log records request outcomes, users, and timestamps, with CSV export support.

![Activity Log](Activity%20Log.png)

### 8. Analytics
The analytics page summarizes request activity and response outcomes across users.

![Analytics](Analytics.png)


## AWS Infrastructure

### Amazon EC2
Hosts the Streamlit dashboard.

![EC2](AWS%20EC2%20instance.png)

### AWS Lambda
Runs the FastAPI gateway and processes incoming requests.

![Lambda](Lambda.png)

### Amazon DynamoDB
Stores API key records, request counters, and activity logs.

![DynamoDB](Dynamo%20db.png)

### AWS IAM
Controls service permissions using IAM roles and policies.

![IAM](IAM.png)

### Amazon CloudWatch
Provides monitoring and server-side logs for the gateway.

![CloudWatch](Cloudwatch.png)
  Demo Video: https://drive.google.com/file/d/18bh3Uhd3LMA4q9JwU2NotkgQIDpt5mcZ/view?usp=drive_link
- Anyone can request a key; key creation is rate limited by IP.

## Security
Never commit `.env`, `.pem` files or API keys.
