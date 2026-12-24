"""DynamoDB storage. One table with partition key 'pk' and sort key 'sk' (both strings)."""
import os
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

TABLE_NAME = os.getenv("TABLE_NAME", "daily-brief")


def table():
    return boto3.resource("dynamodb").Table(TABLE_NAME)


def init_db():
    """The table is created once in the AWS console."""


def now_text():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def add_api_key(username, key_hash):
    table().put_item(Item={"pk": "KEY", "sk": key_hash, "username": username,
                           "created_at": now_text(), "active": 1})


def get_user_by_hash(key_hash):
    item = table().get_item(Key={"pk": "KEY", "sk": key_hash}).get("Item")
    return item if item and item.get("active") else None


def take_slot(client, limit, window_seconds):
    """Fixed window counter. Returns the number used, or None if over the limit."""
    window = int(time.time()) // window_seconds
    try:
        result = table().update_item(
            Key={"pk": f"RATE#{client}", "sk": str(window)},
            UpdateExpression="ADD hits :one SET expires_at = :exp",
            ConditionExpression="attribute_not_exists(hits) OR hits < :limit",
            ExpressionAttributeValues={":one": 1, ":limit": limit,
                                       ":exp": (window + 2) * window_seconds},
            ReturnValues="UPDATED_NEW",
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return None
        raise
    return int(result["Attributes"]["hits"])


def log_request(username, endpoint, status_code, message):
    created = now_text()
    item = {"pk": "LOG", "sk": f"{created}#{uuid.uuid4().hex}", "endpoint": endpoint,
            "status_code": status_code, "message": message, "created_at": created,
            "expires_at": int(time.time()) + 7 * 86400}
    if username:
        item["username"] = username
    table().put_item(Item=item)


def _query(pk, limit=None, newest_first=False):
    args = {"KeyConditionExpression": Key("pk").eq(pk), "ScanIndexForward": not newest_first}
    if limit:
        args["Limit"] = limit
    items = []
    while True:
        page = table().query(**args)
        items += page["Items"]
        if "LastEvaluatedKey" not in page or (limit and len(items) >= limit):
            return items[:limit] if limit else items
        args["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def list_api_keys():
    keys = sorted(_query("KEY"), key=lambda k: k["created_at"], reverse=True)
    return [{"username": k["username"], "created_at": k["created_at"],
             "active": int(k["active"])} for k in keys]


def get_logs(limit=100):
    return [{"username": r.get("username"), "endpoint": r["endpoint"],
             "status_code": int(r["status_code"]), "message": r["message"],
             "created_at": r["created_at"]} for r in _query("LOG", limit, True)]


COLUMNS = {200: "successful", 400: "invalid", 401: "unauthorized", 429: "rate_limited"}


def get_stats():
    codes = [int(r["status_code"]) for r in _query("LOG")]
    return {"total": len(codes), "successful": codes.count(200), "invalid": codes.count(400),
            "unauthorized": codes.count(401), "limited": codes.count(429),
            "users": sum(1 for k in _query("KEY") if k["active"])}


def get_user_activity():
    users = defaultdict(lambda: dict.fromkeys(["total", *COLUMNS.values()], 0))
    for r in _query("LOG"):
        row = users[r.get("username") or "Unknown (no valid key)"]
        row["total"] += 1
        column = COLUMNS.get(int(r["status_code"]))
        if column:
            row[column] += 1
    return sorted(({"user": u, **c} for u, c in users.items()), key=lambda r: -r["total"])
