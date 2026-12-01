"""Single entrypoint to run sync_portal -> analyze_photos -> build_timeline."""
import argparse
import subprocess
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent


def run_step(script: str, args: list[str]) -> None:
    cmd = [sys.executable, str(SRC_DIR / script), *args]
    print(f"\n=== Running {script} {' '.join(args)} ===", flush=True)
    subprocess.run(cmd, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full basement renovation archive pipeline.")
    parser.add_argument("--reset", action="store_true", help="Reset raw_downloads and seen_posts.json")
    parser.add_argument("--force", action="store_true", help="Clear photo_metadata.json and re-analyze all photos")
    parser.add_argument("--no-resize", action="store_true", help="Send full-resolution images to Ollama")
    parser.add_argument("--max-dim", type=int, default=None, help="Max pixel dimension when resizing")
    parser.add_argument("--no-debug", action="store_true", help="Disable writing to dist/debug.log")
    parser.add_argument("--mode", choices=["all", "sync", "analyze"], default="all", help="Which pipeline stages to run")
    args = parser.parse_args()

    sync_args = (["--reset"] if args.reset else []) + (["--no-debug"] if args.no_debug else [])
    analyze_args = (
        (["--force"] if args.force else [])
        + (["--no-resize"] if args.no_resize else [])
        + (["--max-dim", str(args.max_dim)] if args.max_dim else [])
        + (["--no-debug"] if args.no_debug else [])
    )

    try:
        if args.mode in ("all", "sync"):
            run_step("sync_portal.py", sync_args)
        if args.mode in ("all", "analyze"):
            run_step("analyze_photos.py", analyze_args)
        run_step("build_timeline.py", [])
    except Exception as exc:
        import json
        pf = SRC_DIR.parent / "dist" / "progress.json"
        pf.parent.mkdir(parents=True, exist_ok=True)
        pf.write_text(json.dumps({"stage": "idle", "done": 0, "total": 0, "detail": f"Error: {exc}"}), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
