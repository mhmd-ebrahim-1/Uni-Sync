# UniSync — Automated University Portal → Local & Google Drive Sync Engine

> **Built for Faculty of Artificial Intelligence — Kafr El Sheikh University (KFS)**  
> *Designed so any student or batch leader can fork, configure, and run an automated 24/7 course-materials archive for their batch with zero manual effort.*

---

## 1. What is UniSync? (ما هو UniSync؟)

**UniSync** is a reliable Python automation engine that keeps your local hard drive and your batch's shared **Google Drive** 100% synchronized with the University Faculty Portal (`https://itexam.kfs.edu.eg/FacultyPortal/`).

Every time it runs (manually via one click, or automatically every 2 hours via Windows Task Scheduler), it:
1. Logs into the University Faculty Portal automatically.
2. Scans all enrolled courses for new or updated materials (both direct **Download** files and online **View / E-Book** PDFs, plus external Google Drive / MediaFire links).
3. Classifies each material into the right course and category (`Lectures`, `Summaries`, `Questions`).
4. Downloads files atomically (`.part` staging) and rejects corrupted HTML/anti-bot pages.
5. Automatically converts `.pptx`, `.ppt`, `.docx`, `.doc`, and images to `.pdf` (using LibreOffice & Pillow).
6. Scans your local `Lectures`, `Summaries`, and `Questions` folders so any summaries or question banks you add manually are uploaded to Google Drive too.
7. Uploads to Google Drive with **Read-After-Write (RAW) verification**, **SHA-256 deduplication**, and **in-place updates** (zero duplicate files or duplicate folders).
8. Sends instant notifications via **Windows Toast**, **Telegram Bot** (optional, free), and/or **Email** (optional).

---

## 2. How It Works (Architecture)

```text
University Faculty Portal (itexam.kfs.edu.eg/FacultyPortal)
          │
          ▼  1. ASP.NET AntiForgeryToken Login (.env credentials)
   Course Library Scraper
          │  • Matches Arabic/English/Code names via config.json
          │  • Detects Download links, View (E-Book) PDFs, & external links
          │  • Auto-categorizes into Lectures / Summaries / Questions
          ▼
   Safe Atomic Downloader (.part → final file)
          │  • Skips if file or converted PDF already exists locally
          │  • Blocks HTML / Cloudflare challenge pages from saving as PDF
          ▼
   Auto PDF Converter (LibreOffice + Pillow)
          │  • Converts PPTX/DOCX/Images → PDF and verifies output
          ▼
   Local Folder Scanner (D:\UNI\<Level>\<Semester>\<Course>\<Category>)
          │  • Detects manually added Summaries, Questions, & Lectures
          ▼
   SHA-256 Manifest Engine (synced.json + synced.json.bak)
          │  • Atomic writes + automatic self-healing from backup
          │  • Per-course/category SHA-256 deduplication & change detection
          ▼
   Google Drive Manager (OAuth 2.0 + drive_cache.json)
          │  • Dynamic root folder discovery (no stale hardcoded IDs)
          │  • Smart find-or-create with Read-After-Write verification
          │  • Updates existing files in-place (never creates duplicates)
          ▼
   Notifications & Logs (Windows Toast / Telegram / Gmail + logs/sync.log)
```

---

## 3. Folder Structure (Local & Google Drive)

UniSync maintains an identical, clean 3-category structure for every course — both on your PC and on Google Drive:

```text
<Local Root or Google Drive Root>
└── <Level>                          (e.g., Local: "Fourth Level" | Drive: "Level 4")
    └── <Semester>                   (e.g., "First Semester")
        ├── Internet of Things
        │   ├── Lectures
        │   ├── Summaries
        │   └── Questions
        ├── The Computing Technology Inside Your Smartphone
        │   ├── Lectures
        │   ├── Summaries
        │   └── Questions
        ├── System Design for Artificial Intelligence
        │   ├── Lectures
        │   ├── Summaries
        │   └── Questions
        ├── Intelligent Decision Support Systems
        │   ├── Lectures
        │   ├── Summaries
        │   └── Questions
        ├── Artificial Vision and Pattern Recognition
        │   ├── Lectures
        │   ├── Summaries
        │   └── Questions
        └── Cognitive Psychology
            ├── Lectures
            ├── Summaries
            └── Questions
```

> **Data Safety Guarantee**: UniSync is **preservation-first**. It never deletes or modifies historical folders (`Level 1`, `Level 2`, `Level 3`, etc.) and never deletes your local or Google Drive files even if a professor removes them from the portal.

---

## 4. Complete Setup Guide for New Students / Batches (دليل الإعداد من الصفر)

If you are a student from a new batch and want to deploy **UniSync** for your own batch's Google Drive, follow these steps carefully:

### Step 1: Prerequisites
1. **Python 3.10+** — Download from [python.org](https://www.python.org/downloads/) (check **"Add Python to PATH"** during install).
2. **LibreOffice** *(Optional, recommended)* — Download from [libreoffice.org](https://www.libreoffice.org/) so `.pptx` and `.docx` lectures are automatically converted to `.pdf`.
3. **Git** — Download from [git-scm.com](https://git-scm.com/).

### Step 2: Clone & Install Dependencies
```bash
git clone https://github.com/mhmd-ebrahim-1/Uni-Sync.git
cd Uni-Sync

# Create virtual environment
python -m venv .venv

# Activate virtual environment (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Install required packages
pip install -r requirements.txt
```

### Step 3: Set Up Google Drive API (`credentials.json`)
To allow UniSync to upload files to your Google Drive:
1. Go to [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project (e.g., `UniSync`).
3. Navigate to **APIs & Services → Library**, search for **Google Drive API**, and click **Enable**.
4. Go to **APIs & Services → OAuth consent screen**:
   - Choose **External** → fill in App Name (`UniSync`) and your email.
   - Under **Test users**, add the Gmail address that owns your batch's Google Drive folder.
5. Go to **APIs & Services → Credentials** → **Create Credentials → OAuth client ID**:
   - Application type: **Desktop app**.
   - Click **Create**, then click **Download JSON**.
6. Rename the downloaded file to **`credentials.json`** and place it in the project root folder (`Uni-Sync/credentials.json`).

### Step 4: Configure Your Credentials (`.env`)
Copy `.env.example` to `.env`:
```bash
copy .env.example .env
```
Open `.env` and fill in your university portal login:
```env
UNI_ID=YOUR_NATIONAL_ID
UNI_PASS=YOUR_PORTAL_PASSWORD

# Optional: Leave empty to auto-discover Drive root by name in config.json
UNI_DRIVE_ROOT_ID=

# Optional: Free Telegram Notifications
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=

# Optional: Gmail Notifications (requires Google App Password)
EMAIL_SENDER=
EMAIL_APP_PASSWORD=
EMAIL_RECEIVER=
```

### Step 5: Configure Your Batch, Semester & Courses (`config.json`)
Open `config.json` and update it for your academic year, level, semester, Google Drive root folder name, and courses:
```json
{
  "academic_year": "2026-2027",
  "local_root": "D:\\UNI",
  "level": "Fourth Level",
  "drive_level": "Level 4",
  "semester": "First Semester",
  "drive_root_name": "AI KFS (Dofat 2023-2027)",
  "courses": [
    "Internet of Things",
    "The Computing Technology Inside Your Smartphone",
    "System Design for Artificial Intelligence",
    "Intelligent Decision Support Systems",
    "Artificial Vision and Pattern Recognition",
    "Cognitive Psychology"
  ],
  "categories": ["Lectures", "Summaries", "Questions"],
  "course_mapping": {
    "ES411": "Internet of Things",
    "إنترنت الأشياء": "Internet of Things"
  }
}
```
> **Important**: Create your main root folder on Google Drive first (matching `drive_root_name`, e.g. `AI KFS (Dofat 2024-2028)`). UniSync will automatically find it and build all Level/Semester/Course/Category subfolders inside it.

### Step 6: First-Time Authorization & Folder Setup
Run setup once — your browser will open to authorize your Google account and save `token.json`:
```bash
python uni_sync.py --setup
```
Then run a full system health check:
```bash
python uni_sync.py --health
```
Preview what will be synced without changing anything:
```bash
python uni_sync.py --dry-run
```
Run your first live sync:
```bash
python uni_sync.py
```

---

## 5. Daily Usage & Automation

### One-Click Manual Sync
Double-click:
```text
scripts\run_manual.bat
```
It activates `.venv`, runs a full sync, shows the formatted report, and pauses so you can read the result.

### One-Click Health Check
Double-click:
```text
scripts\health_check.bat
```

### 24/7 Automatic Sync (Windows Task Scheduler)
To run UniSync automatically every 2 hours in the background:
1. Run `scripts\setup_automatic.bat` to see the exact command for your folder path, OR open **Command Prompt (CMD)** and run:
   ```cmd
   schtasks /create /tn "UniSync Auto Sync" /tr "C:\path\to\Uni-Sync\scripts\run_automatic.bat" /sc daily /st 00:00 /ri 120 /du 24:00 /f
   ```
2. Make sure you only have **one** UniSync task registered so two instances don't trigger at the exact same second.

---

## 6. CLI Reference

| Command | Description |
| :--- | :--- |
| `python uni_sync.py` | Full live sync (Portal + Local folders → Google Drive) |
| `python uni_sync.py --dry-run` | Safe preview — detects changes without downloading or uploading |
| `python uni_sync.py --setup` | Creates & verifies local and Google Drive folder hierarchies |
| `python uni_sync.py --health` | Diagnostics across Python, config, OAuth, Drive, Portal, LibreOffice |
| `python uni_sync.py --course "Internet of Things"` | Sync a single course only |
| `python uni_sync.py --category Lectures` | Sync a single category only (`Lectures`, `Summaries`, or `Questions`) |

---

## 7. Repository Structure

| File / Folder | Purpose |
| :--- | :--- |
| `uni_sync.py` | Core synchronization engine, portal scraper, PDF converter, Drive manager, CLI |
| `config.json` | Academic year, paths, courses, Arabic/English course aliases, retry & notification config |
| `.env.example` | Template for `.env` credentials (portal login, Telegram, Email) |
| `requirements.txt` | Python dependencies |
| `run.bat` | Root launcher (delegates to `scripts\run_automatic.bat`) |
| `scripts\run_manual.bat` | Interactive one-click manual sync launcher |
| `scripts\run_automatic.bat` | Headless Task Scheduler launcher |
| `scripts\health_check.bat` | One-click system diagnostics |
| `scripts\setup_automatic.bat` | Windows Task Scheduler inspection & setup helper |
| `scripts\list_dups.py` | Utility to audit Google Drive folders for duplicate filenames |
| `scripts\cleanup_drive_dups.py` | Utility to clean redundant duplicate copies from Google Drive |
| `tests\test_components.py` | Unit tests for course mapping, ProcessLock, SHA-256 hashing, manifest recovery |
| `docs\PROJECT_STATUS.md` | Architecture & operational status overview |

**Local Runtime Files (Automatically Ignored by `.gitignore`):**
- `.env` — Your private portal & notification credentials.
- `credentials.json` & `token.json` — Your private Google OAuth credentials & session token.
- `synced.json` & `synced.json.bak` — Atomic sync manifest & self-healing backup.
- `drive_cache.json` — Cached Google Drive folder IDs.
- `logs/sync.log` — Detailed execution logs.

---

## 8. How to Switch to a New Semester (Next Term)

When a new semester starts, you **do not** need to touch the Python code:
1. Open `config.json`.
2. Update `"semester"` (e.g., `"Second Semester"`), `"level"` / `"drive_level"` (if moving to a new year), `"courses"`, and `"course_mapping"` (add the new course codes & Arabic names from the portal).
3. Run:
   ```bash
   python uni_sync.py --setup
   ```
4. Run `python uni_sync.py --dry-run` to verify all new courses resolve cleanly, then run `python uni_sync.py`.

---

## 9. Optional Free Notifications (Telegram / Gmail)

### Telegram Bot (Recommended — 100% Free & Instant)
1. Open Telegram and message **`@BotFather`** → send `/newbot` → copy the **Bot Token**.
2. Message **`@userinfobot`** → copy your **Chat ID**.
3. Put both into `.env`:
   ```env
   TELEGRAM_BOT_TOKEN=123456:ABC-DEF...
   TELEGRAM_CHAT_ID=987654321
   ```
4. UniSync will automatically send you a Telegram alert whenever new lectures are uploaded or if an error occurs!

### Gmail Notifications
1. Enable 2-Step Verification on your Google Account and create a **Google App Password**.
2. Add `EMAIL_SENDER`, `EMAIL_APP_PASSWORD`, and `EMAIL_RECEIVER` to `.env`.

---

## 10. Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| **Login failed** | Wrong `UNI_ID`/`UNI_PASS` or university server down | Check `.env` credentials; test portal in browser |
| **Google OAuth `invalid_grant` / expired token** | `token.json` expired or revoked | Delete `token.json` and run `python uni_sync.py --setup` to re-authenticate |
| **Course skipped as `Unknown/unmapped course`** | New course code or Arabic spelling not in `config.json` | Add the course code/title to `course_mapping` in `config.json` |
| **External MediaFire link skipped** | MediaFire enabled Cloudflare anti-bot protection | Download that file manually from the portal and drop it in the local course folder; UniSync will auto-upload it to Drive |
| **PPTX/DOCX not converted to PDF** | LibreOffice not installed | Install LibreOffice in default `C:\Program Files\LibreOffice\` |
| **`Another UniSync instance is already running`** | Overlap or stale `.sync.lock` | Wait for active sync to finish; remove `.sync.lock` only if no Python process is running |
| **Task Scheduler shows duplicate tasks** | Two tasks registered (`\UniSync` and `\UniSync Auto Sync`) | Run CMD as Administrator: `schtasks /delete /tn "UniSync" /f` to keep only `\UniSync Auto Sync` |

---

## 11. Security Rules

- **NEVER** commit `.env`, `credentials.json`, `token.json`, `synced.json`, or `logs/` to GitHub.
- All sensitive files are explicitly excluded in `.gitignore`.
- Passwords, OAuth tokens, and secrets are never printed to logs or console output.

---

## 12. Running Tests

```bash
python -m unittest tests/test_components.py
```

---

*Created with care for Kafr El Sheikh University — Faculty of Artificial Intelligence students.*
