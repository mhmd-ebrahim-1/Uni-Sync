# UniSync

**Automated University Portal to Local Storage & Google Drive Synchronization Engine**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Google Drive API](https://img.shields.io/badge/Google%20Drive-API%20v3-4285F4?logo=googledrive&logoColor=white)](https://developers.google.com/drive)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)](#)
[![PRs Welcome](https://img.shields.io/badge/PRs-Welcome-brightgreen.svg)](#contributing--forking)

**UniSync** is a production-grade, fault-tolerant Python synchronization engine built for university students, academic representatives, and study cohorts. It continuously monitors a university faculty portal, detects newly published or updated academic materials, downloads and converts them into clean PDFs locally, and mirrors the entire academic hierarchy to a shared **Google Drive** — completely hands-free.

Originally engineered for the **Faculty of Artificial Intelligence at Kafr El Sheikh University**, UniSync is fully configuration-driven and works across **any academic level, semester, department, or cohort** without modifying source code. You can also fork and adapt its portal scraper for other universities.

---

## Key Features

- **Configuration-Driven Academic Hierarchy**: Define any academic year, level, semester, course list, and alias mapping via `config.json` — zero hardcoded course or batch logic.
- **Comprehensive Portal Scraping**: Authenticates via session/anti-forgery tokens and discovers direct downloads, embedded e-book/PDF viewers, and external cloud links (Google Drive, MediaFire).
- **Smart Auto-Categorization**: Organizes materials into clean, consistent course subfolders (`Lectures`, `Summaries`, `Questions`).
- **Two-Way Local + Portal Ingestion**: Automatically uploads files downloaded from the portal **and** files you manually place in local folders (such as handwritten summaries or practice question banks).
- **Automatic PDF Conversion**: Converts `.pptx`, `.ppt`, `.docx`, `.doc`, and image files into `.pdf` locally via LibreOffice (headless) and Pillow before uploading.
- **Atomic Downloads & HTML Challenge Protection**: Uses `.part` staging files and inspects HTTP headers and magic bytes to reject anti-bot/HTML error pages before they ever reach disk or Google Drive.
- **SHA-256 Deduplication & In-Place Updates**: Tracks content hashes per course and category. Identical files are never re-uploaded; modified files update existing Google Drive items in place rather than creating duplicates.
- **Read-After-Write (RAW) Drive Verification**: Confirms folder hierarchy creation and file uploads directly through the Google Drive API v3 before recording state.
- **Self-Healing Atomic Manifest**: Persists sync history atomically (`synced.json` + automatic `synced.json.bak` recovery) and prevents overlapping runs via PID-validated process locking (`.sync.lock`).
- **Multi-Channel Notifications**: Native Windows 10/11 desktop toast alerts, plus optional free **Telegram Bot** and **SMTP/Gmail** notifications.

---

## Architecture Overview

```text
University Faculty Portal
          │
          ▼  1. Session Authentication (.env credentials)
   Course Library Scraper
          │  • Maps portal course codes/titles to canonical names (config.json)
          │  • Extracts direct downloads, inline PDFs, and external links
          │  • Classifies items into Lectures / Summaries / Questions
          ▼
   Atomic File Downloader (.part staging)
          │  • Skips existing local files or already-converted PDFs
          │  • Validates MIME types & magic bytes (blocks HTML error pages)
          ▼
   Document & Image Converter (LibreOffice + Pillow)
          │  • Converts Office documents & images to verified PDFs
          ▼
   Local Directory Scanner (<local_root>/<Level>/<Semester>/<Course>/<Category>)
          │  • Picks up manually added Summaries, Questions, and Lectures
          ▼
   SHA-256 Sync Manifest (synced.json + synced.json.bak)
          │  • Atomic state persistence & automatic corruption recovery
          │  • Detects new files, content updates, and duplicates
          ▼
   Google Drive Manager (OAuth 2.0 + drive_cache.json)
          │  • Dynamic root discovery & cached folder ID resolution
          │  • Read-After-Write verification & in-place file updates
          ▼
   Notifications & Audit Log (Windows Toast / Telegram / Email + logs/sync.log)
```

---

## Directory Hierarchy (Local & Google Drive)

UniSync mirrors the exact same clean structure locally and on Google Drive for any configured level and semester:

```text
<Root Folder>
└── <Academic Level>                 (e.g., Local: "Third Level" | Drive: "Level 3")
    └── <Semester>                   (e.g., "First Semester" or "Second Semester")
        ├── <Course 1>
        │   ├── Lectures
        │   ├── Summaries
        │   └── Questions
        ├── <Course 2>
        │   ├── Lectures
        │   ├── Summaries
        │   └── Questions
        └── <Course N>
            ├── Lectures
            ├── Summaries
            └── Questions
```

> **Preservation-First Design**: UniSync never deletes or modifies historical levels/semesters on your local drive or Google Drive, and never deletes existing synced files if an item is later removed from the university portal.

---

## Getting Started

### 1. Prerequisites

- **Python 3.10 or higher** ([Download Python](https://www.python.org/downloads/) — ensure **"Add Python to PATH"** is checked).
- **Git** ([Download Git](https://git-scm.com/)).
- **LibreOffice** *(Optional, recommended)* ([Download LibreOffice](https://www.libreoffice.org/)) — required only if you want automatic `.pptx` / `.docx` to `.pdf` conversion.

### 2. Clone & Install

```bash
git clone https://github.com/mhmd-ebrahim-1/Uni-Sync.git
cd Uni-Sync

# Create and activate a virtual environment (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Google Drive OAuth 2.0 (`credentials.json`)

1. Open the [Google Cloud Console](https://console.cloud.google.com/) and create a new project (e.g., `UniSync`).
2. Navigate to **APIs & Services → Library**, search for **Google Drive API**, and click **Enable**.
3. Go to **APIs & Services → OAuth consent screen**:
   - Select **External**, enter an application name (`UniSync`), and provide your contact email.
   - Add your Google account under **Test users**.
4. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Choose **Desktop app** as the application type.
   - Download the JSON file, rename it to **`credentials.json`**, and place it in the project root (`Uni-Sync/credentials.json`).

### 4. Configure Environment Secrets (`.env`)

Create your local `.env` file from the provided template:

```bash
copy .env.example .env
```

Edit `.env` with your portal credentials and optional notification settings:

```env
# University Faculty Portal Credentials (Required)
UNI_ID=YOUR_STUDENT_OR_NATIONAL_ID
UNI_PASS=YOUR_PORTAL_PASSWORD

# Optional: Explicit Google Drive Root Folder ID
# Leave blank to auto-discover by "drive_root_name" in config.json
UNI_DRIVE_ROOT_ID=

# Optional: Telegram Bot Alerts
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=

# Optional: Email / Gmail Alerts (requires an App Password)
EMAIL_SENDER=
EMAIL_APP_PASSWORD=
EMAIL_RECEIVER=
```

### 5. Configure Your Level, Semester & Courses (`config.json`)

Customize `config.json` to match **your** cohort, academic level, semester, and enrolled courses:

```json
{
  "academic_year": "2026-2027",
  "local_root": "D:\\UNI",
  "level": "First Level",
  "drive_level": "Level 1",
  "semester": "First Semester",
  "drive_root_name": "AI KFS (Cohort Drive)",
  "courses": [
    "Introduction to Computer Science",
    "Discrete Mathematics",
    "Structured Programming",
    "Linear Algebra"
  ],
  "categories": [
    "Lectures",
    "Summaries",
    "Questions"
  ],
  "course_mapping": {
    "CS101": "Introduction to Computer Science",
    "Introduction to Computer Science": "Introduction to Computer Science",
    "MATH101": "Discrete Mathematics",
    "CS102": "Structured Programming",
    "MATH102": "Linear Algebra"
  },
  "retry_settings": {
    "max_retries": 3,
    "backoff_seconds": [2, 5, 10],
    "request_timeout_seconds": 30,
    "download_timeout_seconds": 120
  },
  "skip_books": false
}
```

> **Tip**: Create the root folder specified in `"drive_root_name"` inside your Google Drive once. UniSync will automatically discover it and create the entire level, semester, course, and category hierarchy inside it.

### 6. Initialize & Verify

```bash
# 1. Authenticate Google OAuth (opens browser once) & build folder structure
python uni_sync.py --setup

# 2. Run system diagnostics across all components
python uni_sync.py --health

# 3. Preview detected materials without making any changes
python uni_sync.py --dry-run

# 4. Run full live synchronization
python uni_sync.py
```

---

## Usage & Automation

### CLI Commands

| Command | Description |
| :--- | :--- |
| `python uni_sync.py` | Execute full synchronization (Portal + Local → Google Drive) |
| `python uni_sync.py --dry-run` | Preview downloads, uploads, and folder actions without modifying anything |
| `python uni_sync.py --setup` | Authenticate Google Drive and initialize/verify all local & Drive folders |
| `python uni_sync.py --health` | Run end-to-end health checks (Python, OAuth, Drive, Portal, LibreOffice) |
| `python uni_sync.py --course "<Name>"` | Synchronize a single course only |
| `python uni_sync.py --category Lectures` | Synchronize a single category (`Lectures`, `Summaries`, or `Questions`) |

### One-Click Batch Scripts (Windows)

- **`scripts\run_manual.bat`** — Double-click to run an interactive sync session with status summary.
- **`scripts\health_check.bat`** — Double-click to inspect system readiness.
- **`scripts\setup_automatic.bat`** — Inspect or generate the Windows Task Scheduler command.
- **`scripts\run_automatic.bat`** — Non-interactive headless runner designed for Task Scheduler.

### 24/7 Background Scheduling (Windows Task Scheduler)

To run UniSync automatically every 2 hours in the background:

```cmd
schtasks /create /tn "UniSync Auto Sync" /tr "C:\path\to\Uni-Sync\scripts\run_automatic.bat" /sc daily /st 00:00 /ri 120 /du 24:00 /f
```

---

## Transitioning to a New Semester or Academic Level

Switching to a new term requires **zero code changes**:
1. Update `"level"`, `"drive_level"`, `"semester"`, `"courses"`, and `"course_mapping"` in `config.json`.
2. Run `python uni_sync.py --setup` to create and verify the new semester's folders alongside your previous semesters.
3. Run `python uni_sync.py --dry-run` to confirm course mappings, then resume normal sync.

---

## Repository Layout

```text
Uni-Sync/
├── uni_sync.py                  # Core sync engine, scraper, converter, Drive manager & CLI
├── config.json                  # Centralized academic & course mapping configuration
├── .env.example                 # Environment variables template (no secrets)
├── requirements.txt             # Python package dependencies
├── run.bat                      # Root launcher (delegates to scripts/run_automatic.bat)
├── scripts/
│   ├── run_manual.bat           # Interactive one-click launcher
│   ├── run_automatic.bat        # Headless Task Scheduler launcher
│   ├── setup_automatic.bat      # Task Scheduler setup helper
│   ├── health_check.bat         # One-click diagnostics runner
│   ├── list_dups.py             # Google Drive duplicate filename auditor
│   └── cleanup_drive_dups.py    # Redundant duplicate cleaner for Google Drive
├── tests/
│   └── test_components.py       # Unit test suite (resolver, locking, SHA-256, manifest)
└── docs/
    └── PROJECT_STATUS.md        # System architecture & verification documentation
```

---

## Optional Notifications Setup

- **Telegram Bot (Free & Instant)**: Create a bot via `@BotFather` on Telegram, grab your Chat ID from `@userinfobot`, and set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`.
- **Email / Gmail**: Generate a 16-character Google App Password and set `EMAIL_SENDER`, `EMAIL_APP_PASSWORD`, and `EMAIL_RECEIVER` in `.env`.

---

## Troubleshooting

| Symptom | Cause | Resolution |
| :--- | :--- | :--- |
| **Portal login fails** | Missing/incorrect `.env` credentials or portal downtime | Verify `UNI_ID` and `UNI_PASS` in `.env`; check portal availability in browser |
| **Google OAuth token expired** | `token.json` revoked or expired | Delete `token.json` and re-run `python uni_sync.py --setup` |
| **`Unknown/unmapped course` warning** | Portal course code/title not listed in `course_mapping` | Add the course code or portal title to `course_mapping` in `config.json` |
| **External link skipped** | Third-party host (e.g., MediaFire) blocked automated requests with a browser CAPTCHA | Download the file once manually into the local course folder; UniSync will automatically sync it to Google Drive |
| **Office files remain `.pptx`/`.docx`** | LibreOffice is not installed | Install LibreOffice to `C:\Program Files\LibreOffice\` |
| **`Another UniSync instance is already running`** | Concurrent run active or stale `.sync.lock` | Wait for active run to complete; delete `.sync.lock` only if no Python sync process is active |

---

## Security Best Practices

- **Never commit secrets**: `.env`, `credentials.json`, `token.json`, `synced.json`, `drive_cache.json`, and `logs/` are gitignored by default.
- If you fork this repository, keep your `.env` and OAuth credentials strictly on your local machine.

---

## Running Unit Tests

```bash
python -m unittest tests/test_components.py
```

---

## Contributing & Forking

**Want to build a similar system for your cohort, add a new university portal adapter, or improve UniSync?**  
Forks, adaptations, bug reports, and pull requests are warmly welcome!

- **Fork for Your Cohort or University**: Feel free to fork this repository, customize `config.json` for your faculty/level, or adapt `login()` and `scrape_resources()` in `uni_sync.py` to support other university LMS portals (Moodle, Blackboard, Canvas, or custom ASP.NET portals).
- **Contribute Improvements**:
  1. Fork the repository on GitHub.
  2. Create a feature branch (`git checkout -b feat/your-feature`).
  3. Ensure all unit tests pass (`python -m unittest tests/test_components.py`) and verify **no personal credentials, course paths, or tokens** are staged.
  4. Commit your changes with a clear message and open a **Pull Request**.

Ideas for contributions include cross-platform Linux/macOS schedulers (`cron`/`systemd`), modular portal scraper plugins, async batch downloads, and a web/CLI dashboard.
