"""Photo records in DynamoDB, with a short Redis cache in front for reads."""
import json

import boto3
import redis

from photoshare import config

table = boto3.resource("dynamodb").Table(config.TABLE)
cache = redis.Redis.from_url(config.REDIS_URL)


def add(photo_id, owner, raw_key):
    item = {"id": photo_id, "owner": owner, "raw": raw_key, "thumbs": {}, "status": "processing"}
    table.put_item(Item=item)
    return item


def get(photo_id):
    hit = cache.get(f"photo:{photo_id}")
    if hit:
        return json.loads(hit)
    item = table.get_item(Key={"id": photo_id}).get("Item")
    if item:
        cache.setex(f"photo:{photo_id}", 60, json.dumps(item, default=str))
    return item


def set_thumbs(photo_id, thumbs):
    table.update_item(
        Key={"id": photo_id},
        UpdateExpression="SET thumbs = :t, #s = :done",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":t": thumbs, ":done": "ready"},
    )
    cache.delete(f"photo:{photo_id}")
