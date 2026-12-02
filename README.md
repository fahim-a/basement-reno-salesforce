# Basement Renovation Salesforce Portal Archive

**[Live Static Demo](https://fahim-a.github.io/basement-reno-salesforce/)** *(sample data)* · **[Documentation Wiki](https://github.com/fahim-a/basement-reno-salesforce/wiki)**

A local-first archival and timeline app for a contractor's Salesforce Experience Cloud portal—scraping Chatter updates, progress photos, and financial tables via Playwright, analyzing photos with **Ollama** vision models, and rendering a React + Tailwind timeline.

## Operation Modes

| Mode | How to Run | Capabilities |
| :--- | :--- | :--- |
| **Docker / Unraid** *(recommended)* | `docker compose up -d` | Full UI on `:8090`, bundled Ollama, 6-hour auto-sync, live Settings/Sync/Cancel, Debug Log, Help, Export PDF, Add Post |
| **Local Server** | `python src/server.py` | Same full UI on `http://localhost:8090` using local Python + local/remote Ollama |
| **Standalone (`file://`)** | Open `dist/timeline/index.html` | Read-only offline archive (timeline, photos, filters, Before/After, Export PDF) |

## Quick Start

```powershell
# 1. Configure .env (SF_LOGIN_URL, SF_USERNAME, SF_PASSWORD)
# 2. Start the app + bundled Ollama
docker compose up -d   # http://localhost:8090
```

*Running locally without Docker*
```powershell
pip install -r requirements.txt && playwright install chromium && python src/run.py && python src/server.py
```

For Docker/Unraid, Ollama model tuning, `/api/*` endpoints, and testing, see the **[Wiki](https://github.com/fahim-a/basement-reno-salesforce/wiki)**.

## UI Overview

### Timeline, Account Summary & Time-Lapse
![Timeline Overview](docs/images/timeline_overview.png)

### Settings & Live Diagnostics
![Settings Dialog](docs/images/settings_dialog.png)

### Custom User Posts & Photo Uploads (`Add Post`)
![Add Post](docs/images/add_post.png)

---

*Disclaimer: Intended for personal archival of your own contractor portal data. Respect your portal's terms of service.*
