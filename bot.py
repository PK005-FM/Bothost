#!/usr/bin/env python3
"""
⚡ PYTHON CLOUD HOST V4 — Commercial Flask + Telegram Bot Hosting Platform.
Owner: @PKFM005

V4 Upgrades:
  • Commercial Subscription Plans (1M ₹50, 2M ₹99, 3M ₹139) + Payment Requests + Auto-Expiry.
  • Auto Package Installer on Upload/Approval (OCR, CV2, Pyrogram, Telebot, etc.).
  • Full File Explorer + In-Browser Code Editor + Live Process CPU/RAM Monitor.
  • Complete ZIP Backup (DB + All Customer Projects) + Telegram Auto-Send & Restore.
  • Full Telegram /admin Inline Control Panel (Approvals, Plans, Bots, Backup, Broadcast, Toggles).
  • Basic Security Code Scanner before running user scripts.

Run:
    pip install -r requirements.txt
    BOT_TOKEN=xxx OWNER_ID=123456 OWNER_USERNAME=PKFM005 python flashweb.py
"""

import os, sys, re, ast, io, json, time, uuid, signal, shutil, sqlite3, subprocess
import threading, zipfile, asyncio, secrets, traceback
from pathlib import Path
from datetime import datetime, timedelta, timezone
from functools import wraps
from contextlib import contextmanager

from flask import (Flask, request, session, g, redirect, url_for, jsonify,
                   send_file, abort, Response, stream_with_context)
from werkzeug.security import generate_password_hash, check_password_hash

# ── Optional: Telegram & Psutil ───────────────────────────────────────────────
try:
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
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
PORT           = int(os.environ.get("PCH_PORT", "5000"))
OWNER_USER     = os.environ.get("OWNER_USERNAME", "PKFM005")
BOT_TOKEN      = os.environ.get("BOT_TOKEN", "")
OWNER_ID       = os.environ.get("OWNER_ID", "")
UPI_ID         = os.environ.get("UPI_ID", "pkfm005@upi")
MAX_UPLOAD_MB  = 50
MAX_EXTRACT_MB = 200
MAX_FILES_ZIP  = 500
PIP_TIMEOUT    = 300
VENV_TIMEOUT   = 120
IS_TERMUX      = "com.termux" in os.environ.get("PREFIX", "") or "ANDROID_ROOT" in os.environ

if SECRET_FILE.exists():
    SECRET_KEY = SECRET_FILE.read_text().strip()
else:
    SECRET_KEY = secrets.token_hex(32)
    SECRET_FILE.write_text(SECRET_KEY)
    try: os.chmod(SECRET_FILE, 0o600)
    except Exception: pass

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
  telegram_id TEXT,
  is_admin INTEGER DEFAULT 0,
  suspended INTEGER DEFAULT 0,
  plan TEXT DEFAULT 'free',
  plan_expires_at TEXT,
  max_projects INTEGER DEFAULT 1,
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
  admin_id INTEGER NOT NULL,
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
"""

MIGRATION_COLS = [
    ("users", "plan_expires_at", "TEXT"),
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
    ("free", "Free Trial", 7, 0, 1, 0),
    ("1m", "1 Month Starter", 30, 50, 2, 1),
    ("2m", "2 Months Pro", 60, 99, 5, 1),
    ("3m", "3 Months Ultra", 90, 139, 10, 1),
]

DEFAULT_SETTINGS = {
    "site_name": "PK Python Cloud Host",
    "tagline": "Upload your bot. Auto-install packages. Stay online 24/7.",
    "owner": f"@{OWNER_USER}",
    "upi_id": UPI_ID,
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
        for table, col, decl in MIGRATION_COLS:
            if not _column_exists(cur, table, col):
                cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
        for code, name, days, price, max_p, ar in DEFAULT_PLANS:
            cur.execute(
                "INSERT OR IGNORE INTO plans(code,name,days,price_inr,max_projects,auto_restart) "
                "VALUES(?,?,?,?,?,?)", (code, name, days, price, max_p, ar))
        for k, v in DEFAULT_SETTINGS.items():
            cur.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
        conn.commit()
        print("[migrate] V4 schema ready")
    finally:
        conn.close()


def ensure_owner_is_admin():
    try:
        with db_ctx() as c:
            row = c.execute("SELECT id, is_admin FROM users WHERE LOWER(username)=LOWER(?)",
                            (OWNER_USER,)).fetchone()
            if row and not row["is_admin"]:
                c.execute("UPDATE users SET is_admin=1, plan='3m', max_projects=50 WHERE id=?", (row["id"],))
    except Exception as e:
        print(f"[bootstrap] {e}")


def get_db():
    if "db" not in g:
        g.db = db_conn()
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db: db.close()


def get_setting(key, default=None):
    row = get_db().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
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


def is_user_plan_active(user_row):
    if user_row["is_admin"]:
        return True
    exp = user_row["plan_expires_at"]
    if not exp:
        return user_row["plan"] == "free"
    try:
        dt = datetime.fromisoformat(exp)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt > now_dt()
    except Exception:
        return False


def activate_user_plan(user_id, plan_code, cursor=None):
    def _run(c):
        plan = c.execute("SELECT * FROM plans WHERE code=?", (plan_code,)).fetchone()
        if not plan:
            raise ValueError("Invalid plan")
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
        c.execute("UPDATE users SET plan=?, plan_expires_at=?, max_projects=? WHERE id=?",
                  (plan["code"], new_exp, plan["max_projects"], user_id))
        c.execute("UPDATE projects SET auto_restart=? WHERE user_id=?",
                  (plan["auto_restart"], user_id))
        return new_exp, plan["name"]

    if cursor is not None:
        return _run(cursor)
    with db_ctx() as c:
        return _run(c)


def log_admin_action(admin_id, action, target=None, cursor=None):
    sql = "INSERT INTO admin_logs(admin_id,action,target,created_at) VALUES(?,?,?,?)"
    args = (admin_id, action, str(target) if target is not None else None, now_iso())
    if cursor is not None:
        cursor.execute(sql, args); return
    with db_ctx() as c:
        c.execute(sql, args)


def log_approval(project_id, admin_id, old_status, new_status, notes=None, cursor=None):
    sql = ("INSERT INTO approval_history(project_id,admin_id,old_status,new_status,notes,created_at) "
           "VALUES(?,?,?,?,?,?)")
    args = (project_id, admin_id, old_status, new_status, notes, now_iso())
    if cursor is not None:
        cursor.execute(sql, args); return
    with db_ctx() as c:
        c.execute(sql, args)


# ─────────────────────────────────────────────────────────────────────────────
# PROCESS MANAGER + AUTO PACKAGE INSTALLER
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

    def auto_install_background(self, project_id):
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
                        with db_ctx() as c:
                            c.execute("UPDATE projects SET pkg_status='ready' WHERE id=?", (project_id,))
                        return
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
            except Exception as e:
                with db_ctx() as c:
                    c.execute("UPDATE projects SET pkg_status='failed', last_error=? WHERE id=?",
                              (f"Auto-install error: {e}"[:250], project_id))

        threading.Thread(target=_worker, daemon=True).start()

    def stats(self, project_id):
        with self.lock:
            p = self.procs.get(project_id)
            if not p or p.poll() is not None:
                return {"alive": False, "cpu": 0.0, "ram_mb": 0.0, "uptime": "—"}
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
            return {"alive": True, "cpu": round(cpu, 1), "ram_mb": round(ram_mb, 1), "uptime": uptime}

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
# HELPERS: ZIP Extraction, Security Scan, Import Detection, Full Backup
# ─────────────────────────────────────────────────────────────────────────────
def safe_extract_zip(zip_path, dest):
    dest = Path(dest).resolve()
    total = 0; count = 0
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            count += 1
            if count > MAX_FILES_ZIP:
                raise ValueError(f"Archive has more than {MAX_FILES_ZIP} files")
            name = info.filename
            if not name or name.endswith("/"): continue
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


def create_full_backup_zip():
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


# ─────────────────────────────────────────────────────────────────────────────
# TELEGRAM BOT (Full Admin Control Panel + Notifications)
# ─────────────────────────────────────────────────────────────────────────────
tg_app = None
_tg_loop = None
_ADMIN_STATE = {}  # chat_id -> {"action": "broadcast" | "activate_plan", ...}


def _is_tg_admin(tid):
    if str(tid) == str(OWNER_ID):
        return True
    with db_ctx() as c:
        r = c.execute("SELECT is_admin FROM users WHERE telegram_id=?", (str(tid),)).fetchone()
        return bool(r and r["is_admin"])


def _admin_menu_kb():
    with db_ctx() as c:
        pend = c.execute("SELECT COUNT(*) c FROM projects WHERE approval_status='pending'").fetchone()["c"]
        pay_pend = c.execute("SELECT COUNT(*) c FROM payment_requests WHERE status='pending'").fetchone()["c"]
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🟡 Pending Bots ({pend})", callback_data="adm_pending"),
         InlineKeyboardButton(f"💳 Payments ({pay_pend})", callback_data="adm_payments")],
        [InlineKeyboardButton("🤖 Running Bots", callback_data="adm_running"),
         InlineKeyboardButton("👥 Users & Plans", callback_data="adm_users")],
        [InlineKeyboardButton("📦 Full Backup Now", callback_data="adm_backup"),
         InlineKeyboardButton("📢 Broadcast", callback_data="adm_broadcast")],
        [InlineKeyboardButton("⚙️ Quick Toggles", callback_data="adm_settings"),
         InlineKeyboardButton("🔄 Refresh Stats", callback_data="adm_home")],
    ])


def _admin_stats_text():
    with db_ctx() as c:
        u = c.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
        p = c.execute("SELECT COUNT(*) c FROM projects").fetchone()["c"]
        pend = c.execute("SELECT COUNT(*) c FROM projects WHERE approval_status='pending'").fetchone()["c"]
        pay = c.execute("SELECT COUNT(*) c FROM payment_requests WHERE status='pending'").fetchone()["c"]
    running = sum(1 for pid in list(manager.procs) if manager.is_alive(pid))
    cpu = ram = 0
    if PSUTIL:
        try: cpu = psutil.cpu_percent(0.1); ram = psutil.virtual_memory().percent
        except Exception: pass
    return (
        "<blockquote>👑 <b>ADMIN CONTROL PANEL — V4</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"👥 Total Users: <b>{u}</b>\n"
        f"📦 Total Projects: <b>{p}</b>\n"
        f"🟢 Live Running: <b>{running}</b>\n"
        f"🟡 Pending Bots: <b>{pend}</b>\n"
        f"💳 Pending Payments: <b>{pay}</b>\n"
        f"🖥 Server: CPU <b>{cpu:.1f}%</b> | RAM <b>{ram:.1f}%</b>\n"
        "━━━━━━━━━━━━━━━━━━</blockquote>"
    )


def start_telegram_bot():
    if not TG_AVAILABLE or not BOT_TOKEN:
        print("[telegram] disabled (set BOT_TOKEN)")
        return
    global tg_app, _tg_loop

    async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        rows = [
            [InlineKeyboardButton("🌐 Open Web Dashboard", url=f"http://{HOST}:{PORT}/")],
            [InlineKeyboardButton("📦 My Bots", callback_data="user_projects"),
             InlineKeyboardButton("💎 Buy Hosting Plan", callback_data="user_plans")],
        ]
        if _is_tg_admin(tid):
            rows.append([InlineKeyboardButton("👑 Admin Control Panel", callback_data="adm_home")])
        await update.message.reply_text(
            "<blockquote>⚡ <b>PK PYTHON CLOUD HOST — V4</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "• Upload <code>.py</code> or <code>.zip</code> bots\n"
            "• Auto package installation (OCR, Pyrogram, Telebot)\n"
            "• Live logs, File Editor & 24/7 Uptime\n"
            f"👑 Owner: @{OWNER_USER}</blockquote>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(rows)
        )

    async def cmd_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not ctx.args:
            await update.message.reply_text("Usage: <code>/link your_username</code>", parse_mode="HTML"); return
        username = ctx.args[0].strip()
        tid = str(update.effective_user.id)
        with db_ctx() as c:
            user = c.execute("SELECT id, username FROM users WHERE LOWER(username)=LOWER(?)", (username,)).fetchone()
            if not user:
                await update.message.reply_text("❌ Username not found on website."); return
            c.execute("UPDATE users SET telegram_id=? WHERE id=?", (tid, user["id"]))
        await update.message.reply_text(
            f"✅ Linked account <b>{user['username']}</b> to Telegram ID <code>{tid}</code>",
            parse_mode="HTML"
        )

    async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        if not _is_tg_admin(tid):
            await update.message.reply_text("⛔ Unauthorized."); return
        _ADMIN_STATE.pop(tid, None)
        await update.message.reply_text(_admin_stats_text(), parse_mode="HTML", reply_markup=_admin_menu_kb())

    async def on_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        q = update.callback_query
        await q.answer()
        tid = str(update.effective_user.id)
        data = q.data

        # User callbacks
        if data == "user_projects":
            with db_ctx() as c:
                u = c.execute("SELECT * FROM users WHERE telegram_id=?", (tid,)).fetchone()
                if not u:
                    await q.message.reply_text("🔗 Link first using <code>/link username</code>", parse_mode="HTML"); return
                projs = c.execute("SELECT * FROM projects WHERE user_id=? ORDER BY id DESC", (u["id"],)).fetchall()
            if not projs:
                await q.message.reply_text("📭 No bots uploaded yet."); return
            lines = [f"📦 <b>Your Bots ({u['plan'].upper()})</b>\n"]
            for p in projs:
                st = "🟢 RUNNING" if manager.is_alive(p["id"]) else f"⚪ {p['status'].upper()}"
                lines.append(f"• <b>#{p['id']} {p['name']}</b> — {st} ({p['approval_status']})")
            await q.message.reply_text("\n".join(lines), parse_mode="HTML")
            return

        if data == "user_plans":
            with db_ctx() as c:
                plans = c.execute("SELECT * FROM plans WHERE active=1").fetchall()
            txt = "💎 <b>HOSTING PLANS</b>\n━━━━━━━━━━━━━━━━━━\n"
            for pl in plans:
                txt += f"• <b>{pl['name']}</b> — ₹{pl['price_inr']} ({pl['days']} Days, {pl['max_projects']} Bots)\n"
            txt += f"\nPay via UPI: <code>{UPI_ID}</code> and submit UTR on the website dashboard."
            await q.message.reply_text(txt, parse_mode="HTML")
            return

        # Admin callbacks
        if not _is_tg_admin(tid):
            await q.message.reply_text("⛔ Admin only."); return

        if data == "adm_home":
            _ADMIN_STATE.pop(tid, None)
            await q.message.edit_text(_admin_stats_text(), parse_mode="HTML", reply_markup=_admin_menu_kb())

        elif data == "adm_pending":
            with db_ctx() as c:
                rows = c.execute(
                    "SELECT p.*, u.username FROM projects p JOIN users u ON u.id=p.user_id "
                    "WHERE p.approval_status='pending' ORDER BY p.id ASC LIMIT 10"
                ).fetchall()
            if not rows:
                await q.message.edit_text("✅ No pending bot approvals.", reply_markup=_admin_menu_kb()); return
            p = rows[0]
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Approve & Auto-Install", callback_data=f"appr_ok_{p['id']}"),
                 InlineKeyboardButton("❌ Reject", callback_data=f"appr_no_{p['id']}")],
                [InlineKeyboardButton("🔙 Back to Admin", callback_data="adm_home")]
            ])
            await q.message.edit_text(
                f"🟡 <b>PENDING BOT (#{p['id']})</b>\n"
                f"👤 User: @{p['username']}\n"
                f"📦 Name: <b>{p['name']}</b>\n"
                f"📄 File: <code>{p['original_filename']}</code>\n"
                f"📝 Notes: {p['review_notes'] or 'Clean'}",
                parse_mode="HTML", reply_markup=kb
            )

        elif data.startswith("appr_ok_"):
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
                if p:
                    c.execute("UPDATE projects SET approval_status='approved', reviewed_at=? WHERE id=?", (now_iso(), pid))
                    log_approval(pid, 0, p["approval_status"], "approved", "Approved via Telegram", cursor=c)
            if p:
                manager.auto_install_background(pid)
                tg_notify_user(p["user_id"], f"✅ Your bot <b>{p['name']}</b> (#{pid}) is approved! Packages are auto-installing.")
            await q.message.edit_text(f"✅ Project #{pid} approved & auto-installing packages!", reply_markup=_admin_menu_kb())

        elif data.startswith("appr_no_"):
            pid = int(data.split("_")[-1])
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
                if p:
                    c.execute("UPDATE projects SET approval_status='rejected', rejection_reason='Rejected by admin via TG' WHERE id=?", (pid,))
            if p:
                tg_notify_user(p["user_id"], f"❌ Your bot <b>{p['name']}</b> (#{pid}) was rejected by admin.")
            await q.message.edit_text(f"❌ Project #{pid} rejected.", reply_markup=_admin_menu_kb())

        elif data == "adm_payments":
            with db_ctx() as c:
                pays = c.execute(
                    "SELECT r.*, u.username FROM payment_requests r JOIN users u ON u.id=r.user_id "
                    "WHERE r.status='pending' ORDER BY r.id ASC LIMIT 10"
                ).fetchall()
            if not pays:
                await q.message.edit_text("✅ No pending payment requests.", reply_markup=_admin_menu_kb()); return
            pay = pays[0]
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Activate Plan", callback_data=f"pay_ok_{pay['id']}"),
                 InlineKeyboardButton("❌ Reject", callback_data=f"pay_no_{pay['id']}")],
                [InlineKeyboardButton("🔙 Back", callback_data="adm_home")]
            ])
            await q.message.edit_text(
                f"💳 <b>PAYMENT REQUEST #{pay['id']}</b>\n"
                f"👤 User: @{pay['username']}\n"
                f"💎 Plan: <b>{pay['plan_code'].upper()}</b> (₹{pay['amount_inr']})\n"
                f"🧾 UTR/Ref: <code>{pay['utr_ref']}</code>",
                parse_mode="HTML", reply_markup=kb
            )

        elif data.startswith("pay_ok_"):
            rid = int(data.split("_")[-1])
            with db_ctx() as c:
                pay = c.execute("SELECT * FROM payment_requests WHERE id=?", (rid,)).fetchone()
                if pay and pay["status"] == "pending":
                    exp, pname = activate_user_plan(pay["user_id"], pay["plan_code"], cursor=c)
                    c.execute("UPDATE payment_requests SET status='approved' WHERE id=?", (rid,))
                    tg_notify_user(pay["user_id"], f"🎉 <b>{pname}</b> activated! Valid until <code>{exp[:10]}</code>.")
            await q.message.edit_text(f"✅ Payment #{rid} approved & plan activated!", reply_markup=_admin_menu_kb())

        elif data.startswith("pay_no_"):
            rid = int(data.split("_")[-1])
            with db_ctx() as c:
                pay = c.execute("SELECT * FROM payment_requests WHERE id=?", (rid,)).fetchone()
                if pay:
                    c.execute("UPDATE payment_requests SET status='rejected' WHERE id=?", (rid,))
                    tg_notify_user(pay["user_id"], "❌ Your payment request was rejected. Contact admin.")
            await q.message.edit_text(f"❌ Payment #{rid} rejected.", reply_markup=_admin_menu_kb())

        elif data == "adm_running":
            alive_ids = [pid for pid in list(manager.procs) if manager.is_alive(pid)]
            if not alive_ids:
                await q.message.edit_text("⚪ No bots currently running.", reply_markup=_admin_menu_kb()); return
            btns = []
            lines = ["🤖 <b>LIVE RUNNING BOTS</b>\n"]
            with db_ctx() as c:
                for pid in alive_ids[:15]:
                    p = c.execute("SELECT name FROM projects WHERE id=?", (pid,)).fetchone()
                    st = manager.stats(pid)
                    nm = p["name"] if p else f"Proj {pid}"
                    lines.append(f"• #{pid} <b>{nm}</b> — RAM: {st['ram_mb']}MB | {st['uptime']}")
                    btns.append([InlineKeyboardButton(f"⏹ Stop #{pid} ({nm})", callback_data=f"bot_stop_{pid}")])
            btns.append([InlineKeyboardButton("🔙 Back", callback_data="adm_home")])
            await q.message.edit_text("\n".join(lines), parse_mode="HTML", reply_markup=InlineKeyboardMarkup(btns))

        elif data.startswith("bot_stop_"):
            pid = int(data.split("_")[-1])
            manager.stop(pid)
            with db_ctx() as c:
                c.execute("UPDATE projects SET status='stopped', pid=NULL WHERE id=?", (pid,))
            await q.message.edit_text(f"⏹ Stopped bot #{pid}.", reply_markup=_admin_menu_kb())

        elif data == "adm_users":
            _ADMIN_STATE[tid] = {"action": "activate_plan"}
            await q.message.edit_text(
                "👥 <b>ACTIVATE USER PLAN</b>\n\n"
                "Send message in format:\n<code>username 1m</code> or <code>username 2m</code> or <code>username 3m</code>\n"
                "Example: <code>kumar 1m</code>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="adm_home")]])
            )

        elif data == "adm_backup":
            await q.message.edit_text("⏳ Creating full ZIP backup (DB + All Projects)...")
            zpath = create_full_backup_zip()
            with open(zpath, "rb") as f:
                await q.message.reply_document(
                    document=f,
                    filename=zpath.name,
                    caption=f"📦 Full Cloud Backup ({now_iso()})"
                )
            await q.message.reply_text("✅ Backup sent!", reply_markup=_admin_menu_kb())

        elif data == "adm_broadcast":
            _ADMIN_STATE[tid] = {"action": "broadcast"}
            await q.message.edit_text(
                "📢 Send the broadcast message now (will be sent to all linked Telegram users):",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="adm_home")]])
            )

        elif data == "adm_settings":
            with db_ctx() as c:
                s = {r["key"]: r["value"] for r in c.execute("SELECT key,value FROM settings")}
            up = "🟢 ON" if s.get("upload_system_enabled") == "1" else "🔴 OFF"
            auto_ap = "🟢 ON" if s.get("auto_approval_enabled") == "1" else "🔴 OFF"
            maint = "🟢 ON" if s.get("maintenance") == "1" else "🔴 OFF"
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton(f"Uploads: {up}", callback_data="tgl_upload_system_enabled")],
                [InlineKeyboardButton(f"Auto-Approval: {auto_ap}", callback_data="tgl_auto_approval_enabled")],
                [InlineKeyboardButton(f"Maintenance: {maint}", callback_data="tgl_maintenance")],
                [InlineKeyboardButton("🔙 Back", callback_data="adm_home")],
            ])
            await q.message.edit_text("⚙️ <b>QUICK SYSTEM TOGGLES</b>", parse_mode="HTML", reply_markup=kb)

        elif data.startswith("tgl_"):
            key = data[4:]
            with db_ctx() as c:
                cur = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
                new_val = "0" if (cur and cur["value"] == "1") else "1"
                c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, new_val))
            await q.message.edit_text(f"✅ Updated <code>{key}</code> = <b>{new_val}</b>", parse_mode="HTML", reply_markup=_admin_menu_kb())

    async def on_admin_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        if tid not in _ADMIN_STATE or not _is_tg_admin(tid):
            return
        st = _ADMIN_STATE.pop(tid)
        txt = (update.message.text or "").strip()
        if st["action"] == "broadcast":
            with db_ctx() as c:
                users = c.execute("SELECT telegram_id FROM users WHERE telegram_id IS NOT NULL").fetchall()
            sent = 0
            for u in users:
                try:
                    await tg_app.bot.send_message(chat_id=u["telegram_id"], text=f"📢 <b>ANNOUNCEMENT</b>\n\n{txt}", parse_mode="HTML")
                    sent += 1
                except Exception:
                    pass
            await update.message.reply_text(f"✅ Broadcast sent to {sent} users.", reply_markup=_admin_menu_kb())
        elif st["action"] == "activate_plan":
            parts = txt.split()
            if len(parts) != 2:
                await update.message.reply_text("❌ Format: <code>username 1m</code>", parse_mode="HTML"); return
            uname, pcode = parts[0], parts[1].lower()
            with db_ctx() as c:
                u = c.execute("SELECT id, username FROM users WHERE LOWER(username)=LOWER(?)", (uname,)).fetchone()
                if not u:
                    await update.message.reply_text("❌ User not found."); return
                try:
                    exp, pname = activate_user_plan(u["id"], pcode, cursor=c)
                except ValueError:
                    await update.message.reply_text("❌ Invalid plan code (use 1m, 2m, 3m, free)."); return
            tg_notify_user(u["id"], f"🎉 Admin activated <b>{pname}</b> for your account! Valid till <code>{exp[:10]}</code>.")
            await update.message.reply_text(f"✅ Activated <b>{pname}</b> for @{u['username']} until {exp[:10]}", parse_mode="HTML", reply_markup=_admin_menu_kb())

    async def _run():
        global tg_app
        tg_app = ApplicationBuilder().token(BOT_TOKEN).build()
        tg_app.add_handler(CommandHandler("start", cmd_start))
        tg_app.add_handler(CommandHandler("link", cmd_link))
        tg_app.add_handler(CommandHandler("admin", cmd_admin))
        tg_app.add_handler(CallbackQueryHandler(on_callback))
        tg_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_admin_text))
        await tg_app.initialize()
        await tg_app.start()
        await tg_app.updater.start_polling()
        print("[telegram] V4 admin bot started")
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


def tg_notify(text: str):
    if not (TG_AVAILABLE and BOT_TOKEN and OWNER_ID and _tg_loop): return
    async def _send():
        try:
            await tg_app.bot.send_message(chat_id=OWNER_ID, text=text, parse_mode="HTML")
        except Exception as e:
            print(f"[tg_notify] {e}")
    try: asyncio.run_coroutine_threadsafe(_send(), _tg_loop)
    except Exception: pass


def tg_notify_document(file_path: Path, caption: str):
    if not (TG_AVAILABLE and BOT_TOKEN and OWNER_ID and _tg_loop): return
    async def _send():
        try:
            with open(file_path, "rb") as f:
                await tg_app.bot.send_document(chat_id=OWNER_ID, document=f, filename=file_path.name, caption=caption)
        except Exception as e:
            print(f"[tg_doc] {e}")
    try: asyncio.run_coroutine_threadsafe(_send(), _tg_loop)
    except Exception: pass


def tg_notify_user(user_id, text: str):
    if not (TG_AVAILABLE and BOT_TOKEN and _tg_loop): return
    with db_ctx() as c:
        row = c.execute("SELECT telegram_id FROM users WHERE id=?", (user_id,)).fetchone()
    if not row or not row["telegram_id"]: return
    chat_id = str(row["telegram_id"])
    async def _send():
        try:
            await tg_app.bot.send_message(chat_id=chat_id, text=text, parse_mode="HTML")
        except Exception as e:
            print(f"[tg_user] {e}")
    try: asyncio.run_coroutine_threadsafe(_send(), _tg_loop)
    except Exception: pass


# ─────────────────────────────────────────────────────────────────────────────
# FLASK APP & SECURITY HELPERS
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
    if not uid: return None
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
    if s is None: return ""
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;"))


# ─────────────────────────────────────────────────────────────────────────────
# STYLES + JS + LAYOUT
# ─────────────────────────────────────────────────────────────────────────────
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
.btn:hover{transform:translateY(-1px)}
.btn.ghost{background:transparent;color:var(--txt)}
.btn.ok{background:linear-gradient(135deg,var(--ok),#0fb870)}
.btn.danger{background:linear-gradient(135deg,var(--err),#c2304a)}
.btn.gold{background:linear-gradient(135deg,var(--gold),#e0a800);color:#111}
.btn.sm{padding:6px 12px;font-size:12px}
.btn:disabled{opacity:.45;cursor:not-allowed;transform:none!important}
.card{background:var(--card);border:1px solid var(--border);border-radius:16px;padding:20px;margin-bottom:14px}
.grid{display:grid;gap:14px}
.g2{grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}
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
    db = get_db()
    s = {r["key"]: r["value"] for r in db.execute("SELECT key,value FROM settings")}
    if s.get("maintenance") == "1" and (not user or not user["is_admin"]):
        return "<html><body style='background:#05050B;color:#fff;padding:40px;text-align:center'><h1>🔧 Under Maintenance</h1></body></html>", 503
    if nav_override:
        nav = nav_override
    elif user:
        adm = '<a href="/admin" style="color:var(--gold)">👑 Admin</a>' if user["is_admin"] else ""
        nav = f"""
        <div class="nav">
          <span class="brand">⚡ {esc(s.get('site_name','PK Cloud Host'))} V4</span>
          <div class="spacer"></div>
          <a href="/dashboard">Dashboard</a>
          <a href="/upload">Upload</a>
          <a href="/plans" style="color:var(--gold)">💎 Plans</a>
          <a href="/support">Support</a>
          {adm}
          <span class="muted">@{esc(user['username'])}</span>
          <button class="btn ghost sm" onclick="doLogout()">Logout</button>
        </div>"""
    else:
        nav = f"""
        <div class="nav">
          <span class="brand">⚡ {esc(s.get('site_name','PK Cloud Host'))} V4</span>
          <div class="spacer"></div>
          <a href="/plans">💎 Pricing</a>
          <a href="/login">Login</a>
          <a href="/register" class="btn sm">Sign Up</a>
        </div>"""
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="csrf" content="{csrf()}"><style>{STYLE}</style></head>
<body>{nav}{body}<script>{JS}{extra_js}</script></body></html>"""


# ─────────────────────────────────────────────────────────────────────────────
# PUBLIC & AUTH ROUTES
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/")
def page_index():
    if session.get("user_id"): return redirect("/dashboard")
    plans = get_db().execute("SELECT * FROM plans WHERE active=1 AND price_inr>0 ORDER BY price_inr").fetchall()
    p_cards = "".join(
        f'<div class="card" style="text-align:center">'
        f'<h3>{esc(p["name"])}</h3>'
        f'<div style="font-size:32px;font-weight:800;color:var(--gold);margin:10px 0">₹{p["price_inr"]}</div>'
        f'<div class="muted">{p["days"]} Days Validity • Up to {p["max_projects"]} Bots</div>'
        f'<div class="muted" style="margin:8px 0">Auto Package Install • 24/7 Auto-Restart</div>'
        f'<a href="/register" class="btn" style="margin-top:12px">Get Started</a></div>'
        for p in plans
    )
    body = f"""
    <div class="container">
      <div style="text-align:center;padding:50px 10px">
        <h1 style="font-size:36px;background:linear-gradient(135deg,var(--pri),var(--cyan));-webkit-background-clip:text;-webkit-text-fill-color:transparent">
          ⚡ PK Python Cloud Host V4
        </h1>
        <p class="muted" style="margin:12px 0 24px">Upload your Telegram Bot (.py or .zip). Packages auto-install. Stay online 24/7.</p>
        <a href="/register" class="btn">🚀 Create Account</a>
        <a href="/login" class="btn ghost">🔑 Login</a>
      </div>
      <h2 style="text-align:center;margin-bottom:16px">💎 Affordable Hosting Plans</h2>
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
      <p class="muted" style="margin-top:12px;text-align:center">Have an account? <a href="/login">Login</a></p>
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
    exp = (now_dt() + timedelta(days=7)).isoformat(timespec="seconds")
    db.execute(
        "INSERT INTO users(username,password_hash,is_admin,plan,plan_expires_at,max_projects,created_at) "
        "VALUES(?,?,?,?,?,?,?)",
        (u, generate_password_hash(p), is_admin, "3m" if is_admin else "free", exp, 50 if is_admin else 1, now_iso())
    )
    db.commit()
    tg_notify(f"👤 New User Registered: <b>{esc(u)}</b>")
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


# ─────────────────────────────────────────────────────────────────────────────
# PLANS & BILLING (1 Month ₹50, 2 Months ₹99, 3 Months ₹139)
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/plans")
def page_plans():
    u = current_user()
    db = get_db()
    plans = db.execute("SELECT * FROM plans WHERE active=1 AND price_inr>0 ORDER BY price_inr").fetchall()
    upi = get_setting("upi_id", UPI_ID)
    cards = "".join(
        f'<div class="card" style="text-align:center">'
        f'<h3>{esc(p["name"])}</h3>'
        f'<div style="font-size:32px;font-weight:800;color:var(--gold);margin:10px 0">₹{p["price_inr"]}</div>'
        f'<div class="muted">{p["days"]} Days • Max {p["max_projects"]} Bots • Auto-Restart</div>'
        f'<button class="btn gold" style="margin-top:14px" onclick="selectPlan(\'{p["code"]}\',{p["price_inr"]})">Select Plan</button>'
        f'</div>' for p in plans
    )
    reqs_html = ""
    if u:
        reqs = db.execute("SELECT * FROM payment_requests WHERE user_id=? ORDER BY id DESC LIMIT 10", (u["id"],)).fetchall()
        reqs_html = "<div class='card'><h3>🧾 Your Payment History</h3><table><tr><th>ID</th><th>Plan</th><th>Amount</th><th>UTR</th><th>Status</th></tr>" + \
            ("".join(f"<tr><td>#{r['id']}</td><td>{r['plan_code'].upper()}</td><td>₹{r['amount_inr']}</td><td class='mono'>{esc(r['utr_ref'])}</td><td><span class='badge {r['status']}'>{r['status'].upper()}</span></td></tr>" for r in reqs) or "<tr><td colspan='5' class='muted'>No payments yet</td></tr>") + "</table></div>"

    body = f"""<div class="container">
      <h1 style="margin-bottom:16px">💎 Subscription Plans</h1>
      <div class="grid g3">{cards}</div>
      <div class="card" id="pay-box" style="display:none;margin-top:16px">
        <h3>💳 Complete UPI Payment</h3>
        <p style="margin:8px 0">Pay <b id="pay-amt" style="color:var(--gold)"></b> to UPI ID: <code style="font-size:16px">{esc(upi)}</code></p>
        <input id="pcode" type="hidden">
        <div style="margin-top:10px"><label class="muted">Enter 12-Digit UPI Transaction ID / UTR Number</label>
          <input id="utr" placeholder="e.g. 435612987654"></div>
        <button class="btn ok" style="margin-top:14px" onclick="submitPay()">Submit Payment Proof</button>
      </div>
      {reqs_html}
    </div>"""
    js = """
    function selectPlan(code, amt){
      document.getElementById('pay-box').style.display='block';
      document.getElementById('pcode').value=code;
      document.getElementById('pay-amt').textContent='₹'+amt;
      document.getElementById('pay-box').scrollIntoView({behavior:'smooth'});
    }
    async function submitPay(){
      const code=document.getElementById('pcode').value, utr=document.getElementById('utr').value.trim();
      if(!utr) return toast('Enter UTR number','err');
      try{await api('POST','/api/plans/buy',{plan_code:code,utr_ref:utr});toast('Submitted! Admin will activate shortly.');setTimeout(()=>location.reload(),1000);}
      catch(e){toast(e.message,'err');}
    }"""
    return page("Hosting Plans", body, user=u, extra_js=js)


@app.route("/api/plans/buy", methods=["POST"])
@login_required
def api_plans_buy():
    require_csrf()
    u = current_user()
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
    db.commit()
    tg_notify(
        f"💳 <b>NEW PAYMENT REQUEST #{cur.lastrowid}</b>\n"
        f"👤 User: @{esc(u['username'])}\n"
        f"💎 Plan: <b>{esc(plan['name'])}</b> (₹{plan['price_inr']})\n"
        f"🧾 UTR: <code>{esc(utr)}</code>\n"
        f"Open /admin in Telegram to approve!"
    )
    return jsonify({"ok": True})


# ─────────────────────────────────────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/dashboard")
@login_required
def page_dashboard():
    u = current_user()
    db = get_db()
    projs = db.execute("SELECT * FROM projects WHERE user_id=? ORDER BY id DESC", (u["id"],)).fetchall()
    active = is_user_plan_active(u)
    exp_str = (u["plan_expires_at"] or "Never")[:10]
    plan_banner = "" if active else '<div class="card" style="border-color:var(--err);color:var(--err)">⚠️ Your subscription plan has expired! <a href="/plans">Renew now</a> to start your bots.</div>'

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
                <span class="badge {p['pkg_status'] or 'pending'}">PKGS: {(p['pkg_status'] or 'pending').upper()}</span>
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

    if not cards:
        cards = '<div class="card" style="text-align:center;padding:40px">📭 No bots yet. <a href="/upload">Upload your first bot!</a></div>'

    body = f"""<div class="container">
      {plan_banner}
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
      {cards}
    </div>"""
    js = """
    async function startP(id){try{await api('POST','/api/project/'+id+'/start');toast('Starting...');setTimeout(()=>location.reload(),800);}catch(e){toast(e.message,'err');}}
    async function stopP(id){try{await api('POST','/api/project/'+id+'/stop');toast('Stopped');setTimeout(()=>location.reload(),600);}catch(e){toast(e.message,'err');}}
    """
    return page("Dashboard", body, user=u, extra_js=js)


# ─────────────────────────────────────────────────────────────────────────────
# UPLOAD + AUTO PACKAGE DETECTION
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/upload")
@login_required
def page_upload():
    u = current_user()
    cfg = upload_config()
    body = f"""<div class="container"><div class="card">
      <h2>📤 Upload Bot (.py or .zip)</h2>
      <p class="muted" style="margin-bottom:14px">Required packages (OCR, Pyrogram, Telebot, Requests, etc.) are detected and installed automatically!</p>
      <div><label class="muted">Bot Name</label><input id="n" placeholder="My Telegram Bot"></div>
      <div style="margin-top:12px"><label class="muted">Description</label><input id="d" placeholder="Optional description"></div>
      <div style="margin-top:14px">
        <div class="drop" onclick="document.getElementById('f').click()">
          <div style="font-size:32px">📁</div>
          <div style="font-weight:600;margin-top:6px">Click to select .py or .zip file</div>
          <div class="muted">Max {cfg['max_upload_mb']} MB</div>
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
      const n=document.getElementById('n').value.trim(), d=document.getElementById('d').value.trim();
      if(!n||!file) return toast('Name and file required','err');
      btn.disabled=true; btn.textContent='Uploading & scanning...';
      const fd=new FormData();
      fd.append('file',file); fd.append('name',n); fd.append('description',d);
      fd.append('_csrf',document.querySelector('meta[name="csrf"]').content);
      try{
        const r=await fetch('/api/project/create',{method:'POST',body:fd});
        const j=await r.json();
        if(!r.ok) throw new Error(j.error||'Failed');
        toast('Uploaded! Detected '+j.detected_packages.length+' packages.');
        setTimeout(()=>location.href='/project/'+j.project_id,900);
      }catch(e){toast(e.message,'err');btn.disabled=false;btn.textContent='⚡ Upload & Auto-Setup';}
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
        return jsonify({"error": f"Bot slot limit reached ({u['max_projects']}). Upgrade your plan!"}), 400

    name = (request.form.get("name") or "").strip()[:100]
    desc = (request.form.get("description") or "").strip()[:500]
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
            shutil.move(str(tmp), str(proj_dir / "main.py"))

        entry = detect_entry(proj_dir)
        if not entry:
            shutil.rmtree(proj_dir, ignore_errors=True)
            return jsonify({"error": "No entry Python file found (e.g., bot.py or main.py)"}), 400

        sec_warnings = scan_dangerous_code(proj_dir)
        notes = "; ".join(sec_warnings) if sec_warnings else "Clean scan"
        appr = "approved" if (u["is_admin"] or cfg["effective_mode"] == "auto") else "pending"

        cur = db.execute(
            "INSERT INTO projects(user_id,name,description,entry_point,directory,approval_status,"
            "review_notes,original_filename,upload_size,submitted_at,file_ext,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (u["id"], name, desc, entry, str(proj_dir), appr, notes, f.filename, fsize, now_iso(),
             "zip" if fn.endswith(".zip") else "py", now_iso())
        )
        pid = cur.lastrowid
        packages = resolve_packages(proj_dir)
        for pkg in packages:
            db.execute("INSERT INTO project_packages(project_id,package) VALUES(?,?)", (pid, pkg))
        db.commit()

        if appr == "approved" and cfg["auto_install"]:
            manager.auto_install_background(pid)
        else:
            tg_notify(
                f"🟡 <b>NEW BOT APPROVAL NEEDED (#{pid})</b>\n"
                f"👤 User: @{esc(u['username'])}\n"
                f"📦 Bot: <b>{esc(name)}</b>\n"
                f"🔍 Scan: {esc(notes)}\n"
                f"Send /admin in Telegram to approve!"
            )
        return jsonify({"ok": True, "project_id": pid, "detected_packages": packages})
    except Exception as e:
        shutil.rmtree(proj_dir, ignore_errors=True)
        return jsonify({"error": str(e)}), 500


# ─────────────────────────────────────────────────────────────────────────────
# PROJECT MANAGER (Live Console + In-Browser File Editor + Explorer + Env)
# ─────────────────────────────────────────────────────────────────────────────
def own_project(pid):
    u = current_user()
    p = get_db().execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p: abort(404)
    if p["user_id"] != u["id"] and not u["is_admin"]: abort(403)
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

    pkg_rows = "".join(
        f'<tr><td class="mono">{esc(r["package"])}</td>'
        f'<td>{"✅ Installed" if r["installed"] else "⏳ Pending"}</td>'
        f'<td><button class="btn sm danger" onclick="delPkg({r["id"]})">✗</button></td></tr>'
        for r in pkgs
    ) or '<tr><td colspan="3" class="muted">No external packages</td></tr>'

    env_rows = "".join(
        f'<tr><td class="mono">{esc(r["key"])}</td><td class="mono">••••••••</td>'
        f'<td><button class="btn sm danger" onclick="delEnv({r["id"]})">✗</button></td></tr>'
        for r in envs
    ) or '<tr><td colspan="3" class="muted">No environment variables</td></tr>'

    file_rows = "".join(
        f'<tr><td class="mono">{esc(f)}</td>'
        f'<td><button class="btn sm ghost" onclick="editFile(\'{esc(f)}\')">✏️ Edit</button> '
        f'<button class="btn sm danger" onclick="delFile(\'{esc(f)}\')">🗑</button></td></tr>'
        for f in files[:200]
    )

    body = f"""<div class="container">
      <div class="card">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px">
          <div>
            <h2>{esc(p['name'])} <span class="badge {appr}">{appr.upper()}</span> <span class="badge {'running' if alive else 'stopped'}">{'● LIVE' if alive else '● STOPPED'}</span></h2>
            <div class="muted mono" style="margin-top:6px">
              Entry: {esc(p['entry_point'])} • RAM: {st_info['ram_mb']} MB • CPU: {st_info['cpu']}% • Uptime: {st_info['uptime']}
            </div>
          </div>
          <div style="display:flex;gap:6px">
            <button class="btn sm ok" onclick="act('start')" {'' if (not alive and can_run) else 'disabled'}>▶ Start</button>
            <button class="btn sm ghost" onclick="act('stop')" {'' if alive else 'disabled'}>⏹ Stop</button>
            <button class="btn sm ghost" onclick="act('restart')" {'' if can_run else 'disabled'}>🔄 Restart</button>
            <button class="btn sm danger" onclick="delProj()">🗑 Delete</button>
          </div>
        </div>
      </div>

      <div class="tab">
        <button class="on" onclick="tab('console',this)">📺 Live Console</button>
        <button onclick="tab('files',this)">📁 File Manager & Editor</button>
        <button onclick="tab('pkgs',this)">📦 Auto Packages</button>
        <button onclick="tab('env',this)">🔐 Env Vars</button>
      </div>

      <div id="p-console" class="pane on"><div class="card">
        <div style="display:flex;gap:8px;margin-bottom:10px">
          <button class="btn sm ok" onclick="installAll()">📥 Re-Install All Packages</button>
          <button class="btn sm ghost" onclick="clearLogs()">🧹 Clear Logs</button>
        </div>
        <div class="log" id="log">Connecting to live bot output...\n</div>
      </div></div>

      <div id="p-files" class="pane"><div class="card">
        <div style="display:flex;gap:8px;margin-bottom:12px;flex-wrap:wrap">
          <input id="new_fname" placeholder="new_file.py or config.json" style="max-width:260px">
          <button class="btn sm" onclick="createNewFile()">+ New File</button>
          <a href="/api/project/{pid}/download" class="btn sm ghost">⬇ Download Project ZIP</a>
        </div>
        <table><tr><th>File Path</th><th>Actions</th></tr>{file_rows}</table>
        <div id="editor-box" style="display:none;margin-top:16px">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
            <b class="mono" id="ed-title" style="color:var(--cyan)"></b>
            <div style="display:flex;gap:8px">
              <button class="btn sm ok" onclick="saveFile(false)">💾 Save</button>
              <button class="btn sm" onclick="saveFile(true)">💾 Save & Restart Bot</button>
            </div>
          </div>
          <textarea id="ed-content" class="code" rows="18"></textarea>
        </div>
      </div></div>

      <div id="p-pkgs" class="pane"><div class="card">
        <table><tr><th>Package</th><th>Status</th><th></th></tr>{pkg_rows}</table>
        <div style="margin-top:12px;display:flex;gap:8px">
          <input id="newpkg" placeholder="e.g. pytesseract or pillow" style="flex:1">
          <button class="btn sm" onclick="addPkg()">+ Add & Install</button>
        </div>
      </div></div>

      <div id="p-env" class="pane"><div class="card">
        <table><tr><th>Key</th><th>Value</th><th></th></tr>{env_rows}</table>
        <div style="margin-top:12px;display:flex;gap:8px">
          <input id="ek" placeholder="BOT_TOKEN" style="flex:1">
          <input id="ev" placeholder="value" style="flex:2">
          <button class="btn sm" onclick="addEnv()">+ Save Var</button>
        </div>
      </div></div>
    </div>"""

    js = f"""
    let currentEditPath='';
    function tab(id,el){{
      document.querySelectorAll('.pane').forEach(x=>x.classList.remove('on'));
      document.querySelectorAll('.tab button').forEach(x=>x.classList.remove('on'));
      document.getElementById('p-'+id).classList.add('on');el.classList.add('on');
    }}
    async function act(a){{
      try{{await api('POST','/api/project/{pid}/'+a);toast('Done');setTimeout(()=>location.reload(),700);}}
      catch(e){{toast(e.message,'err');}}
    }}
    async function delProj(){{
      if(!confirm('Delete this bot permanently?')) return;
      try{{await api('DELETE','/api/project/{pid}');location.href='/dashboard';}}catch(e){{toast(e.message,'err');}}
    }}
    async function editFile(path){{
      try{{
        const d=await api('GET','/api/project/{pid}/file?path='+encodeURIComponent(path));
        currentEditPath=path;
        document.getElementById('ed-title').textContent='Editing: '+path;
        document.getElementById('ed-content').value=d.content;
        document.getElementById('editor-box').style.display='block';
        document.getElementById('editor-box').scrollIntoView({{behavior:'smooth'}});
      }}catch(e){{toast(e.message,'err');}}
    }}
    async function saveFile(restart){{
      if(!currentEditPath) return;
      try{{
        await api('PUT','/api/project/{pid}/file',{{path:currentEditPath,content:document.getElementById('ed-content').value}});
        toast('File saved!');
        if(restart) await act('restart');
      }}catch(e){{toast(e.message,'err');}}
    }}
    async function createNewFile(){{
      const p=document.getElementById('new_fname').value.trim();
      if(!p) return toast('Enter file name','err');
      try{{await api('PUT','/api/project/{pid}/file',{{path:p,content:'# New file\\n'}});location.reload();}}
      catch(e){{toast(e.message,'err');}}
    }}
    async function delFile(path){{
      if(!confirm('Delete '+path+'?')) return;
      try{{await api('DELETE','/api/project/{pid}/file?path='+encodeURIComponent(path));location.reload();}}
      catch(e){{toast(e.message,'err');}}
    }}
    async function installAll(){{
      try{{await api('POST','/api/project/{pid}/install-all');toast('Installing packages in background...');}}
      catch(e){{toast(e.message,'err');}}
    }}
    async function addPkg(){{
      const p=document.getElementById('newpkg').value.trim(); if(!p) return;
      try{{await api('POST','/api/project/{pid}/package',{{package:p}});toast('Added & installing '+p);setTimeout(()=>location.reload(),1000);}}
      catch(e){{toast(e.message,'err');}}
    }}
    async function delPkg(id){{await api('DELETE','/api/project/{pid}/package/'+id);location.reload();}}
    async function addEnv(){{
      const k=document.getElementById('ek').value.trim(), v=document.getElementById('ev').value;
      try{{await api('POST','/api/project/{pid}/env',{{key:k,value:v}});location.reload();}}catch(e){{toast(e.message,'err');}}
    }}
    async function delEnv(id){{await api('DELETE','/api/project/{pid}/env/'+id);location.reload();}}
    async function clearLogs(){{await api('POST','/api/project/{pid}/logs/clear');document.getElementById('log').textContent='';}}
    const es=new EventSource('/api/project/{pid}/logs/stream');
    es.onmessage=e=>{{
      const b=document.getElementById('log'); b.textContent+=e.data+'\\n'; b.scrollTop=b.scrollHeight;
    }};
    """
    return page(p["name"], body, user=u, extra_js=js)


@app.route("/api/project/<int:pid>/start", methods=["POST"])
@login_required
def api_start(pid):
    require_csrf()
    p = own_project(pid)
    u = current_user()
    if p["approval_status"] != "approved":
        return jsonify({"error": "Bot not approved yet"}), 403
    if not is_user_plan_active(u):
        return jsonify({"error": "Plan expired"}), 403
    db = get_db()
    envs = {r["key"]: r["value"] for r in db.execute("SELECT key,value FROM env_vars WHERE project_id=?", (pid,))}
    try:
        proc = manager.start(pid, p["directory"], p["entry_point"], envs)
        db.execute("UPDATE projects SET status='running', pid=?, started_at=?, last_error=NULL WHERE id=?",
                   (proc.pid, now_iso(), pid))
        db.commit()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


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
    p = own_project(pid)
    manager.stop(pid)
    time.sleep(0.3)
    return api_start(pid)


@app.route("/api/project/<int:pid>", methods=["DELETE"])
@login_required
def api_delete(pid):
    require_csrf()
    p = own_project(pid)
    manager.stop(pid, force=True)
    shutil.rmtree(p["directory"], ignore_errors=True)
    shutil.rmtree(VENVS_DIR / f"proj_{pid}", ignore_errors=True)
    shutil.rmtree(LOGS_DIR / f"proj_{pid}", ignore_errors=True)
    db = get_db()
    db.execute("DELETE FROM projects WHERE id=?", (pid,))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/project/<int:pid>/logs/stream")
@login_required
def api_log_stream(pid):
    own_project(pid)
    def gen():
        last_pos = {"stdout.log": 0, "stderr.log": 0}
        log_dir = LOGS_DIR / f"proj_{pid}"
        while True:
            emitted = False
            for name in ("stdout.log", "stderr.log"):
                f = log_dir / name
                if f.exists():
                    try:
                        size = f.stat().st_size
                        if size > last_pos[name]:
                            with open(f, "r", encoding="utf-8", errors="replace") as fh:
                                fh.seek(last_pos[name])
                                chunk = fh.read(size - last_pos[name])
                                last_pos[name] = size
                                for line in chunk.splitlines():
                                    yield f"data: {line}\n\n"
                                    emitted = True
                    except Exception: pass
            time.sleep(0.5 if not emitted else 0.05)
    return Response(stream_with_context(gen()), mimetype="text/event-stream")


@app.route("/api/project/<int:pid>/logs/clear", methods=["POST"])
@login_required
def api_log_clear(pid):
    require_csrf()
    own_project(pid)
    for name in ("stdout.log", "stderr.log"):
        f = LOGS_DIR / f"proj_{pid}" / name
        if f.exists(): f.write_text("")
    return jsonify({"ok": True})


@app.route("/api/project/<int:pid>/install-all", methods=["POST"])
@login_required
def api_install_all(pid):
    require_csrf()
    own_project(pid)
    db = get_db()
    db.execute("UPDATE project_packages SET installed=0 WHERE project_id=?", (pid,))
    db.commit()
    manager.auto_install_background(pid)
    return jsonify({"ok": True})


@app.route("/api/project/<int:pid>/package", methods=["POST"])
@login_required
def api_add_pkg(pid):
    require_csrf()
    own_project(pid)
    d = request.get_json() or {}
    pkg = (d.get("package") or "").strip()
    if not re.match(r"^[a-zA-Z0-9_.\-=<>!~]+$", pkg):
        return jsonify({"error": "Invalid package name"}), 400
    db = get_db()
    db.execute("INSERT INTO project_packages(project_id,package) VALUES(?,?)", (pid, pkg))
    db.commit()
    manager.auto_install_background(pid)
    return jsonify({"ok": True})


@app.route("/api/project/<int:pid>/package/<int:pkg_id>", methods=["DELETE"])
@login_required
def api_del_pkg(pid, pkg_id):
    require_csrf()
    own_project(pid)
    db = get_db()
    db.execute("DELETE FROM project_packages WHERE id=? AND project_id=?", (pkg_id, pid))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/project/<int:pid>/env", methods=["POST"])
@login_required
def api_add_env(pid):
    require_csrf()
    own_project(pid)
    d = request.get_json() or {}
    k = (d.get("key") or "").strip()
    v = d.get("value") or ""
    if not re.match(r"^[A-Z_][A-Z0-9_]{0,63}$", k):
        return jsonify({"error": "Key must be UPPER_SNAKE_CASE"}), 400
    db = get_db()
    db.execute("INSERT OR REPLACE INTO env_vars(project_id,key,value) VALUES(?,?,?)", (pid, k, v))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/project/<int:pid>/env/<int:eid>", methods=["DELETE"])
@login_required
def api_del_env(pid, eid):
    require_csrf()
    own_project(pid)
    db = get_db()
    db.execute("DELETE FROM env_vars WHERE id=? AND project_id=?", (eid, pid))
    db.commit()
    return jsonify({"ok": True})


def safe_join(base, rel):
    target = (Path(base) / rel).resolve()
    if not str(target).startswith(str(Path(base).resolve())):
        abort(403, "Path traversal blocked")
    return target


@app.route("/api/project/<int:pid>/file")
@login_required
def api_file_get(pid):
    p = own_project(pid)
    f = safe_join(p["directory"], request.args.get("path", ""))
    if not f.is_file(): abort(404)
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


@app.route("/api/project/<int:pid>/file", methods=["DELETE"])
@login_required
def api_file_del(pid):
    require_csrf()
    p = own_project(pid)
    f = safe_join(p["directory"], request.args.get("path", ""))
    if f.is_file(): f.unlink()
    return jsonify({"ok": True})


@app.route("/api/project/<int:pid>/download")
@login_required
def api_download(pid):
    p = own_project(pid)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in Path(p["directory"]).rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts:
                zf.write(f, f.relative_to(p["directory"]))
    buf.seek(0)
    return send_file(buf, mimetype="application/zip", as_attachment=True, download_name=f"{p['name']}.zip")


# ─────────────────────────────────────────────────────────────────────────────
# SUPPORT
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/support")
@login_required
def page_support():
    u = current_user()
    tickets = get_db().execute("SELECT * FROM support_tickets WHERE user_id=? ORDER BY id DESC", (u["id"],)).fetchall()
    rows = "".join(f'<tr><td>#{r["id"]}</td><td>{esc(r["subject"])}</td><td>{r["status"]}</td></tr>' for r in tickets)
    body = f"""<div class="container"><div class="card"><h2>🎫 Support</h2>
      <div style="display:flex;gap:8px;margin-top:10px"><input id="s" placeholder="Describe your issue..."><button class="btn" onclick="newT()">Send</button></div>
    </div><div class="card"><table><tr><th>ID</th><th>Issue</th><th>Status</th></tr>{rows}</table></div></div>"""
    js = """async function newT(){
      const s=document.getElementById('s').value.trim(); if(!s) return;
      await api('POST','/api/support/create',{subject:s}); location.reload();
    }"""
    return page("Support", body, user=u, extra_js=js)


@app.route("/api/support/create", methods=["POST"])
@login_required
def api_ticket_create():
    require_csrf()
    u = current_user()
    s = (request.get_json() or {}).get("subject", "").strip()[:200]
    db = get_db()
    db.execute("INSERT INTO support_tickets(user_id,subject,created_at) VALUES(?,?,?)", (u["id"], s, now_iso()))
    db.commit()
    tg_notify(f"🎫 Support Ticket from @{esc(u['username'])}: {esc(s)}")
    return jsonify({"ok": True})


# ─────────────────────────────────────────────────────────────────────────────
# WEB ADMIN PANEL (Approvals, Plans, Users, Backups, Settings)
# ─────────────────────────────────────────────────────────────────────────────
def admin_layout(title, content, active, user):
    nav_items = [
        ("Overview", "/admin", "📊"),
        ("Bot Approvals", "/admin/approvals", "🛡️"),
        ("Payments & Plans", "/admin/payments", "💳"),
        ("Users & Expiry", "/admin/users", "👥"),
        ("Backups", "/admin/backups", "📦"),
        ("Settings", "/admin/settings", "⚙️"),
    ]
    links = "".join(f'<a href="{h}" class="{"on" if h==active else ""}">{i} {l}</a>' for l, h, i in nav_items)
    top = f"""<div class="nav"><span class="brand">👑 Admin V4</span><div class="spacer"></div>
      <a href="/dashboard">User Dashboard</a><button class="btn ghost sm" onclick="doLogout()">Logout</button></div>"""
    body = f'<div class="admin-wrap"><div class="admin-side">{links}</div><div class="admin-main"><h1 style="margin-bottom:16px">{title}</h1>{content}</div></div>'
    return page(title, body, user=user, nav_override=top)


@app.route("/admin")
@login_required
@admin_required
def page_admin():
    u = current_user()
    db = get_db()
    users_c = db.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
    projs_c = db.execute("SELECT COUNT(*) c FROM projects").fetchone()["c"]
    pend_c = db.execute("SELECT COUNT(*) c FROM projects WHERE approval_status='pending'").fetchone()["c"]
    pay_c = db.execute("SELECT COUNT(*) c FROM payment_requests WHERE status='pending'").fetchone()["c"]
    live_c = sum(1 for pid in list(manager.procs) if manager.is_alive(pid))
    content = f"""
    <div class="grid g4" style="margin-bottom:20px">
      <div class="stat"><div class="v">{users_c}</div><div class="l">Total Users</div></div>
      <div class="stat"><div class="v">{live_c} / {projs_c}</div><div class="l">Live Bots</div></div>
      <div class="stat"><div class="v">{pend_c}</div><div class="l">Pending Bots</div></div>
      <div class="stat"><div class="v">{pay_c}</div><div class="l">Pending Payments</div></div>
    </div>
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <a href="/admin/approvals" class="btn">🛡️ Review Bots ({pend_c})</a>
      <a href="/admin/payments" class="btn gold">💳 Approve Payments ({pay_c})</a>
      <a href="/admin/backups" class="btn ok">📦 Download Full Backup</a>
    </div>"""
    return admin_layout("📊 Admin Overview", content, "/admin", u)


@app.route("/admin/approvals")
@login_required
@admin_required
def page_admin_approvals():
    u = current_user()
    rows = get_db().execute(
        "SELECT p.*, u.username FROM projects p JOIN users u ON u.id=p.user_id ORDER BY p.id DESC LIMIT 100"
    ).fetchall()
    tr = "".join(
        f'<tr><td>#{r["id"]}</td><td>{esc(r["name"])}<br><span class="muted mono">{esc(r["review_notes"] or "")}</span></td>'
        f'<td>@{esc(r["username"])}</td><td><span class="badge {r["approval_status"]}">{r["approval_status"].upper()}</span></td>'
        f'<td><button class="btn sm ok" onclick="appr({r["id"]},\'approve\')">✅</button> '
        f'<button class="btn sm danger" onclick="appr({r["id"]},\'reject\')">❌</button> '
        f'<a class="btn sm ghost" href="/project/{r["id"]}">👁 Files</a></td></tr>'
        for r in rows
    )
    content = f'<div class="card"><table><tr><th>ID</th><th>Bot & Security Scan</th><th>User</th><th>Status</th><th>Actions</th></tr>{tr}</table></div>'
    js = """async function appr(id,act){
      await api('POST','/api/admin/approvals/'+id+'/'+act,{reason:'Rejected by admin'}); location.reload();
    }"""
    return page("Bot Approvals", f'<div class="admin-wrap"><div class="admin-side"><a href="/admin">← Back to Admin</a></div><div class="admin-main"><h1>🛡️ Bot Approvals</h1>{content}</div></div>', user=u, extra_js=js)


@app.route("/api/admin/approvals/<int:pid>/<act>", methods=["POST"])
@login_required
@admin_required
def api_admin_appr_act(pid, act):
    require_csrf()
    db = get_db()
    p = db.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p: return jsonify({"error": "Not found"}), 404
    if act == "approve":
        db.execute("UPDATE projects SET approval_status='approved', reviewed_at=? WHERE id=?", (now_iso(), pid))
        db.commit()
        manager.auto_install_background(pid)
        tg_notify_user(p["user_id"], f"✅ Your bot <b>{p['name']}</b> (#{pid}) is approved & auto-installing packages!")
    else:
        manager.stop(pid, force=True)
        db.execute("UPDATE projects SET approval_status='rejected', status='stopped' WHERE id=?", (pid,))
        db.commit()
        tg_notify_user(p["user_id"], f"❌ Your bot <b>{p['name']}</b> (#{pid}) was rejected.")
    return jsonify({"ok": True})


@app.route("/admin/payments")
@login_required
@admin_required
def page_admin_payments():
    u = current_user()
    rows = get_db().execute(
        "SELECT r.*, u.username FROM payment_requests r JOIN users u ON u.id=r.user_id ORDER BY r.id DESC LIMIT 100"
    ).fetchall()
    tr = "".join(
        f'<tr><td>#{r["id"]}</td><td>@{esc(r["username"])}</td><td>{r["plan_code"].upper()} (₹{r["amount_inr"]})</td>'
        f'<td class="mono">{esc(r["utr_ref"])}</td><td><span class="badge {r["status"]}">{r["status"].upper()}</span></td>'
        f'<td><button class="btn sm ok" onclick="payAct({r["id"]},\'approve\')">✅ Activate</button> '
        f'<button class="btn sm danger" onclick="payAct({r["id"]},\'reject\')">❌</button></td></tr>'
        for r in rows
    )
    content = f'<div class="card"><table><tr><th>ID</th><th>User</th><th>Plan</th><th>UTR</th><th>Status</th><th>Action</th></tr>{tr}</table></div>'
    js = """async function payAct(id,a){await api('POST','/api/admin/payments/'+id+'/'+a);location.reload();}"""
    return page("Payments", f'<div class="admin-wrap"><div class="admin-side"><a href="/admin">← Back to Admin</a></div><div class="admin-main"><h1>💳 Payment Requests</h1>{content}</div></div>', user=u, extra_js=js)


@app.route("/api/admin/payments/<int:rid>/<act>", methods=["POST"])
@login_required
@admin_required
def api_admin_pay_act(rid, act):
    require_csrf()
    db = get_db()
    pay = db.execute("SELECT * FROM payment_requests WHERE id=?", (rid,)).fetchone()
    if not pay: return jsonify({"error": "Not found"}), 404
    if act == "approve" and pay["status"] == "pending":
        exp, pname = activate_user_plan(pay["user_id"], pay["plan_code"], cursor=db)
        db.execute("UPDATE payment_requests SET status='approved' WHERE id=?", (rid,))
        db.commit()
        tg_notify_user(pay["user_id"], f"🎉 <b>{pname}</b> activated! Valid till <code>{exp[:10]}</code>.")
    elif act == "reject":
        db.execute("UPDATE payment_requests SET status='rejected' WHERE id=?", (rid,))
        db.commit()
    return jsonify({"ok": True})


@app.route("/admin/users")
@login_required
@admin_required
def page_admin_users():
    u = current_user()
    users = get_db().execute("SELECT * FROM users ORDER BY id DESC LIMIT 200").fetchall()
    tr = "".join(
        f'<tr><td>{r["id"]}</td><td>@{esc(r["username"])}</td><td>{r["plan"].upper()}</td>'
        f'<td class="mono">{(r["plan_expires_at"] or "—")[:10]}</td>'
        f'<td><button class="btn sm ok" onclick="setPlan({r["id"]},\'1m\')">+1M (₹50)</button> '
        f'<button class="btn sm gold" onclick="setPlan({r["id"]},\'2m\')">+2M (₹99)</button> '
        f'<button class="btn sm" onclick="setPlan({r["id"]},\'3m\')">+3M (₹139)</button></td></tr>'
        for r in users
    )
    content = f'<div class="card"><table><tr><th>ID</th><th>User</th><th>Plan</th><th>Expires</th><th>Quick Activate</th></tr>{tr}</table></div>'
    js = """async function setPlan(uid,code){await api('POST','/api/admin/user/'+uid+'/plan',{plan_code:code});toast('Plan activated!');setTimeout(()=>location.reload(),600);}"""
    return page("Users & Plans", f'<div class="admin-wrap"><div class="admin-side"><a href="/admin">← Back to Admin</a></div><div class="admin-main"><h1>👥 Users & Plans</h1>{content}</div></div>', user=u, extra_js=js)


@app.route("/api/admin/user/<int:uid>/plan", methods=["POST"])
@login_required
@admin_required
def api_admin_user_plan(uid):
    require_csrf()
    code = (request.get_json() or {}).get("plan_code", "1m")
    exp, pname = activate_user_plan(uid, code)
    tg_notify_user(uid, f"🎉 Admin activated <b>{pname}</b>! Valid till <code>{exp[:10]}</code>.")
    return jsonify({"ok": True})


@app.route("/admin/backups")
@login_required
@admin_required
def page_admin_backups():
    u = current_user()
    files = sorted(BACKUPS_DIR.glob("full_backup_*.zip"), key=lambda x: x.stat().st_mtime, reverse=True)
    tr = "".join(
        f'<tr><td class="mono">{f.name}</td><td>{f.stat().st_size/1024:.1f} KB</td>'
        f'<td><a class="btn sm ghost" href="/api/admin/backup/download/{f.name}">⬇ Download</a></td></tr>'
        for f in files
    ) or '<tr><td colspan="3" class="muted">No backups yet</td></tr>'
    content = f"""<div class="card">
      <button class="btn ok" onclick="makeBk()" style="margin-bottom:14px">📦 Create & Send Full Backup to Telegram Now</button>
      <table><tr><th>Backup ZIP (DB + All Customer Bots)</th><th>Size</th><th>Download</th></tr>{tr}</table>
    </div>"""
    js = """async function makeBk(){await api('POST','/api/admin/backup/now');toast('Backup created & sent to Telegram!');setTimeout(()=>location.reload(),1000);}"""
    return page("Backups", f'<div class="admin-wrap"><div class="admin-side"><a href="/admin">← Back to Admin</a></div><div class="admin-main"><h1>📦 Full System Backups</h1>{content}</div></div>', user=u, extra_js=js)


@app.route("/api/admin/backup/now", methods=["POST"])
@login_required
@admin_required
def api_admin_backup_now():
    require_csrf()
    zpath = create_full_backup_zip()
    tg_notify_document(zpath, f"📦 Manual Full Backup ({now_iso()})")
    return jsonify({"ok": True})


@app.route("/api/admin/backup/download/<fname>")
@login_required
@admin_required
def api_admin_backup_dl(fname):
    f = safe_join(BACKUPS_DIR, fname)
    if not f.is_file(): abort(404)
    return send_file(f, as_attachment=True)


@app.route("/admin/settings")
@login_required
@admin_required
def page_admin_settings():
    u = current_user()
    s = {r["key"]: r["value"] for r in get_db().execute("SELECT key,value FROM settings")}
    content = f"""<div class="card">
      <div><label class="muted">UPI ID for Payments</label><input id="upi" value="{esc(s.get('upi_id',''))}"></div>
      <div style="margin-top:12px"><label class="muted">Auto-Approval (1 = Auto, 0 = Manual)</label><input id="aa" value="{esc(s.get('auto_approval_enabled','0'))}"></div>
      <div style="margin-top:12px"><label class="muted">Upload System Enabled (1 = ON, 0 = OFF)</label><input id="up" value="{esc(s.get('upload_system_enabled','1'))}"></div>
      <button class="btn" style="margin-top:16px" onclick="saveS()">💾 Save Settings</button>
    </div>"""
    js = """async function saveS(){
      await api('POST','/api/admin/settings',{upi_id:document.getElementById('upi').value,auto_approval_enabled:document.getElementById('aa').value,upload_system_enabled:document.getElementById('up').value});
      toast('Saved!');
    }"""
    return page("Settings", f'<div class="admin-wrap"><div class="admin-side"><a href="/admin">← Back to Admin</a></div><div class="admin-main"><h1>⚙️ System Settings</h1>{content}</div></div>', user=u, extra_js=js)


@app.route("/api/admin/settings", methods=["POST"])
@login_required
@admin_required
def api_admin_settings():
    require_csrf()
    d = request.get_json() or {}
    db = get_db()
    for k, v in d.items():
        db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (k, str(v)))
    db.commit()
    return jsonify({"ok": True})


# ─────────────────────────────────────────────────────────────────────────────
# BACKGROUND WORKERS: DAILY FULL BACKUP + PLAN EXPIRY ENFORCER
# ─────────────────────────────────────────────────────────────────────────────
def background_maintenance_loop():
    last_backup_day = ""
    while True:
        try:
            # 1. Enforce expired plans every 60 seconds
            with db_ctx() as c:
                users = c.execute("SELECT * FROM users WHERE is_admin=0 AND plan_expires_at IS NOT NULL").fetchall()
                for u in users:
                    if not is_user_plan_active(u):
                        running = c.execute("SELECT id, name FROM projects WHERE user_id=? AND status='running'", (u["id"],)).fetchall()
                        for p in running:
                            manager.stop(p["id"], force=True)
                            c.execute("UPDATE projects SET status='stopped', pid=NULL, last_error='Plan expired' WHERE id=?", (p["id"],))
                        if running:
                            tg_notify_user(u["id"], "⚠️ Your hosting plan expired and your bots have been stopped. Renew on the website to restart them.")

            # 2. Daily Full ZIP Backup (DB + All Customer Projects) sent to Owner Telegram
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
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
    print("  ⚡ PK PYTHON CLOUD HOST V4 — COMMERCIAL EDITION")
    print(f"  Owner: @{OWNER_USER} | URL: http://127.0.0.1:{PORT}")
    print("=" * 60)


if __name__ == "__main__":
    bootstrap()
    signal.signal(signal.SIGINT, lambda *_: (manager.shutdown_all(), sys.exit(0)))
    signal.signal(signal.SIGTERM, lambda *_: (manager.shutdown_all(), sys.exit(0)))
    app.run(host=HOST, port=PORT, debug=False, threaded=True)
