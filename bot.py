#!/usr/bin/env python3
"""
⚡ PYTHON CLOUD HOST V3 — Premium Flask + Telegram bot hosting platform.
Owner: @PKFM005

V3: File Upload Approval System + Admin Control Panel.

⚠ TERMUX REALITY:
  • Docker is NOT available on stock Termux.
  • Per-project isolation = Python venvs + process groups + directory sandbox.
    This is PERSONAL-HOST-GRADE, not multi-tenant secure. Do NOT host strangers' code.
  • Uploaded Python files are executable. Admin approval is a REVIEW WORKFLOW,
    not a security sandbox. For real isolation, deploy on Linux with Docker.

Run:
    pip install flask python-telegram-bot psutil
    BOT_TOKEN=... OWNER_ID=... OWNER_USERNAME=tusar python app.py
"""

import os, sys, re, ast, io, json, time, uuid, signal, shutil, sqlite3, subprocess
import threading, zipfile, asyncio, logging, secrets, hashlib, traceback
from pathlib import Path
from datetime import datetime, timedelta, timezone
from functools import wraps
from contextlib import contextmanager

from flask import (Flask, request, session, g, redirect, url_for, jsonify,
                   render_template_string, send_file, abort, Response, stream_with_context)
from werkzeug.security import generate_password_hash, check_password_hash

# ── Optional: Telegram ────────────────────────────────────────────────────────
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

HOST          = os.environ.get("PCH_HOST", "0.0.0.0")
PORT          = int(os.environ.get("PCH_PORT", "5000"))
OWNER_USER    = os.environ.get("OWNER_USERNAME", "FLASH_OWERR")
BOT_TOKEN     = os.environ.get("BOT_TOKEN", "")
OWNER_ID      = os.environ.get("OWNER_ID", "")
MAX_UPLOAD_MB = 50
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

def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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
  max_projects INTEGER DEFAULT 10,
  created_at TEXT NOT NULL,
  last_login TEXT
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
  auto_restart INTEGER DEFAULT 0,
  last_error TEXT,
  started_at TEXT,
  created_at TEXT NOT NULL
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
CREATE TABLE IF NOT EXISTS upload_limits(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  upload_count INTEGER DEFAULT 0,
  window_start TEXT,
  UNIQUE(user_id)
);
CREATE INDEX IF NOT EXISTS idx_projects_user ON projects(user_id);
CREATE INDEX IF NOT EXISTS idx_logs_proj ON deployment_logs(project_id);
CREATE INDEX IF NOT EXISTS idx_envs_proj ON env_vars(project_id);
CREATE INDEX IF NOT EXISTS idx_appr_proj ON approval_history(project_id);
"""

V3_PROJECT_COLUMNS = [
    ("approval_status",   "TEXT DEFAULT 'pending'"),
    ("reviewed_by",       "INTEGER"),
    ("reviewed_at",       "TEXT"),
    ("review_notes",      "TEXT"),
    ("rejection_reason",  "TEXT"),
    ("original_filename", "TEXT"),
    ("upload_size",       "INTEGER DEFAULT 0"),
    ("submitted_at",      "TEXT"),
    ("file_ext",          "TEXT"),
]

DEFAULT_SETTINGS = {
    "site_name": "Python Cloud Host",
    "tagline": "Upload your bot. Deploy in seconds. Stay online.",
    "owner": "@tusar",
    "announcement": "",
    "maintenance": "0",
    "file_forwarding": "0",
    "upload_system_enabled":        "1",
    "new_user_upload_enabled":      "1",
    "existing_user_upload_enabled": "1",
    "approval_required":            "1",
    "auto_approval_enabled":        "0",
    "manual_approval_enabled":      "1",
    "python_upload_enabled":        "1",
    "zip_upload_enabled":           "1",
    "max_upload_mb":                "50",
    "max_projects_per_user":        "10",
    "pending_submission_limit":     "3",
    "require_approval_for_deploy":  "1",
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
    """Idempotent migration — safe to run every boot."""
    conn = db_conn()
    try:
        cur = conn.cursor()
        cur.executescript(SCHEMA_BASE)
        added = []
        for col, decl in V3_PROJECT_COLUMNS:
            if not _column_exists(cur, "projects", col):
                cur.execute(f"ALTER TABLE projects ADD COLUMN {col} {decl}")
                added.append(col)
        cur.execute("UPDATE projects SET approval_status='approved' WHERE approval_status IS NULL")
        for k, v in DEFAULT_SETTINGS.items():
            cur.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
        conn.commit()
        if added:
            print(f"[migrate] added columns: {', '.join(added)}")
        print(f"[migrate] schema ok")
    finally:
        conn.close()


def ensure_owner_is_admin():
    """
    Guarantee that OWNER_USERNAME always has admin rights.
    Called on every boot. If the user exists but is_admin=0, promote them.
    """
    try:
        with db_ctx() as c:
            row = c.execute(
                "SELECT id, is_admin FROM users WHERE LOWER(username)=LOWER(?)",
                (OWNER_USER,)).fetchone()
            if row is None:
                print(f"[bootstrap] owner {OWNER_USER!r} not registered yet — will be auto-promoted on first registration")
                return
            if not row["is_admin"]:
                c.execute("UPDATE users SET is_admin=1 WHERE id=?", (row["id"],))
                print(f"[bootstrap] ✅ promoted {OWNER_USER!r} (id={row['id']}) to admin")
            else:
                print(f"[bootstrap] ✅ {OWNER_USER!r} is already admin")
    except Exception as e:
        print(f"[bootstrap] ensure_owner_is_admin failed: {e}")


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


def setting_bool(key, default=False):
    v = get_setting(key)
    return str(v) in ("1", "true", "True", "on", "yes")


def upload_config():
    cfg = {
        "upload_enabled":          setting_bool("upload_system_enabled"),
        "new_user_upload":         setting_bool("new_user_upload_enabled"),
        "existing_user_upload":    setting_bool("existing_user_upload_enabled"),
        "approval_required":       setting_bool("approval_required"),
        "auto_approval":           setting_bool("auto_approval_enabled"),
        "manual_approval":         setting_bool("manual_approval_enabled"),
        "python_enabled":          setting_bool("python_upload_enabled"),
        "zip_enabled":             setting_bool("zip_upload_enabled"),
        "max_upload_mb":           int(get_setting("max_upload_mb") or 50),
        "max_projects":            int(get_setting("max_projects_per_user") or 10),
        "pending_limit":           int(get_setting("pending_submission_limit") or 3),
        "require_approval_deploy": setting_bool("require_approval_for_deploy"),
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


def log_admin_action(admin_id, action, target=None, cursor=None):
    sql = "INSERT INTO admin_logs(admin_id,action,target,created_at) VALUES(?,?,?,?)"
    args = (admin_id, action, str(target) if target is not None else None, now_iso())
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
# PROCESS MANAGER
# ─────────────────────────────────────────────────────────────────────────────
class ProcessManager:
    def __init__(self):
        self.lock = threading.RLock()
        self.procs = {}

    def venv_python(self, project_id):
        venv = VENVS_DIR / f"proj_{project_id}"
        if sys.platform == "win32":
            p = venv / "Scripts" / "python.exe"
        else:
            p = venv / "bin" / "python"
        return p if p.exists() else None

    def ensure_venv(self, project_id):
        venv = VENVS_DIR / f"proj_{project_id}"
        if (venv / "bin" / "python").exists() or (venv / "Scripts" / "python.exe").exists():
            return venv
        try:
            subprocess.run([sys.executable, "-m", "venv", str(venv)],
                          check=True, capture_output=True, timeout=VENV_TIMEOUT)
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"venv creation failed: {e.stderr.decode(errors='replace')[:300]}")
        except subprocess.TimeoutExpired:
            raise RuntimeError("venv creation timed out")
        return venv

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
                raise RuntimeError("Project venv missing. Install packages first.")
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
            try:
                proc = subprocess.Popen([str(py), "-u", str(entry)], **kwargs)
            except Exception as e:
                raise RuntimeError(f"Spawn failed: {e}")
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
                row = c.execute("SELECT auto_restart, approval_status FROM projects WHERE id=?",
                                (project_id,)).fetchone()
                status = "crashed" if rc != 0 else "stopped"
                c.execute("UPDATE projects SET status=?, pid=NULL, exit_code=?, last_error=? WHERE id=?",
                         (status, rc, f"exit code {rc}" if rc else None, project_id))
            if rc != 0 and row and row["auto_restart"] and row["approval_status"] == "approved":
                threading.Timer(5.0, self._try_restart, args=(project_id,)).start()
        except Exception as e:
            print(f"[monitor] {e}")

    def _try_restart(self, project_id):
        try:
            with db_ctx() as c:
                p = c.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
                if not p: return
                if p["approval_status"] != "approved":
                    print(f"[auto-restart] project {project_id} not approved, skipping")
                    return
                envs = {r["key"]: r["value"] for r in
                       c.execute("SELECT key,value FROM env_vars WHERE project_id=?", (project_id,))}
            self.start(project_id, p["directory"], p["entry_point"], envs)
            with db_ctx() as c:
                c.execute("UPDATE projects SET status='running', started_at=?, last_error=NULL WHERE id=?",
                         (now_iso(), project_id))
        except Exception as e:
            with db_ctx() as c:
                c.execute("UPDATE projects SET status='failed', last_error=? WHERE id=?",
                         (str(e), project_id))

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
# HELPERS: ZIP extraction + import detection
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
    return None


# ─────────────────────────────────────────────────────────────────────────────
# TELEGRAM BOT
# ─────────────────────────────────────────────────────────────────────────────
tg_app = None
_tg_loop = None
_BLOCKED_CHATS = set()
_BLOCKED_LOCK = threading.Lock()


def _reply_target(update):
    """Works for /commands (update.message) AND inline buttons (update.callback_query.message)."""
    if update.message is not None:
        return update.message
    cq = getattr(update, "callback_query", None)
    if cq is not None and getattr(cq, "message", None) is not None:
        return cq.message
    return None


def start_telegram_bot():
    if not TG_AVAILABLE or not BOT_TOKEN:
        print("[telegram] disabled (no BOT_TOKEN or PTB not installed)")
        return
    global tg_app, _tg_loop

    async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        target = _reply_target(update)
        if target is None: return
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🌐 ᴏᴘᴇɴ ᴅᴀsʜʙᴏᴀʀᴅ", url=f"http://{HOST}:{PORT}/")],
            [InlineKeyboardButton("📦 ᴍʏ ᴘʀᴏᴊᴇᴄᴛs", callback_data="my_projects")],
            [InlineKeyboardButton("👑 ᴀᴅᴍɪɴ", callback_data="admin")],
        ])
        await target.reply_text(
            "<blockquote>"
            "⚡ <b>ᴘʏᴛʜᴏɴ ᴄʟᴏᴜᴅ ʜᴏsᴛ</b> — V3\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "ᴜᴘʟᴏᴀᴅ ʏᴏᴜʀ ʙᴏᴛ. ᴡᴀɪᴛ ғᴏʀ ᴀᴘᴘʀᴏᴠᴀʟ. ᴅᴇᴘʟᴏʏ.\n"
            f"👑 ᴏᴡɴᴇʀ: {OWNER_USER}"
            "</blockquote>",
            reply_markup=kb
        )

    async def cmd_projects(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        target = _reply_target(update)
        if target is None: return
        tid = str(update.effective_user.id)
        with db_ctx() as c:
            user = c.execute("SELECT * FROM users WHERE telegram_id=?", (tid,)).fetchone()
            if not user:
                await target.reply_text(
                    "<blockquote>🔗 <b>ʟɪɴᴋ ʏᴏᴜʀ ᴀᴄᴄᴏᴜɴᴛ ғɪʀsᴛ</b>\n\n"
                    "sᴇɴᴅ <code>/link &lt;username&gt;</code> ᴛᴏ ʟɪɴᴋ.</blockquote>",
                    parse_mode="HTML")
                return
            projs = c.execute("SELECT * FROM projects WHERE user_id=? ORDER BY id DESC",
                             (user["id"],)).fetchall()
        if not projs:
            await target.reply_text("📭 <blockquote>ɴᴏ ᴘʀᴏᴊᴇᴄᴛs ʏᴇᴛ.</blockquote>",
                                    parse_mode="HTML")
            return
        lines = ["<blockquote>📦 <b>ʏᴏᴜʀ ᴘʀᴏᴊᴇᴄᴛs</b>\n━━━━━━━━━━━━━━━━━━"]
        for p in projs:
            appr = p["approval_status"] or "pending"
            icon = {"approved":"🟢","pending":"🟡","rejected":"🔴","suspended":"⛔"}.get(appr,"⚫")
            lines.append(f"{icon} <b>#{p['id']}</b> {p['name']} — {appr.upper()}")
        lines.append("━━━━━━━━━━━━━━━━━━</blockquote>")
        await target.reply_text("\n".join(lines), parse_mode="HTML")

    async def cmd_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        target = _reply_target(update)
        if target is None: return
        if not ctx.args:
            await target.reply_text("ᴜsᴀɢᴇ: /link <username>"); return
        username = ctx.args[0]
        tid = str(update.effective_user.id)
        with db_ctx() as c:
            user = c.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
            if not user:
                await target.reply_text("❌ ᴜsᴇʀ ɴᴏᴛ ғᴏᴜɴᴅ"); return
            c.execute("UPDATE users SET telegram_id=? WHERE id=?", (tid, user["id"]))
        await target.reply_text(
            f"<blockquote>✅ <b>ʟɪɴᴋᴇᴅ</b>\n\nᴀᴄᴄᴏᴜɴᴛ: <b>{username}</b>\n"
            f"ᴛᴇʟᴇɢʀᴀᴍ ɪᴅ: <code>{tid}</code></blockquote>",
            parse_mode="HTML")

    async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        target = _reply_target(update)
        if target is None: return
        tid = str(update.effective_user.id)
        if tid != str(OWNER_ID) and not is_admin_tg(tid):
            await target.reply_text("⛔ ᴜɴᴀᴜᴛʜᴏʀɪᴢᴇᴅ"); return
        with db_ctx() as c:
            u = c.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
            p = c.execute("SELECT COUNT(*) c FROM projects").fetchone()["c"]
            pend = c.execute("SELECT COUNT(*) c FROM projects WHERE approval_status='pending'").fetchone()["c"]
        running = len([1 for pid in list(manager.procs) if manager.is_alive(pid)])
        await target.reply_text(
            "<blockquote>👑 <b>ᴀᴅᴍɪɴ sᴛᴀᴛs</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            f"👥 ᴜsᴇʀs: <b>{u}</b>\n"
            f"📦 ᴘʀᴏᴊᴇᴄᴛs: <b>{p}</b>\n"
            f"🟡 ᴘᴇɴᴅɪɴɢ: <b>{pend}</b>\n"
            f"🟢 ʀᴜɴɴɪɴɢ: <b>{running}</b>\n"
            "━━━━━━━━━━━━━━━━━━</blockquote>",
            parse_mode="HTML")

    def is_admin_tg(tid):
        with db_ctx() as c:
            r = c.execute("SELECT is_admin FROM users WHERE telegram_id=?", (tid,)).fetchone()
            return bool(r and r["is_admin"])

    async def on_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        q = update.callback_query
        await q.answer()
        if q.data == "my_projects":
            await cmd_projects(update, ctx)
        elif q.data == "admin":
            await cmd_admin(update, ctx)

    async def _run():
        global tg_app
        tg_app = ApplicationBuilder().token(BOT_TOKEN).build()
        tg_app.add_handler(CommandHandler("start", cmd_start))
        tg_app.add_handler(CommandHandler("projects", cmd_projects))
        tg_app.add_handler(CommandHandler("mybots", cmd_projects))
        tg_app.add_handler(CommandHandler("link", cmd_link))
        tg_app.add_handler(CommandHandler("admin", cmd_admin))
        tg_app.add_handler(CallbackQueryHandler(on_callback))
        await tg_app.initialize()
        await tg_app.start()
        await tg_app.updater.start_polling()
        print("[telegram] bot started")
        stop_event = asyncio.Event()
        await stop_event.wait()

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
    chat_id = str(OWNER_ID)
    with _BLOCKED_LOCK:
        if chat_id in _BLOCKED_CHATS: return
    async def _send():
        try:
            await tg_app.bot.send_message(chat_id=OWNER_ID, text=text, parse_mode="HTML")
        except Exception as e:
            msg = str(e).lower()
            if "blocked" in msg or "forbidden" in msg or "chat not found" in msg:
                with _BLOCKED_LOCK:
                    _BLOCKED_CHATS.add(chat_id)
                print(f"[tg_notify] owner chat blocked — unblock bot or fix OWNER_ID. Skipping.")
            else:
                print(f"[tg_notify] {e}")
    try:
        asyncio.run_coroutine_threadsafe(_send(), _tg_loop)
    except Exception as e:
        print(f"[tg_notify] queue error: {e}")


def tg_notify_user(user_id, text: str):
    if not (TG_AVAILABLE and BOT_TOKEN and _tg_loop): return
    with db_ctx() as c:
        row = c.execute("SELECT telegram_id FROM users WHERE id=?", (user_id,)).fetchone()
    if not row or not row["telegram_id"]: return
    chat_id = str(row["telegram_id"])
    with _BLOCKED_LOCK:
        if chat_id in _BLOCKED_CHATS: return
    async def _send():
        try:
            await tg_app.bot.send_message(chat_id=chat_id, text=text, parse_mode="HTML")
        except Exception as e:
            msg = str(e).lower()
            if "blocked" in msg or "forbidden" in msg or "chat not found" in msg:
                with _BLOCKED_LOCK:
                    _BLOCKED_CHATS.add(chat_id)
                print(f"[tg_notify_user] user {user_id} blocked the bot, skipping")
            else:
                print(f"[tg_notify_user] {e}")
    try:
        asyncio.run_coroutine_threadsafe(_send(), _tg_loop)
    except Exception as e:
        print(f"[tg_notify_user] queue error: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# FLASK APP
# ─────────────────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config.update(
    MAX_CONTENT_LENGTH=MAX_UPLOAD_MB * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
    JSON_SORT_KEYS=False,
)
app.teardown_appcontext(close_db)


@app.errorhandler(Exception)
def _on_uncaught(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return e
    tb = traceback.format_exc()
    print("\n" + "=" * 70)
    print("UNCAUGHT 500 ERROR")
    print("=" * 70)
    print(tb)
    print("=" * 70 + "\n")
    return jsonify({"error": f"{type(e).__name__}: {e}"}), 500


def csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def require_csrf():
    if request.method in ("POST","PUT","DELETE","PATCH"):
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
            if request.path.startswith("/api/"):
                return jsonify({"error": "unauthorized"}), 401
            return redirect(url_for("page_login"))
        return f(*a, **k)
    return w


def admin_required(f):
    @wraps(f)
    def w(*a, **k):
        u = current_user()
        if not u: return jsonify({"error": "unauthorized"}), 401
        if not u["is_admin"]:
            if request.path.startswith("/api/"):
                return jsonify({"error": "forbidden"}), 403
            return ("<html><body style='background:#05050B;color:#fff;font-family:sans-serif;"
                    "padding:40px;text-align:center'>"
                    "<h1>⛔ 403 — Admin access required</h1>"
                    "<p>Your account is not an administrator.</p>"
                    "<p style='margin-top:20px'><a style='color:#00D9FF' href='/dashboard'>← Back to dashboard</a></p>"
                    "</body></html>"), 403
        return f(*a, **k)
    return w


@app.before_request
def _before():
    csrf()


def esc(s):
    if s is None: return ""
    return (str(s).replace("&","&amp;").replace("<","&lt;")
            .replace(">","&gt;").replace('"',"&quot;").replace("'","&#39;"))


_RL = {}
_RL_LOCK = threading.Lock()

def rate_limit(key, max_per_minute=30):
    now = time.time()
    with _RL_LOCK:
        bucket = _RL.setdefault(key, [])
        bucket[:] = [t for t in bucket if now - t < 60]
        if len(bucket) >= max_per_minute:
            return False
        bucket.append(now)
    return True


# ─────────────────────────────────────────────────────────────────────────────
# STYLES + JS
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
  min-height:100vh;line-height:1.5;-webkit-font-smoothing:antialiased}
body::before{content:'';position:fixed;inset:0;z-index:-1;pointer-events:none;
  background:radial-gradient(circle at 20% 0%,rgba(180,92,255,.08),transparent 50%),
            radial-gradient(circle at 80% 100%,rgba(0,217,255,.06),transparent 50%)}
a{color:var(--cyan);text-decoration:none}
.container{max-width:1200px;margin:0 auto;padding:20px}
.nav{position:sticky;top:0;z-index:100;display:flex;gap:10px;align-items:center;
  padding:14px 20px;background:rgba(9,10,18,.85);backdrop-filter:blur(20px);
  border-bottom:1px solid var(--border);flex-wrap:wrap}
.nav .brand{font-size:18px;font-weight:800;
  background:linear-gradient(135deg,var(--pri),var(--cyan));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent}
.nav .spacer{flex:1}
.nav a, .nav button{color:var(--txt);font-size:14px}
.btn{display:inline-flex;align-items:center;gap:6px;padding:10px 16px;border-radius:10px;
  border:1px solid var(--border);background:linear-gradient(135deg,var(--pri),var(--cyan));
  color:#fff;cursor:pointer;font-weight:600;font-size:14px;font-family:inherit;
  transition:all .2s;text-decoration:none}
.btn:hover{transform:translateY(-1px);box-shadow:0 8px 24px rgba(180,92,255,.35)}
.btn.ghost{background:transparent;color:var(--txt)}
.btn.ok{background:linear-gradient(135deg,var(--ok),#0fb870)}
.btn.danger{background:linear-gradient(135deg,var(--err),#c2304a)}
.btn.gold{background:linear-gradient(135deg,var(--gold),#e0a800);color:#111}
.btn.sm{padding:6px 12px;font-size:12px}
.btn:disabled{opacity:.5;cursor:not-allowed;transform:none!important}
.card{background:var(--card);border:1px solid var(--border);border-radius:16px;
  padding:20px;margin-bottom:14px}
.grid{display:grid;gap:14px}
.g2{grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}
.g4{grid-template-columns:repeat(auto-fit,minmax(160px,1fr))}
.muted{color:var(--mute);font-size:13px}
h1{font-size:24px;font-weight:700}
h2{font-size:18px;font-weight:600;margin-bottom:12px}
input,textarea,select{width:100%;padding:11px 14px;border-radius:10px;
  background:var(--bg2);border:1px solid var(--border);color:var(--txt);
  font-family:inherit;font-size:14px;outline:none}
input:focus,textarea:focus{border-color:var(--pri);box-shadow:0 0 0 3px rgba(180,92,255,.15)}
.badge{display:inline-block;padding:3px 10px;border-radius:20px;font-size:11px;font-weight:700}
.badge.running,.badge.approved{background:rgba(22,217,139,.15);color:var(--ok)}
.badge.stopped{background:rgba(139,143,168,.15);color:var(--mute)}
.badge.crashed,.badge.failed,.badge.rejected{background:rgba(255,69,101,.15);color:var(--err)}
.badge.pending,.badge.installing,.badge.starting{background:rgba(255,201,40,.15);color:var(--gold)}
.badge.suspended{background:rgba(180,92,255,.18);color:var(--pri)}
.stat{background:var(--card);padding:18px;border-radius:14px;border:1px solid var(--border)}
.stat .v{font-size:24px;font-weight:800;
  background:linear-gradient(135deg,var(--pri),var(--cyan));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent}
.stat .l{color:var(--mute);font-size:11px;text-transform:uppercase;letter-spacing:1px;margin-top:4px}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:10px;text-align:left;border-bottom:1px solid var(--border)}
th{color:var(--mute);font-size:11px;text-transform:uppercase;font-weight:600}
.mono{font-family:'SF Mono',Menlo,Consolas,monospace;font-size:12px}
.log{background:#000;color:#a0e0a0;padding:14px;border-radius:10px;
  font-family:'SF Mono',monospace;font-size:12px;max-height:400px;overflow-y:auto;
  white-space:pre-wrap;word-break:break-all;border:1px solid var(--border)}
.toast{position:fixed;top:20px;right:20px;padding:14px 20px;border-radius:12px;
  background:var(--card);border:1px solid var(--border);z-index:99999;max-width:340px;
  animation:slideIn .25s ease;box-shadow:0 8px 30px rgba(0,0,0,.5)}
.toast.ok{border-color:var(--ok)} .toast.err{border-color:var(--err)}
@keyframes slideIn{from{transform:translateX(120%)}to{transform:translateX(0)}}
.modal-bg{position:fixed;inset:0;background:rgba(0,0,0,.7);display:none;
  align-items:center;justify-content:center;z-index:99998;padding:20px}
.modal-bg.show{display:flex}
.modal{background:var(--card);border:1px solid var(--border);border-radius:16px;
  padding:24px;max-width:480px;width:100%}
.tab{display:flex;gap:6px;border-bottom:1px solid var(--border);margin-bottom:16px;overflow-x:auto}
.tab button{padding:10px 16px;background:none;border:none;color:var(--mute);
  border-bottom:2px solid transparent;cursor:pointer;font-size:14px;white-space:nowrap}
.tab button.on{color:var(--pri);border-bottom-color:var(--pri)}
.pane{display:none}
.pane.on{display:block}
.drop{border:2px dashed var(--border);border-radius:14px;padding:40px;
  text-align:center;cursor:pointer;transition:all .2s}
.drop:hover,.drop.over{border-color:var(--pri);background:rgba(180,92,255,.05)}
.empty{text-align:center;padding:40px 20px;color:var(--mute)}
.hero{text-align:center;padding:60px 20px}
.hero h1{font-size:36px;
  background:linear-gradient(135deg,var(--pri),var(--cyan));
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:8px}
.auth-box{max-width:400px;margin:60px auto;padding:32px}
.admin-wrap{display:grid;grid-template-columns:260px 1fr;min-height:calc(100vh - 60px)}
.admin-side{background:var(--sidebar);border-right:1px solid var(--border);padding:20px 12px}
.admin-side .sect{font-size:10px;text-transform:uppercase;color:var(--mute);
  letter-spacing:1.5px;padding:14px 12px 6px}
.admin-side a{display:flex;align-items:center;gap:10px;padding:10px 12px;
  border-radius:10px;color:var(--txt);font-size:14px;margin:2px 0}
.admin-side a:hover{background:rgba(180,92,255,.1)}
.admin-side a.on{background:linear-gradient(135deg,rgba(180,92,255,.25),rgba(0,217,255,.15));
  border:1px solid var(--border)}
.admin-main{padding:24px;overflow-x:auto}
@media(max-width:760px){
  .admin-wrap{grid-template-columns:1fr}
  .admin-side{display:flex;overflow-x:auto;padding:8px;border-right:none;border-bottom:1px solid var(--border)}
  .admin-side a{white-space:nowrap}
  .admin-side .sect{display:none}
}
.toggle{display:inline-flex;align-items:center;gap:12px;padding:14px 18px;
  background:var(--bg2);border:1px solid var(--border);border-radius:12px;
  min-width:260px;justify-content:space-between}
.toggle .sw{position:relative;width:48px;height:26px;border-radius:20px;
  background:#2a2c3d;cursor:pointer;transition:.2s;flex-shrink:0}
.toggle .sw.on{background:linear-gradient(135deg,var(--pri),var(--cyan))}
.toggle .sw::after{content:'';position:absolute;top:3px;left:3px;width:20px;height:20px;
  border-radius:50%;background:#fff;transition:.2s}
.toggle .sw.on::after{left:25px}
.toggle .lbl{font-size:14px}
.toggle .lbl small{display:block;color:var(--mute);font-size:11px;margin-top:2px}
.progress{height:8px;background:var(--bg2);border-radius:6px;overflow:hidden;margin-top:10px}
.progress .bar{height:100%;background:linear-gradient(90deg,var(--pri),var(--cyan));
  width:0;transition:width .2s}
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
  const el=document.createElement('div');el.className='toast '+t;el.textContent=m;
  document.body.appendChild(el);setTimeout(()=>el.remove(),4000);
}
function confirmBox(m){
  return new Promise(res=>{
    const bg=document.createElement('div');bg.className='modal-bg show';
    bg.innerHTML=`<div class="modal"><p style="margin-bottom:20px;white-space:pre-wrap">${m}</p>
      <div style="display:flex;gap:10px;justify-content:flex-end">
      <button class="btn ghost" id="no">ᴄᴀɴᴄᴇʟ</button>
      <button class="btn danger" id="yes">ᴄᴏɴғɪʀᴍ</button></div></div>`;
    document.body.appendChild(bg);
    bg.querySelector('#yes').onclick=()=>{bg.remove();res(true);};
    bg.querySelector('#no').onclick=()=>{bg.remove();res(false);};
  });
}
async function doLogout(){try{await api('POST','/api/logout');}catch(e){}location.href='/login';}
"""


def page(title, body, user=None, extra_js="", extra_head="", nav_override=None):
    db = get_db()
    s = {r["key"]: r["value"] for r in db.execute("SELECT key,value FROM settings")}
    if s.get("maintenance") == "1" and (not user or not user["is_admin"]):
        return ("<html><body style='background:#05050B;color:#fff;font-family:sans-serif;"
                "padding:40px;text-align:center'><h1>🔧 ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ</h1>"
                f"<p>{esc(s.get('announcement') or '')}</p></body></html>"), 503
    if nav_override is not None:
        nav = nav_override
    elif user:
        admin_link = '<a href="/admin" style="color:var(--gold)">👑 ᴀᴅᴍɪɴ</a>' if user["is_admin"] else ""
        nav = f"""
        <div class="nav">
          <span class="brand">⚡ {esc(s.get('site_name','Python Cloud Host'))} V3</span>
          <div class="spacer"></div>
          <a href="/dashboard">ᴅᴀsʜʙᴏᴀʀᴅ</a>
          <a href="/upload">ᴜᴘʟᴏᴀᴅ</a>
          <a href="/support">sᴜᴘᴘᴏʀᴛ</a>
          {admin_link}
          <span class="muted">@{esc(user['username'])}</span>
          <button class="btn ghost sm" onclick="doLogout()">ʟᴏɢᴏᴜᴛ</button>
        </div>"""
    else:
        nav = f"""
        <div class="nav">
          <span class="brand">⚡ {esc(s.get('site_name','Python Cloud Host'))} V3</span>
          <div class="spacer"></div>
          <a href="/login">ʟᴏɢɪɴ</a>
          <a href="/register" class="btn sm">sɪɢɴ ᴜᴘ</a>
        </div>"""
    ann = ""
    if s.get("announcement") and s.get("maintenance") != "1":
        ann = (f'<div style="padding:10px 20px;background:rgba(255,201,40,.1);'
               f'border-bottom:1px solid rgba(255,201,40,.3);color:var(--gold);'
               f'text-align:center;font-size:14px">📢 {esc(s["announcement"])}</div>')
    return f"""<!DOCTYPE html><html lang="en"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} — {esc(s.get('site_name','PCH'))}</title>
<meta name="csrf" content="{csrf()}">
<style>{STYLE}</style>{extra_head}
</head><body>
{nav}{ann}
{body}
<script>{JS}
{extra_js}
</script></body></html>"""


# ─────────────────────────────────────────────────────────────────────────────
# PUBLIC ROUTES
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/")
def page_index():
    if session.get("user_id"): return redirect("/dashboard")
    s = {r["key"]: r["value"] for r in get_db().execute("SELECT key,value FROM settings")}
    body = f"""
    <div class="container">
      <div class="hero">
        <h1>⚡ {esc(s.get('site_name','Python Cloud Host'))} V3</h1>
        <p class="muted" style="margin-bottom:24px">{esc(s.get('tagline',''))}</p>
        <div style="display:flex;gap:12px;justify-content:center;flex-wrap:wrap">
          <a href="/register" class="btn">🚀 ɢᴇᴛ sᴛᴀʀᴛᴇᴅ</a>
          <a href="/login" class="btn ghost">🔑 ʟᴏɢɪɴ</a>
        </div>
        <p class="muted" style="margin-top:40px">👑 ᴏᴡɴᴇʀ: {esc(s.get('owner',''))}</p>
      </div>
      <div class="grid g4" style="margin-top:40px">
        <div class="stat"><div class="v">📤</div><div class="l">ᴜᴘʟᴏᴀᴅ .ᴘʏ / .ᴢɪᴘ</div></div>
        <div class="stat"><div class="v">🛡️</div><div class="l">ᴀᴅᴍɪɴ ᴀᴘᴘʀᴏᴠᴀʟ</div></div>
        <div class="stat"><div class="v">▶️</div><div class="l">ʀᴜɴ & ᴍᴏɴɪᴛᴏʀ</div></div>
        <div class="stat"><div class="v">📊</div><div class="l">ʟɪᴠᴇ ᴄᴏɴsᴏʟᴇ</div></div>
      </div>
    </div>"""
    return page("Home", body)


@app.route("/register")
def page_register():
    if session.get("user_id"): return redirect("/dashboard")
    body = """
    <div class="container"><div class="card auth-box">
      <h2>📝 ᴄʀᴇᴀᴛᴇ ᴀᴄᴄᴏᴜɴᴛ</h2>
      <div style="margin-top:16px"><label class="muted">ᴜsᴇʀɴᴀᴍᴇ</label>
        <input id="u" placeholder="your_username"></div>
      <div style="margin-top:12px"><label class="muted">ᴇᴍᴀɪʟ (ᴏᴘᴛɪᴏɴᴀʟ)</label>
        <input id="e" type="email" placeholder="you@example.com"></div>
      <div style="margin-top:12px"><label class="muted">ᴘᴀssᴡᴏʀᴅ</label>
        <input id="p" type="password" placeholder="min 8 chars"></div>
      <button class="btn" style="width:100%;margin-top:20px;justify-content:center"
        onclick="reg()">ᴄʀᴇᴀᴛᴇ →</button>
      <p class="muted" style="margin-top:14px;text-align:center">
        ᴀʟʀᴇᴀᴅʏ ʜᴀᴠᴇ ᴏɴᴇ? <a href="/login">ʟᴏɢɪɴ</a></p>
    </div></div>"""
    js = """
    async function reg(){
      const u=document.getElementById('u').value.trim();
      const e=document.getElementById('e').value.trim();
      const p=document.getElementById('p').value;
      if(u.length<3)return toast('ᴜsᴇʀɴᴀᴍᴇ ᴛᴏᴏ sʜᴏʀᴛ','err');
      if(p.length<8)return toast('ᴘᴀssᴡᴏʀᴅ ᴛᴏᴏ sʜᴏʀᴛ (8+)','err');
      try{await api('POST','/api/register',{username:u,email:e,password:p});
        toast('ᴀᴄᴄᴏᴜɴᴛ ᴄʀᴇᴀᴛᴇᴅ!');
        setTimeout(()=>location.href='/dashboard',500);
      }catch(err){toast(err.message,'err');}
    }"""
    return page("Register", body, extra_js=js)


@app.route("/login")
def page_login():
    if session.get("user_id"): return redirect("/dashboard")
    body = """
    <div class="container"><div class="card auth-box">
      <h2>🔑 ᴡᴇʟᴄᴏᴍᴇ ʙᴀᴄᴋ</h2>
      <div style="margin-top:16px"><label class="muted">ᴜsᴇʀɴᴀᴍᴇ</label>
        <input id="u" placeholder="your_username"></div>
      <div style="margin-top:12px"><label class="muted">ᴘᴀssᴡᴏʀᴅ</label>
        <input id="p" type="password"></div>
      <label style="display:flex;gap:8px;margin-top:12px;align-items:center;font-size:13px">
        <input type="checkbox" id="r" style="width:auto"> ʀᴇᴍᴇᴍʙᴇʀ ᴍᴇ</label>
      <button class="btn" style="width:100%;margin-top:20px;justify-content:center"
        onclick="log()">ʟᴏɢɪɴ →</button>
    </div></div>"""
    js = """
    async function log(){
      const u=document.getElementById('u').value.trim();
      const p=document.getElementById('p').value;
      const r=document.getElementById('r').checked;
      if(!u||!p)return toast('ғɪʟʟ ᴀʟʟ ғɪᴇʟᴅs','err');
      try{await api('POST','/api/login',{username:u,password:p,remember:r});
        toast('ᴡᴇʟᴄᴏᴍᴇ!');setTimeout(()=>location.href='/dashboard',400);
      }catch(e){toast(e.message,'err');}
    }
    document.getElementById('p').addEventListener('keypress',e=>{if(e.key==='Enter')log();});"""
    return page("Login", body, extra_js=js)


# ─────────────────────────────────────────────────────────────────────────────
# AUTH API
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/api/register", methods=["POST"])
def api_register():
    require_csrf()
    if not rate_limit(f"reg:{request.remote_addr}", 10):
        return jsonify({"error": "rate limited"}), 429
    d = request.get_json() or {}
    u = (d.get("username") or "").strip()
    e = (d.get("email") or "").strip()
    p = d.get("password") or ""
    if not re.match(r"^[a-zA-Z0-9_]{3,32}$", u):
        return jsonify({"error": "username: 3-32 letters/numbers/underscore"}), 400
    if len(p) < 8:
        return jsonify({"error": "password too short (min 8)"}), 400
    db = get_db()
    if db.execute("SELECT 1 FROM users WHERE username=?", (u,)).fetchone():
        return jsonify({"error": "username already taken"}), 400
    is_first = db.execute("SELECT COUNT(*) c FROM users").fetchone()["c"] == 0
    is_owner = u.lower() == OWNER_USER.lower()
    is_admin = int(is_first or is_owner)
    db.execute("INSERT INTO users(username,email,password_hash,is_admin,created_at) VALUES(?,?,?,?,?)",
               (u, e, generate_password_hash(p), is_admin, now_iso()))
    db.commit()
    tg_notify(f"<blockquote>👤 <b>ɴᴇᴡ ᴜsᴇʀ ʀᴇɢɪsᴛᴇʀᴇᴅ</b>\n"
              f"ᴜsᴇʀɴᴀᴍᴇ: <b>{esc(u)}</b>\n"
              f"ᴇᴍᴀɪʟ: {esc(e) or '—'}\n"
              f"ᴛɪᴍᴇ: {now_iso()}</blockquote>")
    return jsonify({"ok": True, "is_admin": bool(is_admin)})


@app.route("/api/login", methods=["POST"])
def api_login():
    require_csrf()
    if not rate_limit(f"login:{request.remote_addr}", 20):
        return jsonify({"error": "too many attempts, try later"}), 429
    d = request.get_json() or {}
    u = (d.get("username") or "").strip()
    p = d.get("password") or ""
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE username=?", (u,)).fetchone()
    if not row or not check_password_hash(row["password_hash"], p):
        return jsonify({"error": "invalid credentials"}), 401
    if row["suspended"]:
        return jsonify({"error": "account suspended"}), 403
    session.permanent = bool(d.get("remember"))
    session["user_id"] = row["id"]
    db.execute("UPDATE users SET last_login=? WHERE id=?", (now_iso(), row["id"]))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"ok": True})


# ─────────────────────────────────────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────
def approval_badge(status):
    s = status or "pending"
    return f'<span class="badge {s}">● {s.upper()}</span>'


def approval_hint(status, rejection_reason=None):
    if status == "pending":
        return "⏳ 𝐖𝐚𝐢𝐭𝐢𝐧𝐠 𝐅𝐨𝐫 𝐀𝐝𝐦𝐢𝐧 𝐀𝐩𝐩𝐫𝐨𝐯𝐚𝐥 — Your project is waiting for administrator approval."
    if status == "approved":
        return "✅ 𝐘𝐨𝐮𝐫 𝐏𝐫𝐨𝐣𝐞𝐜𝐭 𝐈𝐬 𝐀𝐩𝐩𝐫𝐨𝐯𝐞𝐝 — Deployment is available."
    if status == "rejected":
        r = f" Reason: {rejection_reason}" if rejection_reason else ""
        return f"❌ Submission rejected. Check the administrator's reason.{r}"
    if status == "suspended":
        return "⛔ Project is temporarily suspended by the administrator."
    return ""


@app.route("/dashboard")
@login_required
def page_dashboard():
    u = current_user()
    db = get_db()
    projs = db.execute("SELECT * FROM projects WHERE user_id=? ORDER BY id DESC",
                      (u["id"],)).fetchall()
    running = sum(1 for p in projs if manager.is_alive(p["id"]))
    pending = sum(1 for p in projs if (p["approval_status"] or "pending") == "pending")
    approved = sum(1 for p in projs if p["approval_status"] == "approved")
    rejected = sum(1 for p in projs if p["approval_status"] == "rejected")
    cpu = ram = 0
    if PSUTIL:
        try: cpu = psutil.cpu_percent(0.1); ram = psutil.virtual_memory().percent
        except Exception: pass
    storage = 0
    for p in projs:
        d = Path(p["directory"])
        if d.exists():
            for f in d.rglob("*"):
                try: storage += f.stat().st_size
                except Exception: pass
    cfg = upload_config()
    cards = "".join(render_proj_card(p) for p in projs) or \
            '<div class="card empty">📭 ɴᴏ ᴘʀᴏᴊᴇᴄᴛs ʏᴇᴛ — <a href="/upload">ᴜᴘʟᴏᴀᴅ ɴᴏᴡ</a></div>'
    upload_disabled = "" if cfg["upload_enabled"] else "disabled"
    upload_note = "" if cfg["upload_enabled"] else \
        '<div class="muted" style="margin-top:6px">⛔ Upload system is currently disabled by admin.</div>'
    body = f"""
    <div class="container">
    <div class="grid g4" style="margin-bottom:20px">
      <div class="stat"><div class="v">{len(projs)}</div><div class="l">ᴛᴏᴛᴀʟ ᴘʀᴏᴊᴇᴄᴛs</div></div>
      <div class="stat"><div class="v">{running}</div><div class="l">ʀᴜɴɴɪɴɢ</div></div>
      <div class="stat"><div class="v">{pending}</div><div class="l">ᴘᴇɴᴅɪɴɢ</div></div>
      <div class="stat"><div class="v">{approved}</div><div class="l">ᴀᴘᴘʀᴏᴠᴇᴅ</div></div>
    </div>
    <div class="grid g4" style="margin-bottom:20px">
      <div class="stat"><div class="v">{rejected}</div><div class="l">ʀᴇᴊᴇᴄᴛᴇᴅ</div></div>
      <div class="stat"><div class="v">{cpu:.1f}%</div><div class="l">ᴄᴘᴜ</div></div>
      <div class="stat"><div class="v">{ram:.1f}%</div><div class="l">ʀᴀᴍ</div></div>
      <div class="stat"><div class="v">{storage/1024/1024:.1f}ᴍʙ</div><div class="l">sᴛᴏʀᴀɢᴇ</div></div>
    </div>
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;flex-wrap:wrap;gap:10px">
      <h2>📦 ᴍʏ ᴘʀᴏᴊᴇᴄᴛs</h2>
      <div><a href="/upload" class="btn" {upload_disabled}>+ ᴜᴘʟᴏᴀᴅ ɴᴇᴡ ʙᴏᴛ</a></div>
    </div>
    {upload_note}
    <div>{cards}</div>
    <h2 style="margin-top:30px">📋 sᴜʙᴍɪssɪᴏɴ ʜɪsᴛᴏʀʏ</h2>
    <div class="card">
      <div style="overflow-x:auto"><table>
        <tr><th>ɪᴅ</th><th>ᴘʀᴏᴊᴇᴄᴛ</th><th>sᴜʙᴍɪᴛᴛᴇᴅ</th>
          <th>ᴀᴘᴘʀᴏᴠᴀʟ</th><th>ᴅᴇᴘʟᴏʏ</th><th></th></tr>
        {''.join(f'''<tr>
          <td>#{p["id"]}</td>
          <td>{esc(p["name"])}<br><span class="muted mono">{esc(p["original_filename"] or "")}</span></td>
          <td class="muted mono">{(p["submitted_at"] or p["created_at"] or "")[:16]}</td>
          <td>{approval_badge(p["approval_status"])}</td>
          <td><span class="badge {"running" if manager.is_alive(p["id"]) else "stopped"}">{(p["status"] or "stopped").upper()}</span></td>
          <td><a href="/project/{p["id"]}" class="btn sm ghost">ᴠɪᴇᴡ</a></td>
        </tr>''' for p in projs) or '<tr><td colspan="6" class="empty">ɴᴏ sᴜʙᴍɪssɪᴏɴs ʏᴇᴛ</td></tr>'}
      </table></div>
    </div>
    </div>"""
    js = """
    async function startP(id){try{await api('POST','/api/project/'+id+'/start');
      toast('sᴛᴀʀᴛɪɴɢ...');setTimeout(()=>location.reload(),800);}catch(e){toast(e.message,'err');}}
    async function stopP(id){if(!await confirmBox('sᴛᴏᴘ ᴛʜɪs ᴘʀᴏᴊᴇᴄᴛ?'))return;
      try{await api('POST','/api/project/'+id+'/stop');toast('sᴛᴏᴘᴘᴇᴅ');
      setTimeout(()=>location.reload(),600);}catch(e){toast(e.message,'err');}}
    async function delP(id){if(!await confirmBox('ᴅᴇʟᴇᴛᴇ ᴘᴇʀᴍᴀɴᴇɴᴛʟʏ?'))return;
      try{await api('DELETE','/api/project/'+id);toast('ᴅᴇʟᴇᴛᴇᴅ');
      setTimeout(()=>location.reload(),400);}catch(e){toast(e.message,'err');}}"""
    return page("Dashboard", body, user=u, extra_js=js)


def render_proj_card(p):
    alive = manager.is_alive(p["id"])
    appr = p["approval_status"] or "pending"
    st = "running" if alive else (p["status"] or "stopped")
    badge_appr = approval_badge(appr)
    start_dis = "" if (not alive and appr == "approved") else "disabled"
    stop_dis = "" if alive else "disabled"
    hint = approval_hint(appr, p["rejection_reason"])
    return f"""
    <div class="card">
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px">
        <div>
          <div style="font-size:17px;font-weight:700">{esc(p['name'])} {badge_appr}
            <span class="badge {st}">● {st.upper()}</span></div>
          <div class="muted">{esc(p['description'] or '')}</div>
          <div class="muted mono" style="margin-top:6px">ᴇɴᴛʀʏ: {esc(p['entry_point'] or '—')} · ᴘɪᴅ: {p['pid'] or '—'}</div>
          <div class="muted" style="margin-top:6px;font-size:12px">{esc(hint)}</div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          <button class="btn sm ok" onclick="startP({p['id']})" {start_dis}>▶ sᴛᴀʀᴛ</button>
          <button class="btn sm ghost" onclick="stopP({p['id']})" {stop_dis}>⏹ sᴛᴏᴘ</button>
          <a class="btn sm ghost" href="/project/{p['id']}">⚙ ᴍᴀɴᴀɢᴇ</a>
          <button class="btn sm danger" onclick="delP({p['id']})">🗑</button>
        </div>
      </div>
    </div>"""


# ─────────────────────────────────────────────────────────────────────────────
# UPLOAD
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/upload")
@login_required
def page_upload():
    u = current_user()
    cfg = upload_config()
    db = get_db()
    total_projects = db.execute("SELECT COUNT(*) c FROM projects WHERE user_id=?", (u["id"],)).fetchone()["c"]
    pending_count = db.execute(
        "SELECT COUNT(*) c FROM projects WHERE user_id=? AND approval_status='pending'",
        (u["id"],)).fetchone()["c"]
    disabled_msg = ""
    disabled_attr = ""
    if not cfg["upload_enabled"]:
        disabled_msg = "⛔ 𝐔𝐩𝐥𝐨𝐚𝐝 𝐒𝐲𝐬𝐭𝐞𝐦 𝐎𝐅𝐅 — uploads are currently disabled by the administrator."
        disabled_attr = "disabled"
    elif total_projects == 0 and not cfg["new_user_upload"]:
        disabled_msg = "⛔ New user uploads are disabled by the administrator."
        disabled_attr = "disabled"
    elif total_projects > 0 and not cfg["existing_user_upload"]:
        disabled_msg = "⛔ Existing user uploads are disabled by the administrator."
        disabled_attr = "disabled"
    elif pending_count >= cfg["pending_limit"]:
        disabled_msg = f"⛔ You have {pending_count} pending submissions (limit {cfg['pending_limit']}). Wait for approval."
        disabled_attr = "disabled"
    accept = []
    if cfg["python_enabled"]: accept.append(".py")
    if cfg["zip_enabled"]: accept.append(".zip")
    accept_attr = ",".join(accept) if accept else ".py,.zip"
    accept_label = " ᴏʀ ".join(accept) if accept else "ɴᴏ ғᴏʀᴍᴀᴛs ᴀʟʟᴏᴡᴇᴅ"
    body = f"""
    <div class="container">
    <div class="card">
      <h2>📤 𝐏ʟᴇᴀsᴇ 𝐔ᴘʟᴏᴀᴅ 𝐘ᴏᴜʀ 𝐅ɪʟᴇ</h2>
      <div class="muted" style="margin-bottom:14px">
        sᴜʙᴍɪᴛ .ᴘʏ ᴏʀ .ᴢɪᴘ. ᴀᴅᴍɪɴ ᴀᴘᴘʀᴏᴠᴀʟ ɪs ʀᴇǫᴜɪʀᴇᴅ ʙᴇғᴏʀᴇ ᴅᴇᴘʟᴏʏ.
      </div>
      {f'<div class="card" style="background:rgba(255,69,101,.08);border-color:rgba(255,69,101,.3);color:var(--err)">{esc(disabled_msg)}</div>' if disabled_msg else ''}
      <div style="margin-top:16px"><label class="muted">𝐏ʀᴏᴊᴇᴄᴛ 𝐍ᴀᴍᴇ</label>
        <input id="n" placeholder="My Awesome Bot" {disabled_attr}></div>
      <div style="margin-top:12px"><label class="muted">𝐃ᴇsᴄʀɪᴘᴛɪᴏɴ (ᴏᴘᴛɪᴏɴᴀʟ)</label>
        <input id="d" placeholder="What does your bot do?" {disabled_attr}></div>
      <div style="margin-top:16px"><label class="muted">𝐒ᴇʟᴇᴄᴛ 𝐅ɪʟᴇ ({accept_label})</label>
        <div class="drop" id="drop" onclick="document.getElementById('f').click()">
          <div style="font-size:36px">📁</div>
          <div style="margin-top:8px;font-weight:600">𝐃ʀᴀɢ & 𝐃ʀᴏᴘ ᴏʀ 𝐂ʟɪᴄᴋ</div>
          <div class="muted">{accept_label} — ᴍᴀx {cfg['max_upload_mb']}MB</div>
          <div id="fname" style="margin-top:10px;color:var(--cyan);font-weight:600"></div>
          <div class="progress" id="prog" style="display:none"><div class="bar" id="bar"></div></div>
        </div>
        <input type="file" id="f" accept="{accept_attr}" style="display:none">
      </div>
      <button class="btn" style="width:100%;margin-top:20px;justify-content:center"
        onclick="up(event)" {disabled_attr}>⚡ 𝐔ᴘʟᴏᴀᴅ & 𝐒ᴜʙᴍɪᴛ</button>
    </div>
    <div class="card">
      <h2>📜 𝐔ᴘʟᴏᴀᴅ 𝐇ɪsᴛᴏʀʏ</h2>
      <div style="overflow-x:auto"><table>
        <tr><th>ɪᴅ</th><th>ɴᴀᴍᴇ</th><th>ғɪʟᴇ</th><th>sɪᴢᴇ</th><th>ᴛɪᴍᴇ</th><th>sᴛᴀᴛᴜs</th></tr>
        {render_upload_history(u["id"])}
      </table></div>
    </div>
    </div>"""
    js = f"""
    const CFG = {json.dumps(cfg)};
    let file=null;
    const drop=document.getElementById('drop');
    const inp=document.getElementById('f');
    ['dragover','dragenter'].forEach(e=>drop.addEventListener(e,ev=>{{
      ev.preventDefault();drop.classList.add('over');}}));
    drop.addEventListener('dragleave',()=>drop.classList.remove('over'));
    drop.addEventListener('drop',ev=>{{
      ev.preventDefault();drop.classList.remove('over');
      if(ev.dataTransfer.files[0])pick(ev.dataTransfer.files[0]);}});
    inp.onchange=e=>{{if(e.target.files[0])pick(e.target.files[0]);}};
    function pick(f){{
      const ext='.'+f.name.split('.').pop().toLowerCase();
      if(ext==='.py' && !CFG.python_enabled)return toast('.ᴘʏ ᴜᴘʟᴏᴀᴅs ᴀʀᴇ ᴅɪsᴀʙʟᴇᴅ','err');
      if(ext==='.zip' && !CFG.zip_enabled)return toast('.ᴢɪᴘ ᴜᴘʟᴏᴀᴅs ᴀʀᴇ ᴅɪsᴀʙʟᴇᴅ','err');
      if(ext!=='.py' && ext!=='.zip')return toast('ᴏɴʟʏ .ᴘʏ ᴏʀ .ᴢɪᴘ','err');
      if(f.size>CFG.max_upload_mb*1024*1024)return toast('ᴛᴏᴏ ʟᴀʀɢᴇ (ᴍᴀx '+CFG.max_upload_mb+'ᴍʙ)','err');
      file=f;
      document.getElementById('fname').textContent='📎 '+f.name+' ('+(f.size/1024).toFixed(1)+' ᴋʙ)';
    }}
    async function up(e){{
      const n=document.getElementById('n').value.trim();
      const d=document.getElementById('d').value.trim();
      if(!n)return toast('ɴᴀᴍᴇ ʀᴇǫᴜɪʀᴇᴅ','err');
      if(!file)return toast('sᴇʟᴇᴄᴛ ᴀ ғɪʟᴇ','err');
      const btn=e.target;btn.disabled=true;btn.textContent='ᴜᴘʟᴏᴀᴅɪɴɢ...';
      const prog=document.getElementById('prog'),bar=document.getElementById('bar');
      prog.style.display='block';
      try{{
        const fd=new FormData();
        fd.append('file',file);fd.append('name',n);fd.append('description',d);
        fd.append('_csrf',document.querySelector('meta[name="csrf"]').content);
        await new Promise((resolve,reject)=>{{
          const xhr=new XMLHttpRequest();
          xhr.open('POST','/api/project/create');
          xhr.upload.onprogress=ev=>{{
            if(ev.lengthComputable){{const pct=(ev.loaded/ev.total*100);
              bar.style.width=pct+'%';}}}};
          xhr.onload=()=>{{try{{const j=JSON.parse(xhr.responseText);
            if(xhr.status>=200&&xhr.status<300)resolve(j);
            else reject(new Error(j.error||('HTTP '+xhr.status)));
          }}catch(e){{reject(e);}}}};
          xhr.onerror=()=>reject(new Error('network error'));
          xhr.send(fd);
        }});
        bar.style.width='100%';
        toast('ᴜᴘʟᴏᴀᴅᴇᴅ! awaiting admin approval');
        setTimeout(()=>location.href='/dashboard',900);
      }}catch(err){{toast(err.message,'err');btn.disabled=false;
        btn.textContent='⚡ 𝐔ᴘʟᴏᴀᴅ & 𝐒ᴜʙᴍɪᴛ';}}
    }}"""
    return page("Upload", body, user=u, extra_js=js)


def render_upload_history(user_id):
    rows = get_db().execute(
        "SELECT id,name,original_filename,upload_size,submitted_at,created_at,approval_status "
        "FROM projects WHERE user_id=? ORDER BY id DESC LIMIT 50", (user_id,)).fetchall()
    if not rows:
        return '<tr><td colspan="6" class="empty">ɴᴏ ᴜᴘʟᴏᴀᴅs ʏᴇᴛ</td></tr>'
    out = []
    for r in rows:
        size_kb = (r["upload_size"] or 0) / 1024
        out.append(
            f'<tr><td>#{r["id"]}</td><td>{esc(r["name"])}</td>'
            f'<td class="mono">{esc(r["original_filename"] or "—")}</td>'
            f'<td>{size_kb:.1f} ᴋʙ</td>'
            f'<td class="muted mono">{(r["submitted_at"] or r["created_at"] or "")[:16]}</td>'
            f'<td>{approval_badge(r["approval_status"])}</td></tr>')
    return "".join(out)


@app.route("/api/project/create", methods=["POST"])
@login_required
def api_create_project():
    require_csrf()
    u = current_user()
    db = get_db()
    cfg = upload_config()
    if not cfg["upload_enabled"] and not u["is_admin"]:
        return jsonify({"error": "Upload system is currently disabled"}), 403
    total_projects = db.execute("SELECT COUNT(*) c FROM projects WHERE user_id=?",
                               (u["id"],)).fetchone()["c"]
    if total_projects == 0 and not cfg["new_user_upload"] and not u["is_admin"]:
        return jsonify({"error": "New user uploads are disabled"}), 403
    if total_projects > 0 and not cfg["existing_user_upload"] and not u["is_admin"]:
        return jsonify({"error": "Existing user uploads are disabled"}), 403
    if total_projects >= cfg["max_projects"] and not u["is_admin"]:
        return jsonify({"error": f"project limit reached ({cfg['max_projects']})"}), 400
    pending_count = db.execute(
        "SELECT COUNT(*) c FROM projects WHERE user_id=? AND approval_status='pending'",
        (u["id"],)).fetchone()["c"]
    if pending_count >= cfg["pending_limit"] and not u["is_admin"]:
        return jsonify({"error": f"pending submission limit reached ({cfg['pending_limit']})"}), 400
    name = (request.form.get("name") or "").strip()
    desc = (request.form.get("description") or "").strip()[:500]
    if not name or len(name) > 100:
        return jsonify({"error": "invalid name"}), 400
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "no file"}), 400
    fn_lower = f.filename.lower()
    is_py = fn_lower.endswith(".py")
    is_zip = fn_lower.endswith(".zip")
    if is_py and not cfg["python_enabled"]:
        return jsonify({"error": ".py uploads are disabled"}), 403
    if is_zip and not cfg["zip_enabled"]:
        return jsonify({"error": ".zip uploads are disabled"}), 403
    if not (is_py or is_zip):
        return jsonify({"error": "only .py or .zip"}), 400
    token = uuid.uuid4().hex[:12]
    proj_dir = PROJECTS_DIR / f"{u['id']}_{token}"
    proj_dir.mkdir(parents=True, exist_ok=True)
    tmp = proj_dir / "_upload"
    file_size = 0
    try:
        f.save(str(tmp))
        file_size = tmp.stat().st_size
        if file_size > cfg["max_upload_mb"] * 1024 * 1024:
            shutil.rmtree(proj_dir, ignore_errors=True)
            return jsonify({"error": f"file too large (max {cfg['max_upload_mb']}MB)"}), 400
        if is_zip:
            try:
                safe_extract_zip(tmp, proj_dir)
            except zipfile.BadZipFile:
                shutil.rmtree(proj_dir, ignore_errors=True)
                return jsonify({"error": "invalid ZIP"}), 400
            except ValueError as e:
                shutil.rmtree(proj_dir, ignore_errors=True)
                return jsonify({"error": str(e)}), 400
            tmp.unlink()
        else:
            shutil.move(str(tmp), str(proj_dir / "main.py"))
        entry = detect_entry(proj_dir)
        if not entry:
            shutil.rmtree(proj_dir, ignore_errors=True)
            return jsonify({"error": "no entry point (main.py/bot.py/app.py/run.py/index.py)"}), 400
        mode = cfg["effective_mode"]
        is_admin_upload = bool(u["is_admin"])
        if is_admin_upload:
            approval_status = "approved"
        elif mode == "auto":
            approval_status = "approved"
        else:
            approval_status = "pending"
        try:
            cur = db.execute(
                "INSERT INTO projects(user_id,name,description,entry_point,directory,"
                "approval_status,original_filename,upload_size,submitted_at,file_ext,created_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (u["id"], name, desc, entry, str(proj_dir), approval_status,
                 f.filename, file_size, now_iso(),
                 "zip" if is_zip else "py", now_iso()))
            pid = cur.lastrowid
        except sqlite3.OperationalError as e:
            shutil.rmtree(proj_dir, ignore_errors=True)
            return jsonify({"error": f"DB insert failed: {e}"}), 500
        packages = resolve_packages(proj_dir)
        for pkg in packages:
            db.execute("INSERT INTO project_packages(project_id,package) VALUES(?,?)", (pid, pkg))
        db.execute("INSERT INTO deployment_logs(project_id,user_id,action,detail,success,created_at) VALUES(?,?,?,?,?,?)",
                  (pid, u["id"], "upload",
                   f"file={f.filename}, entry={entry}, pkgs={len(packages)}, approval={approval_status}",
                   1, now_iso()))
        log_approval(pid, None, None, approval_status,
                     "auto-approved" if approval_status == "approved" else "submitted",
                     cursor=db)
        db.commit()
        if approval_status == "pending":
            tg_notify(
                f"<blockquote>📤 <b>𝐍𝐄𝐖 𝐏𝐑𝐎𝐉𝐄𝐂𝐓 𝐒𝐔𝐁𝐌𝐈𝐒𝐒𝐈𝐎𝐍</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"👤 ᴜsᴇʀ: @{esc(u['username'])}\n"
                f"📦 ᴘʀᴏᴊᴇᴄᴛ: {esc(name)}\n"
                f"🆔 ᴘʀᴏᴊᴇᴄᴛ ɪᴅ: #{pid}\n"
                f"📄 ғɪʟᴇ: {esc(f.filename)}\n"
                f"📊 sᴛᴀᴛᴜs: ᴘᴇɴᴅɪɴɢ\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"⚡ ᴀᴡᴀɪᴛɪɴɢ ᴀᴅᴍɪɴ ʀᴇᴠɪᴇᴡ</blockquote>")
        else:
            tg_notify(f"<blockquote>📤 <b>𝐍𝐄𝐖 𝐏𝐑𝐎𝐉𝐄𝐂𝐓 (ᴀᴜᴛᴏ-ᴀᴘᴘʀᴏᴠᴇᴅ)</b>\n"
                      f"👤 {esc(u['username'])} · 📦 #{pid} {esc(name)}</blockquote>")
            tg_notify_user(u["id"],
                f"<blockquote>✅ <b>𝐘𝐨𝐮𝐫 𝐏𝐫𝐨𝐣𝐞𝐜𝐭 𝐈𝐬 𝐀𝐩𝐩𝐫𝐨𝐯𝐞𝐝</b>\n"
                f"📦 {esc(name)} (#{pid})\n"
                f"🚀 ᴅᴇᴘʟᴏʏᴍᴇɴᴛ ᴀᴠᴀɪʟᴀʙʟᴇ.</blockquote>")
        return jsonify({"ok": True, "project_id": pid, "entry_point": entry,
                        "detected_packages": packages, "approval_status": approval_status})
    except Exception as e:
        shutil.rmtree(proj_dir, ignore_errors=True)
        tb = traceback.format_exc()
        print("=" * 70); print("UPLOAD ERROR"); print("=" * 70)
        print(tb); print("=" * 70)
        return jsonify({"error": f"upload failed: {type(e).__name__}: {e}"}), 500


# ─────────────────────────────────────────────────────────────────────────────
# PROJECT MANAGER
# ─────────────────────────────────────────────────────────────────────────────
def own_project(pid, admin_ok=True):
    u = current_user()
    db = get_db()
    p = db.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p: abort(404)
    if p["user_id"] != u["id"] and not (admin_ok and u["is_admin"]):
        abort(403)
    return p


def assert_deployable(p):
    status = p["approval_status"] or "pending"
    if status != "approved":
        raise PermissionError(f"Project approval required (current: {status})")


@app.route("/project/<int:pid>")
@login_required
def page_project(pid):
    p = own_project(pid)
    u = current_user()
    db = get_db()
    pkgs = db.execute("SELECT * FROM project_packages WHERE project_id=?", (pid,)).fetchall()
    envs = db.execute("SELECT * FROM env_vars WHERE project_id=?", (pid,)).fetchall()
    files = sorted([str(x.relative_to(p["directory"])) for x in Path(p["directory"]).rglob("*") if x.is_file()])
    alive = manager.is_alive(pid)
    appr = p["approval_status"] or "pending"
    st = "running" if alive else (p["status"] or "stopped")
    deployable = (appr == "approved")
    deploy_lock = "" if deployable else "disabled"
    hint = approval_hint(appr, p["rejection_reason"])
    pkg_rows = "".join(
        f'<tr><td class="mono">{esc(r["package"])}</td>'
        f'<td>{"✓" if r["installed"] else "✗"}</td>'
        f'<td><button class="btn sm danger" onclick="delPkg({r["id"]})">✗</button></td></tr>'
        for r in pkgs
    ) or '<tr><td colspan="3" class="empty">ɴᴏ ᴘᴀᴄᴋᴀɢᴇs</td></tr>'
    env_rows = "".join(
        f'<tr><td class="mono">{esc(r["key"])}</td>'
        f'<td class="mono">{"•" * min(len(r["value"]), 20)}</td>'
        f'<td><button class="btn sm danger" onclick="delEnv({r["id"]})">✗</button></td></tr>'
        for r in envs
    ) or '<tr><td colspan="3" class="empty">ɴᴏ ᴠᴀʀs</td></tr>'
    file_rows = "".join(
        f'<tr><td class="mono">{esc(f)}</td>'
        f'<td><a href="/api/project/{pid}/file?path={esc(f)}">ᴇᴅɪᴛ</a> · '
        f'<button class="btn sm danger" onclick="delFile(\'{esc(f)}\')">✗</button></td></tr>'
        for f in files[:200]
    ) or '<tr><td colspan="2" class="empty">ɴᴏ ғɪʟᴇs</td></tr>'
    history = db.execute(
        "SELECT * FROM approval_history WHERE project_id=? ORDER BY id DESC", (pid,)).fetchall()
    history_rows = "".join(
        f'<tr><td class="muted mono">{esc(r["created_at"][:16])}</td>'
        f'<td>{esc(r["old_status"] or "—")} → <b>{esc(r["new_status"])}</b></td>'
        f'<td>{esc(r["notes"] or "")}</td></tr>' for r in history
    ) or '<tr><td colspan="3" class="empty">ɴᴏ ʜɪsᴛᴏʀʏ</td></tr>'
    body = f"""
    <div class="container">
    <div class="card">
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px">
        <div>
          <h1>{esc(p['name'])} {approval_badge(appr)}
            <span class="badge {st}">● {st.upper()}</span></h1>
          <div class="muted">{esc(p['description'] or '')}</div>
          <div class="muted mono" style="margin-top:6px">ᴇɴᴛʀʏ: {esc(p['entry_point'] or '—')} · ᴘɪᴅ: {p['pid'] or '—'}</div>
          <div class="muted" style="margin-top:6px">{esc(hint)}</div>
          {f'<div class="muted" style="margin-top:6px;color:var(--err)">📝 ʀᴇᴊᴇᴄᴛɪᴏɴ: {esc(p["rejection_reason"])}</div>' if p['rejection_reason'] else ''}
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          <button class="btn sm ok" onclick="act('start')" {'' if (not alive and deployable) else 'disabled'}>▶ sᴛᴀʀᴛ</button>
          <button class="btn sm ghost" onclick="act('stop')" {'' if alive else 'disabled'}>⏹ sᴛᴏᴘ</button>
          <button class="btn sm ghost" onclick="act('restart')" {deploy_lock}>🔄 ʀᴇsᴛᴀʀᴛ</button>
        </div>
      </div>
    </div>
    <div class="tab">
      <button class="on" onclick="tab('console',this)">📺 ᴄᴏɴsᴏʟᴇ</button>
      <button onclick="tab('pkgs',this)">📦 ᴘᴀᴄᴋᴀɢᴇs</button>
      <button onclick="tab('env',this)">🔐 ᴇɴᴠ</button>
      <button onclick="tab('files',this)">📁 ғɪʟᴇs</button>
      <button onclick="tab('history',this)">📋 ᴀᴘᴘʀᴏᴠᴀʟ</button>
    </div>
    <div id="p-console" class="pane on"><div class="card">
      <div style="display:flex;gap:8px;margin-bottom:12px">
        <button class="btn sm ok" onclick="installAll()" {deploy_lock}>📥 ɪɴsᴛᴀʟʟ ᴀʟʟ ᴘᴀᴄᴋᴀɢᴇs</button>
        <button class="btn sm ghost" onclick="clearLogs()">🗑 ᴄʟᴇᴀʀ ʟᴏɢs</button>
      </div>
      <div class="log" id="log">ᴄᴏɴɴᴇᴄᴛɪɴɢ...</div>
    </div></div>
    <div id="p-pkgs" class="pane"><div class="card">
      <table><tr><th>ᴘᴀᴄᴋᴀɢᴇ</th><th>ɪɴsᴛᴀʟʟᴇᴅ</th><th></th></tr>{pkg_rows}</table>
      <div style="margin-top:12px;display:flex;gap:8px">
        <input id="newpkg" placeholder="requests==2.31.0" style="flex:1" {deploy_lock}>
        <button class="btn sm" onclick="addPkg()" {deploy_lock}>+ ᴀᴅᴅ</button>
      </div>
      <div class="log" id="pip-log" style="margin-top:12px;display:none"></div>
    </div></div>
    <div id="p-env" class="pane"><div class="card">
      <table><tr><th>ᴋᴇʏ</th><th>ᴠᴀʟᴜᴇ</th><th></th></tr>{env_rows}</table>
      <div style="margin-top:12px;display:flex;gap:8px">
        <input id="ek" placeholder="KEY" style="flex:1">
        <input id="ev" placeholder="value" style="flex:2">
        <button class="btn sm" onclick="addEnv()">+ ᴀᴅᴅ</button>
      </div>
    </div></div>
    <div id="p-files" class="pane"><div class="card">
      <table><tr><th>ᴘᴀᴛʜ</th><th></th></tr>{file_rows}</table>
      <a href="/api/project/{pid}/download" class="btn sm ghost" style="margin-top:12px">⬇ ᴅᴏᴡɴʟᴏᴀᴅ ᴢɪᴘ</a>
    </div></div>
    <div id="p-history" class="pane"><div class="card">
      <table><tr><th>ᴛɪᴍᴇ</th><th>ᴛʀᴀɴsɪᴛɪᴏɴ</th><th>ɴᴏᴛᴇs</th></tr>{history_rows}</table>
    </div></div>
    </div>"""
    js = f"""
    function tab(id,el){{
      document.querySelectorAll('.pane').forEach(x=>x.classList.remove('on'));
      document.querySelectorAll('.tab button').forEach(x=>x.classList.remove('on'));
      document.getElementById('p-'+id).classList.add('on');el.classList.add('on');
    }}
    async function act(a){{
      try{{await api('POST','/api/project/{pid}/'+a);toast('ᴏᴋ');
        setTimeout(()=>location.reload(),800);}}catch(e){{toast(e.message,'err');}}
    }}
    async function installAll(){{
      const box=document.getElementById('pip-log');box.style.display='block';
      box.textContent='ᴄʀᴇᴀᴛɪɴɢ ᴠᴇɴᴠ & ɪɴsᴛᴀʟʟɪɴɢ...';
      try{{
        const r=await fetch('/api/project/{pid}/install-all',{{
          method:'POST',headers:{{'X-CSRF-Token':document.querySelector('meta[name="csrf"]').content}}
        }});
        if(!r.ok){{const e=await r.json().catch(()=>({{error:'http'+r.status}}));
          box.textContent='ᴇʀʀᴏʀ: '+(e.error||r.status);return;}}
        const reader=r.body.getReader();const dec=new TextDecoder();
        while(true){{const {{done,value}}=await reader.read();if(done)break;
          box.textContent+=dec.decode(value);box.scrollTop=box.scrollHeight;}}
        toast('ɪɴsᴛᴀʟʟ ᴄᴏᴍᴘʟᴇᴛᴇ');
        setTimeout(()=>location.reload(),1500);
      }}catch(e){{box.textContent='ᴇʀʀᴏʀ: '+e.message;}}
    }}
    async function addPkg(){{
      const p=document.getElementById('newpkg').value.trim();if(!p)return;
      try{{await api('POST','/api/project/{pid}/package',{{package:p}});
        toast('ɪɴsᴛᴀʟʟɪɴɢ '+p);setTimeout(()=>location.reload(),3000);
      }}catch(e){{toast(e.message,'err');}}
    }}
    async function delPkg(id){{
      if(!await confirmBox('ʀᴇᴍᴏᴠᴇ ᴘᴀᴄᴋᴀɢᴇ?'))return;
      try{{await api('DELETE','/api/project/{pid}/package/'+id);location.reload();
      }}catch(e){{toast(e.message,'err');}}
    }}
    async function addEnv(){{
      const k=document.getElementById('ek').value.trim();
      const v=document.getElementById('ev').value;
      if(!k)return toast('ᴋᴇʏ ʀᴇǫᴜɪʀᴇᴅ','err');
      try{{await api('POST','/api/project/{pid}/env',{{key:k,value:v}});
        toast('sᴀᴠᴇᴅ');setTimeout(()=>location.reload(),400);
      }}catch(e){{toast(e.message,'err');}}
    }}
    async function delEnv(id){{
      if(!await confirmBox('ᴅᴇʟᴇᴛᴇ ᴠᴀʀ?'))return;
      try{{await api('DELETE','/api/project/{pid}/env/'+id);location.reload();
      }}catch(e){{toast(e.message,'err');}}
    }}
    async function delFile(path){{
      if(!await confirmBox('ᴅᴇʟᴇᴛᴇ ғɪʟᴇ?'))return;
      try{{await api('DELETE','/api/project/{pid}/file?path='+encodeURIComponent(path));
        location.reload();}}catch(e){{toast(e.message,'err');}}
    }}
    async function clearLogs(){{
      if(!await confirmBox('ᴄʟᴇᴀʀ ʟᴏɢs?'))return;
      await api('POST','/api/project/{pid}/logs/clear');location.reload();
    }}
    const es = new EventSource('/api/project/{pid}/logs/stream');
    es.onmessage = e => {{
      const box = document.getElementById('log');
      box.textContent += e.data + '\\n';
      box.scrollTop = box.scrollHeight;
      if(box.textContent.length > 50000) box.textContent = box.textContent.slice(-40000);
    }};
    """
    return page(p["name"], body, user=u, extra_js=js)


@app.route("/api/project/<int:pid>/start", methods=["POST"])
@login_required
def api_start(pid):
    require_csrf()
    p = own_project(pid)
    try:
        assert_deployable(p)
    except PermissionError as e:
        return jsonify({"error": str(e)}), 403
    db = get_db()
    envs = {r["key"]: r["value"] for r in
           db.execute("SELECT key,value FROM env_vars WHERE project_id=?", (pid,))}
    try:
        proc = manager.start(pid, p["directory"], p["entry_point"], envs)
        db.execute("UPDATE projects SET status='running', pid=?, started_at=?, last_error=NULL WHERE id=?",
                  (proc.pid, now_iso(), pid))
        db.execute("INSERT INTO deployment_logs(project_id,user_id,action,success,created_at) VALUES(?,?,?,?,?)",
                  (pid, p["user_id"], "start", 1, now_iso()))
        db.commit()
        return jsonify({"ok": True, "pid": proc.pid})
    except Exception as e:
        db.execute("INSERT INTO deployment_logs(project_id,user_id,action,detail,success,created_at) VALUES(?,?,?,?,?,?)",
                  (pid, p["user_id"], "start", str(e)[:300], 0, now_iso()))
        db.execute("UPDATE projects SET status='failed', last_error=? WHERE id=?", (str(e)[:300], pid))
        db.commit()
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
    try:
        assert_deployable(p)
    except PermissionError as e:
        return jsonify({"error": str(e)}), 403
    manager.stop(pid)
    time.sleep(0.4)
    db = get_db()
    envs = {r["key"]: r["value"] for r in
           db.execute("SELECT key,value FROM env_vars WHERE project_id=?", (pid,))}
    try:
        proc = manager.start(pid, p["directory"], p["entry_point"], envs)
        db.execute("UPDATE projects SET status='running', pid=?, started_at=?, last_error=NULL WHERE id=?",
                  (proc.pid, now_iso(), pid))
        db.commit()
        return jsonify({"ok": True, "pid": proc.pid})
    except Exception as e:
        db.execute("UPDATE projects SET status='failed', last_error=? WHERE id=?", (str(e)[:300], pid))
        db.commit()
        return jsonify({"error": str(e)}), 500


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
                                    if line.strip():
                                        yield f"data: {line}\n\n"
                                        emitted = True
                    except Exception: pass
            time.sleep(0.5 if not emitted else 0.05)
    return Response(stream_with_context(gen()),
                   mimetype="text/event-stream",
                   headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.route("/api/project/<int:pid>/logs/clear", methods=["POST"])
@login_required
def api_log_clear(pid):
    require_csrf()
    own_project(pid)
    for name in ("stdout.log", "stderr.log"):
        f = LOGS_DIR / f"proj_{pid}" / name
        if f.exists():
            try: f.write_text("")
            except Exception: pass
    return jsonify({"ok": True})


@app.route("/api/project/<int:pid>/install-all", methods=["POST"])
@login_required
def api_install_all(pid):
    require_csrf()
    p = own_project(pid)
    try:
        assert_deployable(p)
    except PermissionError as e:
        return jsonify({"error": str(e)}), 403
    db = get_db()
    rows = db.execute("SELECT * FROM project_packages WHERE project_id=?", (pid,)).fetchall()
    pkgs = [r["package"] for r in rows]
    def stream():
        yield f"creating venv...\n"
        try:
            manager.ensure_venv(pid)
        except Exception as e:
            yield f"ERROR: {e}\n"; return
        yield f"venv ready\n"
        if not pkgs:
            yield "no packages to install\n"; return
        yield f"installing {len(pkgs)} packages...\n"
        py = manager.venv_python(pid)
        try:
            r = subprocess.Popen([str(py), "-m", "pip", "install", "--upgrade", "pip"],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in r.stdout: yield line
            r.wait()
        except Exception as e:
            yield f"pip upgrade: {e}\n"
        try:
            proc = subprocess.Popen([str(py), "-m", "pip", "install", "--no-input",
                                    "--disable-pip-version-check"] + pkgs,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, env={**os.environ, "PIP_NO_CACHE_DIR": "1"})
            for line in proc.stdout: yield line
            rc = proc.wait()
            ok = rc == 0
        except Exception as e:
            yield f"ERROR: {e}\n"; ok = False
        with db_ctx() as c:
            if ok:
                for r in rows:
                    c.execute("UPDATE project_packages SET installed=1, installed_at=? WHERE id=?",
                             (now_iso(), r["id"]))
            c.execute("INSERT INTO deployment_logs(project_id,user_id,action,detail,success,created_at) VALUES(?,?,?,?,?,?)",
                     (pid, p["user_id"], "pip_install", f"{len(pkgs)} pkgs", int(ok), now_iso()))
        yield f"\n=== DONE ({'OK' if ok else 'FAILED'}) ===\n"
    return Response(stream_with_context(stream()), mimetype="text/plain")


@app.route("/api/project/<int:pid>/package", methods=["POST"])
@login_required
def api_add_pkg(pid):
    require_csrf()
    p = own_project(pid)
    try:
        assert_deployable(p)
    except PermissionError as e:
        return jsonify({"error": str(e)}), 403
    d = request.get_json() or {}
    pkg = (d.get("package") or "").strip()
    if not re.match(r"^[a-zA-Z0-9_.\-=<>!~]+$", pkg):
        return jsonify({"error": "invalid package"}), 400
    db = get_db()
    db.execute("INSERT INTO project_packages(project_id,package) VALUES(?,?)", (pid, pkg))
    db.commit()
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
        return jsonify({"error": "key must be UPPER_SNAKE"}), 400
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
        abort(403, "path traversal")
    return target


@app.route("/api/project/<int:pid>/file")
@login_required
def api_file_get(pid):
    p = own_project(pid)
    rel = request.args.get("path", "")
    f = safe_join(p["directory"], rel)
    if not f.exists() or not f.is_file(): abort(404)
    if f.stat().st_size > 500_000:
        return jsonify({"error": "file too large (>500KB)"}), 400
    try: content = f.read_text(encoding="utf-8", errors="replace")
    except Exception as e: return jsonify({"error": str(e)}), 500
    return jsonify({"path": rel, "content": content})


@app.route("/api/project/<int:pid>/file", methods=["PUT"])
@login_required
def api_file_put(pid):
    require_csrf()
    p = own_project(pid)
    d = request.get_json() or {}
    rel = d.get("path", "")
    content = d.get("content", "")
    f = safe_join(p["directory"], rel)
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content, encoding="utf-8")
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/project/<int:pid>/file", methods=["DELETE"])
@login_required
def api_file_del(pid):
    require_csrf()
    p = own_project(pid)
    rel = request.args.get("path", "")
    f = safe_join(p["directory"], rel)
    try:
        if f.is_file(): f.unlink()
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/project/<int:pid>/download")
@login_required
def api_download(pid):
    p = own_project(pid)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in Path(p["directory"]).rglob("*"):
            if f.is_file():
                zf.write(f, f.relative_to(p["directory"]))
    buf.seek(0)
    return send_file(buf, mimetype="application/zip",
                     as_attachment=True, download_name=f"{p['name']}.zip")


# ─────────────────────────────────────────────────────────────────────────────
# SUPPORT
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/support")
@login_required
def page_support():
    u = current_user()
    db = get_db()
    tickets = db.execute("SELECT * FROM support_tickets WHERE user_id=? ORDER BY id DESC",
                        (u["id"],)).fetchall()
    rows = "".join(
        f'<tr><td>#{r["id"]}</td><td>{esc(r["subject"])}</td>'
        f'<td><span class="badge {"running" if r["status"]=="open" else "stopped"}">{r["status"]}</span></td>'
        f'<td><a href="/support/{r["id"]}">ᴠɪᴇᴡ</a></td></tr>' for r in tickets
    ) or '<tr><td colspan="4" class="empty">ɴᴏ ᴛɪᴄᴋᴇᴛs</td></tr>'
    body = f"""
    <div class="container">
    <div class="card">
      <h2>🎫 sᴜᴘᴘᴏʀᴛ</h2>
      <div style="margin-top:12px;display:flex;gap:8px">
        <input id="s" placeholder="sᴜʙᴊᴇᴄᴛ" style="flex:1">
        <button class="btn" onclick="newT()">+ ɴᴇᴡ</button>
      </div>
    </div>
    <div class="card">
      <table><tr><th>ɪᴅ</th><th>sᴜʙᴊᴇᴄᴛ</th><th>sᴛᴀᴛᴜs</th><th></th></tr>{rows}</table>
    </div>
    </div>"""
    js = """
    async function newT(){
      const s=document.getElementById('s').value.trim();
      if(!s)return toast('sᴜʙᴊᴇᴄᴛ ʀᴇǫᴜɪʀᴇᴅ','err');
      try{const d=await api('POST','/api/support/create',{subject:s});
        location.href='/support/'+d.ticket_id;}catch(e){toast(e.message,'err');}
    }"""
    return page("Support", body, user=u, extra_js=js)


@app.route("/support/<int:tid>")
@login_required
def page_ticket(tid):
    u = current_user()
    db = get_db()
    t = db.execute("SELECT * FROM support_tickets WHERE id=?", (tid,)).fetchone()
    if not t or (t["user_id"] != u["id"] and not u["is_admin"]): abort(403)
    msgs = db.execute("SELECT * FROM ticket_messages WHERE ticket_id=? ORDER BY id", (tid,)).fetchall()
    msg_html = "".join(
        f'<div class="card" style="background:{"rgba(180,92,255,.1)" if m["is_admin"] else "var(--bg2)"}">'
        f'<div class="muted">{"👑 ᴀᴅᴍɪɴ" if m["is_admin"] else "ʏᴏᴜ"} · {esc(m["created_at"][:16])}</div>'
        f'<div style="margin-top:6px;white-space:pre-wrap">{esc(m["message"])}</div></div>'
        for m in msgs
    ) or '<div class="empty">ɴᴏ ᴍᴇssᴀɢᴇs</div>'
    body = f"""
    <div class="container">
    <div class="card"><h2>#{tid}: {esc(t['subject'])}</h2>
      <div class="muted">sᴛᴀᴛᴜs: {t['status']}</div></div>
    {msg_html}
    <div class="card">
      <textarea id="m" placeholder="ᴛʏᴘᴇ ʀᴇᴘʟʏ..." rows="3"></textarea>
      <button class="btn" style="margin-top:10px" onclick="send()">sᴇɴᴅ →</button>
    </div>
    </div>"""
    js = f"""
    async function send(){{
      const m=document.getElementById('m').value.trim();if(!m)return;
      try{{await api('POST','/api/support/{tid}/message',{{message:m}});location.reload();
      }}catch(e){{toast(e.message,'err');}}
    }}"""
    return page("Ticket", body, user=u, extra_js=js)


@app.route("/api/support/create", methods=["POST"])
@login_required
def api_ticket_create():
    require_csrf()
    u = current_user()
    d = request.get_json() or {}
    s = (d.get("subject") or "").strip()[:200]
    if not s: return jsonify({"error": "subject required"}), 400
    db = get_db()
    cur = db.execute("INSERT INTO support_tickets(user_id,subject,created_at) VALUES(?,?,?)",
                    (u["id"], s, now_iso()))
    db.commit()
    return jsonify({"ok": True, "ticket_id": cur.lastrowid})


@app.route("/api/support/<int:tid>/message", methods=["POST"])
@login_required
def api_ticket_msg(tid):
    require_csrf()
    u = current_user()
    db = get_db()
    t = db.execute("SELECT * FROM support_tickets WHERE id=?", (tid,)).fetchone()
    if not t or (t["user_id"] != u["id"] and not u["is_admin"]): abort(403)
    d = request.get_json() or {}
    m = (d.get("message") or "").strip()
    if not m: return jsonify({"error": "message required"}), 400
    db.execute("INSERT INTO ticket_messages(ticket_id,sender_id,is_admin,message,created_at) VALUES(?,?,?,?,?)",
              (tid, u["id"], int(u["is_admin"]), m, now_iso()))
    db.commit()
    return jsonify({"ok": True})


# ─────────────────────────────────────────────────────────────────────────────
# ADMIN PANEL
# ─────────────────────────────────────────────────────────────────────────────
ADMIN_NAV = [
    ("Overview",         "/admin",                "📊"),
    ("Users Management", "/admin/users",          "👥"),
    ("Project Management","/admin/projects",      "📦"),
    ("Upload Approvals", "/admin/approvals",      "🛡️"),
    ("Pending Requests", "/admin/approvals?status=pending", "🟡"),
    ("Approved Projects","/admin/approvals?status=approved","🟢"),
    ("Rejected Projects","/admin/approvals?status=rejected","🔴"),
    ("Upload Settings",  "/admin/settings",       "⚙️"),
    ("System Settings",  "/admin/system",         "🔧"),
    ("Activity Logs",    "/admin/activity",       "📜"),
    ("Security Logs",    "/admin/security",       "🔐"),
    ("Telegram Notifications","/admin/telegram",  "📨"),
]


def admin_page(title, content, active_path, user):
    links = ""
    for label, href, icon in ADMIN_NAV:
        on = "on" if href.split("?")[0] == active_path else ""
        links += f'<a href="{href}" class="{on}"><span>{icon}</span>{esc(label)}</a>'
    admin_nav = f"""
    <div class="nav">
      <span class="brand">⚡ ᴀᴅᴍɪɴ ᴘᴀɴᴇʟ · ᴠ3</span>
      <div class="spacer"></div>
      <a href="/dashboard">ᴜsᴇʀ ᴅᴀsʜʙᴏᴀʀᴅ</a>
      <span class="muted">@{esc(user['username'])}</span>
      <button class="btn ghost sm" onclick="doLogout()">ʟᴏɢᴏᴜᴛ</button>
    </div>"""
    body = f"""
    <div class="admin-wrap">
      <div class="admin-side">
        <div class="sect">Navigation</div>
        {links}
      </div>
      <div class="admin-main">
        <h1 style="margin-bottom:20px">{title}</h1>
        {content}
      </div>
    </div>"""
    return page(title, body, user=user, nav_override=admin_nav)


@app.route("/admin")
@login_required
@admin_required
def page_admin():
    u = current_user()
    db = get_db()
    stats = {
        "users":      db.execute("SELECT COUNT(*) c FROM users").fetchone()["c"],
        "projects":   db.execute("SELECT COUNT(*) c FROM projects").fetchone()["c"],
        "pending":    db.execute("SELECT COUNT(*) c FROM projects WHERE approval_status='pending'").fetchone()["c"],
        "approved":   db.execute("SELECT COUNT(*) c FROM projects WHERE approval_status='approved'").fetchone()["c"],
        "rejected":   db.execute("SELECT COUNT(*) c FROM projects WHERE approval_status='rejected'").fetchone()["c"],
        "suspended":  db.execute("SELECT COUNT(*) c FROM users WHERE suspended=1").fetchone()["c"],
        "uploads":    db.execute("SELECT COUNT(*) c FROM projects").fetchone()["c"],
    }
    stats["running"] = len([pid for pid in list(manager.procs) if manager.is_alive(pid)])
    cpu = ram = disk = 0
    if PSUTIL:
        try:
            cpu = psutil.cpu_percent(0.1); ram = psutil.virtual_memory().percent
            disk = psutil.disk_usage("/").percent
        except Exception: pass
    content = f"""
    <div class="grid g4" style="margin-bottom:20px">
      <div class="stat"><div class="v">{stats['users']}</div><div class="l">𝐓ᴏᴛᴀʟ 𝐔sᴇʀs</div></div>
      <div class="stat"><div class="v">{stats['projects']}</div><div class="l">𝐓ᴏᴛᴀʟ 𝐏ʀᴏᴊᴇᴄᴛs</div></div>
      <div class="stat"><div class="v">{stats['pending']}</div><div class="l">𝐏ᴇɴᴅɪɴɢ 𝐀ᴘᴘʀᴏᴠᴀʟs</div></div>
      <div class="stat"><div class="v">{stats['approved']}</div><div class="l">𝐀ᴘᴘʀᴏᴠᴇᴅ</div></div>
    </div>
    <div class="grid g4" style="margin-bottom:20px">
      <div class="stat"><div class="v">{stats['rejected']}</div><div class="l">𝐑ᴇᴊᴇᴄᴛᴇᴅ</div></div>
      <div class="stat"><div class="v">{stats['running']}</div><div class="l">𝐑ᴜɴɴɪɴɢ</div></div>
      <div class="stat"><div class="v">{stats['suspended']}</div><div class="l">𝐒ᴜsᴘᴇɴᴅᴇᴅ 𝐔sᴇʀs</div></div>
      <div class="stat"><div class="v">{stats['uploads']}</div><div class="l">𝐓ᴏᴛᴀʟ 𝐔ᴘʟᴏᴀᴅs</div></div>
    </div>
    <div class="grid g2">
      <div class="stat"><div class="v">{cpu:.1f}%</div><div class="l">ᴄᴘᴜ</div></div>
      <div class="stat"><div class="v">{ram:.1f}%</div><div class="l">ʀᴀᴍ</div></div>
      <div class="stat"><div class="v">{disk:.1f}%</div><div class="l">ᴅɪsᴋ</div></div>
    </div>
    <div style="margin-top:24px;display:flex;gap:10px;flex-wrap:wrap">
      <a class="btn" href="/admin/approvals?status=pending">🛡️ ʀᴇᴠɪᴇᴡ ᴘᴇɴᴅɪɴɢ ({stats['pending']})</a>
      <a class="btn ghost" href="/admin/settings">⚙️ ᴜᴘʟᴏᴀᴅ sᴇᴛᴛɪɴɢs</a>
      <a class="btn ghost" href="/admin/users">👥 ᴜsᴇʀs</a>
    </div>"""
    return admin_page("📊 𝐎ᴠᴇʀᴠɪᴇᴡ", content, "/admin", u)


@app.route("/admin/users")
@login_required
@admin_required
def page_admin_users():
    u = current_user()
    db = get_db()
    q = (request.args.get("q") or "").strip()
    where = "WHERE username LIKE ?" if q else ""
    args = (f"%{q}%",) if q else ()
    users = db.execute(f"SELECT * FROM users {where} ORDER BY id DESC LIMIT 500", args).fetchall()
    rows = "".join(
        f'<tr><td>{r["id"]}</td><td>{esc(r["username"])}</td><td>{esc(r["email"] or "")}</td>'
        f'<td>{r["plan"]}</td><td>{"👑" if r["is_admin"] else "—"}</td>'
        f'<td>{"🚫" if r["suspended"] else "✓"}</td>'
        f'<td class="mono">{(r["created_at"] or "")[:10]}</td>'
        f'<td>'
        f'<button class="btn sm ghost" onclick="susp({r["id"]})">{"ᴜɴsᴜsᴘ" if r["suspended"] else "sᴜsᴘ"}</button> '
        f'<button class="btn sm ghost" onclick="tgglAdmin({r["id"]})">{"ᴅᴇᴍᴏᴛᴇ" if r["is_admin"] else "ᴘʀᴏᴍᴏᴛᴇ"}</button> '
        f'<button class="btn sm danger" onclick="delU({r["id"]})">ᴅᴇʟ</button>'
        f'</td></tr>' for r in users
    ) or '<tr><td colspan="8" class="empty">ɴᴏ ᴜsᴇʀs</td></tr>'
    content = f"""
    <div class="card">
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <input id="q" placeholder="sᴇᴀʀᴄʜ ᴜsᴇʀɴᴀᴍᴇ" value="{esc(q)}" style="flex:1;min-width:200px">
        <button class="btn" onclick="location.href='/admin/users?q='+encodeURIComponent(document.getElementById('q').value)">sᴇᴀʀᴄʜ</button>
      </div>
    </div>
    <div class="card">
      <div style="overflow-x:auto"><table>
        <tr><th>ɪᴅ</th><th>ᴜsᴇʀ</th><th>ᴇᴍᴀɪʟ</th><th>ᴘʟᴀɴ</th><th>ᴀᴅᴍ</th><th>sᴛᴀᴛ</th><th>ᴄʀᴇᴀᴛᴇᴅ</th><th></th></tr>
        {rows}
      </table></div>
    </div>"""
    js = """
    async function susp(id){
      try{await api('POST','/api/admin/user/'+id+'/suspend');location.reload();}
      catch(e){toast(e.message,'err');}
    }
    async function tgglAdmin(id){
      try{await api('POST','/api/admin/user/'+id+'/toggle-admin');location.reload();}
      catch(e){toast(e.message,'err');}
    }
    async function delU(id){
      if(!await confirmBox('ᴅᴇʟᴇᴛᴇ ᴜsᴇʀ & ᴀʟʟ ᴘʀᴏᴊᴇᴄᴛs?'))return;
      try{await api('DELETE','/api/admin/user/'+id);location.reload();}
      catch(e){toast(e.message,'err');}
    }"""
    return admin_page("👥 𝐔sᴇʀs 𝐌ᴀɴᴀɢᴇᴍᴇɴᴛ", content, "/admin/users", u)


@app.route("/admin/projects")
@login_required
@admin_required
def page_admin_projects():
    u = current_user()
    db = get_db()
    projects = db.execute(
        "SELECT p.*, u.username FROM projects p JOIN users u ON u.id=p.user_id "
        "ORDER BY p.id DESC LIMIT 500").fetchall()
    rows = "".join(
        f'<tr><td>#{r["id"]}</td><td>{esc(r["name"])}<br><span class="muted mono">{esc(r["original_filename"] or "")}</span></td>'
        f'<td>@{esc(r["username"])}</td><td>{approval_badge(r["approval_status"])}</td>'
        f'<td><span class="badge {"running" if manager.is_alive(r["id"]) else "stopped"}">{(r["status"] or "stopped")}</span></td>'
        f'<td class="mono">{(r["submitted_at"] or r["created_at"] or "")[:10]}</td>'
        f'<td><a href="/project/{r["id"]}" class="btn sm ghost">ᴠɪᴇᴡ</a></td></tr>' for r in projects
    ) or '<tr><td colspan="7" class="empty">ɴᴏ ᴘʀᴏᴊᴇᴄᴛs</td></tr>'
    content = f"""
    <div class="card">
      <div style="overflow-x:auto"><table>
        <tr><th>ɪᴅ</th><th>ᴘʀᴏᴊᴇᴄᴛ</th><th>ᴜsᴇʀ</th><th>ᴀᴘᴘʀᴏᴠᴀʟ</th><th>ʀᴜɴᴛɪᴍᴇ</th><th>sᴜʙᴍɪᴛᴛᴇᴅ</th><th></th></tr>
        {rows}
      </table></div>
    </div>"""
    return admin_page("📦 𝐏ʀᴏᴊᴇᴄᴛ 𝐌ᴀɴᴀɢᴇᴍᴇɴᴛ", content, "/admin/projects", u)


@app.route("/admin/approvals")
@login_required
@admin_required
def page_admin_approvals():
    u = current_user()
    db = get_db()
    status_filter = request.args.get("status") or "pending"
    if status_filter not in ("pending", "approved", "rejected", "suspended", "all"):
        status_filter = "pending"
    if status_filter == "all":
        projects = db.execute(
            "SELECT p.*, u.username FROM projects p JOIN users u ON u.id=p.user_id "
            "ORDER BY p.id DESC LIMIT 500").fetchall()
    else:
        projects = db.execute(
            "SELECT p.*, u.username FROM projects p JOIN users u ON u.id=p.user_id "
            "WHERE p.approval_status=? ORDER BY p.id DESC LIMIT 500",
            (status_filter,)).fetchall()
    rows = "".join(render_approval_row(r) for r in projects) or \
           f'<tr><td colspan="8" class="empty">ɴᴏ {status_filter} sᴜʙᴍɪssɪᴏɴs</td></tr>'
    content = f"""
    <div class="card">
      <div class="tab" style="margin:0">
        <button class="{'on' if status_filter=='pending' else ''}" onclick="location.href='?status=pending'">🟡 𝐏ᴇɴᴅɪɴɢ</button>
        <button class="{'on' if status_filter=='approved' else ''}" onclick="location.href='?status=approved'">🟢 𝐀ᴘᴘʀᴏᴠᴇᴅ</button>
        <button class="{'on' if status_filter=='rejected' else ''}" onclick="location.href='?status=rejected'">🔴 𝐑ᴇᴊᴇᴄᴛᴇᴅ</button>
        <button class="{'on' if status_filter=='suspended' else ''}" onclick="location.href='?status=suspended'">⛔ 𝐒ᴜsᴘᴇɴᴅᴇᴅ</button>
        <button class="{'on' if status_filter=='all' else ''}" onclick="location.href='?status=all'">📋 𝐀ʟʟ</button>
      </div>
    </div>
    <div class="card">
      <div style="overflow-x:auto"><table>
        <tr><th>ɪᴅ</th><th>ᴘʀᴏᴊᴇᴄᴛ</th><th>ᴜsᴇʀ</th><th>ғɪʟᴇ</th><th>sɪᴢᴇ</th><th>sᴜʙᴍɪᴛᴛᴇᴅ</th><th>sᴛᴀᴛᴜs</th><th>ᴀᴄᴛɪᴏɴs</th></tr>
        {rows}
      </table></div>
    </div>"""
    js = """
    async function approve(id){
      if(!await confirmBox('𝐀ᴘᴘʀᴏᴠᴇ ᴘʀᴏᴊᴇᴄᴛ #'+id+'?'))return;
      try{await api('POST','/api/admin/approvals/'+id+'/approve',{});
        toast('ᴀᴘᴘʀᴏᴠᴇᴅ');location.reload();}catch(e){toast(e.message,'err');}
    }
    async function reject(id){
      const reason=prompt('𝐑ᴇᴊᴇᴄᴛɪᴏɴ ʀᴇᴀsᴏɴ:');if(!reason)return;
      try{await api('POST','/api/admin/approvals/'+id+'/reject',{reason:reason});
        toast('ʀᴇᴊᴇᴄᴛᴇᴅ');location.reload();}catch(e){toast(e.message,'err');}
    }
    async function suspendP(id){
      if(!await confirmBox('𝐒ᴜsᴘᴇɴᴅ ᴘʀᴏᴊᴇᴄᴛ #'+id+'?'))return;
      try{await api('POST','/api/admin/approvals/'+id+'/suspend',{});
        toast('sᴜsᴘᴇɴᴅᴇᴅ');location.reload();}catch(e){toast(e.message,'err');}
    }
    async function notes(id){
      const n=prompt('𝐀ᴅᴍɪɴ ʀᴇᴠɪᴇᴡ ɴᴏᴛᴇs:');if(n===null)return;
      try{await api('POST','/api/admin/approvals/'+id+'/notes',{notes:n});
        toast('sᴀᴠᴇᴅ');location.reload();}catch(e){toast(e.message,'err');}
    }
    async function delP(id){
      if(!await confirmBox('𝐃ᴇʟᴇᴛᴇ ᴘʀᴏᴊᴇᴄᴛ #'+id+' ᴘᴇʀᴍᴀɴᴇɴᴛʟʏ?'))return;
      try{await api('DELETE','/api/admin/projects/'+id);location.reload();}
      catch(e){toast(e.message,'err');}
    }"""
    return admin_page("🛡️ 𝐀ᴅᴍɪɴ 𝐀ᴘᴘʀᴏᴠᴀʟ 𝐏ᴀɴᴇʟ", content, "/admin/approvals", u)


def render_approval_row(r):
    size_kb = (r["upload_size"] or 0) / 1024
    return f"""
    <tr>
      <td>#{r['id']}</td>
      <td>{esc(r['name'])}<br><span class="muted">{esc(r['description'] or '')}</span></td>
      <td>@{esc(r['username'])}<br><span class="muted">ᴜsᴇʀ ɪᴅ {r['user_id']}</span></td>
      <td class="mono">{esc(r['original_filename'] or '—')}</td>
      <td>{size_kb:.1f} ᴋʙ</td>
      <td class="mono">{(r['submitted_at'] or r['created_at'] or '')[:16]}</td>
      <td>{approval_badge(r['approval_status'])}</td>
      <td>
        <button class="btn sm ok" onclick="approve({r['id']})">✅</button>
        <button class="btn sm danger" onclick="reject({r['id']})">❌</button>
        <button class="btn sm ghost" onclick="suspendP({r['id']})">⛔</button>
        <button class="btn sm ghost" onclick="notes({r['id']})">📝</button>
        <button class="btn sm danger" onclick="delP({r['id']})">🗑</button>
        <a class="btn sm ghost" href="/project/{r['id']}">👁</a>
      </td>
    </tr>"""


@app.route("/api/admin/approvals/<int:pid>/approve", methods=["POST"])
@login_required
@admin_required
def api_admin_approve(pid):
    require_csrf()
    db = get_db()
    p = db.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p: return jsonify({"error": "not found"}), 404
    db.execute("UPDATE projects SET approval_status='approved', reviewed_by=?, reviewed_at=?, rejection_reason=NULL WHERE id=?",
              (current_user()["id"], now_iso(), pid))
    log_approval(pid, current_user()["id"], p["approval_status"], "approved", None, cursor=db)
    log_admin_action(current_user()["id"], "approve_project", pid, cursor=db)
    db.commit()
    tg_notify_user(p["user_id"],
        f"<blockquote>✅ <b>𝐘𝐨𝐮𝐫 𝐏𝐫𝐨𝐣𝐞𝐜𝐭 𝐈𝐬 𝐀𝐩𝐩𝐫𝐨𝐯𝐞𝐝</b>\n"
        f"📦 {esc(p['name'])} (#{pid})\n"
        f"🚀 ᴅᴇᴘʟᴏʏᴍᴇɴᴛ ᴀᴠᴀɪʟᴀʙʟᴇ.</blockquote>")
    return jsonify({"ok": True})


@app.route("/api/admin/approvals/<int:pid>/reject", methods=["POST"])
@login_required
@admin_required
def api_admin_reject(pid):
    require_csrf()
    d = request.get_json() or {}
    reason = (d.get("reason") or "").strip()[:500]
    if not reason: return jsonify({"error": "reason required"}), 400
    db = get_db()
    p = db.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p: return jsonify({"error": "not found"}), 404
    manager.stop(pid, force=True)
    db.execute("UPDATE projects SET approval_status='rejected', reviewed_by=?, reviewed_at=?, "
              "rejection_reason=?, status='stopped', pid=NULL WHERE id=?",
              (current_user()["id"], now_iso(), reason, pid))
    log_approval(pid, current_user()["id"], p["approval_status"], "rejected", reason, cursor=db)
    log_admin_action(current_user()["id"], "reject_project", pid, cursor=db)
    db.commit()
    tg_notify_user(p["user_id"],
        f"<blockquote>❌ <b>𝐏𝐫𝐨𝐣𝐞𝐜𝐭 𝐑𝐞𝐣𝐞𝐜𝐭𝐞𝐝</b>\n"
        f"📦 {esc(p['name'])} (#{pid})\n"
        f"📝 ʀᴇᴀsᴏɴ: {esc(reason)}</blockquote>")
    return jsonify({"ok": True})


@app.route("/api/admin/approvals/<int:pid>/suspend", methods=["POST"])
@login_required
@admin_required
def api_admin_suspend_project(pid):
    require_csrf()
    db = get_db()
    p = db.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p: return jsonify({"error": "not found"}), 404
    manager.stop(pid, force=True)
    db.execute("UPDATE projects SET approval_status='suspended', reviewed_by=?, reviewed_at=?, "
              "status='stopped', pid=NULL WHERE id=?",
              (current_user()["id"], now_iso(), pid))
    log_approval(pid, current_user()["id"], p["approval_status"], "suspended", None, cursor=db)
    log_admin_action(current_user()["id"], "suspend_project", pid, cursor=db)
    db.commit()
    tg_notify_user(p["user_id"],
        f"<blockquote>⛔ <b>𝐏𝐫𝐨𝐣𝐞𝐜𝐭 𝐒𝐮𝐬𝐩𝐞𝐧𝐝𝐞𝐝</b>\n"
        f"📦 {esc(p['name'])} (#{pid})\n"
        f"ᴄᴏɴᴛᴀᴄᴛ ᴀᴅᴍɪɴ ғᴏʀ ᴅᴇᴛᴀɪʟs.</blockquote>")
    return jsonify({"ok": True})


@app.route("/api/admin/approvals/<int:pid>/notes", methods=["POST"])
@login_required
@admin_required
def api_admin_notes(pid):
    require_csrf()
    d = request.get_json() or {}
    notes = (d.get("notes") or "").strip()[:1000]
    db = get_db()
    db.execute("UPDATE projects SET review_notes=? WHERE id=?", (notes, pid))
    log_admin_action(current_user()["id"], "update_notes", pid, cursor=db)
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/admin/projects/<int:pid>", methods=["DELETE"])
@login_required
@admin_required
def api_admin_delete_project(pid):
    require_csrf()
    db = get_db()
    p = db.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not p: return jsonify({"error": "not found"}), 404
    manager.stop(pid, force=True)
    shutil.rmtree(p["directory"], ignore_errors=True)
    shutil.rmtree(VENVS_DIR / f"proj_{pid}", ignore_errors=True)
    shutil.rmtree(LOGS_DIR / f"proj_{pid}", ignore_errors=True)
    db.execute("DELETE FROM projects WHERE id=?", (pid,))
    log_admin_action(current_user()["id"], "delete_project", pid, cursor=db)
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/admin/user/<int:uid>/suspend", methods=["POST"])
@login_required
@admin_required
def api_admin_suspend_user(uid):
    require_csrf()
    db = get_db()
    row = db.execute("SELECT suspended FROM users WHERE id=?", (uid,)).fetchone()
    if not row: return jsonify({"error": "not found"}), 404
    new = 0 if row["suspended"] else 1
    db.execute("UPDATE users SET suspended=? WHERE id=?", (new, uid))
    if new:
        for p in db.execute("SELECT id FROM projects WHERE user_id=?", (uid,)).fetchall():
            manager.stop(p["id"], force=True)
    log_admin_action(current_user()["id"], "suspend_user" if new else "unsuspend_user", uid, cursor=db)
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/admin/user/<int:uid>/toggle-admin", methods=["POST"])
@login_required
@admin_required
def api_admin_toggle_admin(uid):
    require_csrf()
    if uid == session["user_id"]:
        return jsonify({"error": "cannot change own admin status"}), 400
    db = get_db()
    row = db.execute("SELECT is_admin FROM users WHERE id=?", (uid,)).fetchone()
    if not row: return jsonify({"error": "not found"}), 404
    new = 0 if row["is_admin"] else 1
    db.execute("UPDATE users SET is_admin=? WHERE id=?", (new, uid))
    log_admin_action(current_user()["id"], "toggle_admin", uid, cursor=db)
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/admin/user/<int:uid>", methods=["DELETE"])
@login_required
@admin_required
def api_admin_del_user(uid):
    require_csrf()
    if uid == session["user_id"]: return jsonify({"error": "cannot delete self"}), 400
    db = get_db()
    for p in db.execute("SELECT id,directory FROM projects WHERE user_id=?", (uid,)).fetchall():
        manager.stop(p["id"], force=True)
        shutil.rmtree(p["directory"], ignore_errors=True)
        shutil.rmtree(VENVS_DIR / f"proj_{p['id']}", ignore_errors=True)
    db.execute("DELETE FROM users WHERE id=?", (uid,))
    log_admin_action(current_user()["id"], "delete_user", uid, cursor=db)
    db.commit()
    return jsonify({"ok": True})


@app.route("/admin/settings")
@login_required
@admin_required
def page_admin_settings():
    u = current_user()
    cfg = upload_config()
    content = f"""
    <div class="card">
      <h2>⚙️ 𝐔ᴘʟᴏᴀᴅ 𝐒ʏsᴛᴇᴍ</h2>
      <div class="grid g2" style="margin-top:14px">
        {toggle_html("sw_upload", "Upload System", "Master switch", cfg["upload_enabled"])}
        {toggle_html("sw_new", "New User Upload", "First upload allowed", cfg["new_user_upload"])}
        {toggle_html("sw_existing", "Existing User Upload", "Additional uploads", cfg["existing_user_upload"])}
      </div>
    </div>
    <div class="card">
      <h2>🛡️ 𝐀ᴘᴘʀᴏᴠᴀʟ 𝐒ʏsᴛᴇᴍ</h2>
      <div class="grid g2" style="margin-top:14px">
        {toggle_html("sw_appr_req", "Approval Required", "Any approval workflow", cfg["approval_required"])}
        {toggle_html("sw_auto", "Auto Approval", "Auto-approve eligible uploads", cfg["auto_approval"])}
        {toggle_html("sw_manual", "Manual Approval", "Require admin action", cfg["manual_approval"])}
      </div>
      <div class="muted" style="margin-top:12px">
        <b>Effective mode:</b> <code>{cfg['effective_mode']}</code>
      </div>
    </div>
    <div class="card">
      <h2>📄 𝐅ɪʟᴇ 𝐂ᴏɴᴛʀᴏʟs</h2>
      <div class="grid g2" style="margin-top:14px">
        {toggle_html("sw_py", "Python File Upload", "Allow .py files", cfg["python_enabled"])}
        {toggle_html("sw_zip", "ZIP File Upload", "Allow .zip files", cfg["zip_enabled"])}
      </div>
      <div class="grid g2" style="margin-top:14px">
        <div><label class="muted">Maximum Upload Size (MB)</label>
          <input id="in_maxmb" type="number" value="{cfg['max_upload_mb']}"></div>
        <div><label class="muted">Maximum Projects Per User</label>
          <input id="in_maxproj" type="number" value="{cfg['max_projects']}"></div>
        <div><label class="muted">Pending Submission Limit</label>
          <input id="in_pend" type="number" value="{cfg['pending_limit']}"></div>
      </div>
    </div>
    <div style="display:flex;gap:10px">
      <button class="btn" onclick="saveAll()">💾 𝐒ᴀᴠᴇ 𝐀ʟʟ 𝐒ᴇᴛᴛɪɴɢs</button>
    </div>"""
    js = f"""
    const S = {{
      sw_upload: {str(cfg['upload_enabled']).lower()},
      sw_new: {str(cfg['new_user_upload']).lower()},
      sw_existing: {str(cfg['existing_user_upload']).lower()},
      sw_appr_req: {str(cfg['approval_required']).lower()},
      sw_auto: {str(cfg['auto_approval']).lower()},
      sw_manual: {str(cfg['manual_approval']).lower()},
      sw_py: {str(cfg['python_enabled']).lower()},
      sw_zip: {str(cfg['zip_enabled']).lower()},
    }};
    for(const id in S){{
      const el=document.getElementById(id);
      if(S[id]) el.classList.add('on');
      el.onclick=()=>el.classList.toggle('on');
    }}
    async function saveAll(){{
      const get=id=>document.getElementById(id).classList.contains('on')?'1':'0';
      const body={{
        upload_system_enabled: get('sw_upload'),
        new_user_upload_enabled: get('sw_new'),
        existing_user_upload_enabled: get('sw_existing'),
        approval_required: get('sw_appr_req'),
        auto_approval_enabled: get('sw_auto'),
        manual_approval_enabled: get('sw_manual'),
        python_upload_enabled: get('sw_py'),
        zip_upload_enabled: get('sw_zip'),
        max_upload_mb: document.getElementById('in_maxmb').value,
        max_projects_per_user: document.getElementById('in_maxproj').value,
        pending_submission_limit: document.getElementById('in_pend').value,
      }};
      try{{await api('POST','/api/admin/upload-settings',body);toast('sᴀᴠᴇᴅ');location.reload();}}
      catch(e){{toast(e.message,'err');}}
    }}"""
    return admin_page("⚙️ 𝐔ᴘʟᴏᴀᴅ 𝐒ᴇᴛᴛɪɴɢs", content, "/admin/settings", u)


def toggle_html(el_id, label, sub, on):
    on_cls = "on" if on else ""
    return f"""
    <div class="toggle">
      <div class="lbl">{esc(label)}<small>{esc(sub)}</small></div>
      <div class="sw {on_cls}" id="{el_id}"></div>
    </div>"""


@app.route("/api/admin/upload-settings", methods=["POST"])
@login_required
@admin_required
def api_admin_upload_settings():
    require_csrf()
    d = request.get_json() or {}
    allowed_keys = {
        "upload_system_enabled", "new_user_upload_enabled", "existing_user_upload_enabled",
        "approval_required", "auto_approval_enabled", "manual_approval_enabled",
        "python_upload_enabled", "zip_upload_enabled",
        "max_upload_mb", "max_projects_per_user", "pending_submission_limit",
    }
    db = get_db()
    for k in allowed_keys:
        if k in d:
            db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (k, str(d[k])))
    log_admin_action(current_user()["id"], "update_upload_settings",
                     ",".join(f"{k}={d.get(k)}" for k in sorted(d)), cursor=db)
    db.commit()
    return jsonify({"ok": True})


@app.route("/admin/system")
@login_required
@admin_required
def page_admin_system():
    u = current_user()
    s = {r["key"]: r["value"] for r in get_db().execute("SELECT key,value FROM settings")}
    content = f"""
    <div class="card">
      <h2>🔧 𝐒ʏsᴛᴇᴍ 𝐒ᴇᴛᴛɪɴɢs</h2>
      <div style="margin-top:12px"><label class="muted">sɪᴛᴇ ɴᴀᴍᴇ</label>
        <input id="sn" value="{esc(s.get('site_name',''))}"></div>
      <div style="margin-top:12px"><label class="muted">ᴛᴀɢʟɪɴᴇ</label>
        <input id="st" value="{esc(s.get('tagline',''))}"></div>
      <div style="margin-top:12px"><label class="muted">ᴀɴɴᴏᴜɴᴄᴇᴍᴇɴᴛ</label>
        <input id="sa" value="{esc(s.get('announcement',''))}"></div>
      <label style="display:flex;gap:8px;margin-top:12px;align-items:center">
        <input type="checkbox" id="sm" {'checked' if s.get('maintenance')=='1' else ''} style="width:auto">
        ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ᴍᴏᴅᴇ</label>
      <button class="btn" style="margin-top:16px" onclick="saveSettings()">💾 sᴀᴠᴇ</button>
    </div>"""
    js = """
    async function saveSettings(){
      const d={site_name:document.getElementById('sn').value,
               tagline:document.getElementById('st').value,
               announcement:document.getElementById('sa').value,
               maintenance:document.getElementById('sm').checked?'1':'0'};
      try{await api('POST','/api/admin/settings',d);toast('sᴀᴠᴇᴅ');location.reload();}
      catch(e){toast(e.message,'err');}
    }"""
    return admin_page("🔧 𝐒ʏsᴛᴇᴍ 𝐒ᴇᴛᴛɪɴɢs", content, "/admin/system", u)


@app.route("/api/admin/settings", methods=["POST"])
@login_required
@admin_required
def api_admin_settings():
    require_csrf()
    d = request.get_json() or {}
    db = get_db()
    for k in ("site_name","tagline","announcement","maintenance"):
        if k in d:
            db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (k, str(d[k])))
    db.commit()
    return jsonify({"ok": True})


@app.route("/admin/activity")
@login_required
@admin_required
def page_admin_activity():
    u = current_user()
    db = get_db()
    rows = db.execute(
        "SELECT a.*, u.username FROM admin_logs a LEFT JOIN users u ON u.id=a.admin_id "
        "ORDER BY a.id DESC LIMIT 500").fetchall()
    html = "".join(
        f'<tr><td>{r["id"]}</td><td>@{esc(r["username"] or "system")}</td>'
        f'<td>{esc(r["action"])}</td><td class="mono">{esc(r["target"] or "")}</td>'
        f'<td class="mono">{esc(r["created_at"][:16])}</td></tr>' for r in rows
    ) or '<tr><td colspan="5" class="empty">ɴᴏ ᴀᴄᴛɪᴠɪᴛʏ</td></tr>'
    content = f"""
    <div class="card"><div style="overflow-x:auto"><table>
      <tr><th>ɪᴅ</th><th>ᴀᴅᴍɪɴ</th><th>ᴀᴄᴛɪᴏɴ</th><th>ᴛᴀʀɢᴇᴛ</th><th>ᴛɪᴍᴇ</th></tr>
      {html}
    </table></div></div>"""
    return admin_page("📜 𝐀ᴄᴛɪᴠɪᴛʏ 𝐋ᴏɢs", content, "/admin/activity", u)


@app.route("/admin/security")
@login_required
@admin_required
def page_admin_security():
    u = current_user()
    db = get_db()
    rows = db.execute(
        "SELECT * FROM approval_history ORDER BY id DESC LIMIT 500").fetchall()
    html = "".join(
        f'<tr><td>{r["id"]}</td><td>#{r["project_id"]}</td>'
        f'<td>{esc(r["old_status"] or "—")} → <b>{esc(r["new_status"])}</b></td>'
        f'<td>{esc(r["notes"] or "")}</td>'
        f'<td class="mono">{esc(r["created_at"][:16])}</td></tr>' for r in rows
    ) or '<tr><td colspan="5" class="empty">ɴᴏ sᴇᴄᴜʀɪᴛʏ ᴇᴠᴇɴᴛs</td></tr>'
    content = f"""
    <div class="card">
      <h2>🔐 𝐀ᴘᴘʀᴏᴠᴀʟ 𝐇ɪsᴛᴏʀʏ</h2>
      <div style="overflow-x:auto"><table>
        <tr><th>ɪᴅ</th><th>ᴘʀᴏᴊᴇᴄᴛ</th><th>ᴛʀᴀɴsɪᴛɪᴏɴ</th><th>ɴᴏᴛᴇs</th><th>ᴛɪᴍᴇ</th></tr>
        {html}
      </table></div>
    </div>"""
    return admin_page("🔐 𝐒ᴇᴄᴜʀɪᴛʏ 𝐋ᴏɢs", content, "/admin/security", u)


@app.route("/admin/telegram")
@login_required
@admin_required
def page_admin_telegram():
    u = current_user()
    status = "✅ ᴄᴏɴғɪɢᴜʀᴇᴅ" if (TG_AVAILABLE and BOT_TOKEN and OWNER_ID) else "⛔ ɴᴏᴛ ᴄᴏɴғɪɢᴜʀᴇᴅ"
    content = f"""
    <div class="card">
      <h2>📨 𝐓ᴇʟᴇɢʀᴀᴍ 𝐍ᴏᴛɪғɪᴄᴀᴛɪᴏɴs</h2>
      <p style="margin-top:12px">sᴛᴀᴛᴜs: <b>{status}</b></p>
      <div class="muted" style="margin-top:10px">
        sᴇᴛ <code>BOT_TOKEN</code> + <code>OWNER_ID</code> ᴇɴᴠ ᴀɴᴅ ʀᴇsᴛᴀʀᴛ.<br>
        ᴜsᴇʀs ʟɪɴᴋ ᴠɪᴀ <code>/link &lt;username&gt;</code> ɪɴ ᴛʜᴇ ʙᴏᴛ.
      </div>
      <button class="btn" style="margin-top:16px" onclick="testTG()">📤 𝐒ᴇɴᴅ 𝐓ᴇsᴛ 𝐍ᴏᴛɪғɪᴄᴀᴛɪᴏɴ</button>
    </div>"""
    js = """
    async function testTG(){
      try{await api('POST','/api/admin/telegram/test',{});toast('sᴇɴᴛ (ɪғ ᴄᴏɴғɪɢᴜʀᴇᴅ)');}
      catch(e){toast(e.message,'err');}
    }"""
    return admin_page("📨 𝐓ᴇʟᴇɢʀᴀᴍ 𝐍ᴏᴛɪғɪᴄᴀᴛɪᴏɴs", content, "/admin/telegram", u)


@app.route("/api/admin/telegram/test", methods=["POST"])
@login_required
@admin_required
def api_admin_telegram_test():
    require_csrf()
    tg_notify(f"<blockquote>✅ <b>ᴛᴇsᴛ ɴᴏᴛɪғɪᴄᴀᴛɪᴏɴ</b>\n"
              f"ᴀᴅᴍɪɴ: @{esc(current_user()['username'])}\n"
              f"ᴛɪᴍᴇ: {now_iso()}</blockquote>")
    return jsonify({"ok": True})


# ─────────────────────────────────────────────────────────────────────────────
# HEALTH / BACKUP / BOOT
# ─────────────────────────────────────────────────────────────────────────────
@app.route("/health")
def health():
    return jsonify({"ok": True, "time": now_iso(), "version": "3.0",
                    "python": sys.version.split()[0]})


def backup_loop():
    while True:
        try:
            if DB_PATH.exists():
                ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
                shutil.copy2(DB_PATH, BACKUPS_DIR / f"pch_{ts}.db")
                backups = sorted(BACKUPS_DIR.glob("pch_*.db"), key=lambda x: x.stat().st_mtime)
                while len(backups) > 7:
                    backups.pop(0).unlink()
        except Exception as e:
            print(f"[backup] {e}")
        time.sleep(24 * 3600)


def reset_stale():
    with db_ctx() as c:
        c.execute("UPDATE projects SET status='stopped', pid=NULL WHERE status IN ('running','starting')")


def bootstrap():
    migrate_db()
    ensure_owner_is_admin()
    reset_stale()
    threading.Thread(target=backup_loop, daemon=True).start()
    start_telegram_bot()
    print("=" * 60)
    print("  ⚡ ᴘʏᴛʜᴏɴ ᴄʟᴏᴜᴅ ʜᴏsᴛ ᴠ3")
    print(f"  Owner: @{OWNER_USER}")
    print(f"  Data: {DATA_DIR}")
    print(f"  Access: http://127.0.0.1:{PORT}")
    if IS_TERMUX:
        print("  ⚠ TERMUX MODE: no Docker, no real isolation.")
        print("    Personal use only. Do NOT host strangers' code.")
    print("=" * 60)


def _shutdown(signum, frame):
    print("\n[shutdown] stopping all projects...")
    manager.shutdown_all()
    sys.exit(0)


if __name__ == "__main__":
    bootstrap()
    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)
    app.run(host=HOST, port=PORT, debug=False, threaded=True)
