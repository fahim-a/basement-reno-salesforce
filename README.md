# Basement Renovation Salesforce Portal Archive

**[Live Static Demo](https://fahim-a.github.io/basement-reno-salesforce/)** *(sample data)* · **[Documentation Wiki](https://github.com/fahim-a/basement-reno-salesforce/wiki)**

A local-first archival and visualization pipeline for a contractor's Salesforce Experience Cloud portal. Because customer/client portal accounts are not afforded Salesforce REST/Chatter API access (`/services/data/` returns `401 INVALID_SESSION_ID` / `403 API_DISABLED_FOR_ORG`), `src/sync_portal.py` automates a headless Chromium session via Playwright to extract Chatter posts, progress photos, and financial tables directly from the rendered portal UI.

> [!WARNING]
> **Disclaimer:** This scraper is highly dependent on the target Salesforce Experience Cloud DOM structure, CSS selectors, and page layout not changing. It is known to work with the Salesforce portal template/schema used by **[Ottawa General Contractors (OGC LTD)](https://www.ottawageneralcontractors.com/)**. Portal upgrades or theme changes may require updating the selectors in `src/sync_portal.py`. *(Last verified against the live portal on `2026-11-29` — Salesforce API `v68.0`, Playwright `1.65.2`.)*

## Why This Exists
Contractor portals are temporary — once a renovation wraps up, portal access often expires, taking hundreds of progress photos, Chatter updates, and financial summaries with it. This project:
1. **Archives** all Chatter messages, full-resolution progress photos (with original timestamps), and structured financial tables (`Summary`, `Payments`, `Change Orders`) locally into `dist/`.
2. **Enriches** every photo using a local vision-language model (`qwen3-vl:4b` via Ollama) to tag the construction phase (`Framing`, `Insulation`, `Electrical`, `Plumbing`, `Drywall`, `Mudding`, etc.), room, and a concise caption.
3. **Builds** a 100% standalone, offline-ready `dist/timeline/index.html` with search, date-range filtering, a Time-Lapse slideshow, and a full-page **Account Summary** view with **Summary**, **Payments**, and **Change Orders** tabs.

## Project Structure
- `src/run.py` — Single entrypoint that runs `sync_portal.py` → `analyze_photos.py` → `build_timeline.py`.
- `src/sync_portal.py` — Logs into Salesforce via Playwright, extracts `account_summary.json` from DOM tables, batch-downloads new Chatter posts and photos (`8` workers) into `dist/raw_downloads/`, and tracks seen post/photo IDs in `dist/seen_posts.json`.
- `src/analyze_photos.py` — Optionally resizes photos in memory (`768px` max) and analyzes them in parallel (`4` workers) via local Ollama, caching results in `dist/photo_metadata.json` and logging run metrics to `dist/debug.log`.
- `src/build_timeline.py` — Generates `dist/timeline/data.js` and date-sorted photo folders in `dist/timeline/YYYY-MM-DD/`.
- `frontend/` — Vite + React + Tailwind CSS v4 UI that builds into `dist/timeline/` (`index.html` + `assets/`, loading `data.js` so it works both via `http://localhost:8090` and standalone `file://`).
- `src/server.py` — Lightweight HTTP server on port `8090` serving `dist/timeline/` with live `.env` Settings (`GET/POST /api/settings`) and background sync trigger (`POST /api/sync`).
- `dist/` — Git-ignored runtime output directory (`raw_downloads/`, `timeline/`, `photo_metadata.json`, `seen_posts.json`, `debug.log`).

## Operation Modes

| Mode | How to Run | Capabilities |
| :--- | :--- | :--- |
| **Docker / Unraid** *(recommended)* | `docker compose up -d` | Full UI on `:8090`, bundled Ollama, 6-hour auto-sync, live Settings/Sync/Cancel, Debug Log, Help, Export PDF |
| **Local Server** | `python src/server.py` | Same full UI on `http://localhost:8090` using local Python + local/remote Ollama |
| **Standalone (`file://`)** | Open `dist/timeline/index.html` | Read-only offline archive (timeline, photos, filters, Before/After, Export PDF; no live `/api/*` Settings/Sync) |

## Usage Scenarios

### 1. Incremental Sync (Daily / Weekly)
Fetches only new Chatter posts and photos not yet in `dist/seen_posts.json`, analyzes only new photos, and rebuilds the timeline:
```powershell
python src/run.py
```
To serve locally with the live **Settings** dialog (instead of opening `dist/timeline/index.html` via `file://`):
```powershell
python src/server.py   # http://localhost:8090
```

### 2. Full Clean Rebuild
Wipes `dist/raw_downloads/`, `dist/seen_posts.json`, and `dist/photo_metadata.json`, then re-downloads, re-analyzes, and rebuilds from scratch:
```powershell
python src/run.py --reset --force
```

### 3. Re-Analyze All Photos Only
Clears `dist/photo_metadata.json` and re-analyzes every photo in `dist/raw_downloads/photos/`:
```powershell
python src/analyze_photos.py --force
python src/build_timeline.py
# If editing the React UI in frontend/:
cd frontend && npm install && npm run build
```

### 4. Docker / Unraid Deployment (6-Hour Auto-Sync + LAN Hosting)
`Dockerfile` and `docker-compose.yml` run the full stack (`basement-reno` + `ollama`, auto-pulling `qwen3-vl:2b` on startup), serve `dist/timeline/` on port `8090`, and run `python src/run.py` every 6 hours:
```bash
docker compose up -d
```
Then open `http://<SERVER-IP>:8090` on your LAN.

## Options & Configuration

### CLI Flags (`src/run.py` & individual scripts)
- `--reset` (`run.py`, `sync_portal.py`) — Wipes `dist/raw_downloads/` and `dist/seen_posts.json` for a full fresh download (preserves `dist/photo_metadata.json`).
- `--force` (`run.py`, `analyze_photos.py`) — Clears `dist/photo_metadata.json` and re-analyzes all photos from scratch.
- `--no-resize` (`run.py`, `analyze_photos.py`) — Sends full-resolution images to Ollama instead of resizing.
- `--max-dim 1024` (`run.py`, `analyze_photos.py`) — Overrides the default `768px` max resize dimension.
- `--no-debug` (`run.py`, `sync_portal.py`, `analyze_photos.py`) — Disables writing to `dist/debug.log` (shared debug log is on by default).

### Environment (`.env` / Docker `environment`)
- **Standalone:** Copy `.env.example` to `.env` and fill in `SF_LOGIN_URL`, `SF_USERNAME`, and `SF_PASSWORD`.
- **Docker / Unraid:** Set `SF_LOGIN_URL`, `SF_USERNAME`, and `SF_PASSWORD` in your Compose `.env` or Unraid environment variables (passed via `environment:` in `docker-compose.yml`).

### Vision Analyzer (`src/analyze_photos.py`)
- `MODEL` / `OLLAMA_MODEL` (default `"gemma3:27b"`, or `"qwen3-vl:2b"` in `docker-compose.yml`) — Ollama vision model name.
  - **Standalone:** Set `OLLAMA_MODEL` before running (e.g., `$env:OLLAMA_MODEL="qwen3-vl:8b"; python src/run.py`).
  - **Docker:** Update `OLLAMA_MODEL` and the `ollama pull` / `healthcheck` model name in `docker-compose.yml`, then run `docker compose up -d`.
- `OLLAMA_URL` (default `"http://localhost:11434/api/generate"`, or `"http://ollama:11434/api/generate"` in Docker) — Ollama endpoint.
- `ANALYZE_WORKERS` (default `2`), `MAX_IMAGE_DIM` (default `1024`), `OLLAMA_TEMPERATURE` (default `0.1`) — Concurrency, image resize dimension, and sampling temperature for Ollama analysis (also configurable in Settings).
- `MAX_IMAGE_DIM` (default `1024`) — Max pixel dimension for in-memory JPEG resizing before inference.
- `WORKERS` (default `4`) — Concurrent `ThreadPoolExecutor` worker count.

## Screenshots

### Timeline Overview (AI Phase Badges & Captions)
![Timeline Overview](docs/images/timeline_overview.png)

### Account Summary (Full-Page View with Summary, Payments & Change Orders Tabs)
![Account Summary](docs/images/account_summary.png)

### Time-Lapse Slideshow
![Time-Lapse Slideshow](docs/images/time_lapse.png)

### Settings Dialog (Available via `src/server.py` / Docker)
![Settings Dialog](docs/images/settings_dialog.png)
- **Ollama Status & Model Picker:** Live `Online` / `Offline` pill (`/api/ollama`), color-coded vision model dropdown (`▸` green active, `●` blue installed, `○` red not installed with size/VRAM tooltips; auto-pulls missing models on analyze), plus **Workers**, **Max Dim**, and **Temp** tuning inputs.
  - **Pre-defined models:** `qwen3-vl:2b`, `qwen3-vl:4b`, `minicpm-v`, `qwen3-vl:8b`, `llama3.2-vision:11b`, `gemma3:12b`, `mistral-small3.1:24b`, `gemma3:27b`, `qwen3-vl:32b`.
  - **Dynamic models:** Any other models currently installed on the configured Ollama server are also listed automatically (and refreshed whenever **Ollama URL** changes).
- **Split-Button Sync & Cancel:** Run **Refresh All**, **Sync Portal Only**, **Analyze Photos Only**, or **Reset & Re-run All** (defaults to **Save & Reset & Refresh** when settings are modified; disabled until portal credentials are set), with **Cancel** (`/api/sync/cancel`) and automatic page reload on completion.
- **Refresh History, Debug Log, Help & PDF Export:** Browser `localStorage` history of the last 20 runs (`h/m/s` duration, token counts, expandable step logs), live-refreshing `dist/debug.log` viewer (`/api/logs`), live **Help** modal (`README.md`), and client-side **Export PDF** (`jspdf`).

### Custom User Posts & Photo Uploads (`Add Post`)
![Add Post](docs/images/add_post.png)
- Click **Add Post** in the header (`POST /api/posts`) to add your own comments/updates and upload single or batch photos with custom Author, Date, and Time.
- Stored in `dist/user_data/` with unique `user_`-prefixed IDs and filenames, merged into the timeline alongside portal posts.
- Photos without a manual description are automatically captioned by Ollama on the next **Analyze** run.
- **Reset Data** prompts whether to keep or delete `dist/user_data/` (`keep_user_data`).
