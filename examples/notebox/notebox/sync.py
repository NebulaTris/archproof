import json
import urllib.request

from .config import SYNC_URL


class Syncer:
    """Pushes changed notes to a sync server, if one is set."""

    def __init__(self, store, url=SYNC_URL):
        self.store = store
        self.url = url
        self.last = 0.0

    def push(self):
        if not self.url:
            return 0
        changed = self.store.changed_since(self.last)
        payload = json.dumps([n.__dict__ for n in changed]).encode()
        req = urllib.request.Request(self.url, data=payload, method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10)
        self.last = max([n.updated for n in changed], default=self.last)
        return len(changed)
