# Archiving My Basement Renovation: Scraping Salesforce & Analyzing 400+ Photos Locally with Ollama + RTX 5090

When you're in the middle of a basement renovation, your contractor's portal becomes the single source of truth—daily site visit notes, progress photos, payment schedules, and change orders. In my case, that portal runs on **Salesforce Experience Cloud**.

The catch? Customer portal accounts don't get Salesforce REST or Chatter API access (`/services/data/` returns `401 INVALID_SESSION_ID` / `403 API_DISABLED_FOR_ORG`). Once the project wraps up—or if you simply want to search across months of updates, back up full-resolution photos, or export a PDF—you're stuck clicking through a slow web feed.

So I built **[basement-reno-salesforce](https://github.com/fahim-a/basement-reno-salesforce)** ([Live Static Demo](https://fahim-a.github.io/basement-reno-salesforce/))—a local-first archival pipeline and React timeline that pulls everything out of the portal and runs **local vision-language AI** over every photo.

![Timeline Overview](images/blog_timeline.png)

## Why Build This?

1. **Data Ownership:** Full-resolution progress photos (`400+` images, `~670 MB`), Chatter updates, and financial tables belong in a local, searchable archive—not trapped behind a temporary contractor login.
2. **Searchability & Context:** Raw contractor photos are named things like `IMG_8598.jpeg`. Without captions or phase tags, finding *"that photo of the bathroom rough-in before drywall went up"* means scrolling through hundreds of thumbnails.
3. **Zero Cloud AI Cost:** Instead of uploading hundreds of photos of my home to a paid cloud API, everything runs locally on my own hardware.

## The Tech Stack

- **Playwright + `requests.Session` (Python):** Headless Chromium handles the Salesforce Experience Cloud login, navigates the `My Group` feed, and extracts Account Summary / Payments / Change Orders directly from the DOM. Instead of downloading 400+ images sequentially through Playwright, `sync_portal.py` copies Chromium's authenticated session cookies into a `requests.Session` and batch-downloads full-resolution photos across an 8-worker `ThreadPoolExecutor`, deduplicating by Salesforce post ID (`seen_posts.json`) and tracking live `Mbps`/`Kbps` throughput in `dist/progress.json`.
- **Vite + React + Tailwind CSS v4 (`frontend/`):** A fast, dark-mode timeline with search, author/date/type filters, a Before/After comparison slider, Time-Lapse playback, client-side **Export PDF** (`jspdf` with aspect-ratio-preserving 220px canvas thumbnails), and **Add Post** (`dist/user_data/` with `user_`-prefixed IDs).
- **Dual-Mode Architecture (Server + Standalone `file://`):** `build_timeline.py` writes `dist/timeline/data.js` (`window.TIMELINE_DATA = ...`) instead of relying on `fetch('/data.json')`, so `dist/timeline/index.html` works both via `src/server.py` (`ThreadingHTTPServer` on port `8090` with `/api/*` endpoints) **and** offline over `file://` without CORS issues.
- **Docker / Unraid + CI/CD:** Multi-stage `Dockerfile` (`node:22-slim` builds `frontend/`, `mcr.microsoft.com/playwright/python:v1.50.0-noble` runs the backend) + `docker-compose.yml` bundling Ollama, alongside GitHub Actions workflows for the GitHub Pages static demo and `ghcr.io` container releases on `v*` tags.
- **Automated Testing:** Unit tests (`tests/test_unit.py`) and end-to-end `ThreadingHTTPServer` integration tests (`tests/test_e2e.py`), including a local sanitized Salesforce HTML fixture server that exercises `sync_portal.py` end-to-end with headless Playwright.

### System Architecture

```mermaid
flowchart LR
    SF["Salesforce Experience Cloud\n(My Group / Chatter)"] -->|"Playwright + requests\n(8 workers)"| Sync["src/sync_portal.py"]
    Sync -->|"messages/ + photos/\naccount_summary.json"| Dist["dist/"]
    Dist -->|"Pending photos +\nChatter context"| Analyze["src/analyze_photos.py"]
    Analyze <-->|"POST /api/generate\n(format: json)"| Ollama["Ollama\n(gemma3:27b / RTX 5090)"]
    Analyze -->|"photo_metadata.json\nlast_analysis.json"| Dist
    User["User Posts & Uploads\n(dist/user_data/)"] --> Build["src/build_timeline.py"]
    Dist --> Build
    Build -->|"data.js +\nYYYY-MM-DD/photos/"| UI["Vite + React + Tailwind\n(dist/timeline/)"]
    Server["src/server.py (:8090)"] -->|"/api/* + static"| UI
```

### Sync & Analysis Sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as React UI (:8090)
    participant API as src/server.py
    participant Run as src/run.py
    participant SF as Salesforce Portal
    participant OL as Ollama (RTX 5090)

    User->>UI: Click Sync Portal / Analyze
    UI->>API: POST /api/sync
    API->>Run: Spawn background pipeline
    loop Every 1.5s
        UI->>API: GET /api/progress
        API-->>UI: stage, done/total, elapsed, Mbps or tok/s
    end
    Run->>SF: Playwright login & scrape My Group
    SF-->>Run: Chatter posts + batch-downloaded photos
    Run->>OL: GET /api/tags (verify/pull model)
    Run->>OL: POST /api/generate (1024px base64 + JSON)
    OL-->>Run: phase, room, caption + token counts
    Run->>Run: build_timeline.py -> dist/timeline/data.js
    UI->>UI: Auto-reload on stage == idle
```

## Local Vision AI: Ollama + RTX 5090

The fun part of this project is **local multimodal vision-language model (VLM) inference** via **Ollama**.

For every new photo, `analyze_photos.py` resizes an in-memory copy with Pillow (default `MAX_IMAGE_DIM=1024`), base64-encodes it, and sends it alongside that day's Chatter context to Ollama's `/api/generate` endpoint with `"format": "json"`, `"num_ctx": 4096`, `"temperature": 0.1`, and `"keep_alive": "10m"` (keeping the model hot in VRAM across the batch):
- **Construction Phase** (e.g., *Framing*, *Electrical*, *Drywall*, *Paint*, *Tiling*)
- **Room / Area**
- **Descriptive Caption**

Before starting, it queries `GET /api/tags`—if Ollama is offline it skips gracefully, and if the selected model isn't pulled yet it calls `POST /api/pull` automatically. It also captures `prompt_eval_count` + `eval_count` from every response to log total token usage and live `tok/s` throughput.

Running `gemma3:27b` (a 27-billion-parameter vision model, ~17 GB) locally on an **RTX 5090** is awesome—32 GB of GDDR7 VRAM holds the model comfortably with room for concurrent workers (`ANALYZE_WORKERS=2`), chewing through hundreds of high-res renovation photos with zero API rate limits or per-image cloud bills. And if you're running on lighter hardware (or CPU/iGPU), the Settings dialog lets you swap between `qwen3-vl:2b`, `qwen3-vl:8b`, `minicpm-v`, `llama3.2-vision:11b`, `gemma3:12b`, or any model installed on your Ollama server.

![Settings & Ollama Diagnostics](images/blog_settings.png)

## Adding My Own Updates

Even though the portal is the contractor's feed, homeowners take plenty of their own photos too. I added an **Add Post** modal so I can upload my own notes and photo batches (`dist/user_data/`)—and if I leave a photo's description blank, Ollama automatically captions it on the next analysis run.

![Add Post Modal](images/blog_add_post.png)

## Frontend Libraries & Browser State

The UI started as an inline Babel script inside Python, and migrating it to a proper **`frontend/`** project made it much cleaner to iterate on:
- **Vite 6 + React 18 + Tailwind CSS v4 (`@tailwindcss/vite`):** Fast builds (`~1.1s`) outputting into `dist/timeline/` with `base: './'` so relative paths work both on `localhost:8090` and `file://`.
- **`jspdf`:** Generates `basement-renovation-timeline.pdf` entirely client-side—downscaling each photo via an offscreen `<canvas>` to a 220px JPEG thumbnail while preserving portrait/landscape aspect ratios.
- **`marked`:** Renders `README.md` live inside the in-app **Help** modal (fetching `/api/readme` locally or falling back to `./README.md` on GitHub Pages).
- **Browser Storage (`localStorage` & `sessionStorage`):** Tracks the last 20 sync/analysis runs with expandable step logs in `localStorage`, and uses `sessionStorage` to keep the Settings modal open across **Reset Data** reloads.

## Leveling Up on the GitHub Ecosystem

Beyond the code itself, this project was a great excuse to tie together the full **GitHub ecosystem**:
- **GitHub Actions + GitHub Pages:** `.github/workflows/pages.yml` builds `frontend/` on every push to `main` and publishes a sanitized static demo (`demo/data.js` + anonymized photos) to GitHub Pages.
- **GitHub Container Registry (`ghcr.io`) + Releases:** `.github/workflows/release.yml` triggers on `v*` tags, builds the multi-stage Docker image, pushes `:latest` and `:<version>` to `ghcr.io` using `GITHUB_TOKEN`, and creates a GitHub Release with auto-generated notes.
- **GitHub Wiki:** Keeps `README.md` concise for quick-start while offloading deep-dive API, Docker/Unraid, Ollama tuning, and testing docs into the Wiki's own Git-backed Markdown repo.

---

Check out the repo on GitHub: **[fahim-a/basement-reno-salesforce](https://github.com/fahim-a/basement-reno-salesforce)**
