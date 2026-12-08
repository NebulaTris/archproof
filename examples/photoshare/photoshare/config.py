"""Settings, read once from the environment."""
import os

BUCKET = os.environ.get("PHOTOSHARE_BUCKET", "photoshare-uploads")
TABLE = os.environ.get("PHOTOSHARE_TABLE", "photoshare-photos")
QUEUE_URL = os.environ.get("PHOTOSHARE_QUEUE_URL", "")
TOPIC_ARN = os.environ.get("PHOTOSHARE_TOPIC_ARN", "")
REDIS_URL = os.environ.get("PHOTOSHARE_REDIS_URL", "redis://localhost:6379/0")
THUMB_SIZES = (128, 512)
