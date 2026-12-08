# photoshare on AWS: a bucket for photos, a queue for thumbnail jobs, a table for records,
# a topic for "ready" events, a Redis cache, and the Lambda that turns uploads into jobs.

resource "aws_s3_bucket" "uploads" {
  bucket = "photoshare-uploads"
}

resource "aws_sqs_queue" "thumbs" {
  name                       = "photoshare-thumbs"
  visibility_timeout_seconds = 120
}

resource "aws_dynamodb_table" "photos" {
  name         = "photoshare-photos"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "id"
  attribute {
    name = "id"
    type = "S"
  }
}

resource "aws_sns_topic" "ready" {
  name = "photoshare-ready"
}

resource "aws_elasticache_cluster" "cache" {
  cluster_id      = "photoshare-cache"
  engine          = "redis"
  node_type       = "cache.t4g.micro"
  num_cache_nodes = 1
}

resource "aws_lambda_function" "on_upload" {
  function_name = "photoshare-on-upload"
  runtime       = "python3.12"
  handler       = "lambda.handler.handler"
  filename      = "build/lambda.zip"
  role          = "arn:aws:iam::123456789012:role/photoshare-lambda"
}
