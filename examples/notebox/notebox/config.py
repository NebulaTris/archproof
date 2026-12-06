import os

DB_PATH = os.environ.get("NOTEBOX_DB", "notes.db")
SYNC_URL = os.environ.get("NOTEBOX_SYNC_URL", "")
PORT = int(os.environ.get("NOTEBOX_PORT", "8080"))
