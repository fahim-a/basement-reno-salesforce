import argparse
import base64
import collections
import io
import json
import logging
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = BASE_DIR / "dist"
PHOTOS_DIR = DIST_DIR / "raw_downloads" / "photos"
META_FILE = DIST_DIR / "photo_metadata.json"
MODEL = "qwen3-vl:4b"
OLLAMA_URL = "http://localhost:11434/api/generate"
MAX_IMAGE_DIM = 768
WORKERS = 4

PROMPT = (
    "You are analyzing a residential basement renovation photo. "
    "Return ONLY valid JSON with keys: "
    '"phase" (one of: Framing, Electrical, Plumbing, HVAC, Insulation, Drywall, Mudding, Sanding, Painting, Flooring, Finished, Other), '
    '"room" (short label like Rec Room, Bathroom, Utility Room, Stairs, Hallway, Unknown), '
    '"caption" (concise 1-sentence description of what is visible).'
)


def encode_image(path: Path, max_dim: int | None) -> str:
    """Return base64 JPEG, optionally resized in memory to max_dim."""
    if not max_dim:
        return base64.b64encode(path.read_bytes()).decode("ascii")
    with Image.open(path) as img:
        img = img.convert("RGB")
        img.thumbnail((max_dim, max_dim))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        return base64.b64encode(buf.getvalue()).decode("ascii")


def analyze_one(path: Path, max_dim: int | None) -> tuple[str, dict]:
    t0 = time.monotonic()
    b64 = encode_image(path, max_dim)
    payload = {
        "model": MODEL,
        "prompt": PROMPT,
        "images": [b64],
        "stream": False,
        "format": "json",
        "keep_alive": "10m",
        "options": {"num_ctx": 2048, "temperature": 0.1},
    }
    resp = requests.post(OLLAMA_URL, json=payload, timeout=120)
    resp.raise_for_status()
    logging.debug("%s analyzed in %.2fs (b64=%d chars)", path.name, time.monotonic() - t0, len(b64))
    return path.name, json.loads(resp.json()["response"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze basement renovation photos via Ollama.")
    parser.add_argument("--force", action="store_true", help="Re-analyze all photos")
    parser.add_argument("--no-resize", action="store_true", help="Send full-resolution images without resizing")
    parser.add_argument("--max-dim", type=int, default=MAX_IMAGE_DIM, help="Max pixel dimension when resizing")
    parser.add_argument("--no-debug", action="store_true", help="Disable writing debug log to debug.log")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO if args.no_debug else logging.DEBUG,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.NullHandler()] if args.no_debug else [logging.FileHandler(DIST_DIR / "debug.log", encoding="utf-8")],
    )
    max_dim = None if args.no_resize else args.max_dim
    logging.debug("============================================================")
    logging.debug("START analyze_photos (model=%s, workers=%d, max_dim=%s, force=%s)", MODEL, WORKERS, max_dim, args.force)
    max_dim = None if args.no_resize else args.max_dim
    logging.debug("============================================================")

    if args.force and META_FILE.exists():
        META_FILE.unlink()
    meta = {} if args.force else (json.loads(META_FILE.read_text(encoding="utf-8")) if META_FILE.exists() else {})
    photos = sorted(p for p in PHOTOS_DIR.iterdir() if p.is_file())
    pending = photos if args.force else [p for p in photos if p.name not in meta]
    print(f"Found {len(photos)} photos ({len(pending)} pending local {MODEL} analysis, {WORKERS} workers).", flush=True)
    if not pending:
        return

    started = time.monotonic()
    lock = threading.Lock()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(analyze_one, p, max_dim): p for p in pending}
        for idx, fut in enumerate(as_completed(futures), start=1):
            p = futures[fut]
            try:
                name, result = fut.result()
                with lock:
                    meta[name] = result
                    META_FILE.write_text(json.dumps(meta, indent=2), encoding="utf-8")
                print(f"[{idx}/{len(pending)}] {name} -> {result.get('phase')} | {result.get('caption')}", flush=True)
            except Exception as exc:
                print(f"[WARN] {p.name}: {exc}", flush=True)

    elapsed = time.monotonic() - started
    phases = collections.Counter(v.get("phase", "Other") for v in meta.values())
    analysis_stats = {
        "model": MODEL,
        "total_analyzed": len(meta),
        "workers": WORKERS,
        "max_image_dim": max_dim,
        "elapsed_seconds": round(elapsed, 1),
        "phases": dict(phases.most_common()),
    }
    logging.debug("============================================================")
    logging.debug("END analyze_photos: %s", json.dumps(analysis_stats))
    logging.debug("============================================================")


if __name__ == "__main__":
    main()
