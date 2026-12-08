"""Thumbnail jobs travel through SQS; finished photos are announced on SNS."""
import json

import boto3

from photoshare import config

sqs = boto3.client("sqs")
sns = boto3.client("sns")


def enqueue(photo_id):
    sqs.send_message(QueueUrl=config.QUEUE_URL, MessageBody=json.dumps({"photo": photo_id}))


def receive(wait=20):
    resp = sqs.receive_message(QueueUrl=config.QUEUE_URL, MaxNumberOfMessages=5, WaitTimeSeconds=wait)
    for msg in resp.get("Messages", []):
        yield json.loads(msg["Body"])["photo"], msg["ReceiptHandle"]


def done(receipt):
    sqs.delete_message(QueueUrl=config.QUEUE_URL, ReceiptHandle=receipt)


def announce(photo_id):
    sns.publish(TopicArn=config.TOPIC_ARN, Message=json.dumps({"photo": photo_id, "status": "ready"}))
