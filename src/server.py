"""Lightweight HTTP server for dist/timeline/ with live .env settings & sync API."""
import json
import os
import subprocess
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent.parent
TIMELINE_DIR = BASE_DIR / "dist" / "timeline"
ENV_FILE = BASE_DIR / ".env"
KEYS = ("OLLAMA_MODEL", "SF_LOGIN_URL", "SF_USERNAME", "SF_PASSWORD")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(TIMELINE_DIR), **kwargs)

    def _json(self, code: int, data: dict) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if self.path == "/api/settings":
            vals = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}
            return self._json(200, {k: vals.get(k) or os.getenv(k, "") for k in KEYS})
        super().do_GET()

    def do_POST(self) -> None:
        if self.path == "/api/settings":
            length = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(length) or b"{}")
            vals = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}
            for k in KEYS:
                if k in data and data[k] != "":
                    vals[k] = str(data[k])
                    os.environ[k] = str(data[k])
            ENV_FILE.write_text("\n".join(f"{k}={v}" for k, v in vals.items() if v is not None) + "\n", encoding="utf-8")
            return self._json(200, {"ok": True})
        if self.path == "/api/sync":
            subprocess.Popen([sys.executable, str(BASE_DIR / "src" / "run.py")])
            return self._json(202, {"started": True})
        self._json(404, {"error": "Not found"})


if __name__ == "__main__":
    TIMELINE_DIR.mkdir(parents=True, exist_ok=True)
    ThreadingHTTPServer(("0.0.0.0", 8090), Handler).serve_forever()
