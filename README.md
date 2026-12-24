# The Daily Brief — API Rate Limiting & Input Validation Gateway

The Daily Brief is a cloud-hosted news dashboard demonstrating a protected API gateway using FastAPI, Streamlit, Amazon DynamoDB and Amazon EC2.

FastAPI authenticates users with individual API keys, validates incoming requests, enforces per-user rolling request limits and logs activity in DynamoDB. It fetches news from GNews on the server side, while synthetic sample news remains available as a fallback.

The application was deployed using the AWS Management Console, with an Ubuntu EC2 instance configured through SSH from a local terminal.

## Features

- Individual API keys for users, with SHA-256 hashing for stored keys
- JSON request validation and HTTP 400, 401 and 429 responses
- 5 requests per user in a rolling 60-second window by default
- GNews Top Headlines integration for Technology, Business, Science, Sports, World and All
- 15-minute in-memory news cache by default
- Synthetic sample news when the GNews key is missing or the upstream API is unavailable
- Request logging and user activity storage in Amazon DynamoDB
- Streamlit dashboard with Front Page, API Control Room and Analytics sections
- Analytics for request activity, response status and user-wise usage
- GNews API key kept on the backend and never sent to the browser

## 1. AWS deployment architecture

| Component | Purpose |
|---|---|
| Amazon EC2 | Hosts the FastAPI backend and Streamlit dashboard on Ubuntu |
| Amazon DynamoDB | Stores API key records and request activity |
| FastAPI | Handles authentication, validation, rate limiting and news requests |
| Streamlit | Provides the news dashboard, API Control Room and analytics interface |
| GNews API | Supplies real news headlines |
| SSH | Allows deployment and maintenance of the EC2 instance from a local terminal |

### Request flow

1. The user opens the Streamlit dashboard hosted on EC2.
2. The user generates or selects a gateway API key in the API Control Room.
3. The dashboard sends a news request to FastAPI.
4. FastAPI validates the request, authenticates the user and checks the rate limit.
5. The backend serves cached news or fetches fresh headlines from GNews.
6. Request activity is recorded in DynamoDB.
7. The Analytics section displays information from the recorded request logs.

## 2. AWS infrastructure setup

### Amazon DynamoDB

Create the required DynamoDB tables through the AWS Management Console to store API key records and request logs.

The application must be configured to use the corresponding table names and AWS Region.

### Amazon EC2

1. Launch an EC2 instance using an Ubuntu AMI.
2. Configure the instance and its security group to allow the required application traffic and SSH access.
3. Connect to the instance from the local terminal using SSH and the instance's private key.
4. Transfer the project files to the instance.
5. Install the Python dependencies and configure the application environment.
6. Start the FastAPI backend and Streamlit dashboard on the instance.

The application needs permission to access the configured DynamoDB tables. AWS credentials and the GNews API key must not be exposed in the frontend or committed to the repository.

## 3. Configure GNews

1. Create and verify an account at https://gnews.io/.
2. Copy the API key from the GNews dashboard.
3. Configure the key in the backend environment on the EC2 instance.

Example environment variable:

```env
GNEWS_API_KEY=your_actual_key_here
```

Do not commit or share the `.env` file.

## 4. Access the deployed application

Open the public address of the EC2 instance in a browser using the configured dashboard port.

```text
http://<EC2-PUBLIC-IP>:8501
```

The FastAPI health check and interactive API documentation are available through the configured backend port, if external access is enabled:

```text
http://<EC2-PUBLIC-IP>:8001/health
http://<EC2-PUBLIC-IP>:8001/docs
```

The dashboard communicates with the FastAPI gateway on the instance. The browser does not need direct access to DynamoDB or GNews.

## 5. Load the real news feed

1. Open **API Control Room**.
2. Enter a username and click **Generate API key**.
3. The generated key is automatically selected for the front-page feed in that browser session.
4. Open **Front page** and choose a news category.
5. The dashboard sends the request to FastAPI.
6. FastAPI checks the user's key and request limit before obtaining cached or fresh news from GNews.

An existing gateway API key can also be selected in the API Control Room.

## 6. Analytics dashboard

The Analytics section provides visibility into gateway activity using request logs stored in DynamoDB.

It includes:

- Request summary showing the number of sampled requests, successful requests and blocked requests
- Success rate based on HTTP 200 responses
- Response breakdown for HTTP 200, 400, 401 and 429
- Hourly request activity
- User-wise request counts
- An expandable table of underlying request logs

The analytics view uses up to the latest 100 logged requests. The displayed metrics therefore represent the sampled logs rather than necessarily the entire lifetime of the application.

## 7. Test the gateway

Use the API Control Room or the FastAPI interactive documentation to test the gateway.

| Test | Expected result |
|---|---|
| Valid API key and category `{"category": "Technology"}` | HTTP 200 |
| Invalid request body `{"category": 123}` | HTTP 400 |
| Missing or invalid gateway key | HTTP 401 |
| More than 5 requests for one key within 60 seconds | HTTP 429 |
| Repeat a category within the cache duration | Cached news returned without another GNews request |

Request activity can be inspected through the dashboard and the corresponding DynamoDB records.

## 8. Updating the deployed application

To update the dashboard without recreating the EC2 instance or DynamoDB tables:

1. Edit the required section of `dashboard.py` in VS Code.
2. Save and test the changes locally if possible.
3. Connect to the existing EC2 instance using SSH.
4. Back up the deployed `dashboard.py`.
5. Transfer the updated file to the application directory on EC2.
6. Check whether Streamlit reloads the file automatically. Restart the dashboard process if required.
7. Refresh the deployed dashboard and verify the changes.

Saving a file on the local laptop alone does not update the running EC2 application.

## 9. Architecture notes

Streamlit does not call GNews directly. It communicates with the FastAPI gateway using a user API key. The gateway performs authentication, validation and rate limiting before the backend news service contacts GNews.

DynamoDB replaces the SQLite-based storage used in the original local prototype. The in-memory news cache remains suitable for the current single-instance demonstration. A multi-instance deployment would require a shared caching and rate-limiting strategy.

The GNews API key remains on the backend and is not sent to the browser.
