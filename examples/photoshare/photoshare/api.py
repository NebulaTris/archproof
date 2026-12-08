"""The HTTP API: upload a photo, then poll it until its thumbnails are ready."""
import json
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from photoshare import catalog, jobs, storage


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/photos":
            return self._send(404, {"error": "not found"})
        size = int(self.headers.get("Content-Length", 0))
        photo_id = uuid.uuid4().hex
        raw = storage.put_original(photo_id, self.rfile.read(size), self.headers.get("Content-Type", "image/jpeg"))
        catalog.add(photo_id, self.headers.get("X-User", "anonymous"), raw)
        jobs.enqueue(photo_id)
        self._send(202, {"id": photo_id, "status": "processing"})

    def do_GET(self):
        if not self.path.startswith("/photos/"):
            return self._send(404, {"error": "not found"})
        item = catalog.get(self.path.rsplit("/", 1)[-1])
        if not item:
            return self._send(404, {"error": "no such photo"})
        item["urls"] = {size: storage.url_for(key) for size, key in item.get("thumbs", {}).items()}
        self._send(200, item)

    def _send(self, code, body):
        data = json.dumps(body, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)


def serve(port=8080):
    ThreadingHTTPServer(("", port), Handler).serve_forever()
