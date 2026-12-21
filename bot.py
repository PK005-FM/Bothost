#!/usr/bin/env python3
"""
⚡ PK PYTHON HOSTING 24/7 — V7 FULL COMMERCIAL EDITION (Web + Telegram + OCR + RAM Guard + Dynamic Plans + Tamil/EN) (Express QR Checkout + Customer Explorer + Full Admin)
Owner: @PKFM005

V6 Upgrades:
  • Express UPI Checkout with Dynamic QR Code Image (`qrcode` + `Pillow`), Copy UPI ID, Back & Cancel buttons.
  • 2-Step Verification: Screenshot Photo Upload (with duplicate file_unique_id guard) -> 12-Digit UTR -> Live Status Check -> Official Payment Receipt.
  • Customer & File Button Explorer (`/admin` -> `Customers & Files`): Browse every customer as inline buttons -> see their plan, expiry, & every bot file as clickable buttons -> Inspect Code, View Logs, Stop, Restart, Delete, or Download ZIP!
  • Last-5-Days Renewal Lock + IST 6 AM / 12 PM / 6 PM Daily Reminders + 3 Hours Free Trial.
  • System Life Monitor (`/admin` -> `System Life`): Live Server CPU/RAM/Disk/Uptime + all running bots with PID/RAM/CPU/Uptime & instant Stop/Restart/Logs.
  • Auto-Package Installer on Upload/Approval (OCR, CV2, Pyrogram, Telebot, Requests, etc.) + Full ZIP Backup & 1-Click Restore.

Run:
    pip install -r requirements.txt
    BOT_TOKEN=xxx OWNER_ID=123456 OWNER_USERNAME=PKFM005 UPI_ID=p.k.27@superyes python flashweb_v6.py
"""

import os, sys, re, ast, io, json, time, uuid, signal, shutil, sqlite3, subprocess
import threading, zipfile, asyncio, secrets, traceback
from pathlib import Path
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from functools import wraps
from contextlib import contextmanager

from flask import (Flask, request, session, g, redirect, jsonify,
                   send_file, abort, Response, stream_with_context)
from werkzeug.security import generate_password_hash, check_password_hash

try:
    import qrcode
    QR_AVAILABLE = True
except ImportError:
    QR_AVAILABLE = False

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

try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False


# ─────────────────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────────────────
BASE_DIR     = Path(__file__).parent.resolve()
DATA_DIR     = BASE_DIR / "pch_data"
PROJECTS_DIR = DATA_DIR / "projects"
VENVS_DIR    = DATA_DIR / "venvs"
LOGS_DIR     = DATA_DIR / "logs"
BACKUPS_DIR  = DATA_DIR / "backups"
DB_PATH      = DATA_DIR / "pch.db"
SECRET_FILE  = DATA_DIR / "secret.key"

for d in (DATA_DIR, PROJECTS_DIR, VENVS_DIR, LOGS_DIR, BACKUPS_DIR):
    d.mkdir(parents=True, exist_ok=True)

HOST           = os.environ.get("PCH_HOST", "0.0.0.0")
PORT           = int(os.environ.get("PORT") or os.environ.get("PCH_PORT", "5000"))
PUBLIC_URL     = os.environ.get("PUBLIC_URL", f"http://127.0.0.1:{PORT}").rstrip("/")
OWNER_USER     = os.environ.get("OWNER_USERNAME", "PKFM005")
BOT_TOKEN      = os.environ.get("BOT_TOKEN", "")
OWNER_ID       = str(os.environ.get("OWNER_ID", "")).strip()
UPI_ID         = os.environ.get("UPI_ID", "p.k.27@superyes")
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

def fmt_ist(dt_obj=None):
    if dt_obj is None:
        dt_obj = datetime.now(IST)
    elif dt_obj.tzinfo is None:
        dt_obj = dt_obj.replace(tzinfo=timezone.utc).astimezone(IST)
    else:
        dt_obj = dt_obj.astimezone(IST)
    return dt_obj.strftime("%d %b %Y, %I:%M %p")


# ─────────────────────────────────────────────────────────────────────────────
# DATABASE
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
  lang TEXT DEFAULT 'en',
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
  order_code TEXT UNIQUE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  plan_code TEXT NOT NULL,
  amount_inr INTEGER NOT NULL,
  utr_ref TEXT NOT NULL,
  photo_file_id TEXT,
  photo_unique_id TEXT,
  status TEXT DEFAULT 'pending',
  reviewed_by TEXT,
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
CREATE TABLE IF NOT EXISTS admin_logs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  admin_id TEXT NOT NULL,
  action TEXT NOT NULL,
  target TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings(
  key TEXT PRIMARY KEY,
  value TEXT
);
CREATE INDEX IF NOT EXISTS idx_projects_user ON projects(user_id);
CREATE INDEX IF NOT EXISTS idx_users_tg ON users(telegram_id);
"""

DEFAULT_PLANS = [
    ("1m", "1 Month Starter", 30, 50, 2, 1),
    ("2m", "2 Months Pro", 60, 99, 5, 1),
    ("3m", "3 Months Ultra", 90, 139, 10, 1),
]

DEFAULT_SETTINGS = {
    "site_name": "PK Python Hosting 24/7",
    "owner": f"@{OWNER_USER}",
    "upi_id": UPI_ID,
    "backup_upi_id": os.environ.get("BACKUP_UPI_ID", ""),
    "payee_name": os.environ.get("PAYEE_NAME", "PK Python Hosting"),
    "updates_url": UPDATES_URL,
    "maintenance": "0",
    "upload_system_enabled": "1",
    "auto_approval_enabled": "0",
    "trial_enabled": "1",
    "auto_install_packages": "1",
    "ocr_check_enabled": "1",
    "bot_ram_limit_mb": "512",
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
        extra_cols = [
            ("users", "plan_expires_at", "TEXT"),
            ("users", "trial_used", "INTEGER DEFAULT 0"),
            ("users", "is_gifted", "INTEGER DEFAULT 0"),
    ("users", "lang", "TEXT DEFAULT 'en'"),
            ("projects", "pkg_status", "TEXT DEFAULT 'pending'"),
            ("payment_requests", "order_code", "TEXT"),
            ("payment_requests", "photo_file_id", "TEXT"),
            ("payment_requests", "photo_unique_id", "TEXT"),
        ]
        for t, col, decl in extra_cols:
            if not _column_exists(cur, t, col):
                cur.execute(f"ALTER TABLE {t} ADD COLUMN {col} {decl}")
        for code, name, days, price, max_p, ar in DEFAULT_PLANS:
            cur.execute(
                "INSERT OR IGNORE INTO plans(code,name,days,price_inr,max_projects,auto_restart) "
                "VALUES(?,?,?,?,?,?)", (code, name, days, price, max_p, ar))
        for k, v in DEFAULT_SETTINGS.items():
            cur.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
        conn.commit()
        print("[migrate] V6 schema ready")
    finally:
        conn.close()


def ensure_owner_is_admin():
    with db_ctx() as c:
        if OWNER_ID:
            row = c.execute("SELECT id FROM users WHERE telegram_id=?", (OWNER_ID,)).fetchone()
            if row:
                c.execute("UPDATE users SET is_admin=1, plan='3m', max_projects=50 WHERE id=?", (row["id"],))
        row2 = c.execute("SELECT id FROM users WHERE LOWER(username)=LOWER(?)", (OWNER_USER,)).fetchone()
        if row2:
            c.execute("UPDATE users SET is_admin=1, plan='3m', max_projects=50 WHERE id=?", (row2["id"],))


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
            cand = f"{base_u}_{idx}"; idx += 1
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
    if db: db.close()


def get_setting(key, default=None):
    with db_ctx() as c:
        row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else (default if default is not None else DEFAULT_SETTINGS.get(key))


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
                if old.tzinfo is None: old = old.replace(tzinfo=timezone.utc)
                if old > base: base = old
            except Exception:
                pass
        new_exp = (base + timedelta(days=plan["days"])).isoformat(timespec="seconds")
        c.execute(
            "UPDATE users SET plan=?, plan_expires_at=?, max_projects=?, is_gifted=? WHERE id=?",
            (plan["code"], new_exp, plan["max_projects"], 1 if gifted else 0, user_id)
        )
        c.execute("UPDATE projects SET auto_restart=? WHERE user_id=?", (plan["auto_restart"], user_id))
        return new_exp, plan["name"], plan["days"]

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


# ─────────────────────────────────────────────────────────────────────────────
# DYNAMIC UPI QR CODE GENERATOR
# ─────────────────────────────────────────────────────────────────────────────

def run_ocr_on_bytes(img_bytes: bytes) -> str:
    if not OCR_AVAILABLE:
        return ""
    try:
        img = Image.open(io.BytesIO(img_bytes))
        return (pytesseract.image_to_string(img) or "").strip()
    except Exception:
        return ""

def build_upi_uri(upi_id: str, amount_inr: int, note: str, payee_name: str = "PK Python Hosting") -> str:
    from urllib.parse import quote
    clean_upi = (upi_id or "").strip()
    clean_note = re.sub(r"[^a-zA-Z0-9_\- ]", "", note or "PKHost")[:40]
    return (
        f"upi://pay?pa={quote(clean_upi)}"
        f"&pn={quote(payee_name)}"
        f"&am={int(amount_inr)}"
        f"&cu=INR"
        f"&tn={quote(clean_note)}"
    )

def generate_upi_qr_bytes(upi_id: str, amount_inr: int, note: str, payee_name: str = "PK Python Hosting") -> io.BytesIO:
    upi_uri = build_upi_uri(upi_id, amount_inr, note, payee_name=payee_name)
    buf = io.BytesIO()
    if QR_AVAILABLE:
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=3,
        )
        qr.add_data(upi_uri)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#05050B", back_color="#FFFFFF")
        img.save(buf, format="PNG")
    else:
        import base64
        buf.write(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="))
    buf.seek(0)
    return buf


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
                raise RuntimeError("Bot is already running")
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
                if not p or p["approval_status"] != "approved": return
                u = c.execute("SELECT * FROM users WHERE id=?", (p["user_id"],)).fetchone()
                if not u or not is_user_plan_active(u): return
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
                    try: os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                    except Exception: proc.terminate()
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
                except Exception: pass
            except Exception: pass
            self.procs.pop(project_id, None)
            return True


    def check_ram_guard(self, project_id, limit_mb: float):
        st = self.stats(project_id)
        if st["alive"] and limit_mb > 0 and st["ram_mb"] > limit_mb:
            log_dir = LOGS_DIR / f"proj_{project_id}"
            log_dir.mkdir(exist_ok=True)
            with open(log_dir / "stderr.log", "a", encoding="utf-8") as err:
                err.write(f"\n[RAM GUARD] Exceeded {limit_mb}MB (actual {st['ram_mb']}MB) -> restarting\n")
            self.stop(project_id, force=True)
            time.sleep(0.5)
            self._try_restart(project_id)
            return True
        return False

    def is_alive(self, project_id):
        with self.lock:
            p = self.procs.get(project_id)
            return p is not None and p.poll() is None

    def shutdown_all(self):
        for pid in list(self.procs.keys()):
            try: self.stop(pid, force=True)
            except Exception: pass


manager = ProcessManager()


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS: ZIP Extraction, Security Scan, Import Detection, Backup & Restore
# ─────────────────────────────────────────────────────────────────────────────
def safe_extract_zip(zip_path, dest):
    dest = Path(dest).resolve()
    total = 0; count = 0
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            count += 1
            if count > MAX_FILES_ZIP:
                raise ValueError(f"Archive has > {MAX_FILES_ZIP} files")
            name = info.filename
            if not name or name.endswith("/"): continue
            if name.startswith("/") or name.startswith("\\") or ".." in Path(name).parts:
                raise ValueError(f"Illegal path: {name}")
            total += info.file_size
            if total > MAX_EXTRACT_MB * 1024 * 1024:
                raise ValueError(f"Extracted size > {MAX_EXTRACT_MB}MB")
        for info in zf.infolist():
            if info.filename.endswith("/"): continue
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
                for a in node.names: found.add(a.name.split(".")[0])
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
        if mod in STDLIB or mod in local: continue
        pkg = IMPORT_TO_PIP.get(mod, mod)
        if pkg not in pkgs: pkgs.append(pkg)
    return pkgs


def detect_entry(project_dir):
    candidates = ["main.py", "bot.py", "app.py", "run.py", "index.py"]
    root = Path(project_dir)
    for c in candidates:
        if (root / c).exists(): return c
    subs = [d for d in root.iterdir() if d.is_dir()]
    if len(subs) == 1:
        for c in candidates:
            if (subs[0] / c).exists(): return f"{subs[0].name}/{c}"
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
# TELEGRAM BOT (Express QR Checkout + Customer Explorer + System Life + Admin)
# ─────────────────────────────────────────────────────────────────────────────
tg_app = None
_tg_loop = None
_USER_STATE = {}


def _is_tg_admin(tid: str) -> bool:
    if OWNER_ID != "" and str(tid) == OWNER_ID:
        return True
    with db_ctx() as c:
        r = c.execute("SELECT is_admin FROM users WHERE telegram_id=?", (str(tid),)).fetchone()
        return bool(r and r["is_admin"])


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


def _plan_selector_text_and_kb(selected_code: str = "1m"):
    pmap = {
        "1m": ("1 MONTH HOSTING PASS", 50, 30, 2),
        "2m": ("2 MONTHS HOSTING PASS", 99, 60, 5),
        "3m": ("3 MONTHS HOSTING PASS", 139, 90, 10),
    }
    pname, amt, days, slots = pmap[selected_code]
    per_day = round(amt / days, 2)
    text = (
        f"✦ <b>PK PYTHON HOSTING 24/7</b> ✦\n"
        f"👑 <b>PLAN: {pname}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"💰 <b>Price:</b> ₹{amt} / {days} DAYS (₹{per_day}/day)\n"
        f"⏳ <b>Validity:</b> {days} days • Up to {slots} Bots\n\n"
        f"📅 <b>CHOOSE DURATION:</b>\n"
        f"• 1 MONTH: <b>₹50</b> (30 DAYS • 2 BOTS)\n"
        f"• 2 MONTHS: <b>₹99</b> (60 DAYS • 5 BOTS)\n"
        f"• 3 MONTHS: <b>₹139</b> (90 DAYS • 10 BOTS)\n\n"
        f"✨ <b>Included Perks:</b>\n"
        f"✔️ Auto Package Installer (OCR, Telebot, Pyrogram)\n"
        f"✔️ 24/7 Auto-Restart & Live Logs\n"
        f"✔️ Full File Manager & Code Editor"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"{'✅ ' if selected_code=='1m' else ''}1 MONTH • ₹50", callback_data="sel_1m")],
        [InlineKeyboardButton(f"{'✅ ' if selected_code=='2m' else ''}2 MONTHS • ₹99", callback_data="sel_2m")],
        [InlineKeyboardButton(f"{'✅ ' if selected_code=='3m' else ''}3 MONTHS • ₹139", callback_data="sel_3m")],
        [InlineKeyboardButton(f"💳 SELECT PAYMENT (₹{amt})", callback_data=f"pay_qr_{selected_code}")],
        [InlineKeyboardButton("◀ Back", callback_data="sub_back")],
    ])
    return text, kb


def _admin_menu_kb() -> InlineKeyboardMarkup:
    with db_ctx() as c:
        pend = c.execute("SELECT COUNT(*) c FROM projects WHERE approval_status='pending'").fetchone()["c"]
        pay = c.execute("SELECT COUNT(*) c FROM payment_requests WHERE status='pending'").fetchone()["c"]
        ucnt = c.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
    live_n = sum(1 for pid in list(manager.procs) if manager.is_alive(pid))
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"💓 System Life ({live_n} Live)", callback_data="adm_syslife")],
        [InlineKeyboardButton(f"👥 Customers & Files ({ucnt})", callback_data="adm_cust_list_0")],
        [InlineKeyboardButton(f"🟡 Pending Bots ({pend})", callback_data="adm_pending"),
         InlineKeyboardButton(f"💳 Payments ({pay})", callback_data="adm_payments")],
        [InlineKeyboardButton("🎁 Gift / Revoke Plan", callback_data="adm_gift"),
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
        print("[telegram] disabled (no BOT_TOKEN)")
        return
    global tg_app, _tg_loop

    async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        _USER_STATE.pop(tid, None)
        u = get_or_create_tg_user(update.effective_user)
        with db_ctx() as c:
            cnt = c.execute("SELECT COUNT(*) c FROM projects WHERE user_id=?", (u["id"],)).fetchone()["c"]
        await update.message.reply_text(_welcome_text(u, cnt), parse_mode="HTML", reply_markup=MAIN_MENU_KB)


    async def cmd_lang(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        u = get_or_create_tg_user(update.effective_user)
        new_lang = "ta" if (u["lang"] or "en") == "en" else "en"
        with db_ctx() as c:
            c.execute("UPDATE users SET lang=? WHERE id=?", (new_lang, u["id"]))
        msg = "Tamil mode enabled!" if new_lang == "ta" else "English mode enabled!"
        await update.message.reply_text(msg, reply_markup=MAIN_MENU_KB)

    async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        if not _is_tg_admin(tid):
            await update.message.reply_text("⛔ Unauthorized. Admin only.")
            return
        _USER_STATE.pop(tid, None)
        await update.message.reply_text(
            "<blockquote>👑 <b>ADMIN CONTROL PANEL — V6</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Control Customers, Files, System Life, Payments, Gifts & Backups:</blockquote>",
            parse_mode="HTML",
            reply_markup=_admin_menu_kb(),
        )

    async def handle_photo(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        st = _USER_STATE.get(tid)
        if not st or st.get("action") != "await_screenshot":
            return
        photo = update.message.photo[-1]
        uniq = photo.file_unique_id
        with db_ctx() as c:
            dup = c.execute("SELECT id FROM payment_requests WHERE photo_unique_id=?", (uniq,)).fetchone()
        if dup:
            await update.message.reply_text(
                "⚠️ <b>Duplicate Screenshot Detected!</b> Please send a fresh payment screenshot.",
                parse_mode="HTML",
            )
            return
        st["action"] = "await_utr"
        st["photo_file_id"] = photo.file_id
        st["photo_unique_id"] = uniq
        await update.message.reply_text(
            "✦ <b>PK PYTHON HOSTING 24/7</b> ✦\n"
            "✅ <b>SCREENSHOT ACCEPTED!</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "Now send your <b>12-digit UTR / Transaction ID</b> in text.\n"
            "<i>(Find it under UPI transaction details)</i>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✖ Cancel", callback_data="pay_cancel")]]),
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
            if active and not allowed:
                await update.message.reply_text(
                    f"<blockquote>💰 <b>SUBSCRIPTION PLANS</b> 💎\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"✅ ACTIVE: <b>{u['plan'].upper()}</b>\n"
                    f"⏳ EXPIRES: <code>{(u['plan_expires_at'] or '—')[:19]}</code>\n"
                    f"📅 DAYS LEFT: <b>{d_left}</b>\n\n"
                    f"🔒 RENEWAL IS LOCKED WHILE YOUR PLAN IS ACTIVE.\n"
                    f"YOU CAN RENEW OR BUY A PLAN ONLY IN THE LAST 5 DAYS.\n"
                    f"YOU WILL GET A REMINDER DAILY AT 6 AM, 12 PM AND 6 PM IN THE LAST 5 DAYS.</blockquote>",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("🔒 1 MONTH - 50 INR (2 BOTS)", callback_data="locked_warn")],
                        [InlineKeyboardButton("🔒 2 MONTHS - 99 INR (5 BOTS)", callback_data="locked_warn")],
                        [InlineKeyboardButton("🔒 3 MONTHS - 139 INR (10 BOTS)", callback_data="locked_warn")],
                    ]),
                )
            else:
                ptxt, pkb = _plan_selector_text_and_kb("1m")
                await update.message.reply_text(ptxt, parse_mode="HTML", reply_markup=pkb)
            return

        if txt == "HISTORY":
            with db_ctx() as c:
                pays = c.execute("SELECT * FROM payment_requests WHERE user_id=? ORDER BY id DESC LIMIT 10", (u["id"],)).fetchall()
            if not pays:
                await update.message.reply_text("<blockquote>🚚 <b>HISTORY</b>\n━━━━━━━━━━━━━━━━━━\nNO TRANSACTION HISTORY FOUND.</blockquote>", parse_mode="HTML")
                return
            lines = ["<blockquote>🚚 <b>TRANSACTION HISTORY</b>\n━━━━━━━━━━━━━━━━━━"]
            for r in pays:
                oid = r["order_code"] or f"#{r['id']}"
                lines.append(f"• <code>{oid}</code> | <b>{r['plan_code'].upper()}</b> (₹{r['amount_inr']}) | UTR: <code>{esc(r['utr_ref'])}</code> — <b>{r['status'].upper()}</b>")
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

        # Interactive States
        st = _USER_STATE.get(tid)
        if not st:
            return

        if st.get("action") == "await_screenshot":
            await update.message.reply_text("📸 Please send the <b>payment screenshot photo</b> first (or click Cancel).", parse_mode="HTML")
            return

        if st.get("action") == "await_utr":
            utr = re.sub(r"\s+", "", txt)[:30]
            if len(utr) < 6:
                await update.message.reply_text("❌ Invalid UTR / Transaction ID. Please send your valid 12-digit UTR number.")
                return
            _USER_STATE.pop(tid, None)
            order_code = f"P{datetime.now(IST).strftime('%y%m%d')}{secrets.randbelow(90000000)+10000000}"
            with db_ctx() as c:
                cur = c.execute(
                    "INSERT INTO payment_requests(order_code,user_id,plan_code,amount_inr,utr_ref,photo_file_id,photo_unique_id,created_at) "
                    "VALUES(?,?,?,?,?,?,?,?)",
                    (order_code, u["id"], st["plan_code"], st["amount_inr"], utr,
                     st.get("photo_file_id"), st.get("photo_unique_id"), now_iso()),
                )
                rid = cur.lastrowid

            # Notify Owner with Screenshot + Approval Buttons
            admin_caption = (
                f"✦ <b>PK PYTHON HOSTING 24/7</b> ✦\n"
                f"🔔 <b>NEW HOSTING PAYMENT REQUEST</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"👤 <b>User ID:</b> <code>{tid}</code>\n"
                f"🔗 <b>Username:</b> @{esc(u['username'])}\n"
                f"👑 <b>Plan:</b> {st['plan_code'].upper()} ({st['days']}d)\n"
                f"💰 <b>Amount:</b> ₹{st['amount_inr']}\n"
                f"🔢 <b>UTR:</b> <code>{esc(utr)}</code>\n"
                f"🔍 <b>Check:</b> 🟡 Manual Check Required\n"
                f"🕒 <b>Time:</b> {fmt_ist()}\n"
                f"🆔 <b>Req ID:</b> <code>{order_code}</code>"
            )
            admin_kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Approve & Activate", callback_data=f"pay_ok_{rid}"),
                 InlineKeyboardButton("❌ Reject", callback_data=f"pay_no_{rid}")],
            ])
            if st.get("photo_file_id") and TG_AVAILABLE and BOT_TOKEN and OWNER_ID and _tg_loop:
                async def _send_photo_admin():
                    try:
                        await tg_app.bot.send_photo(
                            chat_id=OWNER_ID,
                            photo=st["photo_file_id"],
                            caption=admin_caption,
                            parse_mode="HTML",
                            reply_markup=admin_kb,
                        )
                    except Exception:
                        await tg_app.bot.send_message(chat_id=OWNER_ID, text=admin_caption, parse_mode="HTML", reply_markup=admin_kb)
                asyncio.run_coroutine_threadsafe(_send_photo_admin(), _tg_loop)
            else:
                tg_notify(admin_caption, reply_markup=admin_kb)

            await update.message.reply_text(
                f"✦ <b>PK PYTHON HOSTING 24/7</b> ✦\n"
                f"🟡 <b>SUBMITTED FOR MANUAL VERIFICATION</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"🆔 <b>Request ID:</b> <code>{order_code}</code>\n"
                f"🔢 <b>UTR:</b> <code>{esc(utr)}</code>\n\n"
                f"Admin verify pannina udane plan activate aagum ✅",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("⏳ Check Live Status", callback_data=f"pay_status_{rid}")]
                ]),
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
                    exp, pname, _ = activate_user_plan(tu["id"], pcode, gifted=True, cursor=c)
                except ValueError:
                    await update.message.reply_text("❌ Invalid plan code (use <code>1m</code>, <code>2m</code>, <code>3m</code>, or <code>revoke</code>).", parse_mode="HTML")
                    return
            tg_notify_user(tu["id"], f"🎁 <b>GIFT RECEIVED!</b>\nAdmin gifted you <b>{pname}</b> (valid till <code>{exp[:10]}</code>).")
            await update.message.reply_text(f"✅ Gifted <b>{pname}</b> to @{tu['username']} till {exp[:10]}.", parse_mode="HTML", reply_markup=_admin_menu_kb())
            return

        if st.get("action") == "set_upi_primary":
            _USER_STATE.pop(tid, None)
            with db_ctx() as c:
                c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('upi_id',?)", (txt,))
            await update.message.reply_text(f"✅ Primary UPI updated to <code>{esc(txt)}</code>. QR codes will use this now!", parse_mode="HTML", reply_markup=_admin_menu_kb())
            return

        if st.get("action") == "set_upi_backup":
            _USER_STATE.pop(tid, None)
            val = "" if txt.lower() == "none" else txt
            with db_ctx() as c:
                c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('backup_upi_id',?)", (val,))
            await update.message.reply_text(f"✅ Backup UPI updated to <code>{esc(val or 'None')}</code>.", parse_mode="HTML", reply_markup=_admin_menu_kb())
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

        if data == "locked_warn":
            await q.answer(f"🔒 Renewal locked! {plan_days_left(u)} days left (renew only in last 5 days).", show_alert=True)
            return

        # ── Express Plan Selector & QR Checkout ──────────────────────────────
        if data in ("sel_1m", "sel_2m", "sel_3m"):
            await q.answer()
            code = data.split("_")[1]
            ptxt, pkb = _plan_selector_text_and_kb(code)
            await q.message.edit_text(ptxt, parse_mode="HTML", reply_markup=pkb)
            return

        if data == "sub_back":
            await q.answer()
            await q.message.delete()
            return

        if data.startswith("pay_qr_"):
            allowed, reason = can_renew_plan(u)
            if not allowed:
                await q.answer(f"🔒 {reason}", show_alert=True)
                return
            await q.answer()
            code = data.split("_")[-1]
            pmap = {"1m": ("1 Month Hosting Pass", 50, 30), "2m": ("2 Months Hosting Pass", 99, 60), "3m": ("3 Months Hosting Pass", 139, 90)}
            pname, amt, days = pmap[code]
            upi = (get_setting("upi_id", UPI_ID) or UPI_ID).strip()
            backup_upi = (get_setting("backup_upi_id", "") or "").strip()
            payee = (get_setting("payee_name", "PK Python Hosting") or "PK Python Hosting").strip()
            _USER_STATE[tid] = {"action": "await_screenshot", "plan_code": code, "amount_inr": amt, "days": days}
            qr_buf = generate_upi_qr_bytes(upi, amt, f"PKHost_{code}_{tid}", payee_name=payee)
            qr_note = "" if QR_AVAILABLE else "\n⚠️ <i>Install qrcode & Pillow for full QR image.</i>"
            backup_line = f"\n🔁 <b>Backup UPI:</b> <code>{esc(backup_upi)}</code>" if backup_upi else ""
            caption = (
                f"✦ <b>PK PYTHON HOSTING 24/7</b> ✦\n"
                f"💳 <b>EXPRESS UPI CHECKOUT (AUTO QR)</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"👑 <b>Plan:</b> {pname}\n"
                f"⏳ <b>Validity:</b> {days} days\n"
                f"💰 <b>Pay Exact:</b> ₹{amt}\n"
                f"🏷 <b>Payee:</b> {esc(payee)}\n"
                f"🏦 <b>UPI ID:</b> <code>{esc(upi)}</code>{backup_line}{qr_note}\n\n"
                f"1️⃣ Scan QR & pay <b>₹{amt}</b>\n"
                f"2️⃣ Send full <b>payment screenshot</b> here 📸\n"
                f"3️⃣ Enter <b>12-digit UTR / Ref ID</b>"
            )
            kb_rows = [
                [InlineKeyboardButton(f"📋 Copy UPI ID: {upi}", callback_data="copy_upi_hint")],
            ]
            if backup_upi:
                kb_rows.append([InlineKeyboardButton(f"🔁 Backup QR (₹{amt})", callback_data=f"pay_qr_bak_{code}")])
            kb_rows.append([
                InlineKeyboardButton("◀ Back", callback_data="qr_back"),
                InlineKeyboardButton("✖ Cancel", callback_data="pay_cancel"),
            ])
            kb = InlineKeyboardMarkup(kb_rows)
            await q.message.reply_photo(photo=qr_buf, caption=caption, parse_mode="HTML", reply_markup=kb)
            return

        if data.startswith("pay_qr_bak_"):
            allowed, reason = can_renew_plan(u)
            if not allowed:
                await q.answer(f"🔒 {reason}", show_alert=True)
                return
            await q.answer("Generating backup QR...")
            code = data.split("_")[-1]
            pmap = {"1m": ("1 Month Hosting Pass", 50, 30), "2m": ("2 Months Hosting Pass", 99, 60), "3m": ("3 Months Hosting Pass", 139, 90)}
            pname, amt, days = pmap[code]
            backup_upi = (get_setting("backup_upi_id", "") or get_setting("upi_id", UPI_ID)).strip()
            payee = (get_setting("payee_name", "PK Python Hosting") or "PK Python Hosting").strip()
            _USER_STATE[tid] = {"action": "await_screenshot", "plan_code": code, "amount_inr": amt, "days": days}
            qr_buf = generate_upi_qr_bytes(backup_upi, amt, f"PKHost_BAK_{code}_{tid}", payee_name=payee)
            await q.message.reply_photo(
                photo=qr_buf,
                caption=(
                    f"🔁 <b>BACKUP UPI QR CHECKOUT</b>\n"
                    f"👑 Plan: {pname} • 💰 ₹{amt}\n"
                    f"🏦 UPI ID: <code>{esc(backup_upi)}</code>\n\n"
                    "Scan QR & send payment screenshot 📸"
                ),
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✖ Cancel", callback_data="pay_cancel")]]),
            )
            return

        if data == "copy_upi_hint":
            upi = get_setting("upi_id", UPI_ID)
            await q.answer(f"Tap the UPI ID in message to copy: {upi}", show_alert=True)
            return

        if data == "qr_back":
            await q.answer()
            _USER_STATE.pop(tid, None)
            await q.message.delete()
            ptxt, pkb = _plan_selector_text_and_kb("1m")
            await q.message.reply_text(ptxt, parse_mode="HTML", reply_markup=pkb)
            return

        if data == "pay_cancel":
            await q.answer("Cancelled")
            _USER_STATE.pop(tid, None)
            await q.message.edit_reply_markup(reply_markup=None)
            await q.message.reply_text("❌ Payment checkout cancelled.", reply_markup=MAIN_MENU_KB)
            return

        if data.startswith("pay_status_"):
            rid = int(data.split("_")[-1])
            with db_ctx() as c:
                pay = c.execute("SELECT * FROM payment_requests WHERE id=?", (rid,)).fetchone()
            if not pay:
                await q.answer("Request not found", show_alert=True)
                return
            st = pay["status"].upper()
            if st == "PENDING":
                await q.answer("⏳ Still waiting for admin verification. Please wait!", show_alert=True)
            elif st == "APPROVED":
                await q.answer("✅ Approved! Your plan is active.", show_alert=True)
            else:
                await q.answer("❌ Rejected by admin.", show_alert=True)
            return

        # ── User File Controls ───────────────────────────────────────────────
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

        # ── Admin Panel Callbacks ────────────────────────────────────────────
        await q.answer()
        if not _is_tg_admin(tid):
            await q.message.reply_text("⛔ Admin only.")
            return

        if data == "adm_home":
            _USER_STATE.pop(tid, None)
            await q.message.edit_text("👑 <b>ADMIN CONTROL PANEL — V6</b>", parse_mode="HTML", reply_markup=_admin_menu_kb())

        elif data == "adm_syslife":
            txt, kb = _system_life_text_and_kb()
            await q.message.edit_text(txt, parse_mode="HTML", reply_markup=kb)

        # ── Customers & Files Button Explorer (Every Customer -> Every File) ──
        elif data.startswith("adm_cust_list_"):
            page_idx = int(data.split("_")[-1])
            per_page = 10
            with db_ctx() as c:
                total_u = c.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
                users = c.execute(
                    "SELECT u.*, (SELECT COUNT(*) FROM projects p WHERE p.user_id=u.id) AS bot_cnt "
                    "FROM users u ORDER BY u.id DESC LIMIT ? OFFSET ?",
                    (per_page, page_idx * per_page)
                ).fetchall()
            btns = []
            for r in users:
                dot = "🟢" if is_user_plan_active(r) else "⚪"
                btns.append([
                    InlineKeyboardButton(
                        f"{dot} @{r['username']} • {r['plan'].upper()} ({r['bot_cnt']} files)",
                        callback_data=f"adm_cust_{r['id']}"
                    )
                ])
            nav_row = []
            if page_idx > 0:
                nav_row.append(InlineKeyboardButton("⬅ Prev", callback_data=f"adm_cust_list_{page_idx-1}"))
            if (page_idx + 1) * per_page < total_u:
                nav_row.append(InlineKeyboardButton("Next ➡", callback_data=f"adm_cust_list_{page_idx+1}"))
            if nav_row:
                btns.append(nav_row)
            btns.append([InlineKeyboardButton("🔙 Admin Home", callback_data="adm_home")])
            await q.message.edit_text(
                f"👥 <b>CUSTOMERS & FILES EXPLORER ({total_u} Users)</b>\n"
                "Tap any customer to inspect their plan & hosted files:",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(btns),
            )

        elif data.startswith("adm_cust_"):
            uid = int(data.split("_")[-1])
            with db_ctx() as c:
                cu = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
                projs = c.execute("SELECT * FROM projects WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall()
            if not cu:
                await q.message.edit_text("❌ Customer not found.", reply_markup=_admin_menu_kb())
                return
            btns = []
            for p in projs:
                st = "🟢" if manager.is_alive(p["id"]) else ("🟡" if p["approval_status"] == "pending" else "🔴")
                btns.append([
                    InlineKeyboardButton(f"{st} #{p['id']} {p['name']} ({(p['file_ext'] or 'py').upper()})", callback_data=f"adm_file_{p['id']}")
                ])
            btns.append([
                InlineKeyboardButton("🎁 Gift 1M", callback_data=f"adm_qgift_{uid}_1m"),
                InlineKeyboardButton("🎁 Gift 2M", callback_data=f"adm_qgift_{uid}_2m"),
                InlineKeyboardButton("🚫 Revoke", callback_data=f"adm_qgift_{uid}_revoke"),
            ])
            btns.append([InlineKeyboardButton("⬅ Back to Customers", callback_data="adm_cust_list_0")])
            exp_s = (cu["plan_expires_at"] or "None")[:10]
            await q.message.edit_text(
                f"👤 <b>CUSTOMER: @{esc(cu['username'])}</b>\n"
                f"🆔 TG ID: <code>{cu['telegram_id'] or cu['id']}</code>\n"
                f"💎 Plan: <b>{cu['plan'].upper()}</b> (Exp: <code>{exp_s}</code>)\n"
                f"📁 Files Hosted: <b>{len(projs)}/{cu['max_projects']}</b>\n\n"
                "Tap any file below to control or view code:",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(btns),
            )

        elif data.startswith("adm_qgift_"):
            parts = data.split("_")
            uid, act_code = int(parts[2]), parts[3]
            with db_ctx() as c:
                cu = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
                if not cu:
                    return
                if act_code == "revoke":
                    c.execute("UPDATE users SET plan='none', plan_expires_at=NULL, max_projects=0, is_gifted=0 WHERE id=?", (uid,))
                    for p in c.execute("SELECT id FROM projects WHERE user_id=?", (uid,)).fetchall():
                        manager.stop(p["id"], force=True)
                    msg_txt = f"🚫 Revoked plan for @{cu['username']}."
                else:
                    exp, pname, _ = activate_user_plan(uid, act_code, gifted=True, cursor=c)
                    tg_notify_user(uid, f"🎁 Admin gifted you <b>{pname}</b> (valid till <code>{exp[:10]}</code>)!")
                    msg_txt = f"🎁 Gifted <b>{pname}</b> to @{cu['username']}!"
            await q.message.edit_text(msg_txt, parse_mode="HTML", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Back to Customer", callback_data=f"adm_cust_{uid}")]]))

        elif data.startswith("adm_file_"):
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT p.*, u.username FROM projects p JOIN users u ON u.id=p.user_id WHERE p.id=?", (pid,)).fetchone()
            if not p:
                return
            st = manager.stats(pid)
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("📄 View Code", callback_data=f"adm_viewfile_{pid}"),
                 InlineKeyboardButton("📦 Live Logs", callback_data=f"adm_log_{pid}")],
                [InlineKeyboardButton("▶/🔄 Start/Rst", callback_data=f"adm_rst_{pid}"),
                 InlineKeyboardButton("⏹ Stop", callback_data=f"adm_stop_{pid}")],
                [InlineKeyboardButton("⬇ Download ZIP", callback_data=f"adm_dlzip_{pid}"),
                 InlineKeyboardButton("🗑 Delete File", callback_data=f"adm_delfile_{pid}")],
                [InlineKeyboardButton(f"⬅ Back to @{p['username']}", callback_data=f"adm_cust_{p['user_id']}")],
            ])
            await q.message.edit_text(
                f"📁 <b>FILE #{pid}: {esc(p['name'])}</b>\n"
                f"👤 Owner: @{esc(p['username'])}\n"
                f"⚡ Status: <b>{'🟢 LIVE' if st['alive'] else '🔴 STOPPED'}</b> ({p['approval_status'].upper()})\n"
                f"📊 RAM: {st['ram_mb']}MB | CPU: {st['cpu']}% | ⏱ {st['uptime']}",
                parse_mode="HTML",
                reply_markup=kb,
            )

        elif data.startswith("adm_dlzip_"):
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
            if not p:
                return
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for f in Path(p["directory"]).rglob("*"):
                    if f.is_file() and "__pycache__" not in f.parts:
                        zf.write(f, f.relative_to(p["directory"]))
            buf.seek(0)
            await q.message.reply_document(document=buf, filename=f"{p['name']}.zip", caption=f"📦 Project #{pid} ({p['name']})")

        elif data.startswith("adm_delfile_"):
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
                if p:
                    uid = p["user_id"]
                    manager.stop(pid, force=True)
                    shutil.rmtree(p["directory"], ignore_errors=True)
                    shutil.rmtree(VENVS_DIR / f"proj_{pid}", ignore_errors=True)
                    c.execute("DELETE FROM projects WHERE id=?", (pid,))
            await q.message.edit_text(f"🗑 Deleted project #{pid}.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Back", callback_data=f"adm_cust_{uid}")]]))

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
                    "SELECT r.*, u.username, u.telegram_id FROM payment_requests r JOIN users u ON u.id=r.user_id "
                    "WHERE r.status='pending' ORDER BY r.id ASC LIMIT 1"
                ).fetchone()
            if not pay:
                await q.message.edit_text("✅ No pending payment requests.", reply_markup=_admin_menu_kb())
                return
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Approve & Activate", callback_data=f"pay_ok_{pay['id']}"),
                 InlineKeyboardButton("❌ Reject", callback_data=f"pay_no_{pay['id']}")],
                [InlineKeyboardButton("🔙 Back", callback_data="adm_home")],
            ])
            await q.message.edit_text(
                f"💳 <b>PAYMENT REQUEST {pay['order_code'] or '#'+str(pay['id'])}</b>\n"
                f"👤 User: @{esc(pay['username'])} (<code>{pay['telegram_id']}</code>)\n"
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
                u_row = c.execute("SELECT * FROM users WHERE id=?", (pay["user_id"],)).fetchone()
                exp, pname, days = activate_user_plan(pay["user_id"], pay["plan_code"], cursor=c)
                c.execute("UPDATE payment_requests SET status='approved', reviewed_by=? WHERE id=?", (tid, rid))

            # Send Official Payment Receipt to Customer
            oid = pay["order_code"] or f"P{rid}"
            receipt_msg = (
                f"✦ <b>PK PYTHON HOSTING 24/7</b> ✦\n"
                f"🧾 <b>OFFICIAL HOSTING PAYMENT RECEIPT</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"🆔 <b>Order ID:</b> <code>{oid}</code>\n"
                f"👤 <b>Member:</b> {esc(u_row['username'])} (<code>{u_row['telegram_id']}</code>)\n"
                f"👑 <b>Plan:</b> {pname} ({days} Days)\n"
                f"💰 <b>Paid Amount:</b> ₹{pay['amount_inr']} (UPI)\n"
                f"🔢 <b>UTR / Ref ID:</b> <code>{esc(pay['utr_ref'])}</code>\n"
                f"📅 <b>Activated On:</b> {fmt_ist()}\n"
                f"⏳ <b>Valid Till:</b> <code>{exp[:10]}</code>\n"
                f"✅ <b>Status:</b> PAID & VERIFIED\n\n"
                f"👇 Send your <code>.py</code> or <code>.zip</code> bot file now to deploy!"
            )
            tg_notify_user(pay["user_id"], receipt_msg)
            done_txt = f"✅ <b>APPROVED by Admin {tid}</b>\nOrder: <code>{oid}</code> • {pname} activated for @{u_row['username']}!"
            if q.message.photo:
                await q.message.edit_caption(caption=done_txt, parse_mode="HTML", reply_markup=_admin_menu_kb())
            else:
                await q.message.edit_text(done_txt, parse_mode="HTML", reply_markup=_admin_menu_kb())

        elif data.startswith("pay_no_"):
            rid = int(data.split("_")[-1])
            with db_ctx() as c:
                pay = c.execute("SELECT * FROM payment_requests WHERE id=?", (rid,)).fetchone()
                if pay and pay["status"] == "pending":
                    c.execute("UPDATE payment_requests SET status='rejected', reviewed_by=? WHERE id=?", (tid, rid))
                    tg_notify_user(pay["user_id"], "❌ Your payment request was rejected by admin. Contact owner.")
            rej_txt = f"❌ Payment #{rid} rejected by Admin {tid}."
            if q.message.photo:
                await q.message.edit_caption(caption=rej_txt, reply_markup=_admin_menu_kb())
            else:
                await q.message.edit_text(rej_txt, reply_markup=_admin_menu_kb())

        elif data == "adm_gift":
            _USER_STATE[tid] = {"action": "gift_plan"}
            await q.message.edit_text(
                "🎁 <b>GIFT / REVOKE SUBSCRIPTION</b>\n\n"
                "Send: <code>telegram_id_or_username 1m</code> (or <code>2m</code>, <code>3m</code>)\n"
                "To remove plan: <code>telegram_id_or_username revoke</code>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="adm_home")]]),
            )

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
            upi_now = get_setting("upi_id", UPI_ID)
            bak_now = get_setting("backup_upi_id", "") or "None"
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(f"Uploads: {up}", callback_data="tgl_upload_system_enabled")],
                [InlineKeyboardButton(f"Auto-Approval: {aa}", callback_data="tgl_auto_approval_enabled")],
                [InlineKeyboardButton(f"Maintenance: {mt}", callback_data="tgl_maintenance")],
                [InlineKeyboardButton("🏦 Set Primary UPI", callback_data="adm_set_upi"),
                 InlineKeyboardButton("🔁 Set Backup UPI", callback_data="adm_set_bak_upi")],
                [InlineKeyboardButton("🔙 Back", callback_data="adm_home")],
            ])
            await q.message.edit_text(
                f"⚙️ <b>QUICK SYSTEM TOGGLES & UPI</b>\n"
                f"🏦 Primary UPI: <code>{esc(upi_now)}</code>\n"
                f"🔁 Backup UPI: <code>{esc(bak_now)}</code>",
                parse_mode="HTML",
                reply_markup=kb,
            )

        elif data == "adm_set_upi":
            _USER_STATE[tid] = {"action": "set_upi_primary"}
            await q.message.edit_text("🏦 Send the new <b>Primary UPI ID</b> (QR auto-updates):", parse_mode="HTML")

        elif data == "adm_set_bak_upi":
            _USER_STATE[tid] = {"action": "set_upi_backup"}
            await q.message.edit_text("🔁 Send the <b>Backup UPI ID</b> (or <code>none</code> to clear):", parse_mode="HTML")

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
        tg_app.add_handler(CommandHandler("admin", cmd_admin))
        tg_app.add_handler(CommandHandler("lang", cmd_lang))
        tg_app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
        tg_app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
        tg_app.add_handler(CallbackQueryHandler(on_callback))
        tg_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu_and_text))
        await tg_app.initialize()
        await tg_app.start()
        await tg_app.updater.start_polling()
        print("[telegram] V6 commercial bot started")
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
# FLASK WEB SERVER (Health + Live Overview)
# ─────────────────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = SECRET_KEY
app.teardown_appcontext(close_db)


@app.route("/")
def index():
    live_n = sum(1 for pid in list(manager.procs) if manager.is_alive(pid))
    return (
        "<html><body style='background:#05050B;color:#fff;font-family:sans-serif;text-align:center;padding:60px'>"
        "<h1>⚡ PK Python Hosting 24/7 — V6</h1>"
        f"<p>Live Running Bots: <b>{live_n}</b></p>"
        "<p>Open the Telegram Bot to buy plans via Express QR Checkout, upload files, and control your bots.</p>"
        "</body></html>"
    )



def own_project_full(pid):
    u = current_user()
    p = get_db().execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p:
        abort(404)
    if p["user_id"] != u["id"] and not u["is_admin"]:
        abort(403)
    return p

def admin_required_web(f):
    @wraps(f)
    def w(*a, **k):
        uid = session.get("user_id")
        if not uid:
            return redirect("/login")
        u = get_db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if not u or not u["is_admin"]:
            return ("<html><body style='background:#05050B;color:#fff;font-family:sans-serif;padding:40px;text-align:center'>"
                    "<h1>403 Admin Only</h1><a style='color:#00D9FF' href='/'>Home</a></body></html>"), 403
        return f(*a, **k)
    return w

@app.route("/api/project/<int:pid>/download")
def api_proj_download(pid):
    if not session.get("user_id"):
        return jsonify({"error": "unauthorized"}), 401
    p = own_project_full(pid)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in Path(p["directory"]).rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts:
                zf.write(f, f.relative_to(p["directory"]))
    buf.seek(0)
    return send_file(buf, mimetype="application/zip", as_attachment=True, download_name=f"{p['name']}.zip")

@app.route("/api/project/<int:pid>/file", methods=["DELETE"])
def api_proj_file_del(pid):
    if not session.get("user_id"):
        return jsonify({"error": "unauthorized"}), 401
    require_csrf()
    p = own_project_full(pid)
    rel = request.args.get("path", "")
    base_dir = Path(p["directory"]).resolve()
    target = (base_dir / rel).resolve()
    if not str(target).startswith(str(base_dir)):
        abort(403)
    if target.is_file():
        target.unlink()
    return jsonify({"ok": True})

@app.route("/api/project/<int:pid>/env", methods=["POST"])
def api_proj_env_add(pid):
    if not session.get("user_id"):
        return jsonify({"error": "unauthorized"}), 401
    require_csrf()
    own_project_full(pid)
    d = request.get_json() or {}
    k = (d.get("key") or "").strip()
    v = d.get("value") or ""
    if not re.match(r"^[A-Z_][A-Z0-9_]{0,63}$", k):
        return jsonify({"error": "Key must be UPPER_SNAKE"}), 400
    db = get_db()
    db.execute("INSERT OR REPLACE INTO env_vars(project_id,key,value) VALUES(?,?,?)", (pid, k, v))
    db.commit()
    return jsonify({"ok": True})

@app.route("/admin/users")
@admin_required_web
def web_admin_users():
    db = get_db()
    users = db.execute("SELECT * FROM users ORDER BY id DESC LIMIT 200").fetchall()
    rows = "".join(
        f"<tr><td>{r['id']}</td><td>@{esc(r['username'])}</td><td>{r['plan'].upper()}</td>"
        f"<td>{'ADMIN' if r['is_admin'] else 'USER'}</td><td>{'SUSPENDED' if r['suspended'] else 'ACTIVE'}</td>"
        f"<td><button onclick='act({r['id']})'>Toggle Susp</button></td></tr>"
        for r in users
    )
    return (
        "<html><body style='background:#05050B;color:#fff;font-family:sans-serif;padding:24px'>"
        f"<meta name='csrf' content='{csrf()}'>"
        "<h2>Admin Users</h2><a style='color:#00D9FF' href='/admin'>Back to Admin</a>"
        "<table border=1 cellpadding=8 cellspacing=0 style='margin-top:14px;width:100%;border-color:#333'>"
        f"<tr><th>ID</th><th>User</th><th>Plan</th><th>Role</th><th>Status</th><th>Action</th></tr>{rows}</table>"
        "<script>async function act(id){await fetch('/api/admin/user/'+id+'/suspend',{method:'POST',headers:{'X-CSRF-Token':document.querySelector('meta[name=csrf]').content}});location.reload();}</script>"
        "</body></html>"
    )

@app.route("/api/admin/user/<int:uid>/suspend", methods=["POST"])
@admin_required_web
def api_web_susp_user(uid):
    require_csrf()
    db = get_db()
    row = db.execute("SELECT suspended, telegram_id FROM users WHERE id=?", (uid,)).fetchone()
    if not row:
        return jsonify({"error": "not found"}), 404
    if OWNER_ID and str(row["telegram_id"]) == OWNER_ID:
        return jsonify({"error": "cannot suspend super admin"}), 403
    new_v = 0 if row["suspended"] else 1
    db.execute("UPDATE users SET suspended=? WHERE id=?", (new_v, uid))
    db.commit()
    return jsonify({"ok": True})

@app.route("/admin/backups")
@admin_required_web
def web_admin_backups():
    files = sorted(BACKUPS_DIR.glob("full_backup_*.zip"), key=lambda x: x.stat().st_mtime, reverse=True)
    rows = "".join(
        f"<tr><td>{esc(f.name)}</td><td>{f.stat().st_size/1024:.1f} KB</td>"
        f"<td><a style='color:#00D9FF' href='/api/admin/backup/dl/{esc(f.name)}'>Download</a></td></tr>"
        for f in files
    )
    return (
        "<html><body style='background:#05050B;color:#fff;font-family:sans-serif;padding:24px'>"
        "<h2>Backups</h2><a style='color:#00D9FF' href='/admin'>Back to Admin</a>"
        "<table border=1 cellpadding=8 cellspacing=0 style='margin-top:14px;width:100%;border-color:#333'>"
        f"<tr><th>File</th><th>Size</th><th>Download</th></tr>{rows or '<tr><td colspan=3>No backups</td></tr>'}</table>"
        "</body></html>"
    )

@app.route("/api/admin/backup/dl/<fname>")
@admin_required_web
def api_web_backup_dl(fname):
    base_dir = BACKUPS_DIR.resolve()
    target = (base_dir / fname).resolve()
    if not str(target).startswith(str(base_dir)) or not target.is_file():
        abort(404)
    return send_file(target, as_attachment=True)

@app.route("/health")
def health():
    return jsonify({"ok": True, "version": "6.0", "live_bots": sum(1 for p in list(manager.procs) if manager.is_alive(p))})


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

            try:
                ram_lim = float(get_setting("bot_ram_limit_mb", "512") or 512)
                for pid in list(manager.procs):
                    if manager.is_alive(pid):
                        manager.check_ram_guard(pid, ram_lim)
            except Exception:
                pass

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
    print("  ⚡ PK PYTHON HOSTING 24/7 — V6 EXPRESS EDITION")
    print(f"  Owner: @{OWNER_USER} | Port: {PORT}")
    print("=" * 60)


if __name__ == "__main__":
    bootstrap()
    signal.signal(signal.SIGINT, lambda *_: (manager.shutdown_all(), sys.exit(0)))
    signal.signal(signal.SIGTERM, lambda *_: (manager.shutdown_all(), sys.exit(0)))
    app.run(host=HOST, port=PORT, debug=False, threaded=True)
