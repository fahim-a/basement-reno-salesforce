import argparse
import base64
import collections
import io
import json
import logging
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import requests
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = BASE_DIR / "dist"
PHOTOS_DIR = DIST_DIR / "raw_downloads" / "photos"
META_FILE = DIST_DIR / "photo_metadata.json"
MODEL = os.getenv("OLLAMA_MODEL", "gemma3:27b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
MAX_IMAGE_DIM = 1024
WORKERS = 2

PROMPT = (
    "You are analyzing a residential basement renovation photo. "
    "Return ONLY valid JSON with keys: "
    '"phase" (one of: Framing, Electrical, Plumbing, HVAC, Insulation, Drywall, Mudding, Sanding, Painting, Flooring, Finished, Other), '
    '"room" (short label like Rec Room, Bathroom, Utility Room, Stairs, Hallway, Unknown), '
    '"caption" (concise 1-sentence description of what is visible). '
    "Visual cues: Framing (bare studs/plates), Electrical (Romex wires/outlet boxes/panel), "
    "Plumbing (PEX/ABS/copper pipes), HVAC (metal/flex ducts/furnace), "
    "Insulation (fiberglass batts/spray foam/poly vapor barrier), Drywall (hung sheets/screws), "
    "Mudding/Sanding (taping knife/mud pan/joint compound/sanding pole), "
    "Painting (paint roller/tray/painter's tape/primer), Flooring (OSB/DriCore/LVP/tile/floor paper), "
    "Finished (trim/doors/fixtures/outlet covers)."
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


def load_chatter_by_date() -> dict[str, str]:
    msg_dir = DIST_DIR / "raw_downloads" / "messages"
    by_date: dict[str, list[str]] = {}
    if not msg_dir.exists():
        return {}
    for f in sorted(msg_dir.glob("*.txt")):
        txt = f.read_text(encoding="utf-8", errors="ignore")
        date_str = f.name[:10] if len(f.name) >= 10 and f.name[4] == "-" else ""
        body = txt.split("\n\n", 1)[1].strip() if "\n\n" in txt else txt.strip()
        if date_str and body:
            by_date.setdefault(date_str, []).append(body[:200])
    return {d: " | ".join(v) for d, v in by_date.items()}


def build_prompt(path: Path, chatter: dict[str, str]) -> str:
    day = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d")
    note = chatter.get(day, "")
    if not note:
        prior = [d for d in sorted(chatter.keys(), reverse=True) if d <= day]
        if prior:
            note = f"(from {prior[0]}) {chatter[prior[0]]}"
    ctx = f"\nPhoto date: {day}." + (f" Recent contractor update: {note}" if note else "")
    return PROMPT + ctx


def analyze_one(path: Path, max_dim: int | None, chatter: dict[str, str]) -> tuple[str, dict]:
    t0 = time.monotonic()
    b64 = encode_image(path, max_dim)
    payload = {
        "model": MODEL,
        "prompt": build_prompt(path, chatter),
        "images": [b64],
        "stream": False,
        "format": "json",
        "keep_alive": "10m",
        "options": {"num_ctx": 4096, "temperature": float(os.getenv("OLLAMA_TEMPERATURE", "0.1"))},
    }
    resp = requests.post(OLLAMA_URL, json=payload, timeout=120)
    resp.raise_for_status()
    data = resp.json()
    pt, et = data.get("prompt_eval_count", 0), data.get("eval_count", 0)
    logging.debug("%s analyzed in %.2fs (b64=%d chars, tokens=%d+%d)", path.name, time.monotonic() - t0, len(b64), pt, et)
    return path.name, json.loads(data["response"]), pt, et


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
    user_photos_dir = DIST_DIR / "user_data" / "photos"
    photos = sorted(
        [p for p in PHOTOS_DIR.iterdir() if p.is_file()]
        + ([p for p in user_photos_dir.iterdir() if p.is_file()] if user_photos_dir.exists() else [])
    )
    pending = photos if args.force else [p for p in photos if p.name not in meta]
    print(f"Found {len(photos)} photos ({len(pending)} pending local {MODEL} analysis, {WORKERS} workers).", flush=True)
    if not pending:
        return

    base_url = OLLAMA_URL.rsplit("/api/", 1)[0]
    try:
        tags = requests.get(f"{base_url}/api/tags", timeout=5).json().get("models", [])
    except Exception as e:
        print(f"Ollama is offline/unreachable at {base_url} ({e}); skipping photo analysis.", flush=True)
        (DIST_DIR / "progress.json").write_text(json.dumps({"stage": "idle", "done": 0, "total": 0, "detail": "Skipped analysis (Ollama offline)"}), encoding="utf-8")
        return
    try:
        if not any(m.get("name") == MODEL or m.get("name", "").startswith(f"{MODEL}:") for m in tags):
            print(f"Pulling Ollama model {MODEL}...", flush=True)
            (DIST_DIR / "progress.json").write_text(json.dumps({"stage": "analyze", "done": 0, "total": 0, "detail": f"Pulling Ollama model {MODEL}..."}), encoding="utf-8")
            requests.post(f"{base_url}/api/pull", json={"name": MODEL, "stream": False}, timeout=1800).raise_for_status()
    except Exception as e:
        print(f"Warning: could not pull Ollama model {MODEL}: {e}", flush=True)

    chatter = load_chatter_by_date()
    logging.getLogger("PIL").setLevel(logging.WARNING)
    started = time.monotonic()
    lock = threading.Lock()
    prompt_tokens = 0
    eval_tokens = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(analyze_one, p, max_dim, chatter): p for p in pending}
        for idx, fut in enumerate(as_completed(futures), start=1):
            p = futures[fut]
            try:
                name, result, pt, et = fut.result()
                with lock:
                    meta[name] = result
                    prompt_tokens += pt
                    eval_tokens += et
                    META_FILE.write_text(json.dumps(meta, indent=2), encoding="utf-8")
                    tok_s = (prompt_tokens + eval_tokens) / max(0.1, time.monotonic() - started)
                    (DIST_DIR / "progress.json").write_text(json.dumps({"stage": "analyze", "done": idx, "total": len(pending), "detail": "Analyzing photos", "rate": f"{tok_s:.1f} tok/s"}), encoding="utf-8")
                print(f"[{idx}/{len(pending)}] {name} -> {result.get('phase')} | {result.get('caption')}", flush=True)
            except Exception as exc:
                print(f"[WARN] {p.name}: {exc}", flush=True)

    elapsed = time.monotonic() - started
    total_tokens = prompt_tokens + eval_tokens
    (DIST_DIR / "progress.json").write_text(json.dumps({"stage": "idle", "done": len(pending), "total": len(pending)}), encoding="utf-8")
    (DIST_DIR / "last_analysis.json").write_text(json.dumps({"model": MODEL, "analyzed": len(meta), "pending": len(pending), "elapsed_s": round(elapsed, 1), "prompt_tokens": prompt_tokens, "eval_tokens": eval_tokens, "total_tokens": total_tokens}), encoding="utf-8")
    phases = collections.Counter(v.get("phase", "Other") for v in meta.values())
    analysis_stats = {
        "model": MODEL,
        "total_analyzed": len(meta),
        "workers": WORKERS,
        "max_image_dim": max_dim,
        "elapsed_seconds": round(elapsed, 1),
        "prompt_tokens": prompt_tokens,
        "eval_tokens": eval_tokens,
        "total_tokens": total_tokens,
        "phases": dict(phases.most_common()),
    }
    logging.debug("============================================================")
    logging.debug("END analyze_photos: %s", json.dumps(analysis_stats))
    logging.debug("============================================================")


if __name__ == "__main__":
    main()
