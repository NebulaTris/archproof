"""Photo bytes live in S3: originals under raw/, thumbnails under thumbs/."""
import boto3

from photoshare import config

s3 = boto3.client("s3")


def put_original(photo_id, data, content_type):
    key = f"raw/{photo_id}"
    s3.put_object(Bucket=config.BUCKET, Key=key, Body=data, ContentType=content_type)
    return key


def get_original(photo_id):
    obj = s3.get_object(Bucket=config.BUCKET, Key=f"raw/{photo_id}")
    return obj["Body"].read()


def put_thumb(photo_id, size, data):
    key = f"thumbs/{size}/{photo_id}.jpg"
    s3.put_object(Bucket=config.BUCKET, Key=key, Body=data, ContentType="image/jpeg")
    return key


def url_for(key):
    return s3.generate_presigned_url("get_object", Params={"Bucket": config.BUCKET, "Key": key}, ExpiresIn=3600)
