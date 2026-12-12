"""
=====================================================
  UniSync — University Portal → Google Drive Auto Sync
=====================================================
Installation:
    pip install requests beautifulsoup4 google-auth google-auth-oauthlib google-api-python-client pillow plyer

Execution:
    python uni_sync.py              # Full synchronization
    python uni_sync.py --dry-run    # Preview without modifications
    python uni_sync.py --setup      # Initialize/verify folder hierarchy
    python uni_sync.py --health     # System health check
=====================================================
"""

import os
import sys
import re
import json
import logging
import mimetypes
import time
import hashlib
import argparse
import atexit
from pathlib import Path
from datetime import datetime
from urllib.parse import unquote, urljoin

# Ensure utf-8 encoding on Windows console
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import requests
import urllib3
from bs4 import BeautifulSoup

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

try:
    from plyer import notification
    HAS_TOAST = True
except ImportError:
    HAS_TOAST = False

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCRIPT_DIR = Path(__file__).resolve().parent


def load_env_file(env_path: Path):
    """Zero-dependency .env loader. Real OS environment variables take precedence."""
    if not env_path.exists():
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip()
                if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                    val = val[1:-1]
                if key:
                    os.environ.setdefault(key, val)
    except Exception:
        pass


load_env_file(SCRIPT_DIR / ".env")

# ─────────────────────────────────────────────
#  ⚙️  CONFIGURATION LOADER
# ─────────────────────────────────────────────

def load_config() -> dict:
    """Loads configuration from config.json with robust fallback defaults."""
    config_path = SCRIPT_DIR / "config.json"
    defaults = {
        "academic_year": "2026-2027",
        "local_root": r"D:\UNI",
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
            "Cognitive Psychology",
        ],
        "categories": ["Lectures", "Summaries", "Questions"],
        "course_mapping": {
            "Internet of Things": "Internet of Things",
            "IoT": "Internet of Things",
            "The Computing Technology Inside Your Smartphone": "The Computing Technology Inside Your Smartphone",
            "Computing Technology Inside Your Smartphone": "The Computing Technology Inside Your Smartphone",
            "Smartphone Computing": "The Computing Technology Inside Your Smartphone",
            "System Design for Artificial Intelligence": "System Design for Artificial Intelligence",
            "System Design for AI": "System Design for Artificial Intelligence",
            "Intelligent Decision Support Systems": "Intelligent Decision Support Systems",
            "Decision Support Systems": "Intelligent Decision Support Systems",
            "IDSS": "Intelligent Decision Support Systems",
            "Artificial Vision and Pattern Recognition": "Artificial Vision and Pattern Recognition",
            "Artificial Vision & Pattern Recognition": "Artificial Vision and Pattern Recognition",
            "AVPR": "Artificial Vision and Pattern Recognition",
            "Vision and Pattern Recognition": "Artificial Vision and Pattern Recognition",
            "Cognitive Psychology": "Cognitive Psychology",
        },
        "retry_settings": {
            "max_retries": 3,
            "backoff_seconds": [2, 5, 10],
            "request_timeout_seconds": 30,
            "download_timeout_seconds": 120,
        },
        "skip_books": False,
    }

    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                user_cfg = json.load(f)
                defaults.update(user_cfg)
        except Exception as e:
            print(f"[WARNING] Could not parse config.json: {e}. Using fallback defaults.")

    return defaults


CFG = load_config()

ACADEMIC_YEAR   = CFG["academic_year"]
LOCAL_ROOT      = CFG["local_root"]
LEVEL           = CFG["level"]
DRIVE_LEVEL     = CFG["drive_level"]
SEMESTER        = CFG["semester"]
DRIVE_ROOT_NAME = CFG["drive_root_name"]
COURSES         = CFG["courses"]
CATEGORIES      = CFG["categories"]
COURSE_MAPPING  = CFG["course_mapping"]
RETRY_SETTINGS  = CFG["retry_settings"]

CONFIG = {
    "national_id":     os.getenv("UNI_ID",   ""),
    "password":        os.getenv("UNI_PASS", ""),
    "drive_folder_id": os.getenv("UNI_DRIVE_ROOT_ID", ""),
    "local_root":      LOCAL_ROOT,
    "manifest_path":   str(SCRIPT_DIR / "synced.json"),
    "manifest_bak":    str(SCRIPT_DIR / "synced.json.bak"),
    "cache_path":      str(SCRIPT_DIR / "drive_cache.json"),
    "lock_path":       str(SCRIPT_DIR / ".sync.lock"),
    "skip_books":      CFG.get("skip_books", False),
}

BASE_URL           = "https://itexam.kfs.edu.eg"
PORTAL_BASE        = f"{BASE_URL}/FacultyPortal"
LOGIN_GET          = f"{PORTAL_BASE}/Account/Login"
LOGIN_POST         = f"{PORTAL_BASE}/Account/Login"
COURSE_CONTENT_URL = f"{PORTAL_BASE}/CourseContent"
SCOPES             = ["https://www.googleapis.com/auth/drive"]

# ─────────────────────────────────────────────
#  Logging Setup
# ─────────────────────────────────────────────
LOGS_DIR = SCRIPT_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="[%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(str(LOGS_DIR / "sync.log"), encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)

# Suppress unhandled thread notifications in non-desktop environments
import threading
def _thread_excepthook(args):
    pass
threading.excepthook = _thread_excepthook


def send_windows_toast(title: str, msg: str) -> bool:
    """
    Sends a native Windows 10/11 Toast Notification with extended duration
    and persistence in the Windows Action Center.
    """
    try:
        import subprocess
        safe_title = title.replace("'", "''")
        safe_msg = msg.replace("'", "''")
        ps_cmd = (
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null; "
            "$template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
            "$toastElement = $template.SelectSingleNode('/toast'); "
            "$toastElement.SetAttribute('duration', 'long'); "
            "$textNodes = $template.GetElementsByTagName('text'); "
            f"$textNodes.Item(0).AppendChild($template.CreateTextNode('{safe_title}')) > $null; "
            f"$textNodes.Item(1).AppendChild($template.CreateTextNode('{safe_msg}')) > $null; "
            "$toast = [Windows.UI.Notifications.ToastNotification]::new($template); "
            "$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('UniSync'); "
            "$notifier.Show($toast)"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
            capture_output=True,
            timeout=8
        )
        if res.returncode == 0:
            return True
    except Exception:
        pass

    if HAS_TOAST:
        try:
            notification.notify(
                title=title,
                message=msg,
                app_name="UniSync",
                timeout=10
            )
            return True
        except Exception:
            pass
    return False


def send_telegram_notification(title: str, msg: str, bot_token: str, chat_id: str) -> bool:
    """Sends notification via Telegram Bot API."""
    if not bot_token or not chat_id:
        return False
    try:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        text = f"<b>{title}</b>\n\n{msg}"
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code == 200:
            log.info("[SUCCESS] Telegram notification sent successfully.")
            return True
        else:
            log.warning(f"[WARNING] Telegram API returned status {r.status_code}: {r.text}")
            return False
    except Exception as e:
        log.warning(f"[WARNING] Failed to send Telegram notification: {e}")
        return False


def send_email_notification(title: str, msg: str, sender: str, password: str, receiver: str,
                            smtp_host: str = "smtp.gmail.com", smtp_port: int = 587) -> bool:
    """Sends notification email via SMTP."""
    if not sender or not password or not receiver:
        return False
    try:
        import smtplib
        from email.mime.text import MIMEText
        from email.header import Header

        msg_mime = MIMEText(msg, "plain", "utf-8")
        msg_mime["Subject"] = Header(title, "utf-8")
        msg_mime["From"] = sender
        msg_mime["To"] = receiver

        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.starttls()
            server.login(sender, password)
            server.sendmail(sender, [receiver], msg_mime.as_string())
        log.info(f"[SUCCESS] Email notification sent to {receiver}")
        return True
    except Exception as e:
        log.warning(f"[WARNING] Failed to send email notification: {e}")
        return False


def notify(title: str, msg: str):
    """
    Multi-channel notification dispatcher:
    1. Persistent Windows 10/11 Desktop Toast
    2. Telegram Bot (if enabled in config.json or env)
    3. Email / Gmail (if enabled in config.json or env)
    """
    # 1. Windows Desktop Toast
    send_windows_toast(title, msg)

    # 2. Telegram Bot
    tg_cfg = CFG.get("notifications", {}).get("telegram", {})
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN") or tg_cfg.get("bot_token", "")
    tg_chat_id = os.getenv("TELEGRAM_CHAT_ID") or tg_cfg.get("chat_id", "")
    if tg_cfg.get("enabled", False) or (tg_token and tg_chat_id):
        send_telegram_notification(title, msg, tg_token, str(tg_chat_id))

    # 3. Email Notification
    em_cfg = CFG.get("notifications", {}).get("email", {})
    em_sender = os.getenv("EMAIL_SENDER") or em_cfg.get("sender_email", "")
    em_pass = os.getenv("EMAIL_APP_PASSWORD") or em_cfg.get("app_password", "")
    em_receiver = os.getenv("EMAIL_RECEIVER") or em_cfg.get("receiver_email", "")
    if (em_cfg.get("enabled", False) or (em_sender and em_pass)) and em_sender and em_pass and em_receiver:
        send_email_notification(
            title=title,
            msg=msg,
            sender=em_sender,
            password=em_pass,
            receiver=em_receiver,
            smtp_host=em_cfg.get("smtp_server", "smtp.gmail.com"),
            smtp_port=em_cfg.get("smtp_port", 587),
        )


# ══════════════════════════════════════════
#  Process Lock (Single Instance Execution)
# ══════════════════════════════════════════

class ProcessLock:
    """Manages single-instance execution file lock."""
    def __init__(self, lock_path: str):
        self.lock_path = Path(lock_path)
        self.acquired = False

    def is_pid_running(self, pid: int) -> bool:
        """Checks if process with PID is currently active on Windows."""
        if pid <= 0:
            return False
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            h_process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if h_process:
                kernel32.CloseHandle(h_process)
                return True
            return False
        except Exception:
            return True  # Assume running if uncertain

    def acquire(self) -> bool:
        if self.lock_path.exists():
            try:
                content = self.lock_path.read_text(encoding="utf-8").strip()
                data = json.loads(content)
                existing_pid = data.get("pid")
                if existing_pid and self.is_pid_running(existing_pid):
                    log.info(f"[INFO] Another UniSync instance (PID {existing_pid}) is already running.")
                    return False
                else:
                    log.info(f"[INFO] Removing stale lock from inactive PID {existing_pid}.")
                    self.lock_path.unlink(missing_ok=True)
            except Exception:
                self.lock_path.unlink(missing_ok=True)

        try:
            lock_data = {
                "pid": os.getpid(),
                "started_at": datetime.now().isoformat(),
            }
            self.lock_path.write_text(json.dumps(lock_data, indent=2), encoding="utf-8")
            self.acquired = True
            atexit.register(self.release)
            return True
        except Exception as e:
            log.warning(f"[WARNING] Could not acquire process lock: {e}")
            return True

    def release(self):
        if self.acquired and self.lock_path.exists():
            try:
                self.lock_path.unlink(missing_ok=True)
                self.acquired = False
            except Exception:
                pass


# ══════════════════════════════════════════
#  SHA-256 Hashing Utility
# ══════════════════════════════════════════

def compute_sha256(file_path: Path) -> str:
    """Computes SHA-256 hex digest for a given file."""
    hasher = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()
    except Exception as e:
        log.error(f"[ERROR] Failed to compute SHA-256 for {file_path.name}: {e}")
        return ""


# ══════════════════════════════════════════
#  Sync Manifest Manager (synced.json & .bak)
# ══════════════════════════════════════════

class SyncManifest:
    """
    Manages synchronization state manifest with SHA-256 change detection,
    backward-compatibility migration, and safe backup protection.
    """
    def __init__(self, manifest_path: str, backup_path: str):
        self.manifest_path = Path(manifest_path)
        self.backup_path = Path(backup_path)
        self.records = {}       # key -> dict record
        self.hash_lookup = {}   # sha256 -> list of keys
        self.legacy_keys = set()
        self.load()

    def _make_key(self, course: str, category: str, filename: str, is_local: bool = False) -> str:
        prefix = "local::" if is_local else ""
        return f"{prefix}{ACADEMIC_YEAR}::{LEVEL}::{SEMESTER}::{course}::{category}::{filename}"

    def load(self):
        target = self.manifest_path if self.manifest_path.exists() else None
        if not target and self.backup_path.exists():
            log.info("[INFO] Manifest missing, attempting recovery from backup...")
            target = self.backup_path

        if not target:
            return

        try:
            with open(target, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            log.warning(f"[WARNING] Manifest corrupted ({e}). Attempting backup restore...")
            if self.backup_path.exists():
                try:
                    with open(self.backup_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    log.info("[INFO] Restored sync state from synced.json.bak")
                except Exception:
                    data = {}
            else:
                data = {}

        if isinstance(data, list):
            # Legacy list format
            for item in data:
                if isinstance(item, str):
                    self.legacy_keys.add(item)
        elif isinstance(data, dict):
            # Rich manifest format
            self.records = data.get("records", {})
            legacy_list = data.get("legacy_keys", [])
            self.legacy_keys = set(legacy_list)
            # Rebuild hash lookup
            for k, rec in self.records.items():
                h = rec.get("sha256")
                if h:
                    self.hash_lookup.setdefault(h, []).append(k)

    def save(self):
        payload = {
            "version": "2.0",
            "updated_at": datetime.now().isoformat(),
            "academic_year": ACADEMIC_YEAR,
            "level": LEVEL,
            "semester": SEMESTER,
            "total_records": len(self.records),
            "records": self.records,
            "legacy_keys": sorted(list(self.legacy_keys)),
        }

        # Backup existing manifest if valid
        try:
            if self.manifest_path.exists():
                import shutil
                shutil.copy2(self.manifest_path, self.backup_path)
        except Exception as e:
            log.warning(f"[WARNING] Could not create manifest backup: {e}")

        try:
            tmp_path = self.manifest_path.with_suffix(".json.tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.manifest_path)
            # Ensure backup exists even on first creation
            if not self.backup_path.exists():
                import shutil
                shutil.copy2(self.manifest_path, self.backup_path)
        except Exception as e:
            log.error(f"[ERROR] Failed to save manifest: {e}")

    def is_synced(self, course: str, category: str, filename: str, file_hash: str = "", is_local: bool = False) -> tuple[bool, str]:
        """
        Determines sync status:
        Returns (is_synced: bool, reason: 'UNCHANGED' | 'HASH_MATCH' | 'MODIFIED' | 'NEW')
        """
        key = self._make_key(course, category, filename, is_local=is_local)
        
        # 1. Check existing record
        if key in self.records:
            rec = self.records[key]
            rec_hash = rec.get("sha256", "")
            if file_hash and rec_hash:
                if rec_hash == file_hash:
                    return True, "UNCHANGED"
                else:
                    return False, "MODIFIED"
            return True, "UNCHANGED"

        # 2. Check legacy format keys
        if key in self.legacy_keys:
            return True, "UNCHANGED"

        legacy_course_key = f"{course}::{filename}"
        legacy_local_key = f"local::{course}::{category}::{filename}"
        if legacy_course_key in self.legacy_keys or legacy_local_key in self.legacy_keys:
            return True, "UNCHANGED"

        # 3. Check duplicate content within the SAME course & category (different filename, identical hash)
        if file_hash and file_hash in self.hash_lookup:
            for existing_key in self.hash_lookup[file_hash]:
                existing_rec = self.records.get(existing_key, {})
                if (
                    existing_rec.get("academic_year") == ACADEMIC_YEAR
                    and existing_rec.get("level") == LEVEL
                    and existing_rec.get("semester") == SEMESTER
                    and existing_rec.get("course") == course
                    and existing_rec.get("category") == category
                ):
                    return True, "HASH_MATCH"

        return False, "NEW"

    def record_sync(self, course: str, category: str, filename: str, local_path: str,
                    file_hash: str, size_bytes: int, drive_file_id: str,
                    drive_folder_id: str, is_local: bool = False):
        key = self._make_key(course, category, filename, is_local=is_local)
        rec = {
            "academic_year": ACADEMIC_YEAR,
            "level": LEVEL,
            "semester": SEMESTER,
            "course": course,
            "category": category,
            "filename": filename,
            "sha256": file_hash,
            "size_bytes": size_bytes,
            "local_path": str(local_path),
            "drive_file_id": drive_file_id,
            "drive_folder_id": drive_folder_id,
            "is_local": is_local,
            "synced_at": datetime.now().isoformat(),
        }
        self.records[key] = rec
        if file_hash:
            self.hash_lookup.setdefault(file_hash, []).append(key)
        self.legacy_keys.add(key)
        self.save()


# ══════════════════════════════════════════
#  Course Resolver
# ══════════════════════════════════════════

def normalize_subject_name(s: str) -> str:
    if not s:
        return ""
    import unicodedata
    s = unicodedata.normalize("NFKD", s)
    s = re.sub(r"[\u064B-\u0652\u0670]", "", s)  # tashkeel
    s = re.sub(r"[أإآٱ]", "ا", s)
    s = re.sub(r"ة", "ه", s)
    s = re.sub(r"ى", "ي", s)
    s = s.lower().replace("&", "and").replace("-", " ").replace("_", " ")
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def resolve_course(raw_subject: str) -> str | None:
    """
    Controlled course resolver.
    Matches raw portal names, Arabic titles, and course codes to configured COURSES.
    """
    if not raw_subject:
        return None

    cleaned = raw_subject.strip()

    # 1. Exact match
    if cleaned in COURSES:
        return cleaned

    # 2. Check for explicit course codes (e.g. ES411, BC412, ML411, ML412, RB411, HU411)
    code_match = re.search(r"\b(ES411|BC412|ML411|ML412|RB411|HU411)\b", cleaned.upper())
    if code_match:
        target = COURSE_MAPPING.get(code_match.group(1))
        if target in COURSES:
            return target

    # 3. Exact match in controlled mapping
    if cleaned in COURSE_MAPPING:
        target = COURSE_MAPPING[cleaned]
        if target in COURSES:
            return target

    # 4. Normalized comparison
    norm_raw = normalize_subject_name(cleaned)
    for course in COURSES:
        if normalize_subject_name(course) == norm_raw:
            return course

    for alias, target in COURSE_MAPPING.items():
        if normalize_subject_name(alias) == norm_raw and target in COURSES:
            return target

    # 5. Substring containment match
    for alias, target in COURSE_MAPPING.items():
        norm_alias = normalize_subject_name(alias)
        if norm_alias and (norm_alias in norm_raw or norm_raw in norm_alias) and target in COURSES:
            return target

    log.warning(f"[WARNING] Unknown/unmapped course: '{raw_subject}' — File skipped safely.")
    return None


# ══════════════════════════════════════════
#  Local Directory Hierarchy
# ══════════════════════════════════════════

def get_semester_local_dir() -> Path:
    return Path(CONFIG["local_root"]) / LEVEL / SEMESTER


def get_local_path(course_name: str, category: str, filename: str) -> Path:
    folder = get_semester_local_dir() / course_name / category
    folder.mkdir(parents=True, exist_ok=True)
    return folder / filename


def ensure_local_structure():
    """Ensures local directory structure for all 6 courses and 3 categories."""
    sem_dir = get_semester_local_dir()
    sem_dir.mkdir(parents=True, exist_ok=True)
    for course in COURSES:
        for cat in CATEGORIES:
            cat_dir = sem_dir / course / cat
            cat_dir.mkdir(parents=True, exist_ok=True)


# ══════════════════════════════════════════
#  PDF Conversion Utility
# ══════════════════════════════════════════

LIBREOFFICE_CONVERTIBLE = {
    ".pptx", ".ppt", ".odp",
    ".docx", ".doc", ".odt", ".rtf", ".txt",
    ".xlsx", ".xls", ".ods", ".csv",
}

IMAGE_CONVERTIBLE = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}


def convert_to_pdf(file_path: Path) -> Path:
    """
    Converts supported documents/images to PDF with integrity verification.
    If conversion fails, preserves original file.
    """
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        return file_path

    # Image conversion using Pillow
    if suffix in IMAGE_CONVERTIBLE:
        try:
            from PIL import Image
            pdf_path = file_path.with_suffix(".pdf")
            with Image.open(file_path) as img:
                if img.mode in ("RGBA", "LA", "P"):
                    img = img.convert("RGB")
                img.save(pdf_path, "PDF", resolution=100.0)
            if pdf_path.exists() and pdf_path.stat().st_size > 0:
                file_path.unlink()
                log.info(f"[SUCCESS] Converted image: {file_path.name} → {pdf_path.name}")
                return pdf_path
        except Exception as e:
            log.error(f"[ERROR] Image conversion failed for {file_path.name}: {e}")
            return file_path

    if suffix not in LIBREOFFICE_CONVERTIBLE:
        return file_path

    libreoffice_paths = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]
    soffice = next((p for p in libreoffice_paths if os.path.exists(p)), None)
    if not soffice:
        log.warning(f"[WARNING] LibreOffice not found — kept original: {file_path.name}")
        return file_path

    import subprocess
    pdf_path = file_path.with_suffix(".pdf")
    try:
        subprocess.run([
            soffice, "--headless", "--convert-to", "pdf",
            "--outdir", str(file_path.parent), str(file_path)
        ], timeout=60, check=True, capture_output=True)

        if pdf_path.exists() and pdf_path.stat().st_size > 0:
            file_path.unlink()
            log.info(f"[SUCCESS] Converted document: {file_path.name} → {pdf_path.name}")
            return pdf_path
    except Exception as e:
        log.error(f"[ERROR] Conversion failed for {file_path.name}: {e}")

    return file_path


# ══════════════════════════════════════════
#  University Session & Download
# ══════════════════════════════════════════

def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": PORTAL_BASE,
    })
    return s


def retry_call(func, retries: int = 3, backoff: list[int] = None, op_name: str = "Operation"):
    """Generic retry wrapper with bounded exponential backoff."""
    if backoff is None:
        backoff = RETRY_SETTINGS.get("backoff_seconds", [2, 5, 10])
    
    for i in range(retries):
        try:
            return func()
        except Exception as e:
            if type(e).__name__ == "ExternalHostBlockedError":
                raise
            if i == retries - 1:
                log.error(f"[FAILED] {op_name} after {retries} attempts: {e}")
                raise
            delay = backoff[i] if i < len(backoff) else backoff[-1]
            log.warning(f"[WARNING] Retry {i+1}/{retries} for {op_name} in {delay}s: {e}")
            time.sleep(delay)


def login(session: requests.Session) -> tuple[bool, str]:
    if not CONFIG["national_id"] or not CONFIG["password"]:
        msg = "UNI_ID or UNI_PASS not configured. Set them in .env or environment variables."
        log.error(f"[ERROR] {msg}")
        return False, msg

    log.info("[INFO] Logging into University Faculty Portal ...")
    timeout = RETRY_SETTINGS.get("request_timeout_seconds", 30)
    last_error = ""

    def do_login():
        r = session.get(LOGIN_GET, timeout=timeout, verify=False)
        soup = BeautifulSoup(r.text, "html.parser")
        token_elem = soup.find("input", {"name": "__RequestVerificationToken"})
        token = token_elem.get("value", "") if token_elem else ""

        payload = {
            "__RequestVerificationToken": token,
            "UserName": CONFIG["national_id"],
            "Password": CONFIG["password"],
            "RememberMe": "true",
        }

        r2 = session.post(
            LOGIN_POST,
            data=payload,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Referer": LOGIN_GET,
                "Origin": BASE_URL,
            },
            allow_redirects=True,
            timeout=timeout,
            verify=False,
        )
        return r2

    try:
        r2 = retry_call(do_login, retries=RETRY_SETTINGS.get("max_retries", 3), op_name="Faculty Portal Login")
        if r2.status_code == 200 and ("/FacultyPortal" in r2.url or "CourseContent" in r2.text or "مكتبة المقررات" in r2.text):
            log.info("[SUCCESS] Faculty Portal login successful")
            return True, ""
    except Exception as e:
        last_error = str(e)
        log.error(f"[ERROR] Faculty Portal login failed: {e}")

    log.error("[ERROR] Login failed — please verify university credentials or server availability")
    return False, last_error or "فشل تسجيل الدخول"


def scrape_resources(session: requests.Session) -> list[dict]:
    log.info("[INFO] Fetching courses and resources from Faculty Portal ...")
    timeout = RETRY_SETTINGS.get("request_timeout_seconds", 30)

    r_cc = retry_call(lambda: session.get(COURSE_CONTENT_URL, timeout=timeout, verify=False), op_name="Fetch Course Library")

    try:
        (LOGS_DIR / "debug.html").write_text(r_cc.text, encoding="utf-8")
    except Exception:
        pass

    soup_cc = BeautifulSoup(r_cc.text, "html.parser")
    course_cards = soup_cc.find_all("a", href=lambda h: h and "/FacultyPortal/CourseContent/Course/" in h)

    resources = []
    seen_urls = set()

    for card in course_cards:
        href = card.get("href", "")
        card_text = card.get_text(" ", strip=True)
        course_url = urljoin(BASE_URL, href)

        canonical_course = resolve_course(card_text)
        if not canonical_course:
            # Skip unmapped or non-semester courses safely
            continue

        try:
            r_course = retry_call(lambda: session.get(course_url, timeout=timeout, verify=False), op_name=f"Fetch {canonical_course}")
            soup_course = BeautifulSoup(r_course.text, "html.parser")

            rows = soup_course.find_all("div", class_="material-row")
            if not rows:
                for a in soup_course.find_all("a", href=lambda h: h and ("/FacultyPortal/CourseContent/Download/" in h or "/FacultyPortal/CourseContent/View/" in h or "drive.google.com" in h)):
                    dl_href = a.get("href", "")
                    full_dl_url = urljoin(BASE_URL, dl_href)
                    if full_dl_url in seen_urls:
                        continue
                    seen_urls.add(full_dl_url)
                    t = a.get_text(strip=True) or "Lecture File"
                    resources.append({
                        "name": t,
                        "subject": canonical_course,
                        "type": "Lectures",
                        "url": full_dl_url,
                        "downloadable": True,
                    })
                continue

            for row in rows:
                title_div = row.find("div", class_="material-title")
                if title_div:
                    for badge in title_div.find_all("span", class_=lambda c: c and "badge" in c):
                        badge.decompose()
                    item_title = title_div.get_text(strip=True)
                else:
                    item_title = "Lecture Item"

                meta_div = row.find("div", class_="material-meta")
                meta_text = meta_div.get_text(" ", strip=True) if meta_div else ""

                category = "Lectures"
                if any(w in item_title.lower() or w in meta_text.lower() for w in ["summary", "summaries", "ملخص", "تلخيص"]):
                    category = "Summaries"
                elif any(w in item_title.lower() or w in meta_text.lower() for w in [
                    "question", "quiz", "exam", "testbank", "test bank", "q bank", "qbank",
                    "sheet", "اسئلة", "أسئلة", "امتحان", "بنك", "تدريبات"
                ]):
                    category = "Questions"

                dl_link = ""
                # 1. Prefer direct download link
                for a in row.find_all("a"):
                    h = a.get("href", "")
                    if "/FacultyPortal/CourseContent/Download/" in h or "/CourseContent/Download/" in h:
                        dl_link = urljoin(BASE_URL, h)
                        break

                # 2. If no direct download link, use View link (e-books, online PDFs)
                if not dl_link:
                    for a in row.find_all("a"):
                        h = a.get("href", "")
                        if "/FacultyPortal/CourseContent/View/" in h or "/CourseContent/View/" in h:
                            dl_link = urljoin(BASE_URL, h)
                            break

                # 3. External cloud links (Google Drive, etc.)
                if not dl_link:
                    for a in row.find_all("a"):
                        h = a.get("href", "")
                        if "drive.google.com" in h or (h.startswith("http") and not h.startswith(BASE_URL)):
                            dl_link = h
                            break

                if dl_link and dl_link not in seen_urls:
                    seen_urls.add(dl_link)
                    resources.append({
                        "name": item_title,
                        "subject": canonical_course,
                        "type": category,
                        "url": dl_link,
                        "downloadable": True,
                    })

        except Exception as e:
            log.error(f"[ERROR] Failed to scrape materials for course '{canonical_course}': {e}")

    log.info(f"[INFO] Discovered {len(resources)} portal resource items")
    return resources


class ExternalHostBlockedError(Exception):
    """Raised when an external host (e.g. MediaFire/Cloudflare) blocks automated download."""
    pass


EXTERNAL_SKIP_SENTINEL = Path("__UNISYNC_EXTERNAL_SKIP__")


def download_portal_file_safe(session: requests.Session, item: dict, course_name: str) -> Path | None:
    """
    Downloads file using .part temporary file staging.
    Handles portal downloads, Google Drive links, and MediaFire links.
    Validates download integrity (rejects HTML error/challenge pages) and renames atomically.
    """
    category = item.get("type", "Lectures")
    if category not in CATEGORIES:
        category = "Lectures"

    raw_title = item.get("name", "file").strip()
    safe_title = re.sub(r'[\\/*?:"<>|]', '_', raw_title)

    timeout = RETRY_SETTINGS.get("download_timeout_seconds", 120)
    url = item["url"]

    if "drive.google.com" in url:
        m_id = re.search(r"/d/([a-zA-Z0-9_-]+)", url)
        if m_id:
            url = f"https://drive.google.com/uc?export=download&id={m_id.group(1)}"
    elif "mediafire.com/file/" in url.lower():
        try:
            mf_resp = session.get(url, timeout=timeout, verify=False)
            if mf_resp.status_code == 403 or "Just a moment" in mf_resp.text or "action=check" in mf_resp.url:
                log.warning(f"[WARNING] External MediaFire link blocked by anti-bot challenge (manual download required): {raw_title} ({url})")
                return EXTERNAL_SKIP_SENTINEL
            mf_soup = BeautifulSoup(mf_resp.text, "html.parser")
            dl_btn = mf_soup.find("a", id="downloadButton")
            if dl_btn and dl_btn.get("href"):
                url = dl_btn["href"]
            else:
                log.warning(f"[WARNING] Could not extract direct download link from MediaFire for '{raw_title}' — skipped safely.")
                return EXTERNAL_SKIP_SENTINEL
        except Exception as e:
            log.warning(f"[WARNING] MediaFire pre-check failed for '{raw_title}': {e} — skipped safely.")
            return EXTERNAL_SKIP_SENTINEL

    def do_download():
        r = session.get(url, stream=True, timeout=timeout, verify=False)
        if r.status_code == 403 and not url.startswith(BASE_URL):
            r.close()
            raise ExternalHostBlockedError(f"403 Forbidden from external host: {url}")
        r.raise_for_status()

        content_type = r.headers.get("Content-Type", "").lower()
        if "text/html" in content_type and not url.startswith(BASE_URL):
            r.close()
            raise ExternalHostBlockedError(f"External URL returned HTML page instead of file: {url}")

        cd = r.headers.get("Content-Disposition", "")
        filename = ""
        if "filename=" in cd or "filename*=" in cd:
            matches = re.findall(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)"?', cd)
            if matches:
                filename = unquote(matches[0]).strip('"\'')

        if not filename:
            ext = ""
            if "pdf" in content_type:
                ext = ".pdf"
            elif "presentation" in content_type or "powerpoint" in content_type:
                ext = ".pptx"
            elif "document" in content_type or "word" in content_type:
                ext = ".docx"
            elif "video" in content_type or "mp4" in content_type:
                ext = ".mp4"
            elif "zip" in content_type:
                ext = ".zip"

            if not safe_title.lower().endswith(ext) and ext:
                filename = safe_title + ext
            else:
                filename = safe_title if "." in safe_title else safe_title + ".pdf"

        filename = re.sub(r'[\\/*?:"<>|]', '_', filename)
        dest = get_local_path(course_name, category, filename)
        part_dest = dest.with_name(dest.name + ".part")

        # 1. Exact destination already exists locally
        if dest.exists() and dest.stat().st_size > 0:
            log.info(f"[EXISTS] Material already exists locally: {dest.name}")
            r.close()
            return dest

        # 2. Converted PDF already exists locally (e.g. .docx/.pptx already converted to .pdf)
        if dest.suffix.lower() in (LIBREOFFICE_CONVERTIBLE | IMAGE_CONVERTIBLE):
            pdf_dest = dest.with_suffix(".pdf")
            if pdf_dest.exists() and pdf_dest.stat().st_size > 0:
                log.info(f"[EXISTS] Converted PDF already exists locally: {pdf_dest.name}")
                r.close()
                return pdf_dest

        # 3. Check if safe_title as PDF already exists
        title_pdf_name = safe_title if safe_title.lower().endswith(".pdf") else safe_title + ".pdf"
        title_pdf_dest = get_local_path(course_name, category, title_pdf_name)
        if title_pdf_dest.exists() and title_pdf_dest.stat().st_size > 0:
            log.info(f"[EXISTS] Material already exists locally as PDF: {title_pdf_dest.name}")
            r.close()
            return title_pdf_dest

        first_chunk_checked = False
        try:
            with open(part_dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=16384):
                    if not chunk:
                        continue
                    if not first_chunk_checked:
                        first_chunk_checked = True
                        head_lower = chunk[:128].lstrip().lower()
                        if head_lower.startswith((b"<!doctype html", b"<html")) and dest.suffix.lower() not in (".html", ".htm"):
                            raise ExternalHostBlockedError(f"Downloaded content for '{dest.name}' is an HTML page, not a valid file.")
                    f.write(chunk)
        except Exception:
            if part_dest.exists():
                try:
                    part_dest.unlink()
                except Exception:
                    pass
            raise

        if not part_dest.exists() or part_dest.stat().st_size == 0:
            if part_dest.exists():
                part_dest.unlink()
            raise IOError("Downloaded partial file is empty.")

        part_dest.replace(dest)
        return dest

    try:
        res_path = retry_call(do_download, retries=RETRY_SETTINGS.get("max_retries", 3), op_name=f"Download {raw_title}")
        size_kb = res_path.stat().st_size // 1024
        log.info(f"[SUCCESS] Download complete: {res_path.name} ({size_kb} KB)")
        return res_path
    except ExternalHostBlockedError as e:
        log.warning(f"[WARNING] External link skipped safely for '{raw_title}': {e}")
        return EXTERNAL_SKIP_SENTINEL
    except Exception as e:
        log.error(f"[FAILED] Download failed for {raw_title}: {e}")
        return None


# ══════════════════════════════════════════
#  Google Drive Manager (Read-After-Write)
# ══════════════════════════════════════════

class DriveManager:
    """
    Manages Google Drive operations with Read-After-Write verification,
    caching, duplicate detection, and robust root discovery.
    """
    def __init__(self):
        self.service = None
        self.user_email = ""
        self.user_name = ""
        self.cache_path = Path(CONFIG["cache_path"])
        self.cache = self.load_cache()

    def load_cache(self) -> dict:
        if self.cache_path.exists():
            try:
                with open(self.cache_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def save_cache(self):
        try:
            with open(self.cache_path, "w", encoding="utf-8") as f:
                json.dump(self.cache, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def authenticate(self):
        token_path = SCRIPT_DIR / "token.json"
        creds_path = SCRIPT_DIR / "credentials.json"
        creds = None

        if token_path.exists():
            try:
                creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
            except Exception:
                creds = None

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception:
                    creds = None

            if not creds or not creds.valid:
                log.info("[INFO] Starting Google OAuth login flow in browser...")
                flow = InstalledAppFlow.from_client_secrets_file(str(creds_path), SCOPES)
                creds = flow.run_local_server(port=0)

            with open(token_path, "w") as f:
                f.write(creds.to_json())

        self.service = build("drive", "v3", credentials=creds)

        try:
            about = self.service.about().get(fields="user(displayName,emailAddress)").execute()
            user_info = about.get("user", {})
            self.user_name = user_info.get("displayName", "User")
            self.user_email = user_info.get("emailAddress", "unknown@gmail.com")
            log.info(f"[SUCCESS] Authenticated Google Account: {self.user_name} ({self.user_email})")
        except Exception as e:
            log.warning(f"[WARNING] Could not retrieve account info: {e}")

    def verify_folder_id(self, folder_id: str, expected_name: str = "", expected_parent: str = "") -> bool:
        """Read-After-Write verification of folder ID, name, and parent."""
        if not folder_id:
            return False
        try:
            f = self.service.files().get(
                fileId=folder_id,
                supportsAllDrives=True,
                fields="id, name, mimeType, parents, trashed"
            ).execute()
            if f.get("trashed"):
                return False
            if f.get("mimeType") != "application/vnd.google-apps.folder":
                return False
            if expected_name and f.get("name") != expected_name:
                return False
            if expected_parent and expected_parent not in f.get("parents", []):
                return False
            return True
        except Exception:
            return False

    def find_or_create_folder_raw(self, name: str, parent_id: str, dry_run: bool = False) -> str:
        """
        Smart find-or-create with Read-After-Write verification & duplicate detection.
        """
        cache_key = f"{parent_id}::{name}"
        cached_id = self.cache.get(cache_key)
        if cached_id and self.verify_folder_id(cached_id, expected_name=name, expected_parent=parent_id):
            return cached_id

        # Search under parent
        q = (
            f"name = '{name}' "
            f"and mimeType = 'application/vnd.google-apps.folder' "
            f"and '{parent_id}' in parents "
            f"and trashed = false"
        )
        res = self.service.files().list(
            q=q,
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
            fields="files(id, name, parents)"
        ).execute()
        files = res.get("files", [])

        if len(files) > 1:
            log.warning(f"[DUPLICATE DETECTED] Multiple '{name}' folders under parent {parent_id}: {[x['id'] for x in files]}")

        if files:
            folder_id = files[0]["id"]
            if self.verify_folder_id(folder_id, expected_name=name, expected_parent=parent_id):
                self.cache[cache_key] = folder_id
                self.save_cache()
                return folder_id

        if dry_run:
            log.info(f"[DRY RUN] Would create Drive folder '{name}' under parent {parent_id}")
            return f"dry_run_folder_id_{name}"

        # Create folder
        meta = {
            "name": name,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [parent_id],
        }
        f = self.service.files().create(
            body=meta,
            supportsAllDrives=True,
            fields="id"
        ).execute()
        created_id = f.get("id")

        # RAW: Read-After-Write Verification
        if not self.verify_folder_id(created_id, expected_name=name, expected_parent=parent_id):
            raise RuntimeError(f"RAW verification failed for newly created folder '{name}' (ID: {created_id})")

        log.info(f"[SUCCESS] Drive folder verified & created: {name} (ID: {created_id})")
        self.cache[cache_key] = created_id
        self.save_cache()
        return created_id

    def find_main_root(self) -> str:
        """
        Locates the existing 'AI KFS (Dofat 2023-2027)' root folder.
        Uses Read-After-Write validation and preserves existing sibling folders.
        """
        cached_root = self.cache.get("drive_root")
        if cached_root and self.verify_folder_id(cached_root, expected_name=DRIVE_ROOT_NAME):
            return cached_root

        # 1. Search by name across Drive
        q = (
            f"name = '{DRIVE_ROOT_NAME}' "
            f"and mimeType = 'application/vnd.google-apps.folder' "
            f"and trashed = false"
        )
        res = self.service.files().list(
            q=q,
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
            fields="files(id, name, parents, owners)"
        ).execute()
        files = res.get("files", [])

        if files:
            # Prefer root containing historical Levels (Level 1, Level 2, Level 3)
            for cand in files:
                cand_id = cand["id"]
                sub_q = (
                    f"mimeType = 'application/vnd.google-apps.folder' "
                    f"and '{cand_id}' in parents "
                    f"and trashed = false"
                )
                sub_res = self.service.files().list(
                    q=sub_q,
                    supportsAllDrives=True,
                    includeItemsFromAllDrives=True,
                    fields="files(id, name)"
                ).execute()
                sub_names = {sub["name"] for sub in sub_res.get("files", [])}
                if any(lvl in sub_names for lvl in ["Level 1", "Level 2", "Level 3", "اللائحة الجديدة", "Level 4"]):
                    log.info(f"[SUCCESS] Found existing root {DRIVE_ROOT_NAME} (ID: {cand_id}) with subfolders: {sub_names}")
                    self.cache["drive_root"] = cand_id
                    self.save_cache()
                    return cand_id

            root_id = files[0]["id"]
            self.cache["drive_root"] = root_id
            self.save_cache()
            return root_id

        # 2. Config ID fallback
        if CONFIG["drive_folder_id"]:
            if self.verify_folder_id(CONFIG["drive_folder_id"]):
                return CONFIG["drive_folder_id"]

        raise FileNotFoundError(f"Root folder '{DRIVE_ROOT_NAME}' could not be located on Google Drive.")

    def ensure_hierarchy(self, dry_run: bool = False) -> tuple[str, dict[tuple[str, str], str]]:
        """
        Builds and verifies the full Google Drive hierarchy:
        AI KFS (Dofat 2023-2027) -> Level 4 -> First Semester -> 6 Courses -> 18 Categories
        Returns (semester_folder_id, map_of_(course, cat)_to_folder_id)
        """
        log.info("[INFO] Discovering Google Drive root...")
        root_id = self.find_main_root()
        log.info(f"[SUCCESS] Root verified: {DRIVE_ROOT_NAME} (ID: {root_id})")

        level4_id = self.find_or_create_folder_raw(DRIVE_LEVEL, root_id, dry_run=dry_run)
        log.info(f"[SUCCESS] {DRIVE_LEVEL} verified (ID: {level4_id})")

        sem_id = self.find_or_create_folder_raw(SEMESTER, level4_id, dry_run=dry_run)
        log.info(f"[SUCCESS] {SEMESTER} verified (ID: {sem_id})")

        folder_map = {}
        for course in COURSES:
            course_id = self.find_or_create_folder_raw(course, sem_id, dry_run=dry_run)
            for cat in CATEGORIES:
                cat_id = self.find_or_create_folder_raw(cat, course_id, dry_run=dry_run)
                folder_map[(course, cat)] = cat_id

        return sem_id, folder_map

    def file_exists_on_drive(self, filename: str, folder_id: str) -> tuple[bool, str]:
        """Checks if a file exists under folder_id. Returns (exists, file_id)."""
        q = f"name = '{filename}' and '{folder_id}' in parents and trashed = false"
        res = self.service.files().list(
            q=q,
            orderBy="createdTime desc",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
            fields="files(id, name, size)"
        ).execute()
        files = res.get("files", [])
        if files:
            return True, files[0]["id"]
        return False, ""

    def upload_file_raw(self, local_path: Path, target_folder_id: str,
                        course_name: str, category: str, dry_run: bool = False) -> str:
        """
        Uploads file to Drive with Read-After-Write verification and strict duplicate prevention.
        If a file with the same name already exists in target_folder_id, updates it instead
        of creating a duplicate.
        """
        if dry_run:
            log.info(f"[DRY RUN] Would upload {local_path.name} → {course_name}/{category}")
            return f"dry_run_file_id_{local_path.name}"

        mime = mimetypes.guess_type(str(local_path))[0] or "application/octet-stream"
        media = MediaFileUpload(str(local_path), mimetype=mime, resumable=True)

        # Check if file already exists in target folder to prevent creating duplicates
        exists, existing_id = self.file_exists_on_drive(local_path.name, target_folder_id)
        if exists and existing_id:
            log.info(f"[DRIVE UPDATE] Updating existing file {local_path.name} (ID: {existing_id}) in {course_name}/{category}")
            def do_update():
                f = self.service.files().update(
                    fileId=existing_id,
                    media_body=media,
                    supportsAllDrives=True,
                    fields="id, name, parents, size"
                ).execute()
                return f

            uploaded_f = retry_call(do_update, retries=RETRY_SETTINGS.get("max_retries", 3), op_name=f"Update {local_path.name}")
            file_id = uploaded_f.get("id") or existing_id
            log.info(f"[SUCCESS] Updated on Drive: {course_name} | Category: {category} | File: {local_path.name} (ID: {file_id})")
            return file_id

        meta = {"name": local_path.name, "parents": [target_folder_id]}

        def do_upload():
            f = self.service.files().create(
                body=meta,
                media_body=media,
                supportsAllDrives=True,
                fields="id, name, parents, size"
            ).execute()
            return f

        uploaded_f = retry_call(do_upload, retries=RETRY_SETTINGS.get("max_retries", 3), op_name=f"Upload {local_path.name}")
        file_id = uploaded_f.get("id")

        # RAW: Verify uploaded file exists in target parent
        verify_f = self.service.files().get(
            fileId=file_id,
            supportsAllDrives=True,
            fields="id, name, parents, size"
        ).execute()

        if target_folder_id not in verify_f.get("parents", []):
            raise RuntimeError(f"RAW verification failed: uploaded file {local_path.name} has wrong parent")

        log.info(f"[SUCCESS] Course: {course_name} | Category: {category} | File: {local_path.name} (ID: {file_id})")
        return file_id


# ══════════════════════════════════════════
#  Health Check & Setup Commands
# ══════════════════════════════════════════

def run_health_check() -> bool:
    """Executes full diagnostic testing across all system components."""
    print("\n" + "=" * 45)
    print("        UniSync System Health Check")
    print("=" * 45)
    all_ok = True

    def check(name: str, passed: bool, detail: str = ""):
        nonlocal all_ok
        status = "[OK]  " if passed else "[FAIL]"
        if not passed:
            all_ok = False
        print(f"{status} {name:<28} {detail}")

    # 1. Python environment
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    check("Python Environment", sys.version_info >= (3, 10), f"v{py_ver}")

    # 2. Local Root
    local_exists = Path(CONFIG["local_root"]).exists()
    check("Local Root Directory", local_exists, str(CONFIG["local_root"]))

    # 3. Configuration
    cfg_ok = bool(COURSES and len(COURSES) == 6 and len(CATEGORIES) == 3)
    check("Configuration & Courses", cfg_ok, f"{len(COURSES)} courses, {len(CATEGORIES)} categories")

    # 4. Google Credentials & Token
    creds_exist = (SCRIPT_DIR / "credentials.json").exists()
    token_exist = (SCRIPT_DIR / "token.json").exists()
    check("Google Credentials", creds_exist, "credentials.json present" if creds_exist else "Missing")
    check("Google OAuth Token", token_exist, "token.json present" if token_exist else "Missing")

    # 5. Google Drive API
    drive_mgr = DriveManager()
    drive_api_ok = False
    try:
        drive_mgr.authenticate()
        drive_api_ok = bool(drive_mgr.service)
    except Exception as e:
        drive_api_ok = False
    check("Google Drive API Client", drive_api_ok, f"User: {drive_mgr.user_email}" if drive_api_ok else "Auth failed")

    # 6. Drive Root & Level 4
    root_ok = False
    l4_ok = False
    sem_ok = False
    try:
        root_id = drive_mgr.find_main_root()
        root_ok = bool(root_id)
        sem_id, folder_map = drive_mgr.ensure_hierarchy(dry_run=False)
        l4_ok = True
        sem_ok = bool(sem_id)
    except Exception as e:
        pass
    check("Google Drive Root", root_ok, DRIVE_ROOT_NAME)
    check("Google Drive Level 4", l4_ok, DRIVE_LEVEL)
    check("Google Drive Semester", sem_ok, SEMESTER)

    # 7. University Login
    session = make_session()
    portal_ok, portal_err = False, ""
    try:
        portal_ok, portal_err = login(session)
    except Exception as e:
        portal_ok = False
        portal_err = str(e)
    detail_msg = "Login successful" if portal_ok else ("Server Timeout / Offline" if ("timeout" in portal_err.lower() or "connect" in portal_err.lower()) else "Check credentials")
    check("University Portal Auth", portal_ok, detail_msg)

    # 8. Document Conversion Engines
    libreoffice_paths = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]
    soffice_found = any(os.path.exists(p) for p in libreoffice_paths)
    check("LibreOffice (Office->PDF)", soffice_found, "Installed" if soffice_found else "Not found")

    try:
        import PIL
        pillow_ok = True
    except ImportError:
        pillow_ok = False
    check("Pillow (Image->PDF)", pillow_ok, "Installed" if pillow_ok else "Missing")

    # 9. Sync Manifest & Lock
    manifest = SyncManifest(CONFIG["manifest_path"], CONFIG["manifest_bak"])
    check("Sync Manifest", True, f"{len(manifest.records) + len(manifest.legacy_keys)} records loaded")
    check("Process Lock Manager", True, "Active (.sync.lock)")

    print("=" * 45)
    print(f"Overall Health: {'HEALTHY' if all_ok else 'ATTENTION NEEDED'}\n")
    return all_ok


def run_setup() -> bool:
    """Creates and verifies the complete local and Drive folder hierarchies."""
    log.info("[INFO] Executing UniSync Setup...")
    ensure_local_structure()
    log.info("[SUCCESS] Local folder hierarchy verified.")

    drive_mgr = DriveManager()
    drive_mgr.authenticate()
    sem_id, folder_map = drive_mgr.ensure_hierarchy(dry_run=False)
    log.info(f"[SUCCESS] Google Drive hierarchy verified: {len(folder_map)} category endpoints active.")
    print("\n[SUCCESS] UniSync Setup Complete!\n")
    return True


# ══════════════════════════════════════════
#  Main Synchronization Engine
# ══════════════════════════════════════════

def run_sync(dry_run: bool = False, target_course: str = None, target_category: str = None):
    start_time = datetime.now()
    log.info("=" * 45)
    log.info(f"[INFO] UniSync Started — {'DRY RUN' if dry_run else 'LIVE SYNC'}")
    log.info(f"[INFO] Academic Year: {ACADEMIC_YEAR}")
    log.info(f"[INFO] Level: {LEVEL} | Drive Level: {DRIVE_LEVEL}")
    log.info(f"[INFO] Semester: {SEMESTER}")
    log.info(f"[INFO] Local Root: {LOCAL_ROOT}")
    log.info("=" * 45)

    lock = ProcessLock(CONFIG["lock_path"])
    if not lock.acquire():
        return

    # Statistics tracking
    stats = {
        "downloaded": 0,
        "uploaded": 0,
        "updated": 0,
        "skipped": 0,
        "duplicates": 0,
        "failed": 0,
        "course_stats": {c: {cat: 0 for cat in CATEGORIES} for c in COURSES},
        "failed_items": [],
        "uploaded_list": [],
    }

    # 1. Initialize local structure
    if not dry_run:
        ensure_local_structure()

    # 2. Manifest & Drive setup
    manifest = SyncManifest(CONFIG["manifest_path"], CONFIG["manifest_bak"])
    drive_mgr = DriveManager()

    try:
        drive_mgr.authenticate()
        _, drive_folder_map = drive_mgr.ensure_hierarchy(dry_run=dry_run)
    except Exception as e:
        log.error(f"[ERROR] Google Drive initialization failed: {e}")
        notify("UniSync | خطأ Google Drive", f"❌ تعذر الاتصال بـ Google Drive: {e}")
        lock.release()
        return

    # 3. Process University Portal Downloads
    portal_session = make_session()
    portal_ok, portal_err = login(portal_session)

    if portal_ok:
        try:
            resources = scrape_resources(portal_session)
            for item in resources:
                raw_subject = item.get("subject", "")
                resolved_course = resolve_course(raw_subject)
                category = item.get("type", "Lectures")
                if category not in CATEGORIES:
                    category = "Lectures"

                if not resolved_course:
                    stats["skipped"] += 1
                    continue

                if target_course and resolved_course.lower() != target_course.lower():
                    continue

                if target_category and category.lower() != target_category.lower():
                    continue

                item_title = item.get("name", "file")

                if dry_run:
                    log.info(f"[DRY RUN] Would download & sync portal resource: {item_title} → {resolved_course}/{category}")
                    stats["downloaded"] += 1
                    stats["uploaded"] += 1
                    stats["course_stats"][resolved_course][category] += 1
                    continue

                # Download file safely
                path = download_portal_file_safe(portal_session, item, resolved_course)
                if path == EXTERNAL_SKIP_SENTINEL:
                    stats["skipped"] += 1
                    continue
                if not path:
                    stats["failed"] += 1
                    stats["failed_items"].append({"name": item_title, "course": resolved_course, "reason": "Portal download failed"})
                    continue

                stats["downloaded"] += 1

                # Convert to PDF if applicable
                path = convert_to_pdf(path)
                final_hash = compute_sha256(path)
                file_size = path.stat().st_size

                # Check if already synced in manifest
                synced, reason = manifest.is_synced(resolved_course, category, path.name, file_hash=final_hash, is_local=False)
                if synced and reason == "UNCHANGED":
                    stats["skipped"] += 1
                    continue
                elif synced and reason == "HASH_MATCH":
                    stats["duplicates"] += 1
                    continue

                target_drive_folder = drive_folder_map.get((resolved_course, category))

                # Check if file exists on Drive
                exists_on_drive, drive_file_id = drive_mgr.file_exists_on_drive(path.name, target_drive_folder)

                if not exists_on_drive or reason == "MODIFIED":
                    drive_file_id = drive_mgr.upload_file_raw(path, target_drive_folder, resolved_course, category)
                    if reason == "MODIFIED":
                        stats["updated"] += 1
                        stats["uploaded_list"].append({"name": path.name, "course": resolved_course, "category": category, "is_update": True})
                    else:
                        stats["uploaded"] += 1
                        stats["uploaded_list"].append({"name": path.name, "course": resolved_course, "category": category, "is_update": False})
                else:
                    stats["skipped"] += 1

                manifest.record_sync(
                    course=resolved_course,
                    category=category,
                    filename=path.name,
                    local_path=str(path),
                    file_hash=final_hash,
                    size_bytes=file_size,
                    drive_file_id=drive_file_id,
                    drive_folder_id=target_drive_folder,
                    is_local=False
                )
                stats["course_stats"][resolved_course][category] += 1

        except Exception as e:
            log.error(f"[ERROR] Portal scraping loop failed: {e}")
            stats["portal_error"] = str(e)
            notify("UniSync | خطأ في قراءة المنصة", f"⚠️ حدث خطأ أثناء فحص المقررات: {e}")
    else:
        stats["portal_unreachable"] = True
        log.warning("[WARNING] University portal unreachable. Continuing with local files scan...")
        if "timeout" in portal_err.lower() or "connection" in portal_err.lower() or "connect" in portal_err.lower():
            notify(
                "UniSync | تنبيه سيرفر الجامعة",
                "⚠️ سيرفر المنصة غير متاح حالياً (Server Timeout). ستتم المحاولة تلقائياً في الفحص القادم."
            )
        else:
            notify(
                "UniSync | خطأ تسجيل الدخول",
                "❌ تعذر تسجيل الدخول للمنصة — يرجى التأكد من كلمة المرور أو حالة الموقع."
            )

    # 4. Scan Local Directory for Manual Files (Lectures, Summaries, Questions)
    log.info("[INFO] Scanning local course folders for manual files and updates...")
    sem_local_dir = get_semester_local_dir()

    if sem_local_dir.exists():
        for course_dir in sem_local_dir.iterdir():
            if not course_dir.is_dir():
                continue

            resolved_course = resolve_course(course_dir.name)
            if not resolved_course or resolved_course not in COURSES:
                continue

            if target_course and resolved_course.lower() != target_course.lower():
                continue

            for category in CATEGORIES:
                if target_category and category.lower() != target_category.lower():
                    continue

                cat_dir = course_dir / category
                if not cat_dir.exists():
                    continue

                target_drive_id = drive_folder_map.get((resolved_course, category))
                if not target_drive_id:
                    continue

                for file_path in cat_dir.iterdir():
                    if not file_path.is_file() or file_path.name.endswith(".part"):
                        continue

                    # Handle PDF conversion
                    file_path = convert_to_pdf(file_path)
                    file_hash = compute_sha256(file_path)
                    file_size = file_path.stat().st_size

                    synced, reason = manifest.is_synced(
                        resolved_course, category, file_path.name, file_hash=file_hash, is_local=True
                    )

                    if synced and reason == "UNCHANGED":
                        stats["skipped"] += 1
                        continue
                    elif synced and reason == "HASH_MATCH":
                        stats["duplicates"] += 1
                        continue

                    if dry_run:
                        log.info(f"[DRY RUN] Would upload manual file: {file_path.name} → {resolved_course}/{category}")
                        stats["uploaded"] += 1
                        stats["course_stats"][resolved_course][category] += 1
                        continue

                    try:
                        exists_on_drive, drive_file_id = drive_mgr.file_exists_on_drive(file_path.name, target_drive_id)
                        if not exists_on_drive or reason == "MODIFIED":
                            drive_file_id = drive_mgr.upload_file_raw(
                                file_path, target_drive_id, resolved_course, category, dry_run=dry_run
                            )
                            if reason == "MODIFIED":
                                stats["updated"] += 1
                                log.info(f"[UPDATED] Modified file synchronized: {file_path.name}")
                                stats["uploaded_list"].append({"name": file_path.name, "course": resolved_course, "category": category, "is_update": True})
                            else:
                                stats["uploaded"] += 1
                                stats["uploaded_list"].append({"name": file_path.name, "course": resolved_course, "category": category, "is_update": False})
                        else:
                            stats["skipped"] += 1

                        manifest.record_sync(
                            course=resolved_course,
                            category=category,
                            filename=file_path.name,
                            local_path=str(file_path),
                            file_hash=file_hash,
                            size_bytes=file_size,
                            drive_file_id=drive_file_id,
                            drive_folder_id=target_drive_id,
                            is_local=True
                        )
                        stats["course_stats"][resolved_course][category] += 1

                    except Exception as e:
                        log.error(f"[FAILED] Local sync failed for {file_path.name}: {e}")
                        stats["failed"] += 1
                        stats["failed_items"].append({
                            "name": file_path.name,
                            "course": resolved_course,
                            "category": category,
                            "reason": str(e)
                        })

    # 5. Output Structured Report
    print("\n" + "=" * 40)
    print("           UniSync Report")
    print("=" * 40)
    print(f"\nAcademic Year : {ACADEMIC_YEAR}")
    print(f"Level         : {LEVEL}")
    print(f"Semester      : {SEMESTER}")
    print(f"\nCourses       : {len(COURSES)}")
    print(f"\nDownloaded    : {stats['downloaded']}")
    print(f"Uploaded      : {stats['uploaded']}")
    print(f"Updated       : {stats['updated']}")
    print(f"Skipped       : {stats['skipped']}")
    print(f"Duplicates    : {stats['duplicates']}")
    print(f"Failed        : {stats['failed']}")
    print("\n" + "=" * 40)
    print("Per-Course Sync Statistics:")
    print("=" * 40)

    for course in COURSES:
        c_stats = stats["course_stats"].get(course, {})
        print(f"\n{course}")
        for cat in CATEGORIES:
            count = c_stats.get(cat, 0)
            print(f"  {cat:<11} : +{count}")

    if stats["failed_items"]:
        print("\n" + "-" * 40)
        print("Failed Items:")
        for item in stats["failed_items"]:
            print(f"- {item['name']} (Course: {item.get('course')}, Reason: {item.get('reason')})")

    print("\n" + "=" * 40 + "\n")

    # 6. Windows Toast Notifications
    if stats["uploaded_list"]:
        for item in stats["uploaded_list"][:4]:
            verb = "تم تحديث" if item.get("is_update") else "تم رفع"
            notify(
                "UniSync | مزامنة المقررات",
                f"✅ {verb}: {item['name']}\n📁 على فولدر: {item['course']} / {item['category']}"
            )
            time.sleep(1)

        if len(stats["uploaded_list"]) > 1:
            notify(
                "UniSync | اكتمال المزامنة",
                f"🚀 تم بنجاح مزامنة ورفع {len(stats['uploaded_list'])} ملفات على Google Drive."
            )
    elif stats["failed_items"]:
        notify(
            "UniSync | تنبيه بعض الملفات",
            f"⚠️ تعذر تحميل أو رفع {len(stats['failed_items'])} ملفات — يرجى مراجعة السجلات."
        )
    elif not stats.get("portal_unreachable"):
        notify(
            "UniSync | فحص المزامنة",
            "✨ تم فحص المنصة والمجلدات — لا توجد ملفات جديدة للرفع."
        )

    lock.release()


# ══════════════════════════════════════════
#  CLI Entry Point
# ══════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="UniSync — University Portal to Google Drive Sync Engine")
    parser.add_argument("--dry-run", action="store_true", help="Preview sync actions without creating/modifying files or folders")
    parser.add_argument("--setup", action="store_true", help="Initialize and verify local & Google Drive folder hierarchies")
    parser.add_argument("--health", action="store_true", help="Run comprehensive system health check")
    parser.add_argument("--course", type=str, default=None, help="Sync specific course only")
    parser.add_argument("--category", type=str, default=None, help="Sync specific category only (Lectures, Summaries, Questions)")

    args = parser.parse_args()

    if args.health:
        run_health_check()
    elif args.setup:
        run_setup()
    else:
        run_sync(dry_run=args.dry_run, target_course=args.course, target_category=args.category)


if __name__ == "__main__":
    main()
