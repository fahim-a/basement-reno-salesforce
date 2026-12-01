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
DEFAULTS = {
    "OLLAMA_MODEL": "gemma3:27b",
    "OLLAMA_URL": "http://localhost:11434/api/generate",
    "ANALYZE_WORKERS": "2",
    "MAX_IMAGE_DIM": "1024",
    "OLLAMA_TEMPERATURE": "0.1",
}
KEYS = ("OLLAMA_MODEL", "OLLAMA_URL", "ANALYZE_WORKERS", "MAX_IMAGE_DIM", "OLLAMA_TEMPERATURE", "SF_LOGIN_URL", "SF_USERNAME", "SF_PASSWORD")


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
        if self.path == "/api/progress":
            pf = BASE_DIR / "dist" / "progress.json"
            data = json.loads(pf.read_text(encoding="utf-8")) if pf.exists() else {"stage": "idle", "done": 0, "total": 0}
            return self._json(200, data)
        if self.path == "/api/logs":
            lf = BASE_DIR / "dist" / "debug.log"
            lines = lf.read_text(encoding="utf-8", errors="replace").splitlines()[-150:] if lf.exists() else []
            return self._json(200, {"lines": lines})
        if self.path == "/api/readme":
            rf = BASE_DIR / "README.md"
            return self._json(200, {"markdown": rf.read_text(encoding="utf-8") if rf.exists() else ""})
        if self.path.startswith("/docs/images/"):
            img = BASE_DIR / self.path.lstrip("/")
            if img.is_file():
                self.send_response(200)
                self.send_header("Content-Type", "image/png" if img.suffix == ".png" else "image/jpeg")
                self.end_headers()
                self.wfile.write(img.read_bytes())
                return
        if self.path == "/api/settings":
            from datetime import datetime, timezone
            vals = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}
            res = {k: vals.get(k) or os.getenv(k) or DEFAULTS.get(k, "") for k in KEYS}
            sync_f = BASE_DIR / "dist" / "raw_downloads" / "account_summary.json"
            ana_f = BASE_DIR / "dist" / "photo_metadata.json"
            res["_last_synced"] = datetime.fromtimestamp(sync_f.stat().st_mtime, tz=timezone.utc).isoformat() if sync_f.exists() else None
            res["_last_analyzed"] = datetime.fromtimestamp(ana_f.stat().st_mtime, tz=timezone.utc).isoformat() if ana_f.exists() else None
            return self._json(200, res)
        if self.path == "/api/ollama" or self.path.startswith("/api/ollama?"):
            import urllib.request, urllib.parse
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            vals = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}
            url = (qs.get("url", [""])[0] or "").strip() or vals.get("OLLAMA_URL") or os.getenv("OLLAMA_URL") or DEFAULTS["OLLAMA_URL"]
            base = url.rsplit("/api/", 1)[0]
            try:
                with urllib.request.urlopen(f"{base}/api/tags", timeout=2) as r:
                    data = json.loads(r.read().decode("utf-8"))
                    models = [m.get("name", "") for m in data.get("models", [])]
                    return self._json(200, {"ok": r.status == 200, "models": models})
            except Exception:
                return self._json(200, {"ok": False, "models": []})
        super().do_GET()

    def do_POST(self) -> None:
        if self.path == "/api/progress":
            pf = BASE_DIR / "dist" / "progress.json"
            data = json.loads(pf.read_text(encoding="utf-8")) if pf.exists() else {"stage": "idle", "done": 0, "total": 0}
            return self._json(200, data)
        if self.path == "/api/logs":
            lf = BASE_DIR / "dist" / "debug.log"
            lines = lf.read_text(encoding="utf-8", errors="replace").splitlines()[-150:] if lf.exists() else []
            return self._json(200, {"lines": lines})
        if self.path == "/api/readme":
            rf = BASE_DIR / "README.md"
            return self._json(200, {"markdown": rf.read_text(encoding="utf-8") if rf.exists() else ""})
        if self.path.startswith("/docs/images/"):
            img = BASE_DIR / self.path.lstrip("/")
            if img.is_file():
                self.send_response(200)
                self.send_header("Content-Type", "image/png" if img.suffix == ".png" else "image/jpeg")
                self.end_headers()
                self.wfile.write(img.read_bytes())
                return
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
            global sync_proc
            n = int(self.headers.get("Content-Length", "0") or 0)
            body = json.loads(self.rfile.read(n).decode("utf-8")) if n > 0 else {}
            mode = body.get("mode", "all")
            if mode not in ("all", "sync", "analyze"):
                mode = "all"
            detail = "Checking Ollama model..." if mode == "analyze" else "Logging into Salesforce..."
            pf = BASE_DIR / "dist" / "progress.json"
            pf.parent.mkdir(parents=True, exist_ok=True)
            pf.write_text(json.dumps({"stage": "analyze" if mode == "analyze" else "sync", "done": 0, "total": 0, "detail": detail}), encoding="utf-8")
            cmd = [sys.executable, str(BASE_DIR / "src" / "run.py"), "--mode", mode]
            if body.get("reset"):
                cmd.append("--reset")
            if body.get("force"):
                cmd.append("--force")
            sync_proc = subprocess.Popen(cmd)
            return self._json(202, {"started": True, "mode": mode})
        if self.path == "/api/sync/cancel":
            cancelled = False
            if sync_proc is not None and sync_proc.poll() is None:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(sync_proc.pid)], capture_output=True)
                else:
                    sync_proc.terminate()
                cancelled = True
            pf = BASE_DIR / "dist" / "progress.json"
            pf.parent.mkdir(parents=True, exist_ok=True)
            pf.write_text(json.dumps({"stage": "idle", "done": 0, "total": 0, "detail": "Cancelled"}), encoding="utf-8")
            return self._json(200, {"ok": True, "cancelled": cancelled})
        if self.path == "/api/reset":
            import shutil
            n = int(self.headers.get("Content-Length", "0") or 0)
            body = json.loads(self.rfile.read(n).decode("utf-8")) if n > 0 else {}
            keep_user = body.get("keep_user_data", True)
            dist = BASE_DIR / "dist"
            if (dist / "raw_downloads").exists():
                shutil.rmtree(dist / "raw_downloads")
            for f in ("seen_posts.json", "last_analysis.json", "photo_metadata.json"):
                if (dist / f).exists():
                    (dist / f).unlink()
            if not keep_user and (dist / "user_data").exists():
                shutil.rmtree(dist / "user_data")
            tl = dist / "timeline"
            if (tl / "data.js").exists():
                (tl / "data.js").unlink()
            if tl.exists():
                for d in tl.iterdir():
                    if d.is_dir() and len(d.name) == 10 and d.name[4] == "-" and d.name[7] == "-":
                        shutil.rmtree(d)
            if keep_user and (dist / "user_data" / "posts.json").exists():
                subprocess.run([sys.executable, str(BASE_DIR / "src" / "build_timeline.py")], check=False)
            (dist / "progress.json").write_text(json.dumps({"stage": "idle", "done": 0, "total": 0, "detail": "Cleared"}), encoding="utf-8")
            return self._json(200, {"ok": True})
        if self.path == "/api/posts":
            import base64, re, time
            n = int(self.headers.get("Content-Length", "0") or 0)
            body = json.loads(self.rfile.read(n).decode("utf-8")) if n > 0 else {}
            udir = BASE_DIR / "dist" / "user_data"
            pdir = udir / "photos"
            pdir.mkdir(parents=True, exist_ok=True)
            posts_file = udir / "posts.json"
            posts = json.loads(posts_file.read_text(encoding="utf-8")) if posts_file.exists() else []
            meta_file = BASE_DIR / "dist" / "photo_metadata.json"
            meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
            saved_photos = []
            for idx, ph in enumerate(body.get("photos") or []):
                raw_b64 = ph.get("dataUrl", "").split(",", 1)[-1]
                if not raw_b64:
                    continue
                safe = re.sub(r"[^A-Za-z0-9._-]", "_", ph.get("name") or f"photo_{idx}.jpg")
                fname = f"user_{int(time.time())}_{idx}_{safe}"
                (pdir / fname).write_bytes(base64.b64decode(raw_b64))
                cap = (ph.get("caption") or "").strip()
                saved_photos.append({"name": fname, "caption": cap})
                if cap:
                    meta[fname] = {"phase": "User Upload", "room": "", "caption": cap}
            if meta:
                meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")
            posts.append({
                "id": f"user_{int(time.time() * 1000)}",
                "author": (body.get("author") or "Homeowner").strip(),
                "date": (body.get("date") or "").strip(),
                "time": (body.get("time") or "").strip(),
                "body": (body.get("body") or "").strip(),
                "photos": saved_photos,
            })
            posts_file.write_text(json.dumps(posts, indent=2), encoding="utf-8")
            subprocess.run([sys.executable, str(BASE_DIR / "src" / "build_timeline.py")], check=True)
            return self._json(201, {"ok": True})
        self._json(404, {"error": "Not found"})


sync_proc = None

if __name__ == "__main__":
    TIMELINE_DIR.mkdir(parents=True, exist_ok=True)
    ThreadingHTTPServer(("0.0.0.0", 8090), Handler).serve_forever()
