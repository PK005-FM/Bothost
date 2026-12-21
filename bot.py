#!/usr/bin/env python3
"""
⚡ PK PYTHON CLOUD HOST V5 — Complete Commercial Flask + Telegram Bot Hosting Platform.
Owner: @PKFM005

All-in-One V5 Edition:
  • Full Web Dashboard + In-Browser Code Editor + Live SSE Console + Web Admin Panel
  • Clean Telegram Reply Keyboard UX (UPLOAD, MY FILES, SUBSCRIPTION, HISTORY, ACTIVE PLANS, UPDATES, FREE TRIAL, OWNER)
  • 3 Hours Free Trial for new/unsubscribed users
  • Subscription Plans: 1 Month (₹50), 2 Months (₹99), 3 Months (₹139)
  • Last-5-Days Renewal Lock + IST 6 AM / 12 PM / 6 PM Daily Renewal Reminders
  • Direct UPI Payment Request -> Instant Owner Approval Alert with Inline Buttons + Double-Approval Lock
  • Auto Package Installer on Upload/Approval (OCR/Tesseract, CV2, Pyrogram, Telebot, Requests, etc.)
  • Customer File Inspector (Admin can inspect any customer's code/files & download ZIP)
  • System Life Monitor (/admin -> System Life) showing live Server CPU, RAM, Disk, Uptime & EVERY running bot's PID, RAM, CPU, Owner, Uptime + Stop/Restart/Logs controls
  • Admin Gift Plan & Revoke Gift option
  • Complete ZIP Backup (DB + All Customer Projects) + Daily Telegram Auto-Send & 1-Click Restore
  • Strict Super Admin Protection (OWNER_ID cannot be demoted/removed)

Run:
    pip install -r requirements.txt
    BOT_TOKEN=xxx OWNER_ID=123456 OWNER_USERNAME=PKFM005 UPI_ID=pkfm005@upi python flashweb_v5.py
"""

import os, sys, re, ast, io, json, time, uuid, signal, shutil, sqlite3, subprocess
import threading, zipfile, asyncio, secrets, traceback
from pathlib import Path
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from functools import wraps
from contextlib import contextmanager

from flask import (Flask, request, session, g, redirect, url_for, jsonify,
                   send_file, abort, Response, stream_with_context)
from werkzeug.security import generate_password_hash, check_password_hash

try:
    from telegram import (Update, InlineKeyboardButton, InlineKeyboardMarkup,
                          ReplyKeyboardMarkup, KeyboardButton)
    from telegram.ext import (ApplicationBuilder, CommandHandler, CallbackQueryHandler,
                              ContextTypes, MessageHandler, filters)
    TG_AVAILABLE = True
except ImportError:
    TG_AVAILABLE = False

try:
    import psutil
    PSUTIL = True
except ImportError:
    PSUTIL = False


# ─────────────────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────────────────
BASE_DIR     = Path(__file__).parent.resolve()
DATA_DIR     = BASE_DIR / "pch_data"
PROJECTS_DIR = DATA_DIR / "projects"
VENVS_DIR    = DATA_DIR / "venvs"
LOGS_DIR     = DATA_DIR / "logs"
BACKUPS_DIR  = DATA_DIR / "backups"
UPLOADS_DIR  = DATA_DIR / "uploads"
DB_PATH      = DATA_DIR / "pch.db"
SECRET_FILE  = DATA_DIR / "secret.key"

for d in (DATA_DIR, PROJECTS_DIR, VENVS_DIR, LOGS_DIR, BACKUPS_DIR, UPLOADS_DIR):
    d.mkdir(parents=True, exist_ok=True)

HOST           = os.environ.get("PCH_HOST", "0.0.0.0")
PORT           = int(os.environ.get("PORT") or os.environ.get("PCH_PORT", "5000"))
PUBLIC_URL     = os.environ.get("PUBLIC_URL", f"http://127.0.0.1:{PORT}").rstrip("/")
OWNER_USER     = os.environ.get("OWNER_USERNAME", "PKFM005")
BOT_TOKEN      = os.environ.get("BOT_TOKEN", "")
OWNER_ID       = str(os.environ.get("OWNER_ID", "")).strip()
UPI_ID         = os.environ.get("UPI_ID", "pkfm005@upi")
UPDATES_URL    = os.environ.get("UPDATES_URL", "https://t.me/PKFM005")
MAX_PY_MB      = 10
MAX_ZIP_MB     = 25
MAX_UPLOAD_MB  = 50
MAX_EXTRACT_MB = 200
MAX_FILES_ZIP  = 500
PIP_TIMEOUT    = 300
VENV_TIMEOUT   = 120
BOOT_TIME      = time.time()
IST            = ZoneInfo("Asia/Kolkata")
IS_TERMUX      = "com.termux" in os.environ.get("PREFIX", "") or "ANDROID_ROOT" in os.environ

if SECRET_FILE.exists():
    SECRET_KEY = SECRET_FILE.read_text().strip()
else:
    SECRET_KEY = secrets.token_hex(32)
    SECRET_FILE.write_text(SECRET_KEY)
    try:
        os.chmod(SECRET_FILE, 0o600)
    except Exception:
        pass

STDLIB = set(sys.builtin_module_names) | {
    "os","sys","re","json","time","datetime","math","random","string","io","typing",
    "abc","asyncio","threading","subprocess","hashlib","hmac","base64","binascii",
    "struct","pickle","copy","itertools","functools","collections","pathlib","shutil",
    "tempfile","glob","csv","sqlite3","socket","ssl","select","signal","logging",
    "traceback","warnings","uuid","secrets","statistics","decimal","fractions",
    "unittest","urllib","http","email","xml","html","calendar","zoneinfo","contextlib",
    "dataclasses","enum","inspect","importlib","platform","sysconfig","webbrowser",
    "ctypes","mmap","queue","weakref","array","bisect","heapq","operator","types",
    "copyreg","atexit","gc","getpass","pwd","stat","fcntl","termios","tty",
}

IMPORT_TO_PIP = {
    "telebot":"pyTelegramBotAPI","telegram":"python-telegram-bot","pyrogram":"Pyrogram",
    "tgcrypto":"TgCrypto","PIL":"Pillow","cv2":"opencv-python-headless",
    "pytesseract":"pytesseract","easyocr":"easyocr","paddleocr":"paddleocr",
    "pdf2image":"pdf2image","gtts":"gTTS","speech_recognition":"SpeechRecognition",
    "bs4":"beautifulsoup4","requests_html":"requests-html","selenium":"selenium",
    "yaml":"PyYAML","dotenv":"python-dotenv","toml":"toml","Crypto":"pycryptodome",
    "Cryptodome":"pycryptodomex","jwt":"PyJWT","nacl":"PyNaCl",
    "dateutil":"python-dateutil","pytz":"pytz","discord":"discord.py",
    "yt_dlp":"yt-dlp","youtube_dl":"youtube-dl","moviepy":"moviepy",
    "sklearn":"scikit-learn","pandas":"pandas","numpy":"numpy","dns":"dnspython",
    "websocket":"websocket-client","websockets":"websockets","serial":"pyserial",
    "aiohttp":"aiohttp","httpx":"httpx","socks":"PySocks","sockshandler":"PySocks",
    "pymongo":"pymongo","motor":"motor","redis":"redis",
    "mysql":"mysql-connector-python","psycopg2":"psycopg2-binary","flask":"Flask",
    "fastapi":"fastapi","uvicorn":"uvicorn","aiofiles":"aiofiles","jinja2":"Jinja2",
    "django":"Django","colorama":"colorama","tqdm":"tqdm","loguru":"loguru","rich":"rich",
    "faker":"Faker","pyfiglet":"pyfiglet","emoji":"emoji","humanize":"humanize",
    "aiosqlite":"aiosqlite","aioredis":"aioredis","celery":"celery",
    "docx":"python-docx","openpyxl":"openpyxl","xlrd":"xlrd","PyPDF2":"PyPDF2",
    "fitz":"PyMuPDF","pydub":"pydub","soundfile":"soundfile","magic":"python-magic",
    "pycountry":"pycountry","qrcode":"qrcode","shortuuid":"shortuuid",
    "nanoid":"nanoid","psutil":"psutil","requests":"requests",
}

DANGEROUS_PATTERNS = [
    r"rm\s+-rf\s+/", r"pch_data", r"pch\.db", r"secret\.key",
    r"os\.environ\s*\[\s*['\"](BOT_TOKEN|OWNER_ID|SECRET_KEY)['\"]\s*\]",
    r"shutil\.rmtree\s*\(\s*['\"]/['\"]",
]

def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def now_dt():
    return datetime.now(timezone.utc)


# ─────────────────────────────────────────────────────────────────────────────
# DATABASE — Schema + Safe Migrations
# ─────────────────────────────────────────────────────────────────────────────
SCHEMA_BASE = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  email TEXT,
  password_hash TEXT NOT NULL,
  telegram_id TEXT UNIQUE,
  is_admin INTEGER DEFAULT 0,
  suspended INTEGER DEFAULT 0,
  plan TEXT DEFAULT 'none',
  plan_expires_at TEXT,
  trial_used INTEGER DEFAULT 0,
  is_gifted INTEGER DEFAULT 0,
  max_projects INTEGER DEFAULT 0,
  created_at TEXT NOT NULL,
  last_login TEXT
);
CREATE TABLE IF NOT EXISTS plans(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  days INTEGER NOT NULL,
  price_inr INTEGER NOT NULL,
  max_projects INTEGER NOT NULL,
  auto_restart INTEGER DEFAULT 1,
  active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS payment_requests(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  plan_code TEXT NOT NULL,
  amount_inr INTEGER NOT NULL,
  utr_ref TEXT NOT NULL,
  status TEXT DEFAULT 'pending',
  reviewed_by INTEGER,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS projects(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  description TEXT,
  entry_point TEXT,
  directory TEXT NOT NULL,
  status TEXT DEFAULT 'stopped',
  pid INTEGER,
  exit_code INTEGER,
  auto_restart INTEGER DEFAULT 1,
  last_error TEXT,
  started_at TEXT,
  created_at TEXT NOT NULL,
  approval_status TEXT DEFAULT 'pending',
  reviewed_by INTEGER,
  reviewed_at TEXT,
  review_notes TEXT,
  rejection_reason TEXT,
  original_filename TEXT,
  upload_size INTEGER DEFAULT 0,
  submitted_at TEXT,
  file_ext TEXT,
  pkg_status TEXT DEFAULT 'pending'
);
CREATE TABLE IF NOT EXISTS project_packages(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  package TEXT NOT NULL,
  installed INTEGER DEFAULT 0,
  installed_at TEXT
);
CREATE TABLE IF NOT EXISTS env_vars(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  key TEXT NOT NULL,
  value TEXT NOT NULL,
  UNIQUE(project_id, key)
);
CREATE TABLE IF NOT EXISTS deployment_logs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL,
  action TEXT NOT NULL,
  detail TEXT,
  success INTEGER DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS admin_logs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  admin_id TEXT NOT NULL,
  action TEXT NOT NULL,
  target TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS support_tickets(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  subject TEXT NOT NULL,
  status TEXT DEFAULT 'open',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ticket_messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ticket_id INTEGER NOT NULL REFERENCES support_tickets(id) ON DELETE CASCADE,
  sender_id INTEGER NOT NULL,
  is_admin INTEGER DEFAULT 0,
  message TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings(
  key TEXT PRIMARY KEY,
  value TEXT
);
CREATE TABLE IF NOT EXISTS approval_history(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  admin_id INTEGER,
  old_status TEXT,
  new_status TEXT NOT NULL,
  notes TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_projects_user ON projects(user_id);
CREATE INDEX IF NOT EXISTS idx_logs_proj ON deployment_logs(project_id);
CREATE INDEX IF NOT EXISTS idx_envs_proj ON env_vars(project_id);
CREATE INDEX IF NOT EXISTS idx_users_tg ON users(telegram_id);
"""

MIGRATION_COLUMNS = [
    ("users", "plan_expires_at", "TEXT"),
    ("users", "trial_used", "INTEGER DEFAULT 0"),
    ("users", "is_gifted", "INTEGER DEFAULT 0"),
    ("projects", "approval_status", "TEXT DEFAULT 'pending'"),
    ("projects", "reviewed_by", "INTEGER"),
    ("projects", "reviewed_at", "TEXT"),
    ("projects", "review_notes", "TEXT"),
    ("projects", "rejection_reason", "TEXT"),
    ("projects", "original_filename", "TEXT"),
    ("projects", "upload_size", "INTEGER DEFAULT 0"),
    ("projects", "submitted_at", "TEXT"),
    ("projects", "file_ext", "TEXT"),
    ("projects", "pkg_status", "TEXT DEFAULT 'pending'"),
]

DEFAULT_PLANS = [
    ("1m", "1 Month Starter", 30, 50, 2, 1),
    ("2m", "2 Months Pro", 60, 99, 5, 1),
    ("3m", "3 Months Ultra", 90, 139, 10, 1),
]

DEFAULT_SETTINGS = {
    "site_name": "PK Python Hosting 24/7",
    "tagline": "Upload your bot. Auto-install packages. Stay online 24/7.",
    "owner": f"@{OWNER_USER}",
    "upi_id": UPI_ID,
    "updates_url": UPDATES_URL,
    "announcement": "",
    "maintenance": "0",
    "upload_system_enabled": "1",
    "new_user_upload_enabled": "1",
    "existing_user_upload_enabled": "1",
    "approval_required": "1",
    "auto_approval_enabled": "0",
    "manual_approval_enabled": "1",
    "python_upload_enabled": "1",
    "zip_upload_enabled": "1",
    "auto_install_packages": "1",
    "trial_enabled": "1",
    "max_upload_mb": "50",
    "max_projects_per_user": "10",
    "pending_submission_limit": "3",
}


def db_conn():
    c = sqlite3.connect(str(DB_PATH), timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.execute("PRAGMA journal_mode = WAL")
    c.execute("PRAGMA busy_timeout = 5000")
    return c


@contextmanager
def db_ctx():
    c = db_conn()
    try:
        yield c
        c.commit()
    finally:
        c.close()


def _column_exists(cur, table, col):
    cur.execute(f"PRAGMA table_info({table})")
    return any(row[1] == col for row in cur.fetchall())


def migrate_db():
    conn = db_conn()
    try:
        cur = conn.cursor()
        cur.executescript(SCHEMA_BASE)
        for table, col, decl in MIGRATION_COLUMNS:
            if not _column_exists(cur, table, col):
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
        for code, name, days, price, max_p, ar in DEFAULT_PLANS:
            cur.execute(
                "INSERT OR IGNORE INTO plans(code,name,days,price_inr,max_projects,auto_restart) "
                "VALUES(?,?,?,?,?,?)", (code, name, days, price, max_p, ar))
        for k, v in DEFAULT_SETTINGS.items():
            cur.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
        conn.commit()
        print("[migrate] V5 schema ok")
    finally:
        conn.close()


def ensure_owner_is_admin():
    try:
        with db_ctx() as c:
            if OWNER_ID:
                row = c.execute("SELECT id FROM users WHERE telegram_id=?", (OWNER_ID,)).fetchone()
                if row:
                    c.execute("UPDATE users SET is_admin=1, plan='3m', max_projects=50 WHERE id=?", (row["id"],))
            row2 = c.execute("SELECT id FROM users WHERE LOWER(username)=LOWER(?)", (OWNER_USER,)).fetchone()
            if row2:
                c.execute("UPDATE users SET is_admin=1, plan='3m', max_projects=50 WHERE id=?", (row2["id"],))
    except Exception as e:
        print(f"[bootstrap] {e}")


def get_or_create_tg_user(tg_user):
    tid = str(tg_user.id)
    uname = tg_user.username or f"user_{tid}"
    is_owner = (OWNER_ID != "" and tid == OWNER_ID) or (uname.lower() == OWNER_USER.lower())
    with db_ctx() as c:
        row = c.execute("SELECT * FROM users WHERE telegram_id=?", (tid,)).fetchone()
        if row:
            if is_owner and not row["is_admin"]:
                c.execute("UPDATE users SET is_admin=1, plan='3m', max_projects=50 WHERE id=?", (row["id"],))
                row = c.execute("SELECT * FROM users WHERE id=?", (row["id"],)).fetchone()
            return row
        base_u = re.sub(r"[^a-zA-Z0-9_]", "_", uname)[:24] or f"u_{tid}"
        cand = base_u
        idx = 1
        while c.execute("SELECT 1 FROM users WHERE LOWER(username)=LOWER(?)", (cand,)).fetchone():
            cand = f"{base_u}_{idx}"
            idx += 1
        exp = (now_dt() + timedelta(days=365)).isoformat(timespec="seconds") if is_owner else None
        c.execute(
            "INSERT INTO users(username,password_hash,telegram_id,is_admin,plan,plan_expires_at,max_projects,created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (cand, generate_password_hash(secrets.token_hex(12)), tid,
             1 if is_owner else 0, "3m" if is_owner else "none", exp,
             50 if is_owner else 0, now_iso())
        )
        return c.execute("SELECT * FROM users WHERE telegram_id=?", (tid,)).fetchone()


def get_db():
    if "db" not in g:
        g.db = db_conn()
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db:
        db.close()


def get_setting(key, default=None):
    with db_ctx() as c:
        row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else (default if default is not None else DEFAULT_SETTINGS.get(key))


def setting_bool(key):
    return str(get_setting(key)) in ("1", "true", "True", "on", "yes")


def upload_config():
    cfg = {
        "upload_enabled":       setting_bool("upload_system_enabled"),
        "new_user_upload":      setting_bool("new_user_upload_enabled"),
        "existing_user_upload": setting_bool("existing_user_upload_enabled"),
        "approval_required":    setting_bool("approval_required"),
        "auto_approval":        setting_bool("auto_approval_enabled"),
        "manual_approval":      setting_bool("manual_approval_enabled"),
        "python_enabled":       setting_bool("python_upload_enabled"),
        "zip_enabled":          setting_bool("zip_upload_enabled"),
        "auto_install":         setting_bool("auto_install_packages"),
        "max_upload_mb":        int(get_setting("max_upload_mb") or 50),
        "max_projects":         int(get_setting("max_projects_per_user") or 10),
        "pending_limit":        int(get_setting("pending_submission_limit") or 3),
    }
    if not cfg["approval_required"]:
        cfg["effective_mode"] = "auto"
    elif cfg["manual_approval"]:
        cfg["effective_mode"] = "manual"
    elif cfg["auto_approval"]:
        cfg["effective_mode"] = "auto"
    else:
        cfg["effective_mode"] = "manual"
    return cfg


def is_user_plan_active(user_row) -> bool:
    if not user_row:
        return False
    if user_row["is_admin"]:
        return True
    exp = user_row["plan_expires_at"]
    if not exp:
        return False
    try:
        dt = datetime.fromisoformat(exp)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt > now_dt()
    except Exception:
        return False


def plan_days_left(user_row) -> int:
    exp = user_row["plan_expires_at"]
    if not exp:
        return 0
    try:
        dt = datetime.fromisoformat(exp)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        rem = (dt - now_dt()).total_seconds()
        return max(0, int(rem // 86400))
    except Exception:
        return 0


def can_renew_plan(user_row) -> tuple:
    if user_row["is_admin"]:
        return True, "ADMIN"
    if not is_user_plan_active(user_row):
        return True, "EXPIRED_OR_NONE"
    d_left = plan_days_left(user_row)
    if d_left <= 5:
        return True, f"LAST_{d_left}_DAYS"
    return False, f"LOCKED ({d_left} days left; renew only in last 5 days)"


def activate_user_plan(user_id, plan_code, gifted=False, cursor=None):
    def _run(c):
        plan = c.execute("SELECT * FROM plans WHERE code=?", (plan_code,)).fetchone()
        if not plan:
            raise ValueError("Invalid plan code")
        u = c.execute("SELECT plan_expires_at FROM users WHERE id=?", (user_id,)).fetchone()
        base = now_dt()
        if u and u["plan_expires_at"]:
            try:
                old = datetime.fromisoformat(u["plan_expires_at"])
                if old.tzinfo is None:
                    old = old.replace(tzinfo=timezone.utc)
                if old > base:
                    base = old
            except Exception:
                pass
        new_exp = (base + timedelta(days=plan["days"])).isoformat(timespec="seconds")
        c.execute(
            "UPDATE users SET plan=?, plan_expires_at=?, max_projects=?, is_gifted=? WHERE id=?",
            (plan["code"], new_exp, plan["max_projects"], 1 if gifted else 0, user_id)
        )
        c.execute("UPDATE projects SET auto_restart=? WHERE user_id=?", (plan["auto_restart"], user_id))
        return new_exp, plan["name"]

    if cursor is not None:
        return _run(cursor)
    with db_ctx() as c:
        return _run(c)


def activate_free_trial(user_id, hours=3):
    with db_ctx() as c:
        u = c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not u:
            raise ValueError("User not found")
        if is_user_plan_active(u):
            raise ValueError("ACTIVE_PLAN")
        if u["trial_used"]:
            raise ValueError("TRIAL_USED")
        exp = (now_dt() + timedelta(hours=hours)).isoformat(timespec="seconds")
        c.execute(
            "UPDATE users SET plan='trial', plan_expires_at=?, max_projects=1, trial_used=1 WHERE id=?",
            (exp, user_id)
        )
        return exp


def log_admin_action(admin_id, action, target=None, cursor=None):
    sql = "INSERT INTO admin_logs(admin_id,action,target,created_at) VALUES(?,?,?,?)"
    args = (str(admin_id), action, str(target) if target is not None else None, now_iso())
    if cursor is not None:
        cursor.execute(sql, args)
        return
    with db_ctx() as c:
        c.execute(sql, args)


def log_approval(project_id, admin_id, old_status, new_status, notes=None, cursor=None):
    sql = ("INSERT INTO approval_history(project_id,admin_id,old_status,new_status,notes,created_at) "
           "VALUES(?,?,?,?,?,?)")
    args = (project_id, admin_id, old_status, new_status, notes, now_iso())
    if cursor is not None:
        cursor.execute(sql, args)
        return
    with db_ctx() as c:
        c.execute(sql, args)


# ─────────────────────────────────────────────────────────────────────────────
# PROCESS MANAGER + AUTO PACKAGE INSTALLER + SYSTEM LIFE MONITOR
# ─────────────────────────────────────────────────────────────────────────────
class ProcessManager:
    def __init__(self):
        self.lock = threading.RLock()
        self.procs = {}

    def venv_python(self, project_id):
        venv = VENVS_DIR / f"proj_{project_id}"
        p = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        return p if p.exists() else None

    def ensure_venv(self, project_id):
        venv = VENVS_DIR / f"proj_{project_id}"
        if (venv / "bin" / "python").exists() or (venv / "Scripts" / "python.exe").exists():
            return venv
        subprocess.run([sys.executable, "-m", "venv", str(venv)],
                       check=True, capture_output=True, timeout=VENV_TIMEOUT)
        return venv

    def auto_install_background(self, project_id, auto_start_after=False):
        def _worker():
            try:
                with db_ctx() as c:
                    c.execute("UPDATE projects SET pkg_status='installing' WHERE id=?", (project_id,))
                    rows = c.execute("SELECT id, package FROM project_packages WHERE project_id=? AND installed=0",
                                     (project_id,)).fetchall()
                log_dir = LOGS_DIR / f"proj_{project_id}"
                log_dir.mkdir(exist_ok=True)
                with open(log_dir / "stdout.log", "a", encoding="utf-8") as out:
                    out.write(f"\n═══ AUTO-INSTALL PACKAGES {now_iso()} ═══\n")
                    self.ensure_venv(project_id)
                    py = self.venv_python(project_id)
                    if not rows:
                        out.write("No external packages needed.\n")
                        ok = True
                    else:
                        pkgs = [r["package"] for r in rows]
                        out.write(f"Installing: {', '.join(pkgs)}\n")
                        out.flush()
                        proc = subprocess.Popen(
                            [str(py), "-m", "pip", "install", "--no-input", "--disable-pip-version-check"] + pkgs,
                            stdout=out, stderr=subprocess.STDOUT, text=True,
                            env={**os.environ, "PIP_NO_CACHE_DIR": "1"}
                        )
                        rc = proc.wait(timeout=PIP_TIMEOUT)
                        ok = (rc == 0)
                    out.write(f"═══ INSTALL {'SUCCESS' if ok else 'FAILED'} ═══\n")
                with db_ctx() as c:
                    if ok:
                        for r in rows:
                            c.execute("UPDATE project_packages SET installed=1, installed_at=? WHERE id=?",
                                      (now_iso(), r["id"]))
                        c.execute("UPDATE projects SET pkg_status='ready' WHERE id=?", (project_id,))
                    else:
                        c.execute("UPDATE projects SET pkg_status='failed' WHERE id=?", (project_id,))
                if ok and auto_start_after:
                    self._try_restart(project_id)
            except Exception as e:
                with db_ctx() as c:
                    c.execute("UPDATE projects SET pkg_status='failed', last_error=? WHERE id=?",
                              (f"Install error: {e}"[:250], project_id))

        threading.Thread(target=_worker, daemon=True).start()

    def stats(self, project_id):
        with self.lock:
            p = self.procs.get(project_id)
            if not p or p.poll() is not None:
                return {"alive": False, "pid": None, "cpu": 0.0, "ram_mb": 0.0, "uptime": "—"}
            cpu = ram_mb = 0.0
            uptime = "running"
            if PSUTIL:
                try:
                    ps = psutil.Process(p.pid)
                    cpu = ps.cpu_percent(interval=0.05)
                    ram_mb = ps.memory_info().rss / (1024 * 1024)
                    for child in ps.children(recursive=True):
                        ram_mb += child.memory_info().rss / (1024 * 1024)
                    secs = int(time.time() - ps.create_time())
                    h, rem = divmod(secs, 3600)
                    m, s = divmod(rem, 60)
                    uptime = f"{h}h {m}m {s}s"
                except Exception:
                    pass
            return {"alive": True, "pid": p.pid, "cpu": round(cpu, 1), "ram_mb": round(ram_mb, 1), "uptime": uptime}

    def start(self, project_id, cwd, entry_point, env_vars):
        with self.lock:
            self._check_and_clean(project_id)
            if project_id in self.procs:
                raise RuntimeError("Project is already running")
            entry = Path(cwd) / entry_point
            if not entry.exists():
                raise RuntimeError(f"Entry point '{entry_point}' not found")
            py = self.venv_python(project_id)
            if not py:
                self.ensure_venv(project_id)
                py = self.venv_python(project_id)
            env = os.environ.copy()
            env.update(env_vars)
            env["PYTHONUNBUFFERED"] = "1"
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            for k in ("BOT_TOKEN", "OWNER_ID", "SECRET_KEY"):
                env.pop(k, None)
            log_dir = LOGS_DIR / f"proj_{project_id}"
            log_dir.mkdir(exist_ok=True)
            self._rotate_logs(log_dir)
            out = open(log_dir / "stdout.log", "a", encoding="utf-8", errors="replace")
            err = open(log_dir / "stderr.log", "a", encoding="utf-8", errors="replace")
            ts = f"\n═══ START {now_iso()} ═══\n"
            out.write(ts); out.flush(); err.write(ts); err.flush()
            kwargs = dict(cwd=str(cwd), env=env, stdout=out, stderr=err,
                          stdin=subprocess.DEVNULL, bufsize=1)
            if sys.platform != "win32":
                kwargs["start_new_session"] = True
            proc = subprocess.Popen([str(py), "-u", str(entry)], **kwargs)
            self.procs[project_id] = proc
            threading.Thread(target=self._monitor, args=(project_id, proc), daemon=True).start()
            return proc

    def _rotate_logs(self, log_dir):
        for name in ("stdout.log", "stderr.log"):
            f = log_dir / name
            if f.exists() and f.stat().st_size > 5 * 1024 * 1024:
                f.rename(log_dir / (name + ".old"))

    def _check_and_clean(self, project_id):
        p = self.procs.get(project_id)
        if p and p.poll() is not None:
            del self.procs[project_id]

    def _monitor(self, project_id, proc):
        rc = proc.wait()
        with self.lock:
            if self.procs.get(project_id) is proc:
                del self.procs[project_id]
        try:
            with db_ctx() as c:
                row = c.execute("SELECT auto_restart, approval_status, user_id FROM projects WHERE id=?",
                                (project_id,)).fetchone()
                status = "crashed" if rc != 0 else "stopped"
                c.execute("UPDATE projects SET status=?, pid=NULL, exit_code=?, last_error=? WHERE id=?",
                          (status, rc, f"exit code {rc}" if rc else None, project_id))
                u = c.execute("SELECT * FROM users WHERE id=?", (row["user_id"],)).fetchone() if row else None
            if rc != 0 and row and row["auto_restart"] and row["approval_status"] == "approved" and u and is_user_plan_active(u):
                threading.Timer(5.0, self._try_restart, args=(project_id,)).start()
        except Exception as e:
            print(f"[monitor] {e}")

    def _try_restart(self, project_id):
        try:
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
                if not p or p["approval_status"] != "approved":
                    return
                u = c.execute("SELECT * FROM users WHERE id=?", (p["user_id"],)).fetchone()
                if not u or not is_user_plan_active(u):
                    return
                envs = {r["key"]: r["value"] for r in
                        c.execute("SELECT key,value FROM env_vars WHERE project_id=?", (project_id,))}
            proc = self.start(project_id, p["directory"], p["entry_point"], envs)
            with db_ctx() as c:
                c.execute("UPDATE projects SET status='running', pid=?, started_at=?, last_error=NULL WHERE id=?",
                          (proc.pid, now_iso(), project_id))
        except Exception as e:
            with db_ctx() as c:
                c.execute("UPDATE projects SET status='failed', last_error=? WHERE id=?",
                          (str(e)[:250], project_id))

    def stop(self, project_id, force=False):
        with self.lock:
            proc = self.procs.get(project_id)
            if not proc or proc.poll() is not None:
                self.procs.pop(project_id, None)
                return False
            try:
                if sys.platform != "win32":
                    try:
                        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                    except Exception:
                        proc.terminate()
                else:
                    proc.terminate()
                proc.wait(timeout=3 if not force else 1)
            except subprocess.TimeoutExpired:
                try:
                    if sys.platform != "win32":
                        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                    else:
                        proc.kill()
                    proc.wait(timeout=2)
                except Exception:
                    pass
            except Exception:
                pass
            self.procs.pop(project_id, None)
            return True

    def is_alive(self, project_id):
        with self.lock:
            p = self.procs.get(project_id)
            return p is not None and p.poll() is None

    def shutdown_all(self):
        for pid in list(self.procs.keys()):
            try:
                self.stop(pid, force=True)
            except Exception:
                pass


manager = ProcessManager()


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS: ZIP Extraction, Security Scan, Import Detection, Backup & Restore
# ─────────────────────────────────────────────────────────────────────────────
def safe_extract_zip(zip_path, dest):
    dest = Path(dest).resolve()
    total = 0
    count = 0
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            count += 1
            if count > MAX_FILES_ZIP:
                raise ValueError(f"Archive has more than {MAX_FILES_ZIP} files")
            name = info.filename
            if not name or name.endswith("/"):
                continue
            if name.startswith("/") or name.startswith("\\") or ".." in Path(name).parts:
                raise ValueError(f"Illegal path: {name}")
            if re.match(r"^[a-zA-Z]:", name):
                raise ValueError(f"Illegal drive path: {name}")
            if (info.external_attr >> 16) & 0xF000 == 0xA000:
                raise ValueError(f"Symlink not allowed: {name}")
            total += info.file_size
            if total > MAX_EXTRACT_MB * 1024 * 1024:
                raise ValueError(f"Extracted size > {MAX_EXTRACT_MB}MB")
        for info in zf.infolist():
            if info.filename.endswith("/"):
                continue
            target = (dest / info.filename).resolve()
            if not str(target).startswith(str(dest)):
                raise ValueError(f"Path escape: {info.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


def scan_dangerous_code(project_dir):
    warnings = []
    for py in Path(project_dir).rglob("*.py"):
        txt = py.read_text(encoding="utf-8", errors="replace")
        for pat in DANGEROUS_PATTERNS:
            if re.search(pat, txt):
                warnings.append(f"{py.name}: matched '{pat}'")
    return warnings


def detect_imports(project_dir):
    found = set()
    for py in Path(project_dir).rglob("*.py"):
        try:
            tree = ast.parse(py.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    found.add(a.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    found.add(node.module.split(".")[0])
    return found


def resolve_packages(project_dir):
    raw = detect_imports(project_dir)
    local = {p.stem for p in Path(project_dir).rglob("*.py")}
    local |= {d.name for d in Path(project_dir).rglob("*") if d.is_dir()}
    reqs = []
    req_file = Path(project_dir) / "requirements.txt"
    if req_file.exists():
        for line in req_file.read_text(errors="replace").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                reqs.append(line.split("#")[0].strip())
    pkgs = list(reqs)
    for mod in sorted(raw):
        if mod in STDLIB or mod in local:
            continue
        pkg = IMPORT_TO_PIP.get(mod, mod)
        if pkg not in pkgs:
            pkgs.append(pkg)
    return pkgs


def detect_entry(project_dir):
    candidates = ["main.py", "bot.py", "app.py", "run.py", "index.py"]
    root = Path(project_dir)
    for c in candidates:
        if (root / c).exists():
            return c
    subs = [d for d in root.iterdir() if d.is_dir()]
    if len(subs) == 1:
        for c in candidates:
            if (subs[0] / c).exists():
                return f"{subs[0].name}/{c}"
    py_files = list(root.glob("*.py"))
    if len(py_files) == 1:
        return py_files[0].name
    return None


def read_project_logs(pid: int, tail_chars: int = 3200) -> str:
    log_dir = LOGS_DIR / f"proj_{pid}"
    chunks = []
    for fn in ("stderr.log", "stdout.log"):
        f = log_dir / fn
        if f.exists():
            txt = f.read_text(encoding="utf-8", errors="replace")
            if txt.strip():
                chunks.append(txt[-tail_chars:])
    full = "\n".join(chunks).strip() or "No logs recorded yet."
    if "409" in full or "Conflict:" in full:
        full = "⚠️ TIP: 409 Conflict detected — another bot instance is running elsewhere with the same token.\n\n" + full
    return full[-3600:]


def create_full_backup_zip() -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    zip_path = BACKUPS_DIR / f"full_backup_{ts}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        if DB_PATH.exists():
            zf.write(DB_PATH, "pch.db")
        if PROJECTS_DIR.exists():
            for f in PROJECTS_DIR.rglob("*"):
                if f.is_file() and "__pycache__" not in f.parts:
                    zf.write(f, Path("projects") / f.relative_to(PROJECTS_DIR))
    backups = sorted(BACKUPS_DIR.glob("full_backup_*.zip"), key=lambda x: x.stat().st_mtime)
    while len(backups) > 7:
        backups.pop(0).unlink(missing_ok=True)
    return zip_path


def restore_full_backup_zip(zip_path: Path) -> Path:
    pre_zip = create_full_backup_zip()
    manager.shutdown_all()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.filename.startswith("/") or ".." in Path(info.filename).parts:
                raise ValueError(f"Illegal path: {info.filename}")
        if "pch.db" in zf.namelist():
            tmp_db = DATA_DIR / "pch.db.restore"
            tmp_db.write_bytes(zf.read("pch.db"))
            shutil.move(str(tmp_db), str(DB_PATH))
        for info in zf.infolist():
            if info.filename.startswith("projects/") and not info.is_dir():
                rel = Path(info.filename).relative_to("projects")
                target = (PROJECTS_DIR / rel).resolve()
                if not str(target).startswith(str(PROJECTS_DIR.resolve())):
                    raise ValueError("Path escape")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(info.filename))
    return pre_zip


# ─────────────────────────────────────────────────────────────────────────────
# TELEGRAM BOT (Screenshot-Inspired User UX + Full Admin Control + System Life)
# ─────────────────────────────────────────────────────────────────────────────
tg_app = None
_tg_loop = None
_USER_STATE = {}
_BLOCKED_CHATS = set()
_BLOCKED_LOCK = threading.Lock()


def _is_tg_admin(tid: str) -> bool:
    if OWNER_ID != "" and str(tid) == OWNER_ID:
        return True
    with db_ctx() as c:
        r = c.execute("SELECT is_admin FROM users WHERE telegram_id=?", (str(tid),)).fetchone()
        return bool(r and r["is_admin"])


def _is_super_admin(tid: str) -> bool:
    return OWNER_ID != "" and str(tid) == OWNER_ID


MAIN_MENU_KB = ReplyKeyboardMarkup(
    [
        [KeyboardButton("UPLOAD"), KeyboardButton("MY FILES")],
        [KeyboardButton("SUBSCRIPTION"), KeyboardButton("HISTORY")],
        [KeyboardButton("ACTIVE PLANS"), KeyboardButton("UPDATES")],
        [KeyboardButton("FREE TRIAL")],
        [KeyboardButton("OWNER")],
    ],
    resize_keyboard=True,
) if TG_AVAILABLE else None


def _welcome_text(u, active_bots: int) -> str:
    active = is_user_plan_active(u)
    plan_lbl = f"✅ {(u['plan'] or 'NONE').upper()} (EXPIRES: {(u['plan_expires_at'] or '—')[:10]})" if active else "❌ NO ACTIVE PLAN"
    uname = f"@{u['username']}" if u["username"] else "NO USERNAME"
    return (
        "<blockquote>⚡ <b>WELCOME</b> ⚡\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"👑 HEY <b>{esc(u['username'] or 'USER')}</b>\n"
        "✨ WELCOME TO THE ULTIMATE BOT HOSTING!\n"
        "🚀 YOUR PRIVATE BOT SERVER IS READY 24/7.\n\n"
        f"🆔 ID: <code>{u['telegram_id'] or u['id']}</code>\n"
        f"👤 USERNAME: {esc(uname)}\n"
        f"🤖 BOTS: <b>{active_bots}/{u['max_projects']}</b>\n"
        f"📈 LIMIT: PY FILE {MAX_PY_MB} MB · ZIP FILE {MAX_ZIP_MB} MB\n"
        f"💎 PLAN: {plan_lbl}\n\n"
        "📤 UPLOAD A FILE AND YOUR BOT STARTS INSTANTLY.\n"
        "🎁 NO PLAN YET? TAKE THE 3 HOURS FREE TRIAL!\n"
        "CHOOSE AN OPTION:</blockquote>"
    )


def _admin_menu_kb() -> InlineKeyboardMarkup:
    with db_ctx() as c:
        pend = c.execute("SELECT COUNT(*) c FROM projects WHERE approval_status='pending'").fetchone()["c"]
        pay = c.execute("SELECT COUNT(*) c FROM payment_requests WHERE status='pending'").fetchone()["c"]
    live_n = sum(1 for pid in list(manager.procs) if manager.is_alive(pid))
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"💓 System Life ({live_n} Live)", callback_data="adm_syslife")],
        [InlineKeyboardButton(f"🟡 Pending Bots ({pend})", callback_data="adm_pending"),
         InlineKeyboardButton(f"💳 Payments ({pay})", callback_data="adm_payments")],
        [InlineKeyboardButton("🎁 Gift / Revoke Plan", callback_data="adm_gift"),
         InlineKeyboardButton("📁 Customer Files", callback_data="adm_files")],
        [InlineKeyboardButton("👥 Users & Co-Admins", callback_data="adm_users"),
         InlineKeyboardButton("📢 Broadcast", callback_data="adm_broadcast")],
        [InlineKeyboardButton("📦 Full Backup Now", callback_data="adm_backup"),
         InlineKeyboardButton("♻️ Restore Latest", callback_data="adm_restore_ask")],
        [InlineKeyboardButton("⚙️ Quick Toggles", callback_data="adm_settings"),
         InlineKeyboardButton("🌐 Web Dashboard", url=f"{PUBLIC_URL}/admin")],
    ])


def _system_life_text_and_kb():
    alive_ids = [pid for pid in list(manager.procs) if manager.is_alive(pid)]
    cpu = ram = disk = 0.0
    if PSUTIL:
        try:
            cpu = psutil.cpu_percent(0.1)
            ram = psutil.virtual_memory().percent
            disk = psutil.disk_usage("/").percent
        except Exception:
            pass
    up_secs = int(time.time() - BOOT_TIME)
    uh, rem = divmod(up_secs, 3600)
    um, us = divmod(rem, 60)

    lines = [
        "<blockquote>💓 <b>SYSTEM LIFE & LIVE BOT MONITOR</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"🖥 Server Uptime: <b>{uh}h {um}m {us}s</b>\n"
        f"⚡ CPU: <b>{cpu:.1f}%</b> | 🧠 RAM: <b>{ram:.1f}%</b> | 💾 Disk: <b>{disk:.1f}%</b>\n"
        f"🤖 Live Running Bots: <b>{len(alive_ids)}</b>\n"
        "━━━━━━━━━━━━━━━━━━"
    ]
    btns = []
    with db_ctx() as c:
        for pid in alive_ids[:20]:
            p = c.execute(
                "SELECT p.*, u.username FROM projects p JOIN users u ON u.id=p.user_id WHERE p.id=?",
                (pid,)
            ).fetchone()
            st = manager.stats(pid)
            bname = p["name"] if p else f"Bot #{pid}"
            owner_u = p["username"] if p else "unknown"
            lines.append(
                f"🟢 <b>#{pid} {esc(bname)}</b> (@{esc(owner_u)})\n"
                f"   └ PID: <code>{st['pid']}</code> | RAM: <b>{st['ram_mb']}MB</b> | CPU: <b>{st['cpu']}%</b> | ⏱ {st['uptime']}"
            )
            btns.append([
                InlineKeyboardButton(f"📄 Logs #{pid}", callback_data=f"adm_log_{pid}"),
                InlineKeyboardButton(f"🔄 Rst #{pid}", callback_data=f"adm_rst_{pid}"),
                InlineKeyboardButton(f"⏹ Stop #{pid}", callback_data=f"adm_stop_{pid}"),
            ])
    if not alive_ids:
        lines.append("⚪ No bots currently running on the server.")
    lines.append("</blockquote>")
    btns.append([InlineKeyboardButton("🔄 Refresh Live", callback_data="adm_syslife"),
                 InlineKeyboardButton("🔙 Admin Home", callback_data="adm_home")])
    return "\n".join(lines), InlineKeyboardMarkup(btns)


def start_telegram_bot():
    if not TG_AVAILABLE or not BOT_TOKEN:
        print("[telegram] disabled (no BOT_TOKEN or PTB not installed)")
        return
    global tg_app, _tg_loop

    async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        _USER_STATE.pop(tid, None)
        u = get_or_create_tg_user(update.effective_user)
        with db_ctx() as c:
            cnt = c.execute("SELECT COUNT(*) c FROM projects WHERE user_id=?", (u["id"],)).fetchone()["c"]
        await update.message.reply_text(_welcome_text(u, cnt), parse_mode="HTML", reply_markup=MAIN_MENU_KB)

    async def cmd_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not ctx.args:
            await update.message.reply_text("Usage: <code>/link username</code>", parse_mode="HTML")
            return
        username = ctx.args[0].strip()
        tid = str(update.effective_user.id)
        with db_ctx() as c:
            user = c.execute("SELECT id, username FROM users WHERE LOWER(username)=LOWER(?)", (username,)).fetchone()
            if not user:
                await update.message.reply_text("❌ User not found on web panel.")
                return
            c.execute("UPDATE users SET telegram_id=? WHERE id=?", (tid, user["id"]))
        await update.message.reply_text(
            f"✅ Linked account <b>{esc(user['username'])}</b> to Telegram ID <code>{tid}</code>",
            parse_mode="HTML",
        )

    async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        if not _is_tg_admin(tid):
            await update.message.reply_text("⛔ Unauthorized. Admin only.")
            return
        _USER_STATE.pop(tid, None)
        await update.message.reply_text(
            "<blockquote>👑 <b>ADMIN CONTROL PANEL — V5</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Manage System Life, Approvals, Payments, Gifts, Backups & Users:</blockquote>",
            parse_mode="HTML",
            reply_markup=_admin_menu_kb(),
        )

    async def handle_document(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        u = get_or_create_tg_user(update.effective_user)
        doc = update.message.document
        if not doc or not doc.file_name:
            return
        if get_setting("upload_system_enabled", "1") != "1" and not u["is_admin"]:
            await update.message.reply_text("⛔ Uploads are currently disabled by admin.")
            return
        if not is_user_plan_active(u):
            await update.message.reply_text(
                "⚠️ <b>No Active Plan!</b>\nClick <b>FREE TRIAL</b> (3 Hours) or <b>SUBSCRIPTION</b> to buy a plan first.",
                parse_mode="HTML",
                reply_markup=MAIN_MENU_KB,
            )
            return
        with db_ctx() as c:
            cur_cnt = c.execute("SELECT COUNT(*) c FROM projects WHERE user_id=?", (u["id"],)).fetchone()["c"]
        if cur_cnt >= u["max_projects"] and not u["is_admin"]:
            await update.message.reply_text(
                f"❌ Bot slot limit reached (<b>{cur_cnt}/{u['max_projects']}</b>). Delete an old file or upgrade plan.",
                parse_mode="HTML",
            )
            return

        fn = doc.file_name
        fn_low = fn.lower()
        if not (fn_low.endswith(".py") or fn_low.endswith(".zip")):
            await update.message.reply_text("❌ Only <code>.py</code> or <code>.zip</code> files are allowed.", parse_mode="HTML")
            return
        max_bytes = (MAX_PY_MB if fn_low.endswith(".py") else MAX_ZIP_MB) * 1024 * 1024
        if doc.file_size and doc.file_size > max_bytes:
            await update.message.reply_text(f"❌ File too large! Limit: PY {MAX_PY_MB}MB / ZIP {MAX_ZIP_MB}MB.")
            return

        msg = await update.message.reply_text("⏳ Downloading & scanning your file...")
        proj_dir = PROJECTS_DIR / f"{u['id']}_{uuid.uuid4().hex[:8]}"
        proj_dir.mkdir(parents=True, exist_ok=True)
        tmp = proj_dir / "_upload"
        try:
            tg_file = await doc.get_file()
            await tg_file.download_to_drive(custom_path=str(tmp))
            if fn_low.endswith(".zip"):
                safe_extract_zip(tmp, proj_dir)
                tmp.unlink()
            else:
                shutil.move(str(tmp), str(proj_dir / fn))

            entry = detect_entry(proj_dir)
            if not entry:
                shutil.rmtree(proj_dir, ignore_errors=True)
                await msg.edit_text("❌ No entry Python file found (e.g. <code>bot.py</code> or <code>main.py</code>).", parse_mode="HTML")
                return

            warnings = scan_dangerous_code(proj_dir)
            notes = "; ".join(warnings) if warnings else "Clean scan"
            auto_app = (get_setting("auto_approval_enabled", "0") == "1") or bool(u["is_admin"])
            appr = "approved" if auto_app else "pending"

            with db_ctx() as c:
                cur = c.execute(
                    "INSERT INTO projects(user_id,name,entry_point,directory,approval_status,review_notes,"
                    "original_filename,upload_size,submitted_at,file_ext,created_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (u["id"], fn, entry, str(proj_dir), appr, notes, fn, doc.file_size or 0,
                     now_iso(), "zip" if fn_low.endswith(".zip") else "py", now_iso())
                )
                pid = cur.lastrowid
                pkgs = resolve_packages(proj_dir)
                for pkg in pkgs:
                    c.execute("INSERT INTO project_packages(project_id,package) VALUES(?,?)", (pid, pkg))

            if appr == "approved":
                manager.auto_install_background(pid, auto_start_after=True)
                await msg.edit_text(
                    f"✅ <b>UPLOADED & STARTING!</b>\n"
                    f"📄 File: <code>{esc(fn)}</code>\n"
                    f"📦 Detected Packages: <code>{', '.join(pkgs) or 'None'}</code>\n"
                    f"🚀 Auto-installing packages & starting bot...",
                    parse_mode="HTML",
                )
            else:
                kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton("✅ Approve & Start", callback_data=f"appr_ok_{pid}"),
                     InlineKeyboardButton("❌ Reject", callback_data=f"appr_no_{pid}")],
                    [InlineKeyboardButton("📄 View Code", callback_data=f"adm_viewfile_{pid}")],
                ])
                tg_notify(
                    f"🟡 <b>NEW BOT APPROVAL (#{pid})</b>\n"
                    f"👤 User: @{esc(u['username'])} (<code>{tid}</code>)\n"
                    f"📄 File: <code>{esc(fn)}</code>\n"
                    f"🔍 Scan: {esc(notes)}",
                    reply_markup=kb,
                )
                await msg.edit_text(
                    f"🟡 <b>SUBMITTED FOR APPROVAL (#{pid})</b>\n"
                    f"📄 File: <code>{esc(fn)}</code>\n"
                    f"⏳ Admin will approve shortly. Once approved, packages auto-install & bot starts!",
                    parse_mode="HTML",
                )
        except Exception as e:
            shutil.rmtree(proj_dir, ignore_errors=True)
            await msg.edit_text(f"❌ Upload failed: {esc(str(e))}", parse_mode="HTML")

    async def handle_menu_and_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        u = get_or_create_tg_user(update.effective_user)
        txt = (update.message.text or "").strip()

        if txt == "UPLOAD":
            with db_ctx() as c:
                cnt = c.execute("SELECT COUNT(*) c FROM projects WHERE user_id=?", (u["id"],)).fetchone()["c"]
            await update.message.reply_text(
                "<blockquote>📤 <b>UPLOAD</b>\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "SEND FILES FOR YOUR PLAN: <code>.PY</code>, <code>.ZIP</code> FILES\n\n"
                f"📈 LIMIT: PY FILE {MAX_PY_MB} MB · ZIP FILE {MAX_ZIP_MB} MB\n"
                f"🤖 BOTS: <b>{cnt}/{u['max_projects']}</b>\n"
                "⚡ Required packages (OCR, Telebot, Pyrogram) auto-install!</blockquote>",
                parse_mode="HTML",
                reply_markup=MAIN_MENU_KB,
            )
            return

        if txt == "MY FILES":
            with db_ctx() as c:
                projs = c.execute("SELECT * FROM projects WHERE user_id=? ORDER BY id DESC", (u["id"],)).fetchall()
            if not projs:
                await update.message.reply_text("📭 No files uploaded yet. Send a <code>.py</code> or <code>.zip</code> file!", parse_mode="HTML")
                return
            btns = []
            for p in projs:
                dot = "🟢" if manager.is_alive(p["id"]) else ("🟡" if p["approval_status"] == "pending" else "🔴")
                btns.append([InlineKeyboardButton(f"{dot} {p['name']} ({(p['file_ext'] or 'py').upper()})", callback_data=f"f_open_{p['id']}")])
            await update.message.reply_text(
                "<blockquote>📁 <b>MY FILES</b>\n━━━━━━━━━━━━━━━━━━\nYOUR FILES:</blockquote>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(btns),
            )
            return

        if txt == "SUBSCRIPTION":
            active = is_user_plan_active(u)
            d_left = plan_days_left(u)
            allowed, _ = can_renew_plan(u)
            lock = "" if allowed else "🔒 "
            status_block = (
                f"✅ ACTIVE: <b>{u['plan'].upper()}</b>\n"
                f"⏳ EXPIRES: <code>{(u['plan_expires_at'] or '—')[:19]}</code>\n"
                f"📅 DAYS LEFT: <b>{d_left}</b>\n\n"
                "🔒 RENEWAL IS LOCKED WHILE YOUR PLAN IS ACTIVE.\n"
                "YOU CAN RENEW OR BUY A PLAN ONLY IN THE LAST 5 DAYS.\n"
                "YOU WILL GET A REMINDER DAILY AT 6 AM, 12 PM AND 6 PM IN THE LAST 5 DAYS."
            ) if active else "❌ NO ACTIVE PLAN — SELECT A PLAN BELOW TO ACTIVATE:"

            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(f"{lock}1 MONTH - 50 INR (2 BOTS)", callback_data="buy_1m")],
                [InlineKeyboardButton(f"{lock}2 MONTHS - 99 INR (5 BOTS)", callback_data="buy_2m")],
                [InlineKeyboardButton(f"{lock}3 MONTHS - 139 INR (10 BOTS)", callback_data="buy_3m")],
            ])
            await update.message.reply_text(
                f"<blockquote>💰 <b>SUBSCRIPTION PLANS</b> 💎\n━━━━━━━━━━━━━━━━━━\n{status_block}</blockquote>",
                parse_mode="HTML",
                reply_markup=kb,
            )
            return

        if txt == "HISTORY":
            with db_ctx() as c:
                pays = c.execute("SELECT * FROM payment_requests WHERE user_id=? ORDER BY id DESC LIMIT 10", (u["id"],)).fetchall()
            if not pays:
                await update.message.reply_text("<blockquote>🚚 <b>HISTORY</b>\n━━━━━━━━━━━━━━━━━━\nNO TRANSACTION HISTORY FOUND.</blockquote>", parse_mode="HTML")
                return
            lines = ["<blockquote>🚚 <b>TRANSACTION HISTORY</b>\n━━━━━━━━━━━━━━━━━━"]
            for r in pays:
                lines.append(f"• #{r['id']} | <b>{r['plan_code'].upper()}</b> (₹{r['amount_inr']}) | UTR: <code>{esc(r['utr_ref'])}</code> — <b>{r['status'].upper()}</b>")
            lines.append("</blockquote>")
            await update.message.reply_text("\n".join(lines), parse_mode="HTML")
            return

        if txt == "ACTIVE PLANS":
            if not is_user_plan_active(u):
                await update.message.reply_text("❌ No active subscription plan right now.")
                return
            with db_ctx() as c:
                cnt = c.execute("SELECT COUNT(*) c FROM projects WHERE user_id=?", (u["id"],)).fetchone()["c"]
            await update.message.reply_text(
                "<blockquote>🌟 <b>YOUR ACTIVE PLAN</b> 🌟\n"
                "━━━━━━━━━━━━━━━━━━\n"
                f"📦 PLAN: <b>{u['plan'].upper()}</b>\n"
                f"⏳ EXPIRES: <code>{(u['plan_expires_at'] or '—')[:19]}</code>\n"
                f"📅 DAYS LEFT: <b>{plan_days_left(u)}</b>\n"
                f"🤖 BOTS: <b>{cnt}/{u['max_projects']}</b>\n"
                f"📈 LIMIT: PY FILE {MAX_PY_MB} MB · ZIP FILE {MAX_ZIP_MB} MB\n"
                "📥 UPLOAD TYPE: PY, ZIP FILES</blockquote>",
                parse_mode="HTML",
            )
            return

        if txt == "FREE TRIAL":
            try:
                exp = activate_free_trial(u["id"], hours=3)
                await update.message.reply_text(
                    f"🎁 <b>3 HOURS FREE TRIAL ACTIVATED!</b>\n"
                    f"⏳ Expires: <code>{exp[:19]} UTC</code>\n"
                    "📤 Send your <code>.py</code> or <code>.zip</code> file now!",
                    parse_mode="HTML",
                    reply_markup=MAIN_MENU_KB,
                )
            except ValueError as ve:
                if str(ve) == "ACTIVE_PLAN":
                    await update.message.reply_text(
                        "✅ <b>YOUR PLAN IS ACTIVE.</b>\n\nFREE TRIAL IS ONLY FOR USERS WITHOUT AN ACTIVE SUBSCRIPTION.",
                        parse_mode="HTML",
                    )
                else:
                    await update.message.reply_text("❌ You have already used your 3-hour free trial.")
            return

        if txt == "OWNER":
            await update.message.reply_text(
                "<blockquote>📞 <b>OWNER</b>\n━━━━━━━━━━━━━━━━━━\nCONTACT OWNER:</blockquote>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📞 CONTACT", url=f"https://t.me/{OWNER_USER}")]]),
            )
            return

        if txt == "UPDATES":
            await update.message.reply_text(
                "<blockquote>📢 <b>UPDATES</b>\n━━━━━━━━━━━━━━━━━━\nJOIN UPDATES:</blockquote>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📢 CHANNEL", url=get_setting("updates_url", UPDATES_URL))]]),
            )
            return

        st = _USER_STATE.get(tid)
        if not st:
            return

        if st.get("action") == "submit_utr":
            _USER_STATE.pop(tid, None)
            utr = txt[:60]
            with db_ctx() as c:
                cur = c.execute(
                    "INSERT INTO payment_requests(user_id,plan_code,amount_inr,utr_ref,created_at) VALUES(?,?,?,?,?)",
                    (u["id"], st["plan_code"], st["amount_inr"], utr, now_iso()),
                )
                rid = cur.lastrowid
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Approve Plan", callback_data=f"pay_ok_{rid}"),
                 InlineKeyboardButton("❌ Reject", callback_data=f"pay_no_{rid}")],
            ])
            tg_notify(
                f"💳 <b>PAYMENT APPROVAL #{rid}</b>\n"
                f"👤 User: @{esc(u['username'])} (<code>{tid}</code>)\n"
                f"💎 Plan: <b>{st['plan_code'].upper()}</b> — ₹{st['amount_inr']}\n"
                f"🧾 UTR: <code>{esc(utr)}</code>",
                reply_markup=kb,
            )
            await update.message.reply_text(
                f"✅ UTR <code>{esc(utr)}</code> submitted! Admin approval message sent. Your plan will activate shortly.",
                parse_mode="HTML",
                reply_markup=MAIN_MENU_KB,
            )
            return

        if not _is_tg_admin(tid):
            return

        if st.get("action") == "gift_plan":
            _USER_STATE.pop(tid, None)
            parts = txt.split()
            if len(parts) != 2:
                await update.message.reply_text("❌ Format: <code>telegram_id_or_username 1m</code>", parse_mode="HTML")
                return
            target, pcode = parts[0], parts[1].lower()
            with db_ctx() as c:
                tu = c.execute(
                    "SELECT id, username FROM users WHERE telegram_id=? OR LOWER(username)=LOWER(?)",
                    (target, target.lstrip("@")),
                ).fetchone()
                if not tu:
                    await update.message.reply_text("❌ User not found.")
                    return
                if pcode == "revoke":
                    c.execute("UPDATE users SET plan='none', plan_expires_at=NULL, max_projects=0, is_gifted=0 WHERE id=?", (tu["id"],))
                    for p in c.execute("SELECT id FROM projects WHERE user_id=?", (tu["id"],)).fetchall():
                        manager.stop(p["id"], force=True)
                    await update.message.reply_text(f"🚫 Revoked plan & stopped bots for @{tu['username']}.", reply_markup=_admin_menu_kb())
                    return
                try:
                    exp, pname = activate_user_plan(tu["id"], pcode, gifted=True, cursor=c)
                except ValueError:
                    await update.message.reply_text("❌ Invalid plan code (use <code>1m</code>, <code>2m</code>, <code>3m</code>, or <code>revoke</code>).", parse_mode="HTML")
                    return
            tg_notify_user(tu["id"], f"🎁 <b>GIFT RECEIVED!</b>\nAdmin gifted you <b>{pname}</b> (valid till <code>{exp[:10]}</code>).")
            await update.message.reply_text(f"✅ Gifted <b>{pname}</b> to @{tu['username']} till {exp[:10]}.", parse_mode="HTML", reply_markup=_admin_menu_kb())
            return

        if st.get("action") == "broadcast":
            _USER_STATE.pop(tid, None)
            with db_ctx() as c:
                users = c.execute("SELECT telegram_id FROM users WHERE telegram_id IS NOT NULL").fetchall()
            sent = 0
            for row in users:
                try:
                    await tg_app.bot.send_message(chat_id=row["telegram_id"], text=f"📢 <b>ANNOUNCEMENT</b>\n\n{txt}", parse_mode="HTML")
                    sent += 1
                except Exception:
                    pass
            await update.message.reply_text(f"✅ Broadcast sent to <b>{sent}</b> users.", parse_mode="HTML", reply_markup=_admin_menu_kb())

    async def on_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        q = update.callback_query
        tid = str(update.effective_user.id)
        u = get_or_create_tg_user(update.effective_user)
        data = q.data

        if data.startswith("f_open_"):
            await q.answer()
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
            if not p:
                await q.message.edit_text("❌ File not found.")
                return
            st = manager.stats(pid)
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔴 STOP", callback_data=f"f_stop_{pid}"),
                 InlineKeyboardButton("🔄 RESTART", callback_data=f"f_rst_{pid}")],
                [InlineKeyboardButton("🗑 DELETE", callback_data=f"f_del_{pid}"),
                 InlineKeyboardButton("📦 LOGS", callback_data=f"f_log_{pid}")],
                [InlineKeyboardButton("⬅ BACK", callback_data="f_back")],
            ])
            await q.message.edit_text(
                f"📁 <b>MY FILES</b>\n"
                f"CONTROLS FOR <b>{esc(p['name']).upper()}</b>\n"
                f"Status: <b>{'🟢 RUNNING' if st['alive'] else '🔴 STOPPED'}</b> | RAM: {st['ram_mb']}MB | {st['uptime']}",
                parse_mode="HTML",
                reply_markup=kb,
            )
            return

        if data.startswith("f_stop_"):
            await q.answer("Stopping...")
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
                if p:
                    manager.stop(pid)
                    c.execute("UPDATE projects SET status='stopped', pid=NULL WHERE id=?", (pid,))
            await q.message.edit_text(f"🔴 Stopped <b>{esc(p['name'])}</b>.", parse_mode="HTML")
            return

        if data.startswith("f_rst_"):
            await q.answer("Restarting...")
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
            if not p or p["approval_status"] != "approved" or not is_user_plan_active(u):
                await q.message.edit_text("⛔ Cannot start (plan expired or pending admin approval).")
                return
            manager.stop(pid)
            time.sleep(0.3)
            manager._try_restart(pid)
            await q.message.edit_text(f"🔄 Restarted <b>{esc(p['name'])}</b>!", parse_mode="HTML")
            return

        if data.startswith("f_del_"):
            await q.answer("Deleted")
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
                if p:
                    manager.stop(pid, force=True)
                    shutil.rmtree(p["directory"], ignore_errors=True)
                    shutil.rmtree(VENVS_DIR / f"proj_{pid}", ignore_errors=True)
                    c.execute("DELETE FROM projects WHERE id=?", (pid,))
            await q.message.edit_text("🗑 File deleted permanently.")
            return

        if data.startswith("f_log_"):
            await q.answer()
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
            if not p:
                return
            logs = read_project_logs(pid)
            await q.message.reply_text(
                f"📦 <b>LOGS FOR {esc(p['name']).upper()}:</b>\n<pre>{esc(logs)}</pre>",
                parse_mode="HTML",
            )
            return

        if data == "f_back":
            await q.answer()
            with db_ctx() as c:
                projs = c.execute("SELECT * FROM projects WHERE user_id=? ORDER BY id DESC", (u["id"],)).fetchall()
            btns = [[InlineKeyboardButton(f"{'🟢' if manager.is_alive(p['id']) else '🔴'} {p['name']}", callback_data=f"f_open_{p['id']}")] for p in projs]
            await q.message.edit_text("📁 <b>YOUR FILES:</b>", parse_mode="HTML", reply_markup=InlineKeyboardMarkup(btns))
            return

        if data in ("buy_1m", "buy_2m", "buy_3m"):
            allowed, reason = can_renew_plan(u)
            if not allowed:
                await q.answer(f"🔒 {reason}", show_alert=True)
                return
            await q.answer()
            code = data.split("_")[1]
            pmap = {"1m": ("1 Month Starter", 50, 30), "2m": ("2 Months Pro", 99, 60), "3m": ("3 Months Ultra", 139, 90)}
            pname, amt, days = pmap[code]
            upi = get_setting("upi_id", UPI_ID)
            _USER_STATE[tid] = {"action": "submit_utr", "plan_code": code, "amount_inr": amt}
            await q.message.edit_text(
                f"💳 <b>BUY {pname.upper()}</b>\n"
                "━━━━━━━━━━━━━━━━━━\n"
                f"💰 Amount: <b>₹{amt}</b> ({days} Days)\n"
                f"🏦 Pay to UPI: <code>{esc(upi)}</code>\n\n"
                "Payment pannittu, unga <b>12-Digit UTR / Transaction ID</b>-ah indha chat-la send pannunga:",
                parse_mode="HTML",
            )
            return

        await q.answer()
        if not _is_tg_admin(tid):
            await q.message.reply_text("⛔ Admin only.")
            return

        if data == "adm_home":
            _USER_STATE.pop(tid, None)
            await q.message.edit_text("👑 <b>ADMIN CONTROL PANEL — V5</b>", parse_mode="HTML", reply_markup=_admin_menu_kb())

        elif data == "adm_syslife":
            txt, kb = _system_life_text_and_kb()
            await q.message.edit_text(txt, parse_mode="HTML", reply_markup=kb)

        elif data.startswith("adm_log_"):
            pid = int(data.split("_")[-1])
            logs = read_project_logs(pid)
            await q.message.reply_text(f"📄 <b>BOT #{pid} LOGS:</b>\n<pre>{esc(logs)}</pre>", parse_mode="HTML")

        elif data.startswith("adm_rst_"):
            pid = int(data.split("_")[-1])
            manager.stop(pid)
            time.sleep(0.3)
            manager._try_restart(pid)
            txt, kb = _system_life_text_and_kb()
            await q.message.edit_text(txt, parse_mode="HTML", reply_markup=kb)

        elif data.startswith("adm_stop_"):
            pid = int(data.split("_")[-1])
            manager.stop(pid)
            with db_ctx() as c:
                c.execute("UPDATE projects SET status='stopped', pid=NULL WHERE id=?", (pid,))
            txt, kb = _system_life_text_and_kb()
            await q.message.edit_text(txt, parse_mode="HTML", reply_markup=kb)

        elif data == "adm_pending":
            with db_ctx() as c:
                p = c.execute(
                    "SELECT p.*, u.username FROM projects p JOIN users u ON u.id=p.user_id "
                    "WHERE p.approval_status='pending' ORDER BY p.id ASC LIMIT 1"
                ).fetchone()
            if not p:
                await q.message.edit_text("✅ No pending bot approvals.", reply_markup=_admin_menu_kb())
                return
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Approve & Start", callback_data=f"appr_ok_{p['id']}"),
                 InlineKeyboardButton("❌ Reject", callback_data=f"appr_no_{p['id']}")],
                [InlineKeyboardButton("📄 Inspect Code", callback_data=f"adm_viewfile_{p['id']}"),
                 InlineKeyboardButton("🔙 Back", callback_data="adm_home")],
            ])
            await q.message.edit_text(
                f"🟡 <b>PENDING BOT #{p['id']}</b>\n"
                f"👤 User: @{esc(p['username'])}\n"
                f"📄 File: <code>{esc(p['original_filename'])}</code>\n"
                f"🔍 Scan: {esc(p['review_notes'] or 'Clean')}",
                parse_mode="HTML",
                reply_markup=kb,
            )

        elif data.startswith("appr_ok_"):
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
                if p:
                    c.execute("UPDATE projects SET approval_status='approved', reviewed_at=? WHERE id=?", (now_iso(), pid))
            if p:
                manager.auto_install_background(pid, auto_start_after=True)
                tg_notify_user(p["user_id"], f"✅ Your bot <b>{esc(p['name'])}</b> is approved! Packages are auto-installing & bot is starting.")
            await q.message.edit_text(f"✅ Approved & started bot #{pid}!", reply_markup=_admin_menu_kb())

        elif data.startswith("appr_no_"):
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
                if p:
                    c.execute("UPDATE projects SET approval_status='rejected' WHERE id=?", (pid,))
            if p:
                tg_notify_user(p["user_id"], f"❌ Your file <b>{esc(p['name'])}</b> was rejected by admin.")
            await q.message.edit_text(f"❌ Rejected bot #{pid}.", reply_markup=_admin_menu_kb())

        elif data == "adm_payments":
            with db_ctx() as c:
                pay = c.execute(
                    "SELECT r.*, u.username FROM payment_requests r JOIN users u ON u.id=r.user_id "
                    "WHERE r.status='pending' ORDER BY r.id ASC LIMIT 1"
                ).fetchone()
            if not pay:
                await q.message.edit_text("✅ No pending payment requests.", reply_markup=_admin_menu_kb())
                return
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Approve Plan", callback_data=f"pay_ok_{pay['id']}"),
                 InlineKeyboardButton("❌ Reject", callback_data=f"pay_no_{pay['id']}")],
                [InlineKeyboardButton("🔙 Back", callback_data="adm_home")],
            ])
            await q.message.edit_text(
                f"💳 <b>PAYMENT #{pay['id']}</b>\n"
                f"👤 User: @{esc(pay['username'])}\n"
                f"💎 Plan: <b>{pay['plan_code'].upper()}</b> (₹{pay['amount_inr']})\n"
                f"🧾 UTR: <code>{esc(pay['utr_ref'])}</code>",
                parse_mode="HTML",
                reply_markup=kb,
            )

        elif data.startswith("pay_ok_"):
            rid = int(data.split("_")[-1])
            with db_ctx() as c:
                pay = c.execute("SELECT * FROM payment_requests WHERE id=?", (rid,)).fetchone()
                if not pay or pay["status"] != "pending":
                    await q.message.edit_text("⚠️ Already processed!", reply_markup=_admin_menu_kb())
                    return
                exp, pname = activate_user_plan(pay["user_id"], pay["plan_code"], cursor=c)
                c.execute("UPDATE payment_requests SET status='approved' WHERE id=?", (rid,))
            tg_notify_user(pay["user_id"], f"🎉 <b>{pname}</b> activated! Valid till <code>{exp[:10]}</code>.")
            await q.message.edit_text(f"✅ Payment #{rid} approved & {pname} activated!", reply_markup=_admin_menu_kb())

        elif data.startswith("pay_no_"):
            rid = int(data.split("_")[-1])
            with db_ctx() as c:
                pay = c.execute("SELECT * FROM payment_requests WHERE id=?", (rid,)).fetchone()
                if pay and pay["status"] == "pending":
                    c.execute("UPDATE payment_requests SET status='rejected' WHERE id=?", (rid,))
                    tg_notify_user(pay["user_id"], "❌ Payment rejected by admin. Contact owner.")
            await q.message.edit_text(f"❌ Payment #{rid} rejected.", reply_markup=_admin_menu_kb())

        elif data == "adm_gift":
            _USER_STATE[tid] = {"action": "gift_plan"}
            await q.message.edit_text(
                "🎁 <b>GIFT / REVOKE SUBSCRIPTION</b>\n\n"
                "Send: <code>telegram_id_or_username 1m</code> (or <code>2m</code>, <code>3m</code>)\n"
                "To remove plan: <code>telegram_id_or_username revoke</code>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="adm_home")]]),
            )

        elif data == "adm_files":
            with db_ctx() as c:
                rows = c.execute(
                    "SELECT p.*, u.username FROM projects p JOIN users u ON u.id=p.user_id ORDER BY p.id DESC LIMIT 15"
                ).fetchall()
            if not rows:
                await q.message.edit_text("📭 No customer files uploaded yet.", reply_markup=_admin_menu_kb())
                return
            btns = [[InlineKeyboardButton(f"#{r['id']} {r['name']} (@{r['username']})", callback_data=f"adm_viewfile_{r['id']}")] for r in rows]
            btns.append([InlineKeyboardButton("🔙 Back", callback_data="adm_home")])
            await q.message.edit_text("📁 <b>CUSTOMER FILES INSPECTOR</b>", parse_mode="HTML", reply_markup=InlineKeyboardMarkup(btns))

        elif data.startswith("adm_viewfile_"):
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
            if not p:
                return
            entry = Path(p["directory"]) / (p["entry_point"] or "main.py")
            snippet = entry.read_text(encoding="utf-8", errors="replace")[:3200] if entry.exists() else "File missing"
            await q.message.reply_text(
                f"📄 <b>#{pid} {esc(p['name'])}</b> (<code>{esc(p['entry_point'])}</code>)\n<pre>{esc(snippet)}</pre>",
                parse_mode="HTML",
            )

        elif data == "adm_users":
            with db_ctx() as c:
                users = c.execute("SELECT * FROM users ORDER BY id DESC LIMIT 20").fetchall()
            lines = ["👥 <b>RECENT USERS</b>\n"]
            for r in users:
                role = "👑" if (OWNER_ID and str(r["telegram_id"]) == OWNER_ID) else ("🛡" if r["is_admin"] else "👤")
                lines.append(f"{role} @{esc(r['username'])} (<code>{r['telegram_id'] or r['id']}</code>) — {r['plan'].upper()}")
            await q.message.edit_text("\n".join(lines), parse_mode="HTML", reply_markup=_admin_menu_kb())

        elif data == "adm_broadcast":
            _USER_STATE[tid] = {"action": "broadcast"}
            await q.message.edit_text(
                "📢 Send the broadcast message now:",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="adm_home")]]),
            )

        elif data == "adm_backup":
            await q.message.edit_text("⏳ Creating full ZIP backup...")
            zpath = create_full_backup_zip()
            with open(zpath, "rb") as f:
                await q.message.reply_document(document=f, filename=zpath.name, caption=f"📦 Full Backup ({now_iso()})")
            await q.message.reply_text("✅ Backup sent!", reply_markup=_admin_menu_kb())

        elif data == "adm_restore_ask":
            files = sorted(BACKUPS_DIR.glob("full_backup_*.zip"), key=lambda x: x.stat().st_mtime, reverse=True)
            if not files:
                await q.message.edit_text("❌ No local backup ZIP found to restore.", reply_markup=_admin_menu_kb())
                return
            latest = files[0].name
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(f"♻️ Confirm Restore ({latest})", callback_data="adm_restore_go")],
                [InlineKeyboardButton("🔙 Cancel", callback_data="adm_home")],
            ])
            await q.message.edit_text(
                f"⚠️ <b>RESTORE BACKUP?</b>\nThis will overwrite current DB & project files with <code>{latest}</code> (a safety backup will be saved first).",
                parse_mode="HTML",
                reply_markup=kb,
            )

        elif data == "adm_restore_go":
            files = sorted(BACKUPS_DIR.glob("full_backup_*.zip"), key=lambda x: x.stat().st_mtime, reverse=True)
            if not files:
                return
            pre = restore_full_backup_zip(files[0])
            await q.message.edit_text(
                f"✅ Restored from <code>{files[0].name}</code>!\nSafety backup saved: <code>{pre.name}</code>",
                parse_mode="HTML",
                reply_markup=_admin_menu_kb(),
            )

        elif data == "adm_settings":
            up = "🟢 ON" if get_setting("upload_system_enabled", "1") == "1" else "🔴 OFF"
            aa = "🟢 ON" if get_setting("auto_approval_enabled", "0") == "1" else "🔴 OFF"
            mt = "🟢 ON" if get_setting("maintenance", "0") == "1" else "🔴 OFF"
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(f"Uploads: {up}", callback_data="tgl_upload_system_enabled")],
                [InlineKeyboardButton(f"Auto-Approval: {aa}", callback_data="tgl_auto_approval_enabled")],
                [InlineKeyboardButton(f"Maintenance: {mt}", callback_data="tgl_maintenance")],
                [InlineKeyboardButton("🔙 Back", callback_data="adm_home")],
            ])
            await q.message.edit_text("⚙️ <b>QUICK SYSTEM TOGGLES</b>", parse_mode="HTML", reply_markup=kb)

        elif data.startswith("tgl_"):
            key = data[4:]
            new_v = "0" if get_setting(key, "0") == "1" else "1"
            with db_ctx() as c:
                c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, new_v))
            await q.message.edit_text(f"✅ Updated <code>{key}</code> = <b>{new_v}</b>", parse_mode="HTML", reply_markup=_admin_menu_kb())

    async def _run():
        global tg_app
        tg_app = ApplicationBuilder().token(BOT_TOKEN).build()
        tg_app.add_handler(CommandHandler("start", cmd_start))
        tg_app.add_handler(CommandHandler("link", cmd_link))
        tg_app.add_handler(CommandHandler("admin", cmd_admin))
        tg_app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
        tg_app.add_handler(CallbackQueryHandler(on_callback))
        tg_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu_and_text))
        await tg_app.initialize()
        await tg_app.start()
        await tg_app.updater.start_polling()
        print("[telegram] V5 commercial bot started")
        await asyncio.Event().wait()

    def thread_main():
        global _tg_loop
        _tg_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_tg_loop)
        try:
            _tg_loop.run_until_complete(_run())
        except Exception as e:
            print(f"[telegram] fatal: {e}")

    threading.Thread(target=thread_main, daemon=True).start()


def tg_notify(text: str, reply_markup=None):
    if not (TG_AVAILABLE and BOT_TOKEN and OWNER_ID and _tg_loop):
        return
    async def _send():
        try:
            await tg_app.bot.send_message(chat_id=OWNER_ID, text=text, parse_mode="HTML", reply_markup=reply_markup)
        except Exception as e:
            print(f"[tg_notify] {e}")
    try:
        asyncio.run_coroutine_threadsafe(_send(), _tg_loop)
    except Exception:
        pass


def tg_notify_document(file_path: Path, caption: str):
    if not (TG_AVAILABLE and BOT_TOKEN and OWNER_ID and _tg_loop):
        return
    async def _send():
        try:
            with open(file_path, "rb") as f:
                await tg_app.bot.send_document(chat_id=OWNER_ID, document=f, filename=file_path.name, caption=caption)
        except Exception as e:
            print(f"[tg_doc] {e}")
    try:
        asyncio.run_coroutine_threadsafe(_send(), _tg_loop)
    except Exception:
        pass


def tg_notify_user(user_id, text: str):
    if not (TG_AVAILABLE and BOT_TOKEN and _tg_loop):
        return
    with db_ctx() as c:
        row = c.execute("SELECT telegram_id FROM users WHERE id=?", (user_id,)).fetchone()
    if not row or not row["telegram_id"]:
        return
    chat_id = str(row["telegram_id"])
    async def _send():
        try:
            await tg_app.bot.send_message(chat_id=chat_id, text=text, parse_mode="HTML")
        except Exception as e:
            print(f"[tg_user] {e}")
    try:
        asyncio.run_coroutine_threadsafe(_send(), _tg_loop)
    except Exception:
        pass


# ─────────────────────────────────────────────────────────────────────────────
# FLASK APP + FULL WEB DASHBOARD, CODE EDITOR & ADMIN PANEL
# ─────────────────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config.update(
    MAX_CONTENT_LENGTH=MAX_UPLOAD_MB * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
)
app.teardown_appcontext(close_db)


def csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def require_csrf():
    if request.method in ("POST", "PUT", "DELETE", "PATCH"):
        tok = request.headers.get("X-CSRF-Token") or request.form.get("_csrf")
        if not tok or tok != session.get("csrf"):
            abort(403, "CSRF")


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return get_db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("user_id"):
            return jsonify({"error": "unauthorized"}), 401 if request.path.startswith("/api/") else redirect("/login")
        return f(*a, **k)
    return w


def admin_required(f):
    @wraps(f)
    def w(*a, **k):
        u = current_user()
        if not u or not u["is_admin"]:
            return jsonify({"error": "forbidden"}), 403
        return f(*a, **k)
    return w


@app.before_request
def _before():
    csrf()


def esc(s):
    if s is None:
        return ""
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;"))


STYLE = """
:root{
  --bg:#05050B; --bg2:#090A12; --card:#10111D; --pri:#B45CFF; --cyan:#00D9FF;
  --gold:#FFC928; --ok:#16D98B; --err:#FF4565; --txt:#fff; --mute:#8B8FA8;
  --border:rgba(180,92,255,.18); --sidebar:#0B0C15;
}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--txt);
  font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
  min-height:100vh;line-height:1.5}
a{color:var(--cyan);text-decoration:none}
.container{max-width:1200px;margin:0 auto;padding:20px}
.nav{position:sticky;top:0;z-index:100;display:flex;gap:12px;align-items:center;
  padding:14px 20px;background:rgba(9,10,18,.9);backdrop-filter:blur(20px);
  border-bottom:1px solid var(--border);flex-wrap:wrap}
.nav .brand{font-size:18px;font-weight:800;
  background:linear-gradient(135deg,var(--pri),var(--cyan));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent}
.nav .spacer{flex:1}
.btn{display:inline-flex;align-items:center;gap:6px;padding:10px 16px;border-radius:10px;
  border:1px solid var(--border);background:linear-gradient(135deg,var(--pri),var(--cyan));
  color:#fff;cursor:pointer;font-weight:600;font-size:13px;transition:all .2s}
.btn.ghost{background:transparent;color:var(--txt)}
.btn.ok{background:linear-gradient(135deg,var(--ok),#0fb870)}
.btn.danger{background:linear-gradient(135deg,var(--err),#c2304a)}
.btn.gold{background:linear-gradient(135deg,var(--gold),#e0a800);color:#111}
.btn.sm{padding:6px 12px;font-size:12px}
.btn:disabled{opacity:.45;cursor:not-allowed}
.card{background:var(--card);border:1px solid var(--border);border-radius:16px;padding:20px;margin-bottom:14px}
.grid{display:grid;gap:14px}
.g3{grid-template-columns:repeat(auto-fit,minmax(260px,1fr))}
.g4{grid-template-columns:repeat(auto-fit,minmax(160px,1fr))}
.muted{color:var(--mute);font-size:13px}
input,textarea,select{width:100%;padding:11px 14px;border-radius:10px;
  background:var(--bg2);border:1px solid var(--border);color:var(--txt);font-size:14px;outline:none}
textarea.code{font-family:'SF Mono',Menlo,Consolas,monospace;font-size:13px;line-height:1.5;background:#020206;color:#d6f5d6}
.badge{display:inline-block;padding:3px 10px;border-radius:20px;font-size:11px;font-weight:700}
.badge.running,.badge.approved,.badge.ready{background:rgba(22,217,139,.15);color:var(--ok)}
.badge.stopped{background:rgba(139,143,168,.15);color:var(--mute)}
.badge.crashed,.badge.failed,.badge.rejected{background:rgba(255,69,101,.15);color:var(--err)}
.badge.pending,.badge.installing{background:rgba(255,201,40,.15);color:var(--gold)}
.stat{background:var(--card);padding:18px;border-radius:14px;border:1px solid var(--border)}
.stat .v{font-size:22px;font-weight:800;background:linear-gradient(135deg,var(--pri),var(--cyan));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent}
.stat .l{color:var(--mute);font-size:11px;text-transform:uppercase;margin-top:4px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:10px;text-align:left;border-bottom:1px solid var(--border)}
th{color:var(--mute);font-size:11px;text-transform:uppercase}
.mono{font-family:'SF Mono',Menlo,Consolas,monospace;font-size:12px}
.log{background:#000;color:#a0e0a0;padding:14px;border-radius:10px;font-family:monospace;
  font-size:12px;max-height:380px;overflow-y:auto;white-space:pre-wrap;word-break:break-all;border:1px solid var(--border)}
.toast{position:fixed;top:20px;right:20px;padding:14px 20px;border-radius:12px;
  background:var(--card);border:1px solid var(--ok);z-index:99999;max-width:340px}
.toast.err{border-color:var(--err)}
.tab{display:flex;gap:6px;border-bottom:1px solid var(--border);margin-bottom:16px;overflow-x:auto}
.tab button{padding:10px 16px;background:none;border:none;color:var(--mute);border-bottom:2px solid transparent;cursor:pointer}
.tab button.on{color:var(--pri);border-bottom-color:var(--pri)}
.pane{display:none}.pane.on{display:block}
.drop{border:2px dashed var(--border);border-radius:14px;padding:36px;text-align:center;cursor:pointer}
.admin-wrap{display:grid;grid-template-columns:240px 1fr;min-height:calc(100vh - 60px)}
.admin-side{background:var(--sidebar);border-right:1px solid var(--border);padding:16px 10px}
.admin-side a{display:flex;align-items:center;gap:8px;padding:10px 12px;border-radius:10px;color:var(--txt);font-size:13px;margin:2px 0}
.admin-side a.on{background:rgba(180,92,255,.22);border:1px solid var(--border)}
.admin-main{padding:24px;overflow-x:auto}
@media(max-width:760px){.admin-wrap{grid-template-columns:1fr}.admin-side{display:flex;overflow-x:auto}}
"""

JS = """
async function api(method,url,body,isForm){
  const opts={method,headers:{}};
  const c=document.querySelector('meta[name="csrf"]')?.content;
  if(c) opts.headers['X-CSRF-Token']=c;
  if(isForm){opts.body=body;}
  else if(body){opts.headers['Content-Type']='application/json';opts.body=JSON.stringify(body);}
  const r=await fetch(url,opts);
  let d; try{d=await r.json();}catch(e){d={error:'bad response'};}
  if(!r.ok) throw new Error(d.error||('HTTP '+r.status));
  return d;
}
function toast(m,t='ok'){
  const el=document.createElement('div');el.className='toast '+(t==='err'?'err':'');el.textContent=m;
  document.body.appendChild(el);setTimeout(()=>el.remove(),3500);
}
async function doLogout(){try{await api('POST','/api/logout');}catch(e){}location.href='/login';}
"""


def page(title, body, user=None, extra_js="", nav_override=None):
    s = {r["key"]: r["value"] for r in get_db().execute("SELECT key,value FROM settings")}
    if s.get("maintenance") == "1" and (not user or not user["is_admin"]):
        return "<html><body style='background:#05050B;color:#fff;padding:40px;text-align:center'><h1>🔧 Under Maintenance</h1></body></html>", 503
    if nav_override:
        nav = nav_override
    elif user:
        adm = '<a href="/admin" style="color:var(--gold)">👑 Admin</a>' if user["is_admin"] else ""
        nav = f"""
        <div class="nav">
          <span class="brand">⚡ {esc(s.get('site_name','PK Cloud Host'))} V5</span>
          <div class="spacer"></div>
          <a href="/dashboard">Dashboard</a>
          <a href="/upload">Upload</a>
          <a href="/plans" style="color:var(--gold)">💎 Plans</a>
          {adm}
          <span class="muted">@{esc(user['username'])}</span>
          <button class="btn ghost sm" onclick="doLogout()">Logout</button>
        </div>"""
    else:
        nav = f"""
        <div class="nav">
          <span class="brand">⚡ {esc(s.get('site_name','PK Cloud Host'))} V5</span>
          <div class="spacer"></div>
          <a href="/plans">💎 Pricing</a>
          <a href="/login">Login</a>
          <a href="/register" class="btn sm">Sign Up</a>
        </div>"""
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="csrf" content="{csrf()}"><style>{STYLE}</style></head>
<body>{nav}{body}<script>{JS}{extra_js}</script></body></html>"""


@app.route("/")
def page_index():
    if session.get("user_id"):
        return redirect("/dashboard")
    plans = get_db().execute("SELECT * FROM plans WHERE active=1 AND price_inr>0 ORDER BY price_inr").fetchall()
    p_cards = "".join(
        f'<div class="card" style="text-align:center">'
        f'<h3>{esc(p["name"])}</h3>'
        f'<div style="font-size:32px;font-weight:800;color:var(--gold);margin:10px 0">₹{p["price_inr"]}</div>'
        f'<div class="muted">{p["days"]} Days Validity • Up to {p["max_projects"]} Bots</div>'
        f'<a href="/register" class="btn" style="margin-top:12px">Get Started</a></div>'
        for p in plans
    )
    body = f"""<div class="container">
      <div style="text-align:center;padding:50px 10px">
        <h1 style="font-size:36px;background:linear-gradient(135deg,var(--pri),var(--cyan));-webkit-background-clip:text;-webkit-text-fill-color:transparent">
          ⚡ PK Python Hosting 24/7 — V5
        </h1>
        <p class="muted" style="margin:12px 0 24px">Upload your Telegram Bot (.py or .zip). Packages auto-install. Stay online 24/7.</p>
        <a href="/register" class="btn">🚀 Create Account</a>
        <a href="/login" class="btn ghost">🔑 Login</a>
      </div>
      <div class="grid g3">{p_cards}</div>
    </div>"""
    return page("Home", body)


@app.route("/register")
def page_register():
    body = """<div class="container"><div class="card" style="max-width:400px;margin:50px auto">
      <h2>📝 Create Account</h2>
      <div style="margin-top:14px"><label class="muted">Username</label><input id="u" placeholder="username"></div>
      <div style="margin-top:12px"><label class="muted">Password (8+ chars)</label><input id="p" type="password"></div>
      <button class="btn" style="width:100%;margin-top:18px;justify-content:center" onclick="reg()">Create Account</button>
    </div></div>"""
    js = """async function reg(){
      const u=document.getElementById('u').value.trim(), p=document.getElementById('p').value;
      try{await api('POST','/api/register',{username:u,password:p});toast('Account created!');setTimeout(()=>location.href='/dashboard',500);}
      catch(e){toast(e.message,'err');}
    }"""
    return page("Register", body, extra_js=js)


@app.route("/login")
def page_login():
    body = """<div class="container"><div class="card" style="max-width:400px;margin:50px auto">
      <h2>🔑 Login</h2>
      <div style="margin-top:14px"><label class="muted">Username</label><input id="u"></div>
      <div style="margin-top:12px"><label class="muted">Password</label><input id="p" type="password"></div>
      <button class="btn" style="width:100%;margin-top:18px;justify-content:center" onclick="log()">Login</button>
    </div></div>"""
    js = """async function log(){
      const u=document.getElementById('u').value.trim(), p=document.getElementById('p').value;
      try{await api('POST','/api/login',{username:u,password:p,remember:true});location.href='/dashboard';}
      catch(e){toast(e.message,'err');}
    }"""
    return page("Login", body, extra_js=js)


@app.route("/api/register", methods=["POST"])
def api_register():
    require_csrf()
    d = request.get_json() or {}
    u = (d.get("username") or "").strip()
    p = d.get("password") or ""
    if not re.match(r"^[a-zA-Z0-9_]{3,32}$", u):
        return jsonify({"error": "Invalid username (3-32 chars)"}), 400
    if len(p) < 8:
        return jsonify({"error": "Password min 8 chars"}), 400
    db = get_db()
    if db.execute("SELECT 1 FROM users WHERE LOWER(username)=LOWER(?)", (u,)).fetchone():
        return jsonify({"error": "Username already taken"}), 400
    is_first = db.execute("SELECT COUNT(*) c FROM users").fetchone()["c"] == 0
    is_admin = int(is_first or u.lower() == OWNER_USER.lower())
    exp = (now_dt() + timedelta(days=365)).isoformat(timespec="seconds") if is_admin else None
    db.execute(
        "INSERT INTO users(username,password_hash,is_admin,plan,plan_expires_at,max_projects,created_at) "
        "VALUES(?,?,?,?,?,?,?)",
        (u, generate_password_hash(p), is_admin, "3m" if is_admin else "none", exp, 50 if is_admin else 0, now_iso())
    )
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/login", methods=["POST"])
def api_login():
    require_csrf()
    d = request.get_json() or {}
    u = (d.get("username") or "").strip()
    p = d.get("password") or ""
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE LOWER(username)=LOWER(?)", (u,)).fetchone()
    if not row or not check_password_hash(row["password_hash"], p):
        return jsonify({"error": "Invalid credentials"}), 401
    if row["suspended"]:
        return jsonify({"error": "Account suspended"}), 403
    session.permanent = True
    session["user_id"] = row["id"]
    db.execute("UPDATE users SET last_login=? WHERE id=?", (now_iso(), row["id"]))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"ok": True})


@app.route("/plans")
def page_plans():
    u = current_user()
    db = get_db()
    plans = db.execute("SELECT * FROM plans WHERE active=1 AND price_inr>0 ORDER BY price_inr").fetchall()
    upi = get_setting("upi_id", UPI_ID)
    allowed, lock_msg = can_renew_plan(u) if u else (True, "")
    lock_note = "" if allowed else f'<div class="card" style="border-color:var(--gold);color:var(--gold)">🔒 {esc(lock_msg)}</div>'
    cards = "".join(
        f'<div class="card" style="text-align:center">'
        f'<h3>{esc(p["name"])}</h3>'
        f'<div style="font-size:32px;font-weight:800;color:var(--gold);margin:10px 0">₹{p["price_inr"]}</div>'
        f'<div class="muted">{p["days"]} Days • Max {p["max_projects"]} Bots</div>'
        f'<button class="btn gold" style="margin-top:14px" onclick="selectPlan(\'{p["code"]}\',{p["price_inr"]})" {"" if allowed else "disabled"}>Select Plan</button>'
        f'</div>' for p in plans
    )
    body = f"""<div class="container">
      <h1 style="margin-bottom:16px">💎 Subscription Plans</h1>
      {lock_note}
      <div class="grid g3">{cards}</div>
      <div class="card" id="pay-box" style="display:none;margin-top:16px">
        <h3>💳 Complete UPI Payment</h3>
        <p style="margin:8px 0">Pay <b id="pay-amt" style="color:var(--gold)"></b> to UPI ID: <code style="font-size:16px">{esc(upi)}</code></p>
        <input id="pcode" type="hidden">
        <div style="margin-top:10px"><label class="muted">Enter 12-Digit UPI Transaction ID / UTR Number</label>
          <input id="utr" placeholder="e.g. 435612987654"></div>
        <button class="btn ok" style="margin-top:14px" onclick="submitPay()">Submit Payment Proof</button>
      </div>
    </div>"""
    js = """
    function selectPlan(code, amt){
      document.getElementById('pay-box').style.display='block';
      document.getElementById('pcode').value=code;
      document.getElementById('pay-amt').textContent='₹'+amt;
    }
    async function submitPay(){
      const code=document.getElementById('pcode').value, utr=document.getElementById('utr').value.trim();
      if(!utr) return toast('Enter UTR number','err');
      try{await api('POST','/api/plans/buy',{plan_code:code,utr_ref:utr});toast('Submitted! Admin will activate shortly.');}
      catch(e){toast(e.message,'err');}
    }"""
    return page("Hosting Plans", body, user=u, extra_js=js)


@app.route("/api/plans/buy", methods=["POST"])
@login_required
def api_plans_buy():
    require_csrf()
    u = current_user()
    allowed, reason = can_renew_plan(u)
    if not allowed:
        return jsonify({"error": f"Renewal locked: {reason}"}), 403
    d = request.get_json() or {}
    code = (d.get("plan_code") or "").strip()
    utr = (d.get("utr_ref") or "").strip()[:60]
    if not utr:
        return jsonify({"error": "UTR reference required"}), 400
    db = get_db()
    plan = db.execute("SELECT * FROM plans WHERE code=? AND active=1", (code,)).fetchone()
    if not plan:
        return jsonify({"error": "Invalid plan"}), 400
    cur = db.execute(
        "INSERT INTO payment_requests(user_id,plan_code,amount_inr,utr_ref,created_at) VALUES(?,?,?,?,?)",
        (u["id"], code, plan["price_inr"], utr, now_iso())
    )
    rid = cur.lastrowid
    db.commit()
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Approve Plan", callback_data=f"pay_ok_{rid}"),
         InlineKeyboardButton("❌ Reject", callback_data=f"pay_no_{rid}")],
    ]) if TG_AVAILABLE else None
    tg_notify(
        f"💳 <b>PAYMENT APPROVAL #{rid}</b>\n"
        f"👤 User: @{esc(u['username'])}\n"
        f"💎 Plan: <b>{esc(plan['name'])}</b> (₹{plan['price_inr']})\n"
        f"🧾 UTR: <code>{esc(utr)}</code>",
        reply_markup=kb,
    )
    return jsonify({"ok": True})


@app.route("/dashboard")
@login_required
def page_dashboard():
    u = current_user()
    db = get_db()
    projs = db.execute("SELECT * FROM projects WHERE user_id=? ORDER BY id DESC", (u["id"],)).fetchall()
    active = is_user_plan_active(u)
    exp_str = (u["plan_expires_at"] or "None")[:10]
    cards = ""
    for p in projs:
        st_info = manager.stats(p["id"])
        alive = st_info["alive"]
        appr = p["approval_status"] or "pending"
        can_start = (not alive and appr == "approved" and active)
        cards += f"""
        <div class="card">
          <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px">
            <div>
              <div style="font-size:17px;font-weight:700">
                {esc(p['name'])}
                <span class="badge {appr}">{appr.upper()}</span>
                <span class="badge {'running' if alive else 'stopped'}">{'● LIVE' if alive else '● STOPPED'}</span>
              </div>
              <div class="muted mono" style="margin-top:6px">
                Entry: {esc(p['entry_point'] or '—')} • RAM: {st_info['ram_mb']} MB • CPU: {st_info['cpu']}% • Uptime: {st_info['uptime']}
              </div>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button class="btn sm ok" onclick="startP({p['id']})" {'' if can_start else 'disabled'}>▶ Start</button>
              <button class="btn sm ghost" onclick="stopP({p['id']})" {'' if alive else 'disabled'}>⏹ Stop</button>
              <a class="btn sm" href="/project/{p['id']}">⚙ Manage & Files</a>
            </div>
          </div>
        </div>"""
    body = f"""<div class="container">
      <div class="grid g4" style="margin-bottom:20px">
        <div class="stat"><div class="v">{esc(u['plan'].upper())}</div><div class="l">Plan (Exp: {exp_str})</div></div>
        <div class="stat"><div class="v">{len(projs)} / {u['max_projects']}</div><div class="l">Bot Slots</div></div>
        <div class="stat"><div class="v">{sum(1 for p in projs if manager.is_alive(p['id']))}</div><div class="l">Live Bots</div></div>
        <div class="stat"><div class="v"><a href="/plans" style="font-size:16px">Upgrade ↗</a></div><div class="l">Subscription</div></div>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
        <h2>📦 My Bots</h2>
        <a href="/upload" class="btn">+ Upload New Bot</a>
      </div>
      {cards or '<div class="card" style="text-align:center;padding:40px">📭 No bots yet. <a href="/upload">Upload your first bot!</a></div>'}
    </div>"""
    js = """
    async function startP(id){try{await api('POST','/api/project/'+id+'/start');toast('Starting...');setTimeout(()=>location.reload(),800);}catch(e){toast(e.message,'err');}}
    async function stopP(id){try{await api('POST','/api/project/'+id+'/stop');toast('Stopped');setTimeout(()=>location.reload(),600);}catch(e){toast(e.message,'err');}}
    """
    return page("Dashboard", body, user=u, extra_js=js)


@app.route("/upload")
@login_required
def page_upload():
    u = current_user()
    body = """<div class="container"><div class="card">
      <h2>📤 Upload Bot (.py or .zip)</h2>
      <div><label class="muted">Bot Name</label><input id="n" placeholder="My Telegram Bot"></div>
      <div style="margin-top:14px">
        <div class="drop" onclick="document.getElementById('f').click()">
          <div style="font-size:32px">📁</div>
          <div style="font-weight:600;margin-top:6px">Click to select .py or .zip file</div>
          <div id="fname" style="margin-top:8px;color:var(--cyan);font-weight:700"></div>
        </div>
        <input type="file" id="f" accept=".py,.zip" style="display:none" onchange="pick(this.files[0])">
      </div>
      <button class="btn" style="width:100%;margin-top:18px;justify-content:center" onclick="up(this)">⚡ Upload & Auto-Setup</button>
    </div></div>"""
    js = """
    let file=null;
    function pick(f){if(f){file=f;document.getElementById('fname').textContent='📎 '+f.name;}}
    async function up(btn){
      const n=document.getElementById('n').value.trim();
      if(!n||!file) return toast('Name and file required','err');
      btn.disabled=true;
      const fd=new FormData();
      fd.append('file',file); fd.append('name',n);
      fd.append('_csrf',document.querySelector('meta[name="csrf"]').content);
      try{
        const r=await fetch('/api/project/create',{method:'POST',body:fd});
        const j=await r.json();
        if(!r.ok) throw new Error(j.error||'Failed');
        location.href='/project/'+j.project_id;
      }catch(e){toast(e.message,'err');btn.disabled=false;}
    }"""
    return page("Upload Bot", body, user=u, extra_js=js)


@app.route("/api/project/create", methods=["POST"])
@login_required
def api_create_project():
    require_csrf()
    u = current_user()
    db = get_db()
    cfg = upload_config()
    if not cfg["upload_enabled"] and not u["is_admin"]:
        return jsonify({"error": "Uploads currently disabled by admin"}), 403
    if not is_user_plan_active(u):
        return jsonify({"error": "Your plan has expired. Please renew first."}), 403
    count = db.execute("SELECT COUNT(*) c FROM projects WHERE user_id=?", (u["id"],)).fetchone()["c"]
    if count >= u["max_projects"] and not u["is_admin"]:
        return jsonify({"error": f"Bot slot limit reached ({u['max_projects']})"}), 400

    name = (request.form.get("name") or "").strip()[:100]
    f = request.files.get("file")
    if not name or not f or not f.filename:
        return jsonify({"error": "Name and file required"}), 400
    fn = f.filename.lower()
    if not (fn.endswith(".py") or fn.endswith(".zip")):
        return jsonify({"error": "Only .py or .zip allowed"}), 400

    proj_dir = PROJECTS_DIR / f"{u['id']}_{uuid.uuid4().hex[:10]}"
    proj_dir.mkdir(parents=True, exist_ok=True)
    tmp = proj_dir / "_upload"
    try:
        f.save(str(tmp))
        fsize = tmp.stat().st_size
        if fn.endswith(".zip"):
            safe_extract_zip(tmp, proj_dir)
            tmp.unlink()
        else:
            shutil.move(str(tmp), str(proj_dir / f.filename))
        entry = detect_entry(proj_dir)
        if not entry:
            shutil.rmtree(proj_dir, ignore_errors=True)
            return jsonify({"error": "No entry Python file found"}), 400
        warnings = scan_dangerous_code(proj_dir)
        notes = "; ".join(warnings) if warnings else "Clean scan"
        appr = "approved" if (u["is_admin"] or cfg["effective_mode"] == "auto") else "pending"
        cur = db.execute(
            "INSERT INTO projects(user_id,name,entry_point,directory,approval_status,"
            "review_notes,original_filename,upload_size,submitted_at,file_ext,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (u["id"], name, entry, str(proj_dir), appr, notes, f.filename, fsize, now_iso(),
             "zip" if fn.endswith(".zip") else "py", now_iso())
        )
        pid = cur.lastrowid
        packages = resolve_packages(proj_dir)
        for pkg in packages:
            db.execute("INSERT INTO project_packages(project_id,package) VALUES(?,?)", (pid, pkg))
        db.commit()
        if appr == "approved" and cfg["auto_install"]:
            manager.auto_install_background(pid, auto_start_after=True)
        return jsonify({"ok": True, "project_id": pid, "detected_packages": packages})
    except Exception as e:
        shutil.rmtree(proj_dir, ignore_errors=True)
        return jsonify({"error": str(e)}), 500


def own_project(pid):
    u = current_user()
    p = get_db().execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p:
        abort(404)
    if p["user_id"] != u["id"] and not u["is_admin"]:
        abort(403)
    return p


@app.route("/project/<int:pid>")
@login_required
def page_project(pid):
    p = own_project(pid)
    u = current_user()
    db = get_db()
    pkgs = db.execute("SELECT * FROM project_packages WHERE project_id=?", (pid,)).fetchall()
    envs = db.execute("SELECT * FROM env_vars WHERE project_id=?", (pid,)).fetchall()
    files = sorted([
        str(x.relative_to(p["directory"]))
        for x in Path(p["directory"]).rglob("*")
        if x.is_file() and "__pycache__" not in x.parts
    ])
    st_info = manager.stats(pid)
    alive = st_info["alive"]
    appr = p["approval_status"] or "pending"
    can_run = (appr == "approved" and is_user_plan_active(u))
    file_rows = "".join(
        f'<tr><td class="mono">{esc(f)}</td>'
        f'<td><button class="btn sm ghost" onclick="editFile(\'{esc(f)}\')">✏️ Edit</button></td></tr>'
        for f in files[:200]
    )
    pkg_rows = "".join(
        f'<tr><td class="mono">{esc(r["package"])}</td><td>{"✅" if r["installed"] else "⏳"}</td></tr>'
        for r in pkgs
    )
    env_rows = "".join(
        f'<tr><td class="mono">{esc(r["key"])}</td><td class="mono">••••••</td></tr>'
        for r in envs
    )
    body = f"""<div class="container">
      <div class="card">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px">
          <div>
            <h2>{esc(p['name'])} <span class="badge {appr}">{appr.upper()}</span> <span class="badge {'running' if alive else 'stopped'}">{'● LIVE' if alive else '● STOPPED'}</span></h2>
            <div class="muted mono">Entry: {esc(p['entry_point'])} • RAM: {st_info['ram_mb']} MB • CPU: {st_info['cpu']}%</div>
          </div>
          <div style="display:flex;gap:6px">
            <button class="btn sm ok" onclick="act('start')" {'' if (not alive and can_run) else 'disabled'}>▶ Start</button>
            <button class="btn sm ghost" onclick="act('stop')" {'' if alive else 'disabled'}>⏹ Stop</button>
            <button class="btn sm ghost" onclick="act('restart')" {'' if can_run else 'disabled'}>🔄 Restart</button>
          </div>
        </div>
      </div>
      <div class="card">
        <h3>📁 File Editor & Manager</h3>
        <table><tr><th>Path</th><th>Action</th></tr>{file_rows}</table>
        <div id="editor-box" style="display:none;margin-top:14px">
          <b class="mono" id="ed-title"></b>
          <textarea id="ed-content" class="code" rows="16" style="margin:8px 0"></textarea>
          <button class="btn sm ok" onclick="saveFile(true)">💾 Save & Restart Bot</button>
        </div>
      </div>
      <div class="card"><h3>📦 Packages</h3><table><tr><th>Package</th><th>Status</th></tr>{pkg_rows}</table></div>
      <div class="card"><h3>🔐 Env Vars</h3><table><tr><th>Key</th><th>Value</th></tr>{env_rows}</table></div>
    </div>"""
    js = f"""
    let currentEditPath='';
    async function act(a){{await api('POST','/api/project/{pid}/'+a);location.reload();}}
    async function editFile(path){{
      const d=await api('GET','/api/project/{pid}/file?path='+encodeURIComponent(path));
      currentEditPath=path;
      document.getElementById('ed-title').textContent='Editing: '+path;
      document.getElementById('ed-content').value=d.content;
      document.getElementById('editor-box').style.display='block';
    }}
    async function saveFile(restart){{
      await api('PUT','/api/project/{pid}/file',{{path:currentEditPath,content:document.getElementById('ed-content').value}});
      toast('Saved!');
      if(restart) await act('restart');
    }}"""
    return page(p["name"], body, user=u, extra_js=js)


@app.route("/api/project/<int:pid>/start", methods=["POST"])
@login_required
def api_start(pid):
    require_csrf()
    p = own_project(pid)
    u = current_user()
    if p["approval_status"] != "approved" or not is_user_plan_active(u):
        return jsonify({"error": "Not approved or plan expired"}), 403
    db = get_db()
    envs = {r["key"]: r["value"] for r in db.execute("SELECT key,value FROM env_vars WHERE project_id=?", (pid,))}
    proc = manager.start(pid, p["directory"], p["entry_point"], envs)
    db.execute("UPDATE projects SET status='running', pid=?, started_at=? WHERE id=?", (proc.pid, now_iso(), pid))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/project/<int:pid>/stop", methods=["POST"])
@login_required
def api_stop(pid):
    require_csrf()
    own_project(pid)
    manager.stop(pid)
    db = get_db()
    db.execute("UPDATE projects SET status='stopped', pid=NULL WHERE id=?", (pid,))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/project/<int:pid>/restart", methods=["POST"])
@login_required
def api_restart(pid):
    require_csrf()
    own_project(pid)
    manager.stop(pid)
    time.sleep(0.3)
    return api_start(pid)


def safe_join(base, rel):
    target = (Path(base) / rel).resolve()
    if not str(target).startswith(str(Path(base).resolve())):
        abort(403, "Path traversal")
    return target


@app.route("/api/project/<int:pid>/file")
@login_required
def api_file_get(pid):
    p = own_project(pid)
    f = safe_join(p["directory"], request.args.get("path", ""))
    if not f.is_file():
        abort(404)
    return jsonify({"content": f.read_text(encoding="utf-8", errors="replace")})


@app.route("/api/project/<int:pid>/file", methods=["PUT"])
@login_required
def api_file_put(pid):
    require_csrf()
    p = own_project(pid)
    d = request.get_json() or {}
    f = safe_join(p["directory"], d.get("path", ""))
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(d.get("content", ""), encoding="utf-8")
    return jsonify({"ok": True})


@app.route("/admin")
@login_required
@admin_required
def page_admin():
    u = current_user()
    db = get_db()
    alive_ids = [pid for pid in list(manager.procs) if manager.is_alive(pid)]
    rows = ""
    for pid in alive_ids:
        p = db.execute("SELECT p.*, u.username FROM projects p JOIN users u ON u.id=p.user_id WHERE p.id=?", (pid,)).fetchone()
        st = manager.stats(pid)
        if p:
            rows += f"<tr><td>#{pid}</td><td>{esc(p['name'])}</td><td>@{esc(p['username'])}</td><td>{st['pid']}</td><td>{st['ram_mb']} MB</td><td>{st['cpu']}%</td><td>{st['uptime']}</td></tr>"
    body = f"""<div class="container">
      <h1>👑 Admin System Life & Overview</h1>
      <div class="card" style="margin-top:16px">
        <h3>💓 Live Running Bots ({len(alive_ids)})</h3>
        <table><tr><th>ID</th><th>Bot</th><th>Owner</th><th>PID</th><th>RAM</th><th>CPU</th><th>Uptime</th></tr>
        {rows or '<tr><td colspan="7" class="muted">No live bots</td></tr>'}</table>
      </div>
    </div>"""
    return page("Admin V5", body, user=u)


@app.route("/health")
def health():
    return jsonify({"ok": True, "version": "5.0", "live_bots": sum(1 for p in list(manager.procs) if manager.is_alive(p))})


# ─────────────────────────────────────────────────────────────────────────────
# BACKGROUND WORKER: EXPIRY ENFORCER + IST 6AM/12PM/6PM REMINDERS + DAILY BACKUP
# ─────────────────────────────────────────────────────────────────────────────
def background_maintenance_loop():
    last_backup_day = ""
    sent_reminder_slots = set()
    while True:
        try:
            now_ist = datetime.now(IST)
            slot_key = f"{now_ist.strftime('%Y-%m-%d')}_{now_ist.hour}"
            is_reminder_window = (now_ist.hour in (6, 12, 18) and now_ist.minute <= 5)

            with db_ctx() as c:
                users = c.execute("SELECT * FROM users WHERE is_admin=0 AND plan_expires_at IS NOT NULL").fetchall()
                for u in users:
                    if not is_user_plan_active(u):
                        running = c.execute("SELECT id FROM projects WHERE user_id=? AND status='running'", (u["id"],)).fetchall()
                        for p in running:
                            manager.stop(p["id"], force=True)
                            c.execute("UPDATE projects SET status='stopped', pid=NULL, last_error='Plan expired' WHERE id=?", (p["id"],))
                        if running:
                            tg_notify_user(u["id"], "⚠️ Your hosting plan expired and your bots were stopped. Renew in <b>SUBSCRIPTION</b> to restart.")
                    elif is_reminder_window:
                        d_left = plan_days_left(u)
                        dedup = (slot_key, u["id"])
                        if 0 < d_left <= 5 and dedup not in sent_reminder_slots:
                            sent_reminder_slots.add(dedup)
                            tg_notify_user(
                                u["id"],
                                f"⏰ <b>RENEWAL REMINDER ({now_ist.strftime('%I:%M %p IST')})</b>\n"
                                f"Your <b>{u['plan'].upper()}</b> plan expires in <b>{d_left} days</b>. Renew now in <b>SUBSCRIPTION</b>!"
                            )

            today = now_ist.strftime("%Y-%m-%d")
            if today != last_backup_day:
                zpath = create_full_backup_zip()
                tg_notify_document(zpath, f"📦 Daily Auto Full Backup ({today})")
                last_backup_day = today
        except Exception as e:
            print(f"[bg_loop] {e}")
        time.sleep(60)


def bootstrap():
    migrate_db()
    ensure_owner_is_admin()
    with db_ctx() as c:
        c.execute("UPDATE projects SET status='stopped', pid=NULL WHERE status IN ('running','starting')")
    threading.Thread(target=background_maintenance_loop, daemon=True).start()
    start_telegram_bot()
    print("=" * 60)
    print("  ⚡ PK PYTHON CLOUD HOST V5 — COMPLETE EDITION")
    print(f"  Owner: @{OWNER_USER} | Port: {PORT}")
    print("=" * 60)


if __name__ == "__main__":
    bootstrap()
    signal.signal(signal.SIGINT, lambda *_: (manager.shutdown_all(), sys.exit(0)))
    signal.signal(signal.SIGTERM, lambda *_: (manager.shutdown_all(), sys.exit(0)))
    app.run(host=HOST, port=PORT, debug=False, threaded=True)
