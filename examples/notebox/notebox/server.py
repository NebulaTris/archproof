import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from .config import PORT
from .models import Note
from .search import SearchIndex
from .store import NoteStore

store = NoteStore()
index = SearchIndex()
index.rebuild(store.all())


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/search":
            q = parse_qs(url.query).get("q", [""])[0]
            ids = index.query(q)
            self._send([store.get(i).__dict__ for i in ids])
        else:
            self._send({"error": "not found"}, 404)

    def do_POST(self):
        if self.path == "/api/notes":
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            note = store.save(Note(data["title"], data["body"], data.get("tags", [])))
            index.add(note)
            self._send(note.__dict__, 201)

    def _send(self, body, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())


def serve():
    HTTPServer(("", PORT), Handler).serve_forever()
