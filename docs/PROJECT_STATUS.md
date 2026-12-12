# UniSync — Project Status & System Audit Report

**Date**: Academic Year 2026–2027  
**System Status**: 🟢 Operational & Verified  
**Google Drive Authenticated Account**: Configured locally via OAuth (`token.json`)  
**Google Drive Root**: `AI KFS (Dofat 2023-2027)` (Auto-discovered dynamically)  
**Local Storage Root**: `D:\UNI\Fourth Level\First Semester`  

---

## 1. Executive Summary

UniSync has been upgraded to a production-grade, highly reliable synchronization engine for the **Fourth Level (Level 4), First Semester** of the Faculty of Artificial Intelligence, Kafr El Sheikh University.

**University Portal**: `https://itexam.kfs.edu.eg/FacultyPortal/` (Integrated & Verified)  
**Academic Year**: 2026–2027

All core scraping, download, and Drive upload systems have been hardened with:
- **Faculty Portal Integration**: Fully adapted to ASP.NET AntiForgeryToken authentication and Course Library (`/FacultyPortal/CourseContent`).
- **Process Lock (`.sync.lock`)**: Prevents overlapping parallel executions with PID validation.
- **Read-After-Write (RAW) Verification**: Confirms every folder creation and file upload via live Google Drive API calls before marking complete.
- **Drive Cache (`drive_cache.json`)**: Minimizes API quota consumption and accelerates execution.
- **SHA-256 Deduplication**: Guarantees zero duplicate uploads and verifies file integrity.
- **Atomic Downloads**: Uses `.part` temporary files to prevent corrupted downloads.
- **Self-Healing Manifest (`synced.json` + `synced.json.bak`)**: Automatically repairs state files in case of power failure or crash.

---

## 2. Directory Structure Overview

```text
uni_sync/
├── .gitignore               # Excludes secrets, tokens, temporary files, logs, and venvs
├── config.json              # Centralized configuration (courses, paths, timeouts)
├── credentials.json         # Google Cloud OAuth 2.0 Client Credentials
├── token.json               # Authorized OAuth 2.0 User Token
├── synced.json              # Active synchronization manifest (files, hashes, Drive IDs)
├── synced.json.bak          # Automatic backup manifest for self-healing
├── drive_cache.json         # Cached Google Drive folder hierarchy mapping
├── uni_sync.py              # Main synchronization engine and CLI utility
├── run.bat                  # Backward-compatible root launcher (delegates to scripts/run_automatic.bat)
│
├── docs/                    # Documentation & historical archives
│   ├── PROJECT_STATUS.md    # Detailed project status and verification report
│   ├── README_ARCHIVE_AR.md # Preserved original Arabic documentation
│   └── README.md.pdf        # Preserved original PDF documentation
│
├── scripts/                 # Management and execution batch scripts
│   ├── run_manual.bat       # Interactive launcher with formatted output and pause
│   ├── run_automatic.bat    # Headless background launcher for automated triggers
│   ├── setup_automatic.bat  # Task Scheduler verification & configuration utility
│   └── health_check.bat     # One-click health check runner
│
├── logs/                    # Runtime logs & debug captures
│   ├── sync.log             # Rotating UTF-8 execution log
│   └── debug.html           # Portal scraping diagnostic snapshots
│
└── tests/                   # Automated test suite
    └── test_components.py   # Unit tests for resolver, lock, hashing, and manifest
```

---

## 3. Verified Google Drive Hierarchy

The Google Drive hierarchy for Level 4 First Semester was verified on Google Drive with Read-After-Write (RAW) validation.

- **Root**: `AI KFS (Dofat 2023-2027)`
  - 📁 `Level 1` *(Historical - Preserved)*
  - 📁 `Level 2` *(Historical - Preserved)*
  - 📁 `Level 3` *(Historical - Preserved)*
  - 📁 `اللائحة الجديدة` *(Historical - Preserved)*
  - 📁 **`Level 4`**
    - 📁 **`First Semester`**
      - 📁 **Internet of Things** (`Lectures`, `Summaries`, `Questions`)
      - 📁 **The Computing Technology Inside Your Smartphone** (`Lectures`, `Summaries`, `Questions`)
      - 📁 **System Design for Artificial Intelligence** (`Lectures`, `Summaries`, `Questions`)
      - 📁 **Intelligent Decision Support Systems** (`Lectures`, `Summaries`, `Questions`)
      - 📁 **Artificial Vision and Pattern Recognition** (`Lectures`, `Summaries`, `Questions`)
      - 📁 **Cognitive Psychology** (`Lectures`, `Summaries`, `Questions`)

---

## 4. Local File Hierarchy

All files are structured locally on disk under:
`D:\UNI\Fourth Level\First Semester\`

Each of the 6 courses contains exactly 3 subfolders:
- `D:\UNI\Fourth Level\First Semester\<Course Name>\Lectures`
- `D:\UNI\Fourth Level\First Semester\<Course Name>\Summaries`
- `D:\UNI\Fourth Level\First Semester\<Course Name>\Questions`

---

## 5. Task Scheduler Integration

The Windows Task Scheduler executes `scripts\run_automatic.bat` (or `run.bat` for backward compatibility):
- Recommended Task Name: `\UniSync Auto Sync`

The root `run.bat` delegates directly to `scripts\run_automatic.bat`, ensuring complete backward compatibility without breaking existing schedules.

To check or configure automatic scheduled runs:
```cmd
scripts\setup_automatic.bat
```

---

## 6. Verification and Health Checks

The system can be checked at any time using:
```cmd
scripts\health_check.bat
```
Or via CLI:
```bash
python uni_sync.py --health
```

### Dry Run Execution:
To test scraping and see what actions UniSync would take without downloading or uploading files:
```bash
python uni_sync.py --dry-run
```
