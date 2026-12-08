"""AWS Lambda entry point: an S3 upload event becomes a thumbnail job."""
from photoshare import jobs


def handler(event, context):
    for record in event.get("Records", []):
        key = record["s3"]["object"]["key"]
        if key.startswith("raw/"):
            jobs.enqueue(key.split("/", 1)[1])
    return {"ok": True}
