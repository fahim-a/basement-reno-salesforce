import base64
import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from PIL import Image

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import server


class TestServerE2E(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        (self.base / "dist" / "timeline").mkdir(parents=True)
        (self.base / "dist" / "raw_downloads").mkdir(parents=True)
        (self.base / "README.md").write_text("# Test Readme", encoding="utf-8")
        (self.base / "src").mkdir()
        # Copy real build_timeline.py? Instead, point subprocess to real src/build_timeline.py?
        # Server uses BASE_DIR / "src" / "build_timeline.py", so we symlink/copy it or test with real build_timeline.py:
        (self.base / "src" / "build_timeline.py").write_text(
            (SRC_DIR / "build_timeline.py").read_text(encoding="utf-8"), encoding="utf-8"
        )

        self.patches = [
            patch.object(server, "BASE_DIR", self.base),
            patch.object(server, "TIMELINE_DIR", self.base / "dist" / "timeline"),
            patch.object(server, "ENV_FILE", self.base / ".env"),
        ]
        for p in self.patches:
            p.start()

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def _req(self, path, method="GET", body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if data else {}
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode("utf-8"))

    def test_settings_readme_progress_and_ollama_offline(self):
        st, readme = self._req("/api/readme")
        self.assertEqual(st, 200)
        self.assertEqual(readme["markdown"], "# Test Readme")

        st, _ = self._req("/api/settings", method="POST", body={"OLLAMA_MODEL": "qwen3-vl:8b"})
        self.assertEqual(st, 200)
        st, cfg = self._req("/api/settings")
        self.assertEqual(cfg["OLLAMA_MODEL"], "qwen3-vl:8b")

        st, ol = self._req("/api/ollama?url=http://127.0.0.1:59999/api/generate")
        self.assertEqual(st, 200)
        self.assertFalse(ol["ok"])
        self.assertEqual(ol["models"], [])

        # Progress, logs tailing (last 150 lines), and cancel
        st, prog = self._req("/api/progress")
        self.assertEqual(prog["stage"], "idle")
        (self.base / "dist" / "debug.log").write_text("\n".join(f"line {i}" for i in range(200)), encoding="utf-8")
        st, logs = self._req("/api/logs")
        self.assertEqual(len(logs["lines"]), 150)
        self.assertEqual(logs["lines"][-1], "line 199")
        st, can = self._req("/api/sync/cancel", method="POST", body={})
        self.assertTrue(can["ok"])
        st, prog = self._req("/api/progress")
        self.assertEqual(prog["detail"], "Cancelled")

    def test_add_post_and_reset_keep_vs_delete_user_data(self):
        buf = io.BytesIO()
        Image.new("RGB", (16, 16), color=(255, 0, 0)).save(buf, format="PNG")
        b64 = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

        st, res = self._req("/api/posts", method="POST", body={
            "author": "Homeowner",
            "date": "2026-12-01",
            "time": "14:50",
            "body": "E2E test post",
            "photos": [{"name": "e2e.png", "dataUrl": b64, "caption": "Red square"}],
        })
        self.assertEqual(st, 201)
        self.assertTrue(res["ok"])
        self.assertTrue((self.base / "dist" / "user_data" / "posts.json").exists())
        self.assertTrue((self.base / "dist" / "timeline" / "data.js").exists())

        # Reset keeping user data
        st, _ = self._req("/api/reset", method="POST", body={"keep_user_data": True})
        self.assertEqual(st, 200)
        self.assertTrue((self.base / "dist" / "user_data" / "posts.json").exists())
        self.assertTrue((self.base / "dist" / "timeline" / "data.js").exists())

        # Reset deleting user data
        st, _ = self._req("/api/reset", method="POST", body={"keep_user_data": False})
        self.assertEqual(st, 200)
        self.assertFalse((self.base / "dist" / "user_data").exists())


if __name__ == "__main__":
    unittest.main()
