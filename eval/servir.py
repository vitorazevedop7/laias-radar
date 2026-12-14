"""Serve a tela de rotular em http://127.0.0.1:8765 e grava cada rótulo em eval/rotulos.json.

    python eval/servir.py
"""
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = HERE / "rotulos.json"


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.path = "/rotular.html"
        if self.path == "/rotulos.json" and not LABELS.exists():
            return self._json({})
        return super().do_GET()

    def do_POST(self):
        if self.path != "/rotulos.json":
            return self.send_error(404)
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        data = json.loads(body)
        if not isinstance(data, dict):
            return self.send_error(400)
        LABELS.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
        return self._json({"ok": True, "rotulados": len(data)})

    def _json(self, obj):
        raw = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    print("Tela de rotular em http://127.0.0.1:8765")
    ThreadingHTTPServer(("127.0.0.1", 8765), partial(Handler, directory=str(HERE))).serve_forever()
