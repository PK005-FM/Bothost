#!/usr/bin/env python3
"""
⚡ PK PYTHON HOSTING 24/7 — V9 RAILWAY + MONGODB FULL EDITION
Owner: @PKFM005
"""

import os, sys, re, ast, io, time, uuid, signal, shutil, sqlite3, subprocess
import threading, zipfile, asyncio, secrets, traceback
from pathlib import Path
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from urllib.parse import quote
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
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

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
    from pymongo import MongoClient
    MONGO_AVAILABLE = True
except ImportError:
    MONGO_AVAILABLE = False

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
MONGO_URI      = os.environ.get("MONGO_URI", "").strip()
MONGO_DB_NAME  = os.environ.get("MONGO_DB_NAME", "pk_cloud_host_v9").strip() or "pk_cloud_host_v9"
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
}

IMPORT_TO_PIP = {
    "telebot":"pyTelegramBotAPI","telegram":"python-telegram-bot","pyrogram":"Pyrogram",
    "tgcrypto":"TgCrypto","PIL":"Pillow","cv2":"opencv-python-headless",
    "pytesseract":"pytesseract","requests":"requests","aiohttp":"aiohttp",
    "pymongo":"pymongo","flask":"Flask","psutil":"psutil","qrcode":"qrcode",
}

DANGEROUS_PATTERNS = [
    r"rm\s+-rf\s+/", r"pch_data", r"pch\.db", r"secret\.key",
    r"os\.environ\s*\[\s*['\"](BOT_TOKEN|OWNER_ID|SECRET_KEY)['\"]\s*\]",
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

def esc(s):
    if s is None:
        return ""
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;"))

def kbtn(text: str, style: str = "primary"):
    if not TG_AVAILABLE:
        return None
    try:
        return KeyboardButton(text, api_kwargs={"style": style})
    except TypeError:
        return KeyboardButton(text)

def ibtn(text: str, callback_data: str = None, url: str = None, style: str = "primary"):
    if not TG_AVAILABLE:
        return None
    kw = {}
    if callback_data is not None:
        kw["callback_data"] = callback_data
    if url is not None:
        kw["url"] = url
    try:
        return InlineKeyboardButton(text, api_kwargs={"style": style}, **kw)
    except TypeError:
        return InlineKeyboardButton(text, **kw)

# ─────────────────────────────────────────────────────────────────────────────
# SQLITE DB + DEDICATED MONGODB ATLAS PERSISTENCE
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
  ocr_text TEXT,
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

def migrate_db():
    with db_ctx() as c:
        c.executescript(SCHEMA_BASE)
        for code, name, days, price, max_p, ar in DEFAULT_PLANS:
            c.execute(
                "INSERT OR IGNORE INTO plans(code,name,days,price_inr,max_projects,auto_restart) VALUES(?,?,?,?,?,?)",
                (code, name, days, price, max_p, ar),
            )
        for k, v in DEFAULT_SETTINGS.items():
            c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))

_mongo_db = None

def init_mongo():
    global _mongo_db
    if not (MONGO_AVAILABLE and MONGO_URI):
        return False
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        _mongo_db = client[MONGO_DB_NAME]
        _mongo_db["pch_users"].create_index("telegram_id", unique=True, sparse=True)
        _mongo_db["pch_plans"].create_index("code", unique=True)
        print(f"[mongo] Connected to DB '{MONGO_DB_NAME}'", flush=True)
        return True
    except Exception as e:
        print(f"[mongo] Fallback to SQLite: {e}", flush=True)
        _mongo_db = None
        return False

def sync_user_to_mongo(user_id: int):
    if _mongo_db is None:
        return
    try:
        with db_ctx() as c:
            u = c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not u or not u["telegram_id"]:
            return
        _mongo_db["pch_users"].update_one(
            {"telegram_id": str(u["telegram_id"])},
            {"$set": {
                "telegram_id": str(u["telegram_id"]),
                "username": u["username"],
                "is_admin": int(u["is_admin"] or 0),
                "suspended": int(u["suspended"] or 0),
                "plan": u["plan"] or "none",
                "plan_expires_at": u["plan_expires_at"],
                "trial_used": int(u["trial_used"] or 0),
                "is_gifted": int(u["is_gifted"] or 0),
                "lang": u["lang"] or "en",
                "max_projects": int(u["max_projects"] or 0),
                "updated_at": now_iso(),
            }},
            upsert=True,
        )
    except Exception as e:
        print(f"[mongo_sync_user] {e}", flush=True)

def sync_plans_and_settings_to_mongo():
    if _mongo_db is None:
        return
    try:
        with db_ctx() as c:
            plans = c.execute("SELECT * FROM plans").fetchall()
            settings = c.execute("SELECT * FROM settings").fetchall()
        for p in plans:
            _mongo_db["pch_plans"].update_one({"code": p["code"]}, {"$set": dict(p)}, upsert=True)
        for s in settings:
            _mongo_db["pch_settings"].update_one({"key": s["key"]}, {"$set": {"key": s["key"], "value": s["value"]}}, upsert=True)
    except Exception as e:
        print(f"[mongo_sync_meta] {e}", flush=True)

def restore_from_mongo_if_needed():
    if _mongo_db is None:
        return
    try:
        with db_ctx() as c:
            for p in _mongo_db["pch_plans"].find({}):
                if p.get("code"):
                    c.execute(
                        "INSERT OR REPLACE INTO plans(code,name,days,price_inr,max_projects,auto_restart,active) VALUES(?,?,?,?,?,?,?)",
                        (p["code"], p.get("name", p["code"]), int(p.get("days", 30)),
                         int(p.get("price_inr", 50)), int(p.get("max_projects", 2)),
                         int(p.get("auto_restart", 1)), int(p.get("active", 1))),
                    )
            for s in _mongo_db["pch_settings"].find({}):
                if s.get("key") and s.get("key") != "upi_id":
                    c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (s["key"], str(s.get("value", ""))))
            for doc in _mongo_db["pch_users"].find({}):
                tid = str(doc.get("telegram_id") or "")
                if not tid:
                    continue
                existing = c.execute("SELECT id FROM users WHERE telegram_id=?", (tid,)).fetchone()
                if existing:
                    c.execute(
                        "UPDATE users SET plan=?, plan_expires_at=?, max_projects=?, trial_used=?, is_gifted=?, is_admin=?, suspended=?, lang=? WHERE id=?",
                        (doc.get("plan", "none"), doc.get("plan_expires_at"), int(doc.get("max_projects", 0)),
                         int(doc.get("trial_used", 0)), int(doc.get("is_gifted", 0)),
                         int(doc.get("is_admin", 0)), int(doc.get("suspended", 0)),
                         doc.get("lang", "en"), existing["id"]),
                    )
                else:
                    uname = doc.get("username") or f"user_{tid}"
                    if c.execute("SELECT 1 FROM users WHERE LOWER(username)=LOWER(?)", (uname,)).fetchone():
                        uname = f"{uname}_{tid[-4:]}"
                    c.execute(
                        "INSERT INTO users(username,password_hash,telegram_id,is_admin,suspended,plan,plan_expires_at,trial_used,is_gifted,lang,max_projects,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (uname, generate_password_hash(secrets.token_hex(12)), tid,
                         int(doc.get("is_admin", 0)), int(doc.get("suspended", 0)),
                         doc.get("plan", "none"), doc.get("plan_expires_at"),
                         int(doc.get("trial_used", 0)), int(doc.get("is_gifted", 0)),
                         doc.get("lang", "en"), int(doc.get("max_projects", 0)), now_iso()),
                    )
    except Exception as e:
        print(f"[mongo_restore] {e}", flush=True)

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
        cand, idx = base_u, 1
        while c.execute("SELECT 1 FROM users WHERE LOWER(username)=LOWER(?)", (cand,)).fetchone():
            cand = f"{base_u}_{idx}"; idx += 1
        exp = (now_dt() + timedelta(days=365)).isoformat(timespec="seconds") if is_owner else None
        c.execute(
            "INSERT INTO users(username,password_hash,telegram_id,is_admin,plan,plan_expires_at,max_projects,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (cand, generate_password_hash(secrets.token_hex(12)), tid,
             1 if is_owner else 0, "3m" if is_owner else "none", exp, 50 if is_owner else 0, now_iso()),
        )
        new_row = c.execute("SELECT * FROM users WHERE telegram_id=?", (tid,)).fetchone()
    if new_row:
        sync_user_to_mongo(new_row["id"])
    return new_row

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

def get_plans_dict():
    with db_ctx() as c:
        rows = c.execute("SELECT * FROM plans WHERE active=1 ORDER BY price_inr ASC").fetchall()
    return {
        r["code"]: {"code": r["code"], "name": r["name"], "days": int(r["days"]),
                    "price": int(r["price_inr"]), "slots": int(r["max_projects"])}
        for r in rows
    }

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
        return max(0, int((dt - now_dt()).total_seconds() // 86400))
    except Exception:
        return 0

def can_renew_plan(user_row) -> tuple:
    if user_row["is_admin"] or not is_user_plan_active(user_row):
        return True, "OK"
    d_left = plan_days_left(user_row)
    return (True, "LAST_DAYS") if d_left <= 5 else (False, f"LOCKED ({d_left} days left)")

def activate_user_plan(user_id, plan_code, gifted=False, cursor=None):
    def _run(c):
        plan = c.execute("SELECT * FROM plans WHERE code=?", (plan_code,)).fetchone()
        if not plan:
            raise ValueError("Invalid plan")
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
            (plan["code"], new_exp, plan["max_projects"], 1 if gifted else 0, user_id),
        )
        c.execute("UPDATE projects SET auto_restart=? WHERE user_id=?", (plan["auto_restart"], user_id))
        return new_exp, plan["name"], plan["days"]
    if cursor is not None:
        return _run(cursor)
    with db_ctx() as c:
        res = _run(c)
    sync_user_to_mongo(user_id)
    return res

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
        c.execute("UPDATE users SET plan='trial', plan_expires_at=?, max_projects=1, trial_used=1 WHERE id=?", (exp, user_id))
    sync_user_to_mongo(user_id)
    return exp

# ─────────────────────────────────────────────────────────────────────────────
# QR + OCR + PROCESS MANAGER + BACKUP
# ─────────────────────────────────────────────────────────────────────────────
def run_ocr_on_bytes(img_bytes: bytes) -> str:
    if not OCR_AVAILABLE:
        return ""
    try:
        return (pytesseract.image_to_string(Image.open(io.BytesIO(img_bytes))) or "").strip()
    except Exception:
        return ""

def generate_upi_qr_bytes(upi_id: str, amount_inr: int, note: str, payee_name: str = "PK Python Hosting") -> io.BytesIO:
    uri = f"upi://pay?pa={quote(upi_id.strip())}&pn={quote(payee_name)}&am={int(amount_inr)}&cu=INR&tn={quote(note[:40])}"
    buf = io.BytesIO()
    if QR_AVAILABLE:
        qr = qrcode.QRCode(box_size=10, border=3)
        qr.add_data(uri)
        qr.make(fit=True)
        qr.make_image(fill_color="#05050B", back_color="#FFFFFF").save(buf, format="PNG")
    buf.seek(0)
    return buf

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
        if not (venv / "bin/python").exists():
            subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, capture_output=True, timeout=VENV_TIMEOUT)
        return venv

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
                    cpu = ps.cpu_percent(0.05)
                    ram_mb = ps.memory_info().rss / (1024 * 1024)
                    secs = int(time.time() - ps.create_time())
                    h, rem = divmod(secs, 3600)
                    m, s = divmod(rem, 60)
                    uptime = f"{h}h {m}m {s}s"
                except Exception:
                    pass
            return {"alive": True, "pid": p.pid, "cpu": round(cpu, 1), "ram_mb": round(ram_mb, 1), "uptime": uptime}

    def start(self, project_id, cwd, entry_point, env_vars):
        with self.lock:
            p = self.procs.get(project_id)
            if p and p.poll() is None:
                raise RuntimeError("Already running")
            entry = Path(cwd) / entry_point
            if not entry.exists():
                raise RuntimeError("Entry point missing")
            py = self.venv_python(project_id) or sys.executable
            env = {**os.environ, **env_vars, "PYTHONUNBUFFERED": "1"}
            for k in ("BOT_TOKEN", "OWNER_ID", "SECRET_KEY"):
                env.pop(k, None)
            log_dir = LOGS_DIR / f"proj_{project_id}"
            log_dir.mkdir(exist_ok=True)
            out = open(log_dir / "stdout.log", "a", encoding="utf-8", errors="replace")
            err = open(log_dir / "stderr.log", "a", encoding="utf-8", errors="replace")
            kwargs = dict(cwd=str(cwd), env=env, stdout=out, stderr=err, stdin=subprocess.DEVNULL)
            if sys.platform != "win32":
                kwargs["start_new_session"] = True
            proc = subprocess.Popen([str(py), "-u", str(entry)], **kwargs)
            self.procs[project_id] = proc
            return proc

    def stop(self, project_id, force=False):
        with self.lock:
            proc = self.procs.pop(project_id, None)
            if not proc or proc.poll() is not None:
                return False
            try:
                if sys.platform != "win32":
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL if force else signal.SIGTERM)
                else:
                    proc.kill() if force else proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                pass
            return True

    def is_alive(self, project_id):
        with self.lock:
            p = self.procs.get(project_id)
            return p is not None and p.poll() is None

    def shutdown_all(self):
        for pid in list(self.procs.keys()):
            self.stop(pid, force=True)

manager = ProcessManager()

def create_full_backup_zip() -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    zip_path = BACKUPS_DIR / f"full_backup_{ts}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        if DB_PATH.exists():
            zf.write(DB_PATH, "pch.db")
        for f in PROJECTS_DIR.rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts:
                zf.write(f, Path("projects") / f.relative_to(PROJECTS_DIR))
    return zip_path

# ─────────────────────────────────────────────────────────────────────────────
# TELEGRAM BOT
# ─────────────────────────────────────────────────────────────────────────────
tg_app = None
_tg_loop = None
_USER_STATE = {}
_ORDERS = {}

def _is_tg_admin(tid: str) -> bool:
    if OWNER_ID != "" and str(tid) == OWNER_ID:
        return True
    with db_ctx() as c:
        r = c.execute("SELECT is_admin FROM users WHERE telegram_id=?", (str(tid),)).fetchone()
        return bool(r and r["is_admin"])

def _main_menu_kb():
    if not TG_AVAILABLE:
        return None
    return ReplyKeyboardMarkup(
        [
            [kbtn("📤 UPLOAD", "primary"), kbtn("📁 MY FILES", "primary")],
            [kbtn("💰 SUBSCRIPTION", "success"), kbtn("🚚 HISTORY", "primary")],
            [kbtn("🌟 ACTIVE PLANS", "success"), kbtn("📢 UPDATES", "primary")],
            [kbtn("📦 LOGS", "primary"), kbtn("🎁 FREE TRIAL", "success")],
            [kbtn("📞 OWNER", "primary")],
        ],
        resize_keyboard=True,
    )

def _welcome_text(u, first_name: str, active_bots: int) -> str:
    active = is_user_plan_active(u)
    exp_date = (u["plan_expires_at"] or "—")[:10]
    plan_lbl = f"✅ {(u['plan'] or 'PREMIUM').upper()} (EXPIRES: {exp_date})" if active else "❌ NO ACTIVE PLAN"
    uname = f"@{u['username']}" if u["username"] else "NO USERNAME"
    return (
        "<blockquote>⚡ <b>WELCOME</b> ⚡\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"👑 <b>HEY {esc((first_name or u['username'] or 'PK').upper())}</b>\n"
        "🚀 YOUR PRIVATE BOT SERVER IS READY 24/7.\n\n"
        f"🆔 <b>ID:</b> <code>{u['telegram_id'] or u['id']}</code>\n"
        f"👤 <b>USERNAME:</b> {esc(uname)}\n"
        f"🤖 <b>BOTS:</b> <b>{active_bots}/{u['max_projects'] if active else 0}</b>\n"
        f"📈 <b>LIMIT:</b> PY {MAX_PY_MB}MB · ZIP {MAX_ZIP_MB}MB\n"
        f"💎 <b>PLAN:</b> {plan_lbl}\n\n"
        "CHOOSE AN OPTION:</blockquote>"
    )

def start_telegram_bot():
    if not TG_AVAILABLE or not BOT_TOKEN:
        print("[telegram] disabled (no BOT_TOKEN)", flush=True)
        return
    global tg_app, _tg_loop

    async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tg_u = update.effective_user
        tid = str(tg_u.id) if tg_u else "0"
        print(f"[tg] /start from {tid}", flush=True)
        _USER_STATE.pop(tid, None)
        u = get_or_create_tg_user(tg_u)
        with db_ctx() as c:
            cnt = c.execute("SELECT COUNT(*) c FROM projects WHERE user_id=?", (u["id"],)).fetchone()["c"]
        txt = _welcome_text(u, tg_u.first_name if tg_u else "PK", cnt)
        target = update.message or (update.callback_query.message if update.callback_query else None)
        if target:
            await target.reply_text(txt, parse_mode="HTML", reply_markup=_main_menu_kb())

    async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        if not _is_tg_admin(tid):
            await update.message.reply_text("⛔ Admin only.")
            return
        plans = get_plans_dict()
        lines = ["👑 <b>ADMIN PANEL</b>\n"]
        for c_code, pl in plans.items():
            lines.append(f"• <code>{c_code}</code>: ₹{pl['price']} ({pl['days']}d, {pl['slots']} bots)")
        lines.append("\nEdit price: <code>/setprice 1m 50 30 2</code>\nGift: <code>/gift 123456 1m</code>")
        await update.message.reply_text("\n".join(lines), parse_mode="HTML")

    async def cmd_setprice(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not _is_tg_admin(str(update.effective_user.id)):
            return
        if len(ctx.args) != 4:
            await update.message.reply_text("Usage: /setprice 1m 50 30 2")
            return
        code, price, days, slots = ctx.args[0].lower(), int(ctx.args[1]), int(ctx.args[2]), int(ctx.args[3])
        with db_ctx() as c:
            c.execute("UPDATE plans SET price_inr=?, days=?, max_projects=? WHERE code=?", (price, days, slots, code))
        sync_plans_and_settings_to_mongo()
        await update.message.reply_text(f"✅ Updated {code.upper()} -> ₹{price}")

    async def cmd_gift(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not _is_tg_admin(str(update.effective_user.id)):
            return
        if len(ctx.args) != 2:
            await update.message.reply_text("Usage: /gift <tg_id> <1m|2m|3m|revoke>")
            return
        target_tid, code = ctx.args[0], ctx.args[1].lower()
        with db_ctx() as c:
            u = c.execute("SELECT id FROM users WHERE telegram_id=?", (target_tid,)).fetchone()
            if not u:
                await update.message.reply_text("User not found")
                return
            if code == "revoke":
                c.execute("UPDATE users SET plan='none', plan_expires_at=NULL, max_projects=0 WHERE id=?", (u["id"],))
                sync_user_to_mongo(u["id"])
                await update.message.reply_text("🚫 Revoked")
                return
            exp, pname, _ = activate_user_plan(u["id"], code, gifted=True, cursor=c)
        sync_user_to_mongo(u["id"])
        await update.message.reply_text(f"🎁 Gifted {pname} till {exp[:10]}")

    async def handle_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        tid = str(update.effective_user.id)
        u = get_or_create_tg_user(update.effective_user)
        txt = (update.message.text or "").strip().upper()

        if "SUBSCRIPTION" in txt:
            plans = get_plans_dict()
            rows = [[ibtn(f"{pl['name']} • ₹{pl['price']}", callback_data=f"buy_{code}", style="success")] for code, pl in plans.items()]
            await update.message.reply_text("💎 <b>SELECT A PLAN:</b>", parse_mode="HTML", reply_markup=InlineKeyboardMarkup(rows))
        elif "FREE TRIAL" in txt:
            try:
                exp = activate_free_trial(u["id"], hours=3)
                await update.message.reply_text(f"🎁 3-Hour Trial Active till <code>{exp[:19]}</code>", parse_mode="HTML")
            except ValueError as e:
                await update.message.reply_text(f"⚠️ {e}")
        elif "ACTIVE PLANS" in txt:
            await update.message.reply_text(f"Plan: <b>{u['plan'].upper()}</b> | Exp: <code>{(u['plan_expires_at'] or '—')[:10]}</code>", parse_mode="HTML")
        elif "OWNER" in txt:
            await update.message.reply_text("📞 Owner:", reply_markup=InlineKeyboardMarkup([[ibtn("Contact", url=f"https://t.me/{OWNER_USER}")]]))
        elif "UPDATES" in txt:
            await update.message.reply_text("📢 Updates:", reply_markup=InlineKeyboardMarkup([[ibtn("Channel", url=UPDATES_URL)]]))

    async def on_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        q = update.callback_query
        await q.answer()
        if q.data.startswith("buy_"):
            code = q.data.split("_", 1)[1]
            pl = get_plans_dict().get(code)
            if not pl:
                return
            upi = get_setting("upi_id", UPI_ID)
            buf = generate_upi_qr_bytes(upi, pl["price"], f"PK_{code}_{q.from_user.id}")
            await q.message.reply_photo(photo=buf, caption=f"💳 Pay ₹{pl['price']} to <code>{esc(upi)}</code>", parse_mode="HTML")

    async def _run():
        global tg_app
        tg_app = ApplicationBuilder().token(BOT_TOKEN).build()
        tg_app.add_handler(CommandHandler("start", cmd_start))
        tg_app.add_handler(CommandHandler("admin", cmd_admin))
        tg_app.add_handler(CommandHandler("setprice", cmd_setprice))
        tg_app.add_handler(CommandHandler("gift", cmd_gift))
        tg_app.add_handler(CallbackQueryHandler(on_cb))
        tg_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
        await tg_app.initialize()
        try:
            await tg_app.bot.delete_webhook(drop_pending_updates=False)
        except Exception:
            pass
        await tg_app.start()
        await tg_app.updater.start_polling(drop_pending_updates=False)
        print("[telegram] V9 polling started", flush=True)
        await asyncio.Event().wait()

    def thread_main():
        global _tg_loop
        _tg_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_tg_loop)
        _tg_loop.run_until_complete(_run())

    threading.Thread(target=thread_main, daemon=True).start()

# ─────────────────────────────────────────────────────────────────────────────
# FLASK WEB SERVER
# ─────────────────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = SECRET_KEY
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

@app.before_request
def _before():
    csrf()

@app.route("/")
def index():
    live_n = sum(1 for pid in list(manager.procs) if manager.is_alive(pid))
    return f"<html><body style='background:#05050B;color:#fff;font-family:sans-serif;text-align:center;padding:60px'><h1>⚡ PK Python Hosting V9</h1><p>Live Bots: {live_n}</p></body></html>"

@app.route("/health")
def health():
    return jsonify({"ok": True, "version": "9.0", "mongo": _mongo_db is not None})

def bootstrap():
    migrate_db()
    if init_mongo():
        restore_from_mongo_if_needed()
    ensure_owner_is_admin()
    start_telegram_bot()

if __name__ == "__main__":
    bootstrap()
    signal.signal(signal.SIGINT, lambda *_: (manager.shutdown_all(), sys.exit(0)))
    signal.signal(signal.SIGTERM, lambda *_: (manager.shutdown_all(), sys.exit(0)))
    app.run(host=HOST, port=PORT, debug=False, threaded=True)
