import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from PIL import Image

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import analyze_photos
import build_timeline
import sync_portal


class TestTimestampParsing(unittest.TestCase):
    def test_resolve_relative_dates(self):
        self.assertRegex(sync_portal.resolve_relative_date("Today at 10:04 AM"), r"^\d{4}-\d{2}-\d{2}_10-04$")
        self.assertRegex(sync_portal.resolve_relative_date("Yesterday at 3:45 PM"), r"^\d{4}-\d{2}-\d{2}_15-45$")
        self.assertRegex(sync_portal.resolve_relative_date("Two days ago at 11:06 AM"), r"^\d{4}-\d{2}-\d{2}_11-06$")

    def test_absolute_and_unknown_dates(self):
        self.assertEqual(sync_portal.resolve_relative_date("November 27, 2026 at 11:14 AM"), "2026-11-27_11-14")
        self.assertEqual(sync_portal.resolve_relative_date("not a date"), "not a date")


class TestBuildTimeline(unittest.TestCase):
    def test_builds_data_js_and_preserves_vite_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            raw = dist / "raw_downloads"
            msgs = raw / "messages"
            photos = raw / "photos"
            tl = dist / "timeline"
            user_dir = dist / "user_data"
            user_photos = user_dir / "photos"
            for d in (msgs, photos, tl / "assets", user_photos):
                d.mkdir(parents=True, exist_ok=True)

            # Existing Vite build artifacts that must NOT be deleted
            (tl / "index.html").write_text("<html>ok</html>", encoding="utf-8")
            (tl / "assets" / "app.js").write_text("console.log(1);", encoding="utf-8")

            # Portal message & photo
            (msgs / "2026-11-30_10-00_Supervisor_001.txt").write_text(
                "Author: Supervisor\nDate: 2026-11-30_10-00\n\nPrime complete.", encoding="utf-8"
            )
            img = Image.new("RGB", (20, 20), color=(100, 150, 200))
            img.save(photos / "2026-11-30_10-00_Supervisor_IMG_1.jpg")
            (dist / "photo_metadata.json").write_text(
                json.dumps({"2026-11-30_10-00_Supervisor_IMG_1.jpg": {"phase": "Paint", "room": "Rec", "caption": "Primed"}}),
                encoding="utf-8",
            )

            # User post & photo
            img.save(user_photos / "user_1_0_test.jpg")
            (user_dir / "posts.json").write_text(
                json.dumps([{
                    "id": "user_1",
                    "author": "Homeowner",
                    "date": "2026-11-30",
                    "time": "14:00",
                    "body": "Looks great!",
                    "photos": [{"name": "user_1_0_test.jpg", "caption": "My angle"}],
                }]),
                encoding="utf-8",
            )

            import runpy
            (Path(tmp) / "src").mkdir()
            bt_copy = Path(tmp) / "src" / "build_timeline.py"
            bt_copy.write_text((SRC_DIR / "build_timeline.py").read_text(encoding="utf-8"), encoding="utf-8")
            runpy.run_path(str(bt_copy), run_name="__main__")

            self.assertTrue((tl / "index.html").exists())
            self.assertTrue((tl / "assets" / "app.js").exists())
            data_js = (tl / "data.js").read_text(encoding="utf-8")
            payload = json.loads(data_js.split("window.TIMELINE_DATA = ", 1)[1].rstrip(";\n"))
            self.assertGreaterEqual(payload["total_days"], 1)
            self.assertEqual(payload["total_messages"], 2)
            self.assertEqual(payload["total_photos"], 2)
            self.assertTrue((tl / "2026-11-30" / "photos" / "user_1_0_test.jpg").exists())


class TestAnalyzePhotos(unittest.TestCase):
    def test_skips_gracefully_when_ollama_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            photos = dist / "raw_downloads" / "photos"
            photos.mkdir(parents=True)
            Image.new("RGB", (10, 10)).save(photos / "2026-11-30_10-00_A_1.jpg")

            with patch.object(analyze_photos, "DIST_DIR", dist), \
                 patch.object(analyze_photos, "PHOTOS_DIR", photos), \
                 patch.object(analyze_photos, "META_FILE", dist / "photo_metadata.json"), \
                 patch.object(analyze_photos.requests, "get", side_effect=ConnectionError("offline")), \
                 patch.object(sys, "argv", ["analyze_photos.py", "--no-debug"]):
                analyze_photos.main()

            prog = json.loads((dist / "progress.json").read_text(encoding="utf-8"))
            self.assertEqual(prog["stage"], "idle")
            self.assertIn("Ollama offline", prog["detail"])

    def test_analyzes_photo_and_tracks_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            photos = dist / "raw_downloads" / "photos"
            photos.mkdir(parents=True)
            Image.new("RGB", (10, 10)).save(photos / "2026-11-30_10-00_A_1.jpg")

            tags_resp = MagicMock()
            tags_resp.json.return_value = {"models": [{"name": analyze_photos.MODEL}]}
            gen_resp = MagicMock()
            gen_resp.json.return_value = {
                "response": json.dumps({"phase": "Framing", "room": "Basement", "caption": "Studs up"}),
                "prompt_eval_count": 120,
                "eval_count": 30,
            }

            with patch.object(analyze_photos, "DIST_DIR", dist), \
                 patch.object(analyze_photos, "PHOTOS_DIR", photos), \
                 patch.object(analyze_photos, "META_FILE", dist / "photo_metadata.json"), \
                 patch.object(analyze_photos.requests, "get", return_value=tags_resp), \
                 patch.object(analyze_photos.requests, "post", return_value=gen_resp), \
                 patch.object(sys, "argv", ["analyze_photos.py", "--no-debug"]):
                analyze_photos.main()

            meta = json.loads((dist / "photo_metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["2026-11-30_10-00_A_1.jpg"]["phase"], "Framing")
            last = json.loads((dist / "last_analysis.json").read_text(encoding="utf-8"))
            self.assertEqual(last["total_tokens"], 150)

    def test_auto_pulls_missing_model_and_skips_when_no_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            photos = dist / "raw_downloads" / "photos"
            photos.mkdir(parents=True)
            # 0 pending photos -> returns early without network calls
            with patch.object(analyze_photos, "DIST_DIR", dist), \
                 patch.object(analyze_photos, "PHOTOS_DIR", photos), \
                 patch.object(analyze_photos, "META_FILE", dist / "photo_metadata.json"), \
                 patch.object(analyze_photos.requests, "get") as mock_get, \
                 patch.object(sys, "argv", ["analyze_photos.py", "--no-debug"]):
                analyze_photos.main()
            mock_get.assert_not_called()

            # 1 pending photo + missing model -> calls /api/pull then /api/generate
            Image.new("RGB", (10, 10)).save(photos / "2026-11-30_10-00_A_1.jpg")
            tags_resp = MagicMock()
            tags_resp.json.return_value = {"models": []}
            pull_resp = MagicMock()
            gen_resp = MagicMock()
            gen_resp.json.return_value = {
                "response": json.dumps({"phase": "Drywall", "room": "Hall", "caption": "Taped"}),
                "prompt_eval_count": 50,
                "eval_count": 10,
            }
            with patch.object(analyze_photos, "DIST_DIR", dist), \
                 patch.object(analyze_photos, "PHOTOS_DIR", photos), \
                 patch.object(analyze_photos, "META_FILE", dist / "photo_metadata.json"), \
                 patch.object(analyze_photos.requests, "get", return_value=tags_resp), \
                 patch.object(analyze_photos.requests, "post", side_effect=[pull_resp, gen_resp]) as mock_post, \
                 patch.object(sys, "argv", ["analyze_photos.py", "--no-debug"]):
                analyze_photos.main()
            self.assertEqual(mock_post.call_count, 2)
            self.assertIn("/api/pull", mock_post.call_args_list[0][0][0])


class TestRunPipeline(unittest.TestCase):
    def test_mode_sync_and_error_resets_progress(self):
        import run as run_mod
        with patch.object(run_mod, "run_step") as mock_step, \
             patch.object(sys, "argv", ["run.py", "--mode", "sync"]):
            run_mod.main()
        scripts = [c[0][0] for c in mock_step.call_args_list]
        self.assertEqual(scripts, ["sync_portal.py", "build_timeline.py"])

        with tempfile.TemporaryDirectory() as tmp:
            fake_src = Path(tmp) / "src"
            fake_src.mkdir()
            with patch.object(run_mod, "SRC_DIR", fake_src), \
                 patch.object(run_mod, "run_step", side_effect=RuntimeError("boom")), \
                 patch.object(sys, "argv", ["run.py", "--mode", "analyze"]):
                with self.assertRaises(RuntimeError):
                    run_mod.main()
            prog = json.loads((Path(tmp) / "dist" / "progress.json").read_text(encoding="utf-8"))
            self.assertEqual(prog["stage"], "idle")
            self.assertIn("Error: boom", prog["detail"])


if __name__ == "__main__":
    unittest.main()
