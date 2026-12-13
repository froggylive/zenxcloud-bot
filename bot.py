import discord
from discord.ext import commands
import asyncio
import subprocess
import json
import re
from datetime import datetime, timedelta
import shlex
import logging
import shutil
import os
from typing import Optional, List, Dict, Any
import threading
import time
import sqlite3
import random
import requests
import string
import secrets
from dotenv import load_dotenv

# Resolve the Incus CLI explicitly. Override with INCUS_BIN in .env if needed.
# Common install paths are checked because snap-based installs may not be on PATH.
def resolve_incus_binary():
    configured = os.getenv("INCUS_BIN", "").strip()
    candidates = [configured, shutil.which("incus"), "/usr/bin/incus", "/usr/local/bin/incus", "/snap/bin/incus"]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return shutil.which("incus") or "incus"

INCUS_BIN = resolve_incus_binary()

# Load environment variables from .env file
load_dotenv()

# Load environment variables
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
BOT_NAME = os.getenv('BOT_NAME', 'ZenXCloud')
PREFIX = 'zc?'  # ZenXCloud command prefix (legacy 'cb?' also accepted)
YOUR_SERVER_IP = os.getenv('YOUR_SERVER_IP', '127.0.0.1')
MAIN_ADMIN_ID = int(os.getenv('MAIN_ADMIN_ID', '0') or 0)  # set from the panel (Admin -> Discord Bot); no built-in admin
# Discord roles and users that are treated as bot owners/staff (full admin access).
def _zn_id_set(name: str, default: str = '') -> set:
    return {
        int(x) for x in os.getenv(name, default).replace(' ', '').split(',')
        if x.strip().isdigit()
    }

OWNER_ROLE_IDS = _zn_id_set('OWNER_ROLE_IDS')
OWNER_USER_IDS = _zn_id_set(
    'OWNER_USER_IDS',
    '1476930284170645555,1558672886020046953,1553910419888803913',
)
VPS_USER_ROLE_ID = 0  # Legacy compatibility only; VPS access does not use Discord roles
DEFAULT_STORAGE_POOL = os.getenv('DEFAULT_STORAGE_POOL', 'default')
HOST_MOTD = os.getenv('HOST_MOTD', "echo 'Welcome to ZenXCloud - Made by Froggy_live' > /etc/motd")
BOT_VERSION = os.getenv('BOT_VERSION', '8.0-PRO')
BOT_DEVELOPER = os.getenv('BOT_DEVELOPER', 'Froggy_live')
# ZenXCloud logo: keep this image beside bot.py. The bot avatar is updated
# from this local file on startup; embeds use the bot's Discord avatar URL.
BOT_LOGO_PATH = os.getenv('BOT_LOGO_PATH', 'zenxcloud_logo.gif')
BOT_UPDATE_AVATAR = os.getenv('BOT_UPDATE_AVATAR', 'true').strip().lower() in ('1', 'true', 'yes', 'on')
BOT_THUMBNAIL_URL = os.getenv('BOT_THUMBNAIL_URL', '').strip()
BOT_ICON_URL = os.getenv('BOT_ICON_URL', '').strip()
_LOGO_AVATAR_UPDATED = False

# ZenXCloud server emoji registry (custom emojis from the hosting server).
ZN_E = {
    "backup": "<:Backup:1552232335838154852>",  # Backup
    "database": "<:Database:1552232369971404930>",  # Database
    "support": "<:Support:1552232406533013566>",  # Support
    "pterodactyl": "<:Pterodactyl:1552232441027104779>",  # Pterodactyl
    "public": "<:Public:1552232593888518154>",  # Public
    "cpu": "<:Cpu:1552233930655137864>",  # Cpu
    "crown": "<:Crown:1552237656799318156>",  # Crown
    "owner": "<:owner:1552237664198070304>",  # owner
    "cyan_arrow": "<:cyan_arrow:1552237669545807933>",  # cyan_arrow
    "free": "<:Free:1552237672305655839>",  # Free
    "creators_paidpass": "<:Creators_paidpass:1552237675145068624>",  # Creators_paidpass
    "bots": "<:bots:1552237677674364950>",  # bots
    "pinktickets": "<:pinktickets:1552237689347248178>",  # pinktickets
    "ping": "<:ping:1552687171180167178>",  # ping
    "general": "<:General:1552687173764120586>",  # General
    "ram": "<:RAM:1552687178608283788>",  # RAM
    "1271479275966562507": "<:1271479275966562507:1552687181053562890>",  # 1271479275966562507
    "switchon": "<:switchON:1552687183616282794>",  # switchON
    "stone": "<:Stone:1552687189366673411>",  # Stone
    "gold_block": "<:gold_block:1552687192449753202>",  # gold_block
    "diamondblock": "<:DiamondBlock:1552687195511590935>",  # DiamondBlock
    "netheriteblock": "<:NetheriteBlock:1552687198766366801>",  # NetheriteBlock
    "add": "<:add:1552687203661123736>",  # add
    "ticket": "<:ticket:1556607890629066833>",  # ticket
    "general_2": "<a:General:1556611031638343710>",  # General
    "purchase": "<:purchase:1556611197531459624>",  # purchase
    "gift": "<a:gift:1556611248701837412>",  # gift
    "sparklee": "<a:sparklee:1556613523856040087>",  # sparklee
    "staff_team": "<:STAFF_TEAM:1556746080727863366>",  # STAFF_TEAM
    "zapp": "<a:zapp:1557367555440517140>",  # zapp
    "arrow": "<a:arrow:1557368108400910336>",  # arrow
    "lock": "<:Lock:1557368498093817927>",  # Lock
    "link": "<:link:1557368787995463681>",  # link
    "online": "<:online:1557804404281843843>",  # online
    "offline": "<:offline:1557804487140446208>",  # offline
    "clock": "<a:Clock:1557804871372251207>",  # Clock
    "switchoff": "<:switchOFF:1557808644282654780>",  # switchOFF
    "admin": "<:Admin:1559881541457420400>",  # Admin
    "attention": "<:Attention:1559881543827324938>",  # Attention
    "redpower": "<:RedPower:1559881548717883533>",  # RedPower
    "nodeonline": "<:NodeOnline:1559881553826283580>",  # NodeOnline
    "statusonlineanim": "<a:statusonlineanim:1559881567491588117>",  # statusonlineanim
    "diamond_gif": "<a:diamond_gif:1559881573724069938>",  # diamond_gif
    "gift_2": "<a:gift:1559881590274924574>",  # gift
    "arrow_2": "<a:arrow:1559881594515226634>",  # arrow
    "disk": "<:Disk:1561457265301655574>",  # Disk
    "location": "<:location:1561458271649267752>",  # location
    "788278crypto": "<:788278crypto:1565954730910290053>",  # 788278crypto
    "upi": "<:upi:1565955624187994112>",  # upi
    "fampay": "<:fampay:1565955678554824796>",  # fampay
    "gpay": "<:gpay:1565955731092410478>",  # gpay
    "bkash": "<:bkash:1565955786923057262>",  # bkash
    "nagad": "<:nagad:1565955846599610478>",  # nagad
    "jazzcash": "<:jazzcash:1565955886176931931>",  # jazzcash
    "easypaisa": "<:easypaisa:1565955985825337374>",  # easypaisa
    "ethereum": "<:ethereum:1565956363216228502>",  # ethereum
    "ltc": "<:ltc:1565956422703915179>",  # ltc
    "btc": "<:btc:1565956479792582756>",  # btc
    "bnb": "<:bnb:1565956532686946434>",  # bnb
    "ram_2": "<:ram:1571231715161149521>",  # ram
    "cpu_2": "<:CPU:1571231815316934846>",  # CPU
    "disk_2": "<:Disk:1571231884984328314>",  # Disk
    "network": "<:Network:1571232012319203418>",  # Network
    "linux": "<:linux:1571234064986542321>",  # linux
    "support_2": "<:support:1571234909660520619>",  # support
    "supporter": "<:supporter:1571234928987873440>",  # supporter
    "cherry_shy": "<:cherry_shy:1571437973285642300>",  # cherry_shy
    "customer": "<:customer:1571568778364461087>",  # customer
    "zenlogo": "<:zenlogo:1572269203342364682>",  # zenlogo
    "kb_error": "<:kb_error:1572270055809614016>",  # kb_error
    "add_2": "<:Add:1572270210969243668>",  # Add
    "remove": "<:Remove:1572270309720199259>",  # Remove
    "nametag": "<:nametag:1572270427835990026>",  # nametag
    "x_delete": "<:x_delete:1572270946990166096>",  # x_delete
    "note": "<a:note:1572271043702161458>",  # note
    "star": "<:Star:1572271432128536719>",  # Star
    "checkmark": "<:Checkmark:1572595135886135337>",  # Checkmark
    "cake_wave": "<a:cake_wave:1572596085526896714>",  # cake_wave
    "hosting": "<:Hosting:1572677689712836769>",  # Hosting
    "nextintro": "<:nextintro:1575060615641436170>",  # nextintro
    "x_pause": "<:x_pause:1575060758436253796>",  # x_pause
    "dc_playingmusic": "<a:dc_PlayingMusic:1575061033846964455>",  # dc_PlayingMusic
    "previousintro": "<:previousintro:1575061242350014517>",  # previousintro
    "spotify_shuffle": "<:spotify_shuffle:1575061528921636934>",  # spotify_shuffle
    "infinityc": "<a:infinityc:1575061836322177084>",  # infinityc
    "autoplay": "<:autoplay:1575062120394137700>",  # autoplay
    "like": "<a:like:1575062290301063278>",  # like
    "music": "<a:music:1575067884487446588>",  # music
    "nexo_warning": "<:nexo_warning:1577300248437719060>",  # nexo_warning
    "statusonline": "<:StatusOnline:1580986597539577996>",  # StatusOnline
    "rgnodes_vps": "<:rgnodes_vps:1580986607702384831>",  # rgnodes_vps
    "rgnodes_deploy": "<:rgnodes_deploy:1580986615604449401>",  # rgnodes_deploy
    "rgnodes_rocket": "<:rgnodes_rocket:1580986623179497643>",  # rgnodes_rocket
    "rgnodes_server": "<:rgnodes_server:1580986630842613801>",  # rgnodes_server
    "rgnodes_cpu": "<:rgnodes_cpu:1580986638417272882>",  # rgnodes_cpu
    "rgnodes_ram": "<:rgnodes_ram:1580986645941850283>",  # rgnodes_ram
    "rgnodes_disk": "<:rgnodes_disk:1580986653558706288>",  # rgnodes_disk
    "rgnodes_network": "<:rgnodes_network:1580986661263777802>",  # rgnodes_network
    "rgnodes_docker": "<:rgnodes_docker:1580986668939354112>",  # rgnodes_docker
    "rgnodes_ssh": "<:rgnodes_ssh:1580986677252329532>",  # rgnodes_ssh
    "sweetsmile": "<:sweetsmile:1581344733165260870>",  # sweetsmile
    "like_2": "<:like:1581352880982724678>",  # like
}


def get_bot_logo_url():
    if bot.user:
        return bot.user.display_avatar.url
    return BOT_THUMBNAIL_URL or BOT_ICON_URL or 'https://cdn.discordapp.com/embed/avatars/0.png'

# VPS Expiration Settings
DEFAULT_VPS_EXPIRATION_DAYS = int(os.getenv('DEFAULT_VPS_EXPIRATION_DAYS', '30'))
EXPIRATION_WARNING_DAYS = int(os.getenv('EXPIRATION_WARNING_DAYS', '1'))

# SSH Configuration
SSH_FIX_SCRIPT = """#!/bin/bash
cat > /etc/ssh/sshd_config << 'SSHEOF'
Port 22
AddressFamily any
ListenAddress 0.0.0.0
ListenAddress ::
PasswordAuthentication yes
PubkeyAuthentication yes
PermitRootLogin yes
PermitEmptyPasswords no
ChallengeResponseAuthentication no
UsePAM yes
MaxAuthTries 6
MaxSessions 10
SyslogFacility AUTH
LogLevel INFO
X11Forwarding yes
X11DisplayOffset 10
PrintMotd no
PrintLastLog yes
TCPKeepAlive yes
PermitUserEnvironment no
Subsystem sftp /usr/lib/openssh/sftp-server
SSHEOF
systemctl restart ssh 2>/dev/null || service ssh restart 2>/dev/null || /etc/init.d/ssh restart 2>/dev/null || true
"""

# OS Options for VPS Creation and Reinstall
OS_OPTIONS = [
    {"label": "Ubuntu 22.04 LTS", "value": "images:ubuntu/22.04"},
    {"label": "Ubuntu 24.04 LTS", "value": "images:ubuntu/24.04"},
    {"label": "Ubuntu 26.04 LTS", "value": "images:ubuntu/26.04"},
    {"label": "Ubuntu 26.10", "value": "images:ubuntu/26.10"},
    {"label": "Debian 12 (Bookworm)", "value": "images:debian/12"},
    {"label": "Debian 13 (Trixie)", "value": "images:debian/13"},
    {"label": "Debian 14", "value": "images:debian/14"},
    # ---- ZenXCloud extra OS ----
    {"label": "AlmaLinux 8", "value": "images:almalinux/8"},
    {"label": "AlmaLinux 9", "value": "images:almalinux/9"},
    {"label": "Rocky Linux 8", "value": "images:rockylinux/8"},
    {"label": "Rocky Linux 9", "value": "images:rockylinux/9"},
    {"label": "CentOS 9 Stream", "value": "images:centos/9-Stream"},
    {"label": "Fedora 43", "value": "images:fedora/43"},
    {"label": "Fedora 44", "value": "images:fedora/44"},
    {"label": "Fedora 45", "value": "images:fedora/45"},
    {"label": "Alpine 3.21", "value": "images:alpine/3.21"},
    {"label": "Alpine 3.22", "value": "images:alpine/3.22"},
    {"label": "Arch Linux", "value": "images:archlinux"},
    {"label": "openSUSE Tumbleweed", "value": "images:opensuse/tumbleweed"},
    {"label": "Kali Linux", "value": "images:kali"},
]

# Configure logging to file and console
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(f'{BOT_NAME.lower()}_vps_bot')

# ═══════════════════════════════════════════════════════════════════════════
# ROBUST SQLITE DATABASE SYSTEM - PERSISTENT + CRASH SAFE + SILENT SAVES
# ═══════════════════════════════════════════════════════════════════════════

import atexit
from pathlib import Path

# Always keep the database beside this Python file.
# This prevents a restart from another working directory creating a new vps.db.
BASE_DIR = Path(__file__).resolve().parent
DB_FILE = str(BASE_DIR / "vps.db")
DB_BACKUP_DIR = BASE_DIR / "db_backups"
DB_LOCK = threading.RLock()

DB_BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def get_db():
    """Open a reliable SQLite connection for persistent bot data."""
    conn = sqlite3.connect(
        DB_FILE,
        timeout=30.0,
        check_same_thread=False,
    )
    conn.row_factory = sqlite3.Row

    # WAL is configured once during init_db(). These settings are safe
    # for concurrent reads and writes and avoid unnecessary lock errors.
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA synchronous=FULL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.execute("PRAGMA wal_autocheckpoint=1000")
    return conn


def backup_database():
    """Create a consistent SQLite backup without noisy console output."""
    try:
        if not os.path.exists(DB_FILE):
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = DB_BACKUP_DIR / f"vps_backup_{timestamp}.db"

        with DB_LOCK:
            source = get_db()
            try:
                destination = sqlite3.connect(str(backup_path))
                try:
                    source.backup(destination)
                finally:
                    destination.close()
            finally:
                source.close()

        backups = sorted(DB_BACKUP_DIR.glob("vps_backup_*.db"))
        for old_backup in backups[:-10]:
            try:
                old_backup.unlink()
            except OSError:
                pass
    except Exception as e:
        logger.error(f"Database backup failed: {e}")


def init_db():
    """Create/migrate every persistent table and verify database integrity."""
    with DB_LOCK:
        conn = get_db()
        try:
            # Configure WAL once instead of running journal_mode=WAL on every
            # connection. Repeated journal changes can cause lock errors.
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=FULL")
            conn.execute("PRAGMA foreign_keys=ON")

            cur = conn.cursor()

            cur.execute("""
                CREATE TABLE IF NOT EXISTS admins (
                    user_id TEXT PRIMARY KEY,
                    added_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute(
                "INSERT OR IGNORE INTO admins (user_id) VALUES (?)",
                (str(MAIN_ADMIN_ID),),
            )

            cur.execute("""
                CREATE TABLE IF NOT EXISTS nodes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    location TEXT,
                    total_vps INTEGER,
                    tags TEXT DEFAULT '[]',
                    api_key TEXT,
                    url TEXT,
                    is_local INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    last_updated TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Make sure a local node always exists.
            cur.execute("SELECT id FROM nodes WHERE is_local = 1 ORDER BY id LIMIT 1")
            if cur.fetchone() is None:
                cur.execute("""
                    INSERT INTO nodes
                    (name, location, total_vps, tags, api_key, url, is_local)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, ("Local Node", "Local", 100, "[]", None, None, 1))

            cur.execute("""
                CREATE TABLE IF NOT EXISTS vps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    node_id INTEGER NOT NULL DEFAULT 1,
                    container_name TEXT UNIQUE NOT NULL,
                    ram TEXT NOT NULL,
                    cpu TEXT NOT NULL,
                    storage TEXT NOT NULL,
                    config TEXT NOT NULL,
                    os_version TEXT DEFAULT 'ubuntu:22.04',
                    status TEXT DEFAULT 'stopped',
                    suspended INTEGER DEFAULT 0,
                    whitelisted INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    shared_with TEXT DEFAULT '[]',
                    suspension_history TEXT DEFAULT '[]',
                    expiration_date TEXT DEFAULT NULL,
                    root_password TEXT DEFAULT NULL,
                    last_modified TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (node_id) REFERENCES nodes(id)
                )
            """)

            # Safe migrations for databases created by older bot versions.
            cur.execute("PRAGMA table_info(vps)")
            columns = {row[1] for row in cur.fetchall()}
            migrations = [
                ("os_version", "ALTER TABLE vps ADD COLUMN os_version TEXT DEFAULT 'ubuntu:22.04'"),
                ("node_id", "ALTER TABLE vps ADD COLUMN node_id INTEGER DEFAULT 1"),
                ("expiration_date", "ALTER TABLE vps ADD COLUMN expiration_date TEXT DEFAULT NULL"),
                ("root_password", "ALTER TABLE vps ADD COLUMN root_password TEXT DEFAULT NULL"),
                ("last_modified", "ALTER TABLE vps ADD COLUMN last_modified TEXT DEFAULT CURRENT_TIMESTAMP"),
            ]
            for col_name, migration_sql in migrations:
                if col_name not in columns:
                    try:
                        cur.execute(migration_sql)
                    except sqlite3.OperationalError:
                        pass

            cur.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    last_modified TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            for key, value in (("cpu_threshold", "90"), ("ram_threshold", "90")):
                cur.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                    (key, value),
                )

            cur.execute("""
                CREATE TABLE IF NOT EXISTS port_allocations (
                    user_id TEXT PRIMARY KEY,
                    allocated_ports INTEGER DEFAULT 0,
                    last_modified TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS port_forwards (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    vps_container TEXT NOT NULL,
                    vps_port INTEGER NOT NULL,
                    host_port INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    last_modified TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Repair old node tag values that may have been double-encoded.
            cur.execute("SELECT id, tags FROM nodes")
            for row in cur.fetchall():
                raw = row["tags"]
                try:
                    parsed = json.loads(raw or "[]")
                    if isinstance(parsed, str):
                        parsed = json.loads(parsed)
                    if not isinstance(parsed, list):
                        parsed = []
                except (TypeError, ValueError, json.JSONDecodeError):
                    parsed = []
                cur.execute(
                    "UPDATE nodes SET tags = ? WHERE id = ?",
                    (json.dumps(parsed), row["id"]),
                )

            conn.commit()

            # SQLite integrity check. This does not modify user data.
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise sqlite3.DatabaseError(
                    f"SQLite integrity check failed: {integrity}"
                )
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def get_setting(key: str, default: Any = None):
    with DB_LOCK:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
            return row[0] if row else default
        finally:
            conn.close()


def set_setting(key: str, value: str):
    with DB_LOCK:
        conn = get_db()
        try:
            conn.execute("""
                INSERT INTO settings (key, value, last_modified)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    last_modified = CURRENT_TIMESTAMP
            """, (key, value))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def get_nodes() -> List[Dict]:
    with DB_LOCK:
        conn = get_db()
        try:
            rows = conn.execute("SELECT * FROM nodes ORDER BY id").fetchall()
            nodes = []
            for row in rows:
                node = dict(row)
                try:
                    tags = json.loads(node.get("tags") or "[]")
                    if isinstance(tags, str):
                        tags = json.loads(tags)
                    node["tags"] = tags if isinstance(tags, list) else []
                except (TypeError, ValueError, json.JSONDecodeError):
                    node["tags"] = []
                node["is_local"] = int(node.get("is_local", 1)) == 1
                nodes.append(node)
            return nodes
        finally:
            conn.close()


def get_node(node_id: int) -> Optional[Dict]:
    with DB_LOCK:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT * FROM nodes WHERE id = ?", (node_id,)
            ).fetchone()
            if not row:
                return None
            node = dict(row)
            try:
                tags = json.loads(node.get("tags") or "[]")
                if isinstance(tags, str):
                    tags = json.loads(tags)
                node["tags"] = tags if isinstance(tags, list) else []
            except (TypeError, ValueError, json.JSONDecodeError):
                node["tags"] = []
            node["is_local"] = int(node.get("is_local", 1)) == 1
            return node
        finally:
            conn.close()


def _decode_vps_row(row) -> Dict[str, Any]:
    vps = dict(row)
    try:
        vps["shared_with"] = json.loads(vps.get("shared_with") or "[]")
        if not isinstance(vps["shared_with"], list):
            vps["shared_with"] = []
    except (TypeError, ValueError, json.JSONDecodeError):
        vps["shared_with"] = []

    try:
        vps["suspension_history"] = json.loads(
            vps.get("suspension_history") or "[]"
        )
        if not isinstance(vps["suspension_history"], list):
            vps["suspension_history"] = []
    except (TypeError, ValueError, json.JSONDecodeError):
        vps["suspension_history"] = []

    vps["suspended"] = bool(vps.get("suspended", 0))
    vps["whitelisted"] = bool(vps.get("whitelisted", 0))
    vps["os_version"] = vps.get("os_version") or "ubuntu:22.04"
    return vps


def get_vps_by_id(vps_id: int) -> Optional[Dict]:
    with DB_LOCK:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT * FROM vps WHERE id = ?", (vps_id,)
            ).fetchone()
            return _decode_vps_row(row) if row else None
        finally:
            conn.close()


def get_current_vps_count(node_id: int) -> int:
    with DB_LOCK:
        conn = get_db()
        try:
            return conn.execute(
                "SELECT COUNT(*) FROM vps WHERE node_id = ?", (node_id,)
            ).fetchone()[0]
        finally:
            conn.close()


def get_vps_data() -> Dict[str, List[Dict[str, Any]]]:
    with DB_LOCK:
        conn = get_db()
        try:
            rows = conn.execute("SELECT * FROM vps ORDER BY id").fetchall()
            data: Dict[str, List[Dict[str, Any]]] = {}
            for row in rows:
                vps = _decode_vps_row(row)
                user_id = str(vps["user_id"])
                data.setdefault(user_id, []).append(vps)
            return data
        finally:
            conn.close()


def get_admins() -> List[str]:
    with DB_LOCK:
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT user_id FROM admins ORDER BY user_id"
            ).fetchall()
            return [str(row["user_id"]) for row in rows]
        finally:
            conn.close()


def save_vps_data():
    """
    Persist the complete in-memory VPS state.

    Important:
    - UPSERT is based on container_name (UNIQUE), not the in-memory id.
    - This fixes the old 'UPDATE affected 0 rows' problem where data could
      disappear after restart.
    - One transaction writes the whole VPS state atomically.
    - No normal save-success messages are printed to the console.
    """
    with DB_LOCK:
        conn = get_db()
        try:
            cur = conn.cursor()
            cur.execute("BEGIN IMMEDIATE")

            for user_id, vps_list in list(vps_data.items()):
                for vps in list(vps_list):
                    container_name = str(vps.get("container_name") or "").strip()
                    if not container_name:
                        raise ValueError("Cannot persist VPS without container_name")

                    shared_json = json.dumps(
                        vps.get("shared_with", []),
                        ensure_ascii=False,
                    )
                    history_json = json.dumps(
                        vps.get("suspension_history", []),
                        ensure_ascii=False,
                    )

                    cur.execute("""
                        INSERT INTO vps (
                            user_id, node_id, container_name, ram, cpu, storage,
                            config, os_version, status, suspended, whitelisted,
                            created_at, shared_with, suspension_history,
                            expiration_date, root_password, last_modified
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                        ON CONFLICT(container_name) DO UPDATE SET
                            user_id = excluded.user_id,
                            node_id = excluded.node_id,
                            ram = excluded.ram,
                            cpu = excluded.cpu,
                            storage = excluded.storage,
                            config = excluded.config,
                            os_version = excluded.os_version,
                            status = excluded.status,
                            suspended = excluded.suspended,
                            whitelisted = excluded.whitelisted,
                            created_at = excluded.created_at,
                            shared_with = excluded.shared_with,
                            suspension_history = excluded.suspension_history,
                            expiration_date = excluded.expiration_date,
                            root_password = excluded.root_password,
                            last_modified = CURRENT_TIMESTAMP
                    """, (
                        str(user_id),
                        int(vps.get("node_id", 1)),
                        container_name,
                        str(vps.get("ram", "0GB")),
                        str(vps.get("cpu", "0")),
                        str(vps.get("storage", "0GB")),
                        str(vps.get("config", "Custom")),
                        str(vps.get("os_version", "ubuntu:22.04")),
                        str(vps.get("status", "stopped")),
                        1 if vps.get("suspended", False) else 0,
                        1 if vps.get("whitelisted", False) else 0,
                        str(vps.get("created_at") or datetime.now().isoformat()),
                        shared_json,
                        history_json,
                        vps.get("expiration_date"),
                        vps.get("root_password"),
                    ))

                    row = cur.execute(
                        "SELECT id FROM vps WHERE container_name = ?",
                        (container_name,),
                    ).fetchone()
                    if row:
                        vps["id"] = row[0]

            conn.commit()
        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                pass
            logger.error(f"Database error while saving VPS data: {e}", exc_info=True)
            raise
        finally:
            conn.close()


def save_vps_data_immediate():
    """Persist VPS data immediately; keep normal successful saves silent."""
    try:
        save_vps_data()
    except Exception as e:
        logger.error(f"Critical VPS database save failed: {e}")
        backup_database()


def save_admin_data():
    """Persist administrator data atomically."""
    with DB_LOCK:
        conn = get_db()
        try:
            cur = conn.cursor()
            cur.execute("BEGIN IMMEDIATE")

            # Keep the main admin in the database as well.
            admin_ids = {str(x) for x in admin_data.get("admins", [])}
            admin_ids.add(str(MAIN_ADMIN_ID))

            cur.execute("DELETE FROM admins")
            cur.executemany(
                "INSERT INTO admins (user_id) VALUES (?)",
                [(admin_id,) for admin_id in sorted(admin_ids)],
            )
            conn.commit()

            # Keep in-memory state consistent with the database.
            admin_data["admins"] = sorted(admin_ids)
        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                pass
            logger.error(f"Database error while saving admin data: {e}", exc_info=True)
            raise
        finally:
            conn.close()


def save_admin_data_immediate():
    try:
        save_admin_data()
    except Exception as e:
        logger.error(f"Critical admin database save failed: {e}")
        backup_database()


def get_user_allocation(user_id: str) -> int:
    with DB_LOCK:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT allocated_ports FROM port_allocations WHERE user_id = ?",
                (str(user_id),),
            ).fetchone()
            return int(row[0]) if row else 0
        finally:
            conn.close()


def get_user_used_ports(user_id: str) -> int:
    with DB_LOCK:
        conn = get_db()
        try:
            return conn.execute(
                "SELECT COUNT(*) FROM port_forwards WHERE user_id = ?",
                (str(user_id),),
            ).fetchone()[0]
        finally:
            conn.close()


def allocate_ports(user_id: str, amount: int):
    with DB_LOCK:
        conn = get_db()
        try:
            conn.execute("""
                INSERT INTO port_allocations (user_id, allocated_ports, last_modified)
                VALUES (?, MAX(0, ?), CURRENT_TIMESTAMP)
                ON CONFLICT(user_id) DO UPDATE SET
                    allocated_ports = MAX(0, port_allocations.allocated_ports + excluded.allocated_ports),
                    last_modified = CURRENT_TIMESTAMP
            """, (str(user_id), int(amount)))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def deallocate_ports(user_id: str, amount: int):
    with DB_LOCK:
        conn = get_db()
        try:
            conn.execute("""
                INSERT INTO port_allocations (user_id, allocated_ports, last_modified)
                VALUES (?, 0, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id) DO UPDATE SET
                    allocated_ports = MAX(0, port_allocations.allocated_ports - ?),
                    last_modified = CURRENT_TIMESTAMP
            """, (str(user_id), int(amount)))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def get_available_host_port(node_id: int) -> Optional[int]:
    with DB_LOCK:
        conn = get_db()
        try:
            rows = conn.execute("""
                SELECT host_port
                FROM port_forwards
                WHERE vps_container IN (
                    SELECT container_name FROM vps WHERE node_id = ?
                )
            """, (node_id,)).fetchall()
            used_ports = {int(row[0]) for row in rows}

            for _ in range(100):
                port = random.randint(20000, 50000)
                if port not in used_ports:
                    return port
            return None
        finally:
            conn.close()


async def create_port_forward(
    user_id: str, container: str, vps_port: int, node_id: int
) -> Optional[int]:
    host_port = get_available_host_port(node_id)
    if not host_port:
        logger.error(f"No available port found for container {container}")
        return None

    try:
        await execute_incus(
            container,
            f"config device add {container} tcp_proxy_{host_port} "
            f"proxy listen=tcp:0.0.0.0:{host_port} connect=tcp:127.0.0.1:{vps_port}",
            node_id=node_id,
        )
        await execute_incus(
            container,
            f"config device add {container} udp_proxy_{host_port} "
            f"proxy listen=udp:0.0.0.0:{host_port} connect=udp:127.0.0.1:{vps_port}",
            node_id=node_id,
        )

        with DB_LOCK:
            conn = get_db()
            try:
                conn.execute("""
                    INSERT INTO port_forwards
                    (user_id, vps_container, vps_port, host_port, created_at, last_modified)
                    VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """, (
                    str(user_id), container, int(vps_port), int(host_port),
                    datetime.now().isoformat(),
                ))
                conn.commit()
                return host_port
            except Exception as db_error:
                conn.rollback()
                logger.error(
                    f"Database error creating port forward: {db_error}",
                    exc_info=True,
                )
                return None
            finally:
                conn.close()
    except Exception as e:
        logger.error(f"Failed to create port forward: {e}", exc_info=True)
        return None


async def remove_port_forward(
    forward_id: int, is_admin: bool = False
) -> tuple[bool, Optional[str]]:
    with DB_LOCK:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT user_id, vps_container, host_port FROM port_forwards WHERE id = ?",
                (forward_id,),
            ).fetchone()
            if not row:
                return False, None
            user_id, container, host_port = row
        finally:
            conn.close()

    node_id = find_node_id_for_container(container)
    try:
        await execute_incus(
            container,
            f"config device remove {container} tcp_proxy_{host_port}",
            node_id=node_id,
        )
        await execute_incus(
            container,
            f"config device remove {container} udp_proxy_{host_port}",
            node_id=node_id,
        )

        with DB_LOCK:
            conn = get_db()
            try:
                conn.execute(
                    "DELETE FROM port_forwards WHERE id = ?", (forward_id,)
                )
                conn.commit()
            finally:
                conn.close()
        return True, user_id
    except Exception as e:
        logger.error(f"Failed to remove port forward {forward_id}: {e}")
        return False, None


def get_user_forwards(user_id: str) -> List[Dict]:
    with DB_LOCK:
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT * FROM port_forwards WHERE user_id = ? ORDER BY created_at DESC",
                (str(user_id),),
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()


async def recreate_port_forwards(container_name: str) -> int:
    node_id = find_node_id_for_container(container_name)
    readded_count = 0

    with DB_LOCK:
        conn = get_db()
        try:
            rows = conn.execute(
                "SELECT vps_port, host_port FROM port_forwards WHERE vps_container = ?",
                (container_name,),
            ).fetchall()
        finally:
            conn.close()

    for row in rows:
        vps_port = row["vps_port"]
        host_port = row["host_port"]
        try:
            await execute_incus(
                container_name,
                f"config device add {container_name} tcp_proxy_{host_port} "
                f"proxy listen=tcp:0.0.0.0:{host_port} connect=tcp:127.0.0.1:{vps_port}",
                node_id=node_id,
            )
            await execute_incus(
                container_name,
                f"config device add {container_name} udp_proxy_{host_port} "
                f"proxy listen=udp:0.0.0.0:{host_port} connect=udp:127.0.0.1:{vps_port}",
                node_id=node_id,
            )
            readded_count += 1
        except Exception as e:
            logger.error(
                f"Failed to re-add port forward {host_port}->{vps_port} "
                f"for {container_name}: {e}"
            )

    return readded_count


def find_node_id_for_container(container_name: str) -> int:
    with DB_LOCK:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT node_id FROM vps WHERE container_name = ?",
                (container_name,),
            ).fetchone()
            return int(row[0]) if row else 1
        finally:
            conn.close()


# Initialize database. Any initialization error must stop startup rather
# than allowing the bot to run with a blank/new in-memory state.
try:
    init_db()
except Exception as db_init_error:
    logger.error(f"Fatal database initialization error: {db_init_error}", exc_info=True)
    raise

# Load persistent state after the schema is ready.
vps_data = get_vps_data()
admin_data = {"admins": get_admins()}
# Configured owner users always have admin access, even after a DB reset.
for _owner_uid in OWNER_USER_IDS:
    if str(_owner_uid) not in admin_data["admins"]:
        admin_data["admins"].append(str(_owner_uid))

# Make sure the main admin can never disappear from the persistent admin list.
if str(MAIN_ADMIN_ID) not in admin_data["admins"]:
    admin_data["admins"].append(str(MAIN_ADMIN_ID))
    save_admin_data()

# Silent background persistence. Immediate saves are still used by critical
# operations, while this catches any future mutation that forgot to save.
async def auto_save_task():
    await bot.wait_until_ready()
    while not bot.is_closed():
        try:
            await asyncio.sleep(15)
            save_vps_data()
            save_admin_data()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error(f"Background database save failed: {e}")


def cleanup_on_shutdown():
    """Final persistent save without normal database-success console messages."""
    try:
        save_vps_data()
        save_admin_data()
    except Exception as e:
        logger.error(f"Final database save failed: {e}")
        backup_database()


atexit.register(cleanup_on_shutdown)

# Global settings from DB
CPU_THRESHOLD = int(get_setting('cpu_threshold', 90))
RAM_THRESHOLD = int(get_setting('ram_threshold', 90))

# Bot setup
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
bot = commands.Bot(command_prefix=(PREFIX, 'cb?'), intents=intents, help_command=None)

# Resource monitoring settings (logging only)
resource_monitor_active = True

# ═══════════════════════════════════════════════════════════════════════════
# MODERN UI/UX SYSTEM - Beautiful Discord Embeds
# ═══════════════════════════════════════════════════════════════════════════

# Professional Color Palette
COLOR_PRIMARY = 0x2c3e50      # Dark slate blue
COLOR_SUCCESS = 0x27ae60      # Modern green  
COLOR_ERROR = 0xe74c3c        # Bright red
COLOR_WARNING = 0xf39c12      # Amber
COLOR_INFO = 0x3498db         # Ocean blue
COLOR_NETWORK = 0x16a085      # Teal
COLOR_EXPIRED = 0xc0392b      # Dark red
COLOR_ACTIVE = 0x16a085       # Teal green
COLOR_SUSPENDED = 0x95a5a6    # Gray
COLOR_NODE = 0x8e44ad         # Purple

# Helper function to truncate text
def truncate_text(text, max_length=1024):
    if not text:
        return text
    if len(text) <= max_length:
        return text
    return text[:max_length-3] + "..."

# Password generation and management functions
def generate_strong_password(length=16):
    """Generate a cryptographically strong password"""
    # Use mix of uppercase, lowercase, digits, and special characters
    charset = string.ascii_letters + string.digits + "!@#$%^&*"
    password = ''.join(secrets.choice(charset) for _ in range(length))
    return password

def sanitize_username_for_container(username: str) -> str:
    """
    Sanitize username for Incus instance naming.
    Incus instance names use alphanumeric characters and hyphens.
    Replace underscores, spaces, and other invalid chars with hyphens.
    """
    # Replace underscores and spaces with hyphens
    sanitized = username.replace('_', '-').replace(' ', '-')
    # Remove any character that's not alphanumeric or hyphen
    sanitized = ''.join(c for c in sanitized if c.isalnum() or c == '-')
    # Ensure it doesn't start or end with hyphen (Incus naming requirement)
    sanitized = sanitized.strip('-').lower()
    # Limit length to avoid issues (Incus instance names have limits)
    sanitized = sanitized[:30]
    return sanitized

def get_vps_password(container_name):
    """Get password from VPS data"""
    for user_id, vps_list in vps_data.items():
        for vps in vps_list:
            if vps['container_name'] == container_name:
                return vps.get('root_password', None)
    return None

def set_vps_password(container_name, password):
    """Set password for VPS"""
    for user_id, vps_list in vps_data.items():
        for vps in vps_list:
            if vps['container_name'] == container_name:
                vps['root_password'] = password
                save_vps_data_immediate()
                return True
    return False

# ZenXCloud: install openssh/curl/bash on ANY distro (apt, dnf, yum, apk, pacman, zypper)
ZN_PKG_SCRIPT = (
    "export DEBIAN_FRONTEND=noninteractive; "
    "for i in 1 2 3 4 5 6 7 8; do ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && break; sleep 3; done; "
    "if command -v apt-get >/dev/null 2>&1; then "
    "  command -v sshd >/dev/null 2>&1 && command -v curl >/dev/null 2>&1 || (apt-get update -y && apt-get install -y openssh-server curl sudo nano ca-certificates); "
    "elif command -v dnf >/dev/null 2>&1; then dnf install -y openssh-server curl sudo nano passwd; "
    "elif command -v yum >/dev/null 2>&1; then yum install -y openssh-server curl sudo nano passwd; "
    "elif command -v apk >/dev/null 2>&1; then apk add --no-cache openssh curl bash sudo nano shadow; "
    "elif command -v pacman >/dev/null 2>&1; then pacman -Sy --noconfirm openssh curl sudo nano; "
    "elif command -v zypper >/dev/null 2>&1; then zypper --non-interactive install openssh curl sudo nano; "
    "fi; "
    "ssh-keygen -A >/dev/null 2>&1; true"
)
ZN_SSH_FIX_SCRIPT = (
    "[ -x /usr/lib/openssh/sftp-server ] || sed -i 's|^Subsystem sftp .*|Subsystem sftp internal-sftp|' /etc/ssh/sshd_config; "
    "(systemctl enable --now ssh 2>/dev/null || systemctl enable --now sshd 2>/dev/null || "
    "(rc-update add sshd default 2>/dev/null; rc-service sshd restart 2>/dev/null) || true); true"
)

async def zn_install_ssh_packages(container_name, node_id):
    """Make sure sshd/curl/bash exist inside the container (any OS)."""
    try:
        await execute_incus(container_name, f"exec {container_name} -- sh -c {shlex.quote(ZN_PKG_SCRIPT)}",
                          timeout=900, node_id=node_id)
        logger.info(f"ZenXCloud: SSH packages ready on {container_name}")
    except Exception as e:
        logger.warning(f"ZenXCloud: package setup failed on {container_name}: {e}")

async def configure_ssh(container_name, node_id, password):
    """Configure SSH on VPS and set root password"""
    try:
        await zn_install_ssh_packages(container_name, node_id)
        # Simple SSH configuration commands
        ssh_config_content = """Port 22
AddressFamily any
ListenAddress 0.0.0.0
ListenAddress ::
PasswordAuthentication yes
PubkeyAuthentication yes
PermitRootLogin yes
PermitEmptyPasswords no
ChallengeResponseAuthentication no
UsePAM yes
MaxAuthTries 6
MaxSessions 10
SyslogFacility AUTH
LogLevel INFO
X11Forwarding yes
X11DisplayOffset 10
PrintMotd no
PrintLastLog yes
TCPKeepAlive yes
PermitUserEnvironment no
Subsystem sftp /usr/lib/openssh/sftp-server"""

        # Create SSH config using Python string, escaping properly
        config_cmd = ssh_config_content.replace('\n', '\\n')
        
        # Apply SSH configuration
        await execute_incus(container_name, 
            f'exec {container_name} -- bash -c "echo -e \\"{config_cmd}\\" > /etc/ssh/sshd_config"',
            node_id=node_id)
        logger.info(f"SSH config file written on {container_name}")
        
        # Restart SSH service with multiple fallbacks
        restart_cmd = "systemctl restart ssh 2>/dev/null || service ssh restart 2>/dev/null || /etc/init.d/ssh restart 2>/dev/null || true"
        await execute_incus(container_name,
            f'exec {container_name} -- bash -c "{restart_cmd}"',
            node_id=node_id)
        logger.info(f"SSH service restarted on {container_name}")
        try:
            await execute_incus(container_name, f"exec {container_name} -- sh -c {shlex.quote(ZN_SSH_FIX_SCRIPT)}", node_id=node_id)
        except Exception as e:
            logger.warning(f"ZenXCloud ssh service fix failed on {container_name}: {e}")
        
        # Set root password using chpasswd (non-interactive and reliable)
        await execute_incus(container_name,
            f"exec {container_name} -- bash -c \"echo 'root:{password}' | chpasswd\"",
            node_id=node_id)
        logger.info(f"Root password set for {container_name}")
        
        # Store password
        set_vps_password(container_name, password)
        return True, password
    except Exception as e:
        logger.error(f"Failed to configure SSH for {container_name}: {e}")
        return False, str(e)

def truncate_text(text, max_length=1024):
    if not text:
        return text
    if len(text) <= max_length:
        return text
    return text[:max_length-3] + "..."

# Create professional embeds with modern styling
def create_embed(title, description="", color=COLOR_PRIMARY):
    """Create a beautiful, modern embed"""
    embed = discord.Embed(
        title=f"{ZN_E['star']} {title}",
        description=truncate_text(description, 4096),
        color=color
    )
    embed.set_thumbnail(url=BOT_THUMBNAIL_URL or get_bot_logo_url())
    embed.set_footer(
        text=f"Made by Froggy_live • v{BOT_VERSION} • {datetime.now().strftime('%H:%M:%S')}",
        icon_url=BOT_ICON_URL or get_bot_logo_url()
    )
    embed.timestamp = datetime.now()
    return embed

def add_field(embed, name, value, inline=False):
    """Add a field with professional formatting"""
    embed.add_field(
        name=f"{ZN_E['cyan_arrow']} {name}",
        value=truncate_text(value, 1024),
        inline=inline
    )
    return embed

def create_success_embed(title, description=""):
    """Create a success embed (green)"""
    return create_embed(title, description, COLOR_SUCCESS)

def create_error_embed(title, description=""):
    """Create an error embed (red)"""
    return create_embed(title, description, COLOR_ERROR)

def create_info_embed(title, description=""):
    """Create an info embed (blue)"""
    return create_embed(title, description, COLOR_INFO)

def create_warning_embed(title, description=""):
    """Create a warning embed (orange)"""
    return create_embed(title, description, COLOR_WARNING)

# Visual helper functions
def create_progress_bar(value, max_value=100, length=15):
    """Create a visual progress bar with emoji blocks"""
    if max_value == 0:
        percentage = 0
    else:
        percentage = int((value / max_value) * 100)
    filled = int((percentage / 100) * length)
    bar = "🟩" * filled + "⬜" * (length - filled)
    return f"{bar} `{percentage}%`"

def format_expiration(vps):
    """Format expiration date with visual badge"""
    if not vps.get('expiration_date'):
        return "🔵 No expiration"
    
    exp_dt = datetime.fromisoformat(vps['expiration_date'])
    days = (exp_dt - datetime.now()).days
    
    if days < 0:
        return f"🔴 **EXPIRED** (`{abs(days)}d ago`)"
    elif days <= EXPIRATION_WARNING_DAYS:
        return f"🟡 **EXPIRING** (`{days}d left`)"
    else:
        return f"🟢 **ACTIVE** (`{days}d left`)"

def create_vps_card(vps, index):
    """Create a formatted VPS information card"""
    node = get_node(vps.get('node_id', 1))
    status_emoji = "🟢" if (vps.get('status') == 'running' and not vps.get('suspended')) else "🟡" if vps.get('suspended') else "🔴"
    node_emoji = "📍" if (node and node.get('is_local')) else "🌐"
    
    card = (
        f"**#{index}** `{vps['container_name']}`\n"
        f"{status_emoji} {vps.get('status', 'unknown').upper()}"
    )
    if vps.get('suspended'):
        card += " (SUSPENDED)"
    
    card += (
        f"\n⚙️ **Config:** {vps.get('config', 'Custom')}\n"
        f"💾 **RAM:** {vps['ram']} | **CPU:** {vps['cpu']} | **Disk:** {vps['storage']}\n"
        f"{node_emoji} **Node:** {node['name'] if node else 'Unknown'}\n"
        f"⏰ **Expiration:** {format_expiration(vps)}"
    )
    return card

# Admin checks
def zn_member_has_owner_role(member) -> bool:
    """True for configured owner/staff roles or owner user IDs."""
    try:
        if getattr(member, 'id', None) in OWNER_USER_IDS:
            return True
        return any(getattr(role, 'id', None) in OWNER_ROLE_IDS for role in getattr(member, 'roles', []) or [])
    except Exception:
        return False

def is_admin():
    async def predicate(ctx):
        user_id = str(ctx.author.id)
        if user_id == str(MAIN_ADMIN_ID) or user_id in admin_data.get("admins", []):
            return True
        if zn_member_has_owner_role(ctx.author):
            return True
        raise commands.CheckFailure("You need admin permissions to use this command. Contact support.")
    return commands.check(predicate)

def is_main_admin():
    async def predicate(ctx):
        uid = str(ctx.author.id)
        if uid == str(MAIN_ADMIN_ID) or getattr(ctx.author, "id", None) in OWNER_USER_IDS:
            return True
        logger.warning(
            f"Main-admin command denied: user={ctx.author} ({uid}) "
            f"channel=#{getattr(ctx.channel, 'name', '?')} command={getattr(ctx, 'command', None)}"
        )
        raise commands.CheckFailure("Only the main admin can use this command.")
    return commands.check(predicate)

# Incus command execution with multi-node support
async def execute_incus(container_name: str, command: str, timeout=120, node_id: Optional[int] = None):
    """Execute an Incus CLI command on a local node or through a remote node agent.

    `command` must contain Incus arguments only (for example: `list`,
    `start my-vps`, or `exec my-vps -- bash -lc '...'`). The executable is
    always resolved as Incus; this function never invokes the legacy `lxc` CLI.
    """
    if node_id is None:
        node_id = find_node_id_for_container(container_name)
    node = get_node(node_id)
    if not node:
        raise RuntimeError(f"Node {node_id} not found")

    try:
        args = shlex.split(command)
    except ValueError as exc:
        raise RuntimeError(f"Invalid Incus command arguments: {exc}") from exc
    if not args:
        raise ValueError("Empty Incus command")

    # Local node: invoke the Incus binary directly, never `lxc`.
    if node['is_local']:
        binary = resolve_incus_binary()
        if os.path.sep in binary and not (os.path.isfile(binary) and os.access(binary, os.X_OK)):
            raise RuntimeError(
                f"Incus executable not found at {binary}. Install Incus or set INCUS_BIN in .env."
            )
        argv = [binary, *args]
        try:
            proc = await asyncio.create_subprocess_exec(
                *argv,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            except asyncio.TimeoutError as exc:
                proc.kill()
                await proc.wait()
                raise asyncio.TimeoutError(f"Incus command timed out after {timeout} seconds") from exc

            out = stdout.decode(errors="replace").strip() if stdout else ""
            err = stderr.decode(errors="replace").strip() if stderr else ""
            if proc.returncode != 0:
                raise RuntimeError(
                    f"Local Incus command failed (exit {proc.returncode}): {err or 'No error output'}\n"
                    f"Command: {shlex.join(argv)}"
                )
            return out if out else True
        except FileNotFoundError as exc:
            raise RuntimeError(
                f"Incus CLI was not found ({binary}). Install Incus and ensure `incus` is in PATH, "
                "or set INCUS_BIN=/full/path/to/incus in .env."
            ) from exc
        except Exception as exc:
            logger.error("Incus local execution failed: %s", exc, exc_info=True)
            raise

    # Remote node: send Incus command to the node agent.
    url = f"{node['url'].rstrip('/')}/api/execute"
    full_command = shlex.join(["incus", *args])
    params = {"api_key": node["api_key"]}
    try:
        response = await asyncio.to_thread(
            requests.post, url, json={"command": full_command}, params=params, timeout=timeout
        )
        try:
            payload = response.json()
        except ValueError:
            payload = {"detail": response.text[:1000]}

        if response.status_code != 200:
            detail = payload.get("detail") or payload.get("error") or payload.get("stderr") or f"HTTP {response.status_code}"
            raise RuntimeError(f"Remote node {node['name']} rejected Incus command: {detail}")

        returncode = payload.get("returncode", 0)
        if returncode != 0:
            detail = payload.get("stderr") or payload.get("detail") or payload.get("error") or "Command failed"
            # This exact error usually means the REMOTE NODE AGENT is still running old LXC code.
            if "No such file or directory" in str(detail) and "lxc" in str(detail).lower():
                raise RuntimeError(
                    f"Remote node agent on {node['name']} is still trying to execute `lxc`. "
                    "Update/restart the agent on that remote VPS so its /api/execute handler uses `incus`, "
                    "then retry. The Discord bot alone cannot change the remote agent's subprocess command. "
                    f"Agent error: {detail}"
                )
            raise RuntimeError(f"Remote Incus command failed on {node['name']}: {detail}")

        return payload.get("stdout", True)
    except requests.exceptions.ConnectionError as exc:
        raise RuntimeError(
            f"Remote node {node['name']} is unreachable at {node['url']}. Check the agent service and network."
        ) from exc
    except requests.exceptions.Timeout as exc:
        raise RuntimeError(f"Remote node {node['name']} timed out after {timeout}s") from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError(f"Remote execution request failed on {node['name']}: {exc}") from exc

# Apply Incus config
async def apply_incus_config(container_name: str, node_id: int):
    try:
        await execute_incus(container_name, f"config set {container_name} security.nesting true", node_id=node_id)
        await execute_incus(container_name, f"config set {container_name} security.privileged true", node_id=node_id)
        await execute_incus(container_name, f"config set {container_name} security.syscalls.intercept.mknod true", node_id=node_id)
        await execute_incus(container_name, f"config set {container_name} security.syscalls.intercept.setxattr true", node_id=node_id)
        await execute_incus(container_name, f"config set {container_name} linux.kernel_modules overlay,loop,nf_nat,ip_tables,ip6_tables,netlink_diag,br_netfilter", node_id=node_id)
        try:
            await execute_incus(container_name, f"config device add {container_name} fuse unix-char path=/dev/fuse", node_id=node_id)
        except:
            pass
        raw_lxc_config = (
            "lxc.apparmor.profile = unconfined\n"
            "lxc.apparmor.allow_nesting = 1\n"
            "lxc.apparmor.allow_incomplete = 1\n"
            "\n"
            "lxc.cap.drop =\n"
            "lxc.cgroup.devices.allow = a\n"
            "lxc.cgroup2.devices.allow = a\n"
            "\n"
            "lxc.mount.auto = proc:rw sys:rw cgroup:rw shmounts:rw\n"
            "\n"
            "lxc.mount.entry = /dev/fuse dev/fuse none bind,create=file 0 0\n"
        )
        await execute_incus(container_name, f"config set {container_name} raw.lxc '{raw_lxc_config}'", node_id=node_id)
        logger.info(f"Incus permissions applied to {container_name} on node {node_id}")
    except Exception as e:
        logger.error(f"Failed to apply Incus config to {container_name}: {e}")

# Apply internal permissions
async def apply_internal_permissions(container_name: str, node_id: int):
    try:
        await asyncio.sleep(5)
        commands = [
            "mkdir -p /etc/sysctl.d/",
            "echo 'net.ipv4.ip_unprivileged_port_start=0' > /etc/sysctl.d/99-custom.conf",
            "echo 'net.ipv4.ping_group_range=0 2147483647' >> /etc/sysctl.d/99-custom.conf",
            "echo 'fs.inotify.max_user_watches=524288' >> /etc/sysctl.d/99-custom.conf",
            "echo 'kernel.unprivileged_userns_clone=1' >> /etc/sysctl.d/99-custom.conf",
            "sysctl -p /etc/sysctl.d/99-custom.conf || true"
        ]
        for cmd in commands:
            try:
                await execute_incus(container_name, f"exec {container_name} -- bash -c \"{cmd}\"", node_id=node_id)
            except Exception as cmd_error:
                logger.warning(f"Command failed in {container_name}: {cmd} - {cmd_error}")
        logger.info(f"Internal permissions applied to {container_name}")
    except Exception as e:
        logger.error(f"Failed to apply internal permissions to {container_name}: {e}")

# Get or create VPS role
async def get_or_create_vps_role(guild):
    """Roles are not required by ZenXCloud; retained for legacy call sites."""
    return None


# Host resource functions
def get_host_cpu_usage():
    """Get host CPU usage - cross-platform compatible"""
    try:
        import platform
        system = platform.system()
        
        if system == "Windows":
            # Windows: Use wmic or psutil as fallback
            try:
                import psutil
                return psutil.cpu_percent(interval=1)
            except ImportError:
                # Fallback for Windows without psutil
                try:
                    result = subprocess.run(['wmic', 'os', 'get', 'TotalVisibleMemorySize'], 
                                          capture_output=True, text=True, timeout=5)
                    return 0.0  # Default value on Windows
                except:
                    return 0.0
        else:
            # Linux/Unix: Use mpstat or top
            if shutil.which("mpstat"):
                result = subprocess.run(['mpstat', '1', '1'], capture_output=True, text=True, timeout=10)
                output = result.stdout
                for line in output.split('\n'):
                    if 'all' in line and '%' in line:
                        parts = line.split()
                        idle = float(parts[-1])
                        return 100.0 - idle
            else:
                result = subprocess.run(['top', '-bn1'], capture_output=True, text=True, timeout=10)
                output = result.stdout
                for line in output.split('\n'):
                    if '%Cpu(s):' in line:
                        # Parse CPU line - format: %Cpu(s): us,sy,ni,id,wa,hi,si,st
                        cpu_data = line.split('%Cpu(s):')[1].strip()
                        parts = []
                        for item in cpu_data.split(','):
                            val = item.split()[0].strip()
                            try:
                                parts.append(float(val))
                            except ValueError:
                                parts.append(0.0)
                        
                        if len(parts) >= 8:
                            us = parts[0]
                            sy = parts[1]
                            ni = parts[2]
                            id_ = parts[3]
                            wa = parts[4]
                            hi = parts[5]
                            si = parts[6]
                            st = parts[7]
                            usage = us + sy + ni + wa + hi + si + st
                            return usage
            return 0.0
    except Exception as e:
        logger.debug(f"Error getting CPU usage: {e}")
        return 0.0

def get_host_ram_usage():
    """Get host RAM usage - cross-platform compatible"""
    try:
        import platform
        system = platform.system()
        
        if system == "Windows":
            # Windows: Use psutil or wmic
            try:
                import psutil
                mem = psutil.virtual_memory()
                return mem.percent
            except ImportError:
                # Fallback for Windows without psutil
                try:
                    result = subprocess.run(['wmic', 'OS', 'get', 'TotalVisibleMemorySize,FreePhysicalMemory'], 
                                          capture_output=True, text=True, timeout=5)
                    lines = result.stdout.strip().split('\n')
                    if len(lines) > 1:
                        values = lines[1].split()
                        if len(values) >= 2:
                            total = int(values[0])
                            free = int(values[1])
                            used = total - free
                            return (used / total * 100) if total > 0 else 0.0
                except:
                    pass
                return 0.0
        else:
            # Linux/Unix: Use free command
            result = subprocess.run(['free', '-m'], capture_output=True, text=True, timeout=10)
            lines = result.stdout.splitlines()
            if len(lines) > 1:
                mem = lines[1].split()
                total = int(mem[1])
                used = int(mem[2])
                return (used / total * 100) if total > 0 else 0.0
            return 0.0
    except Exception as e:
        logger.debug(f"Error getting RAM usage: {e}")
        return 0.0

async def get_host_stats(node_id: int) -> Dict:
    node = get_node(node_id)
    if node['is_local']:
        return {
            "cpu": get_host_cpu_usage(),
            "ram": get_host_ram_usage(),
            "disk": get_host_disk_usage()
        }
    else:
        # Remote node - handle gracefully if unreachable
        url = f"{node['url']}/api/get_host_stats"
        params = {"api_key": node["api_key"]}
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            stats = response.json()
            # Fallbacks if remote API doesn't provide
            stats['disk'] = stats.get('disk', 'Unknown')
            return stats
        except requests.exceptions.ConnectionError:
            # Remote node unreachable - return graceful defaults
            logger.debug(f"Remote node {node['name']} unreachable - returning default stats")
            return {"cpu": 0.0, "ram": 0.0, "disk": "Unknown"}
        except Exception as e:
            logger.debug(f"Failed to get stats from remote node {node['name']}: {e}")
            return {"cpu": 0.0, "ram": 0.0, "disk": "Unknown"}

def check_vps_expiration():
    """Check and auto-suspend expired VPS"""
    global bot
    try:
        warned_users = set()
        
        for user_id, vps_list in vps_data.items():
            for vps in vps_list:
                if vps.get('expiration_date'):
                    expiration_dt = datetime.fromisoformat(vps['expiration_date'])
                    days_remaining = (expiration_dt - datetime.now()).days
                    hours_remaining = ((expiration_dt - datetime.now()).total_seconds() / 3600)
                    
                    container_name = vps['container_name']
                    node_id = vps.get('node_id', 1)
                    
                    # Auto-suspend if expired
                    if days_remaining < 0:
                        if not vps.get('suspended', False):
                            try:
                                # Suspend the VPS
                                asyncio.run(execute_incus(container_name, f"stop {container_name}", node_id=node_id))
                                vps['status'] = 'stopped'
                                vps['suspended'] = True
                                vps['suspension_history'].append({
                                    'time': datetime.now().isoformat(),
                                    'reason': f'Auto-suspended due to VPS expiration on {expiration_dt.strftime("%Y-%m-%d")}',
                                    'by': 'Expiration Monitor'
                                })
                                save_vps_data_immediate()
                                logger.warning(f"VPS {container_name} auto-suspended due to expiration")
                                
                                # Notify owner
                                try:
                                    owner = asyncio.run(bot.fetch_user(int(user_id)))
                                    dm_embed = create_error_embed("🔴 VPS Expired and Suspended",
                                        f"Your VPS `{container_name}` has expired and been suspended.\n\n"
                                        f"**Expiration Date:** {expiration_dt.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                                        f"Contact an admin to renew your VPS.")
                                    asyncio.run(owner.send(embed=dm_embed))
                                except Exception as e:
                                    logger.debug(f"Failed to notify user {user_id}: {e}")
                            except Exception as e:
                                logger.error(f"Failed to auto-suspend VPS {container_name}: {e}")
                    
                    # Send warning if expiring soon
                    elif 0 < hours_remaining <= (EXPIRATION_WARNING_DAYS * 24):
                        if user_id not in warned_users:
                            try:
                                owner = asyncio.run(bot.fetch_user(int(user_id)))
                                dm_embed = create_warning_embed("⏰ VPS Expiring Soon",
                                    f"Your VPS `{container_name}` will expire in {days_remaining} day(s)!\n\n"
                                    f"**Expiration Date:** {expiration_dt.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                                    f"Contact an admin to renew your VPS before it's automatically suspended.")
                                asyncio.run(owner.send(embed=dm_embed))
                                warned_users.add(user_id)
                                logger.info(f"Sent expiration warning to user {user_id}")
                            except Exception as e:
                                logger.debug(f"Failed to notify user {user_id}: {e}")
    except Exception as e:
        logger.error(f"Error in VPS expiration check: {e}")

def resource_monitor():
    global resource_monitor_active
    last_expiration_check = time.time()
    expiration_check_interval = 3600  # Check every hour
    
    while resource_monitor_active:
        try:
            # Check VPS expiration every hour
            if time.time() - last_expiration_check > expiration_check_interval:
                check_vps_expiration()
                last_expiration_check = time.time()
            
            nodes = get_nodes()
            for node in nodes:
                # Only monitor LOCAL nodes - skip remote nodes to avoid "No route to host" errors
                if node['is_local']:
                    stats = asyncio.run(get_host_stats(node['id']))
                    cpu = stats['cpu']
                    ram = stats['ram']
                    logger.info(f"Node {node['name']}: CPU {cpu:.1f}%, RAM {ram:.1f}%")
                    if cpu > CPU_THRESHOLD or ram > RAM_THRESHOLD:
                        logger.warning(f"Node {node['name']} exceeded thresholds (CPU: {CPU_THRESHOLD}%, RAM: {RAM_THRESHOLD}%). Manual intervention required.")
                else:
                    # Remote nodes - skip monitoring to avoid connection errors
                    logger.debug(f"Skipping remote node {node['name']} - remote nodes monitored on-demand only")
            
            time.sleep(60)
        except Exception as e:
            logger.error(f"Error in resource monitor: {e}")
            time.sleep(60)

# Start resource monitoring thread
monitor_thread = threading.Thread(target=resource_monitor, daemon=True)
monitor_thread.start()

# Container stats with multi-node

# ═══════════════════════════════════════════════════════════════════════════
# ZENXCLOUD - REAL LIVE STATS (CPU / RAM / DISK straight from LXD cgroups)
# ═══════════════════════════════════════════════════════════════════════════
_zn_cpu_prev: Dict[str, Any] = {}

def _zn_parse_size_mb(val) -> int:
    """'4096MB' / '4GB' / '2GiB' / '512MiB' -> MB (int). 0 if unknown."""
    m = re.match(r"^\s*([\d.]+)\s*([a-zA-Z%]*)\s*$", str(val or ""))
    if not m or m.group(2) == "%":
        return 0
    num, unit = float(m.group(1)), m.group(2).lower()
    mult = {"": 1 / (1024 * 1024), "b": 1 / (1024 * 1024), "kb": 1 / 1000, "kib": 1 / 1024,
            "mb": 1, "mib": 1, "gb": 1000, "gib": 1024, "tb": 1000 * 1000, "tib": 1024 * 1024}.get(unit)
    return int(num * mult) if mult else 0

def _zn_fmt_bytes(b) -> str:
    b = float(b or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if b < 1024 or unit == "TB":
            return f"{b:.1f}{unit}" if unit != "B" else f"{int(b)}B"
        b /= 1024

def _zn_cpu_count(val) -> int:
    val = str(val or "").strip()
    if not val:
        return 1
    if val.isdigit():
        return max(1, int(val))
    total = 0
    for part in val.split(","):
        if "-" in part:
            a, b = part.split("-", 1)
            try:
                total += int(b) - int(a) + 1
            except ValueError:
                pass
        elif part.strip().isdigit():
            total += 1
    return max(1, total)

async def zn_live_stats(container_name: str) -> Optional[Dict]:
    """Return live stats for a LOCAL container, or None if unavailable."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "incus", "query", f"/1.0/instances/{container_name}?recursion=1",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=15)
        if proc.returncode != 0:
            return None
        inst = json.loads(out.decode())
        state = inst.get("state") or {}
        status = (inst.get("status") or "unknown").lower()
        cfg = inst.get("expanded_config") or {}
        dev = (inst.get("expanded_devices") or {}).get("root", {}) or {}

        # RAM
        mem = state.get("memory") or {}
        used_mb = int((mem.get("usage") or 0) / (1024 * 1024))
        total_mb = _zn_parse_size_mb(cfg.get("limits.memory")) or int((mem.get("total") or 0) / (1024 * 1024))
        ram = {"used": used_mb, "total": total_mb, "pct": (used_mb / total_mb * 100) if total_mb else 0.0}

        # Disk
        droot = ((state.get("disk") or {}).get("root") or {})
        disk_used = droot.get("usage")
        disk_total_mb = _zn_parse_size_mb(dev.get("size"))
        if disk_used is None:
            disk = "Unknown"
        elif disk_total_mb:
            pct = disk_used / (disk_total_mb * 1024 * 1024) * 100
            disk = f"{_zn_fmt_bytes(disk_used)}/{disk_total_mb / 1000:.0f}GB ({pct:.0f}%)" if disk_total_mb >= 1000 else f"{_zn_fmt_bytes(disk_used)}/{disk_total_mb}MB ({pct:.0f}%)"
        else:
            disk = _zn_fmt_bytes(disk_used)

        # CPU % (delta of cgroup cpu time between two samples)
        cores = _zn_cpu_count(cfg.get("limits.cpu"))
        now_ns = (state.get("cpu") or {}).get("usage") or 0
        now_t = time.monotonic()
        prev = _zn_cpu_prev.get(container_name)
        _zn_cpu_prev[container_name] = (now_ns, now_t)
        cpu_pct = 0.0
        if status == "running":
            if prev is None or now_t - prev[1] < 0.5:
                await asyncio.sleep(1.0)  # first sample: measure over 1 second
                proc2 = await asyncio.create_subprocess_exec(
                    "incus", "query", f"/1.0/instances/{container_name}/state",
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                out2, _ = await asyncio.wait_for(proc2.communicate(), timeout=15)
                st2 = json.loads(out2.decode())
                ns2, t2 = (st2.get("cpu") or {}).get("usage") or 0, time.monotonic()
                dt = max(t2 - now_t, 0.001)
                cpu_pct = (ns2 - now_ns) / (dt * 1e9 * cores) * 100
                _zn_cpu_prev[container_name] = (ns2, t2)
            else:
                dt = max(now_t - prev[1], 0.001)
                cpu_pct = (now_ns - prev[0]) / (dt * 1e9 * cores) * 100
        cpu_pct = max(0.0, min(100.0, cpu_pct))

        uptime = "Unknown"
        return {"status": status, "cpu": cpu_pct, "ram": ram, "disk": disk, "uptime": uptime, "cores": cores}
    except Exception as e:
        logger.debug(f"zn_live_stats failed for {container_name}: {e}")
        return None

async def get_container_stats(container_name: str, node_id: Optional[int] = None) -> Dict:
    if node_id is None:
        node_id = find_node_id_for_container(container_name)
    node = get_node(node_id)
    if node['is_local']:
        _zn = await zn_live_stats(container_name)
        if _zn is not None:
            try:
                _zn["uptime"] = await get_container_uptime_local(container_name)
            except Exception:
                pass
            return _zn
        status = await get_container_status_local(container_name)
        cpu = await get_container_cpu_pct_local(container_name)
        ram = await get_container_ram_local(container_name)
        disk = await get_container_disk_local(container_name)
        uptime = await get_container_uptime_local(container_name)
        return {"status": status, "cpu": cpu, "ram": ram, "disk": disk, "uptime": uptime}
    else:
        # Remote node - handle unreachable nodes gracefully without spamming logs
        url = f"{node['url']}/api/get_container_stats"
        data = {"container": container_name}
        params = {"api_key": node["api_key"]}
        try:
            response = await asyncio.to_thread(requests.post, url, json=data, params=params, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.ConnectionError:
            # Remote node unreachable - return graceful defaults
            logger.debug(f"Remote node {node['name']} unreachable for container {container_name}")
            return {"status": "unknown", "cpu": 0.0, "ram": {"used": 0, "total": 0, "pct": 0.0}, "disk": "Unknown", "uptime": "Unknown"}
        except Exception as e:
            logger.debug(f"Failed to get container stats from remote node {node['name']}: {e}")
            return {"status": "unknown", "cpu": 0.0, "ram": {"used": 0, "total": 0, "pct": 0.0}, "disk": "Unknown", "uptime": "Unknown"}

async def get_container_status_local(container_name: str):
    try:
        proc = await asyncio.create_subprocess_exec(
            "incus", "info", container_name,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await proc.communicate()
        output = stdout.decode()
        for line in output.splitlines():
            if line.startswith("Status: "):
                return line.split(": ", 1)[1].strip().lower()
        return "unknown"
    except Exception:
        return "unknown"

async def get_container_cpu_pct_local(container_name: str):
    try:
        proc = await asyncio.create_subprocess_exec(
            "incus", "exec", container_name, "--", "top", "-bn1",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await proc.communicate()
        output = stdout.decode()
        for line in output.splitlines():
            if '%Cpu(s):' in line:
                # Parse CPU line - format: %Cpu(s): us,sy,ni,id,wa,hi,si,st
                # Remove label and split by commas
                cpu_data = line.split('%Cpu(s):')[1].strip()
                parts = []
                for item in cpu_data.split(','):
                    # Extract number before the percentage/label
                    val = item.split()[0].strip()
                    try:
                        parts.append(float(val))
                    except ValueError:
                        parts.append(0.0)
                
                if len(parts) >= 8:
                    us = parts[0]  # user
                    sy = parts[1]  # system
                    ni = parts[2]  # nice
                    id_ = parts[3] # idle
                    wa = parts[4]  # wait
                    hi = parts[5]  # hardware interrupt
                    si = parts[6]  # software interrupt
                    st = parts[7]  # steal
                    return us + sy + ni + wa + hi + si + st
        return 0.0
    except Exception as e:
        logger.error(f"Error getting container CPU for {container_name}: {e}")
        return 0.0

async def get_container_ram_local(container_name: str):
    try:
        proc = await asyncio.create_subprocess_exec(
            "incus", "exec", container_name, "--", "free", "-m",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await proc.communicate()
        lines = stdout.decode().splitlines()
        if len(lines) > 1:
            parts = lines[1].split()
            total = int(parts[1])
            used = int(parts[2])
            pct = (used / total * 100) if total > 0 else 0.0
            return {'used': used, 'total': total, 'pct': pct}
        return {'used': 0, 'total': 0, 'pct': 0.0}
    except Exception as e:
        logger.error(f"Error getting RAM for {container_name}: {e}")
        return {'used': 0, 'total': 0, 'pct': 0.0}

async def get_container_disk_local(container_name: str):
    try:
        proc = await asyncio.create_subprocess_exec(
            "incus", "exec", container_name, "--", "df", "-h", "/",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await proc.communicate()
        lines = stdout.decode().splitlines()
        for line in lines:
            if '/dev/' in line and ' /' in line:
                parts = line.split()
                if len(parts) >= 5:
                    used = parts[2]
                    size = parts[1]
                    perc = parts[4]
                    return f"{used}/{size} ({perc})"
        return "Unknown"
    except Exception:
        return "Unknown"

async def get_container_uptime_local(container_name: str):
    try:
        proc = await asyncio.create_subprocess_exec(
            "incus", "exec", container_name, "--", "uptime",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await proc.communicate()
        return stdout.decode().strip() if stdout else "Unknown"
    except Exception:
        return "Unknown"

async def get_container_status(container_name: str, node_id: Optional[int] = None):
    stats = await get_container_stats(container_name, node_id)
    return stats['status']

async def get_container_cpu(container_name: str, node_id: Optional[int] = None):
    stats = await get_container_stats(container_name, node_id)
    return f"{stats['cpu']:.1f}%"

async def get_container_cpu_pct(container_name: str, node_id: Optional[int] = None):
    stats = await get_container_stats(container_name, node_id)
    return stats['cpu']

async def get_container_memory(container_name: str, node_id: Optional[int] = None):
    stats = await get_container_stats(container_name, node_id)
    ram = stats['ram']
    return f"{ram['used']}/{ram['total']} MB ({ram['pct']:.1f}%)"

async def get_container_ram_pct(container_name: str, node_id: Optional[int] = None):
    stats = await get_container_stats(container_name, node_id)
    return stats['ram']['pct']

async def get_container_networks(container_name: str, node_id: Optional[int] = None) -> Dict[str, str]:
    """Get all network interfaces and their IPs from a container using ip addr command"""
    try:
        if node_id is None:
            node_id = find_node_id_for_container(container_name)
        
        # First attempt: Use simple ip addr show command
        proc = await asyncio.create_subprocess_exec(
            "incus", "exec", container_name, "--", "ip", "addr", "show",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await proc.communicate()
        
        networks = {}
        
        if proc.returncode == 0:
            output = stdout.decode().strip()
            
            # Parse ip addr show output
            # Format: 
            # 2: eth0: <BROADCAST,RUNNING> mtu 1500
            #     inet 10.0.0.10/24 brd 10.0.0.255 scope global eth0
            
            lines = output.split('\n')
            current_interface = None
            
            for line in lines:
                # Check for interface line (starts with number and interface name)
                if line and line[0].isdigit():
                    # Extract interface name from line like "2: eth0: <BROADCAST>"
                    parts = line.split(':')
                    if len(parts) >= 2:
                        current_interface = parts[1].strip()
                
                # Check for inet line (IPv4 address)
                elif 'inet ' in line and current_interface:
                    # Extract IP from line like "    inet 10.0.0.10/24 brd 10.0.0.255 scope global eth0"
                    parts = line.strip().split()
                    if len(parts) >= 2 and parts[0] == 'inet':
                        ip_with_cidr = parts[1]
                        ip = ip_with_cidr.split('/')[0]
                        
                        # Skip loopback
                        if ip != "127.0.0.1" and current_interface != "lo":
                            networks[current_interface] = ip
        else:
            logger.warning(f"Failed to get network info for {container_name}: {stderr.decode()}")
        
        if networks:
            logger.info(f"Found {len(networks)} network interfaces on {container_name}: {networks}")
        else:
            logger.warning(f"No usable network interfaces found for {container_name}")
        
        return networks
    except Exception as e:
        logger.error(f"Error getting networks for {container_name}: {e}")
        return {}

async def get_container_disk(container_name: str, node_id: Optional[int] = None):
    stats = await get_container_stats(container_name, node_id)
    return stats['disk']

async def get_container_uptime(container_name: str, node_id: Optional[int] = None):
    stats = await get_container_stats(container_name, node_id)
    return stats['uptime']

def get_uptime():
    """Get system uptime - cross-platform compatible"""
    try:
        import platform
        system = platform.system()
        
        if system == "Windows":
            try:
                result = subprocess.run(['net', 'statistics', 'server'], 
                                      capture_output=True, text=True, timeout=5)
                output = result.stdout
                for line in output.split('\n'):
                    if 'Statistics since' in line:
                        return line.strip()
                return "Unknown"
            except:
                # Fallback: use wmic
                try:
                    result = subprocess.run(['wmic', 'os', 'get', 'lastbootuptime'], 
                                          capture_output=True, text=True, timeout=5)
                    return result.stdout.strip() if result.stdout else "Unknown"
                except:
                    return "Unknown"
        else:
            # Linux/Unix: Use uptime command
            result = subprocess.run(['uptime'], capture_output=True, text=True, timeout=5)
            return result.stdout.strip()
    except Exception as e:
        logger.debug(f"Error getting uptime: {e}")
        return "Unknown"

# Try to detect default storage pool or use common defaults
def get_default_storage_pool():
    try:
        result = subprocess.run(['incus', 'storage', 'list', '--format', 'csv'], 
                              capture_output=True, text=True)
        lines = result.stdout.strip().split('\n')
        if lines and lines[0]:
            # Get first storage pool
            return lines[0].split(',')[0]
    except:
        pass
    return "default"  # Fallback to 'default'

DEFAULT_STORAGE_POOL = os.getenv('DEFAULT_STORAGE_POOL', get_default_storage_pool())

# Bot events
@bot.event
async def on_ready():
    global _LOGO_AVATAR_UPDATED
    logger.info(f'{bot.user} has connected to Discord!')

    # Apply the supplied ZenXCloud logo as the Discord bot avatar once per run.
    if BOT_UPDATE_AVATAR and not _LOGO_AVATAR_UPDATED:
        try:
            logo_file = Path(BOT_LOGO_PATH)
            if not logo_file.is_absolute():
                logo_file = BASE_DIR / logo_file
            if logo_file.is_file():
                await bot.user.edit(avatar=logo_file.read_bytes())
                _LOGO_AVATAR_UPDATED = True
                logger.info('ZenXCloud logo applied as bot avatar.')
            else:
                logger.warning(f'Bot logo file not found: {logo_file}')
        except Exception as logo_error:
            logger.warning(f'Could not update bot avatar: {logo_error}')

    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name=f"{BOT_NAME} VPS Manager"))
    logger.info(f"{BOT_NAME} Bot is ready!")
    
    # Start auto-save background task (only once)
    if not any(task.get_name() == 'auto_save_task' for task in asyncio.all_tasks()):
        bot.loop.create_task(auto_save_task())

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(embed=create_error_embed("Missing Argument", f"Please check command usage with `{PREFIX}help`."))
    elif isinstance(error, commands.BadArgument):
        await ctx.send(embed=create_error_embed("Invalid Argument", "Please check your input and try again."))
    elif isinstance(error, commands.CheckFailure):
        error_msg = str(error) if str(error) else "You need admin permissions for this command. Contact support."
        await ctx.send(embed=create_error_embed("Access Denied", error_msg))
    elif isinstance(error, discord.NotFound):
        await ctx.send(embed=create_error_embed("Error", "The requested resource was not found. Please try again."))
    else:
        logger.error(f"Command error: {error}")
        await ctx.send(embed=create_error_embed("System Error", f"{type(error).__name__}: {str(error)[:800]}"))

# Bot commands
@bot.command(name='ping')
async def ping(ctx):
    """Check bot latency"""
    latency = round(bot.latency * 1000)
    embed = create_success_embed(
        "🏓 Pong!",
        f"Bot is responding perfectly!"
    )
    add_field(embed, "Latency", f"`{latency}ms`", inline=True)
    add_field(embed, "Status", "✅ Online", inline=True)
    add_field(embed, "Bot", f"`{BOT_NAME} v{BOT_VERSION}`", inline=True)
    await ctx.send(embed=embed)

@bot.command(name='uptime')
async def uptime(ctx):
    up = get_uptime()
    embed = create_info_embed("Host Uptime", up)
    await ctx.send(embed=embed)

@bot.command(name='thresholds')
@is_admin()
async def thresholds(ctx):
    embed = create_info_embed("Resource Thresholds", f"**CPU:** {CPU_THRESHOLD}%\n**RAM:** {RAM_THRESHOLD}%")
    await ctx.send(embed=embed)

@bot.command(name='set-threshold')
@is_admin()
async def set_threshold(ctx, cpu: int, ram: int):
    global CPU_THRESHOLD, RAM_THRESHOLD
    if cpu < 0 or ram < 0:
        await ctx.send(embed=create_error_embed("Invalid Thresholds", "Thresholds must be non-negative."))
        return
    CPU_THRESHOLD = cpu
    RAM_THRESHOLD = ram
    set_setting('cpu_threshold', str(cpu))
    set_setting('ram_threshold', str(ram))
    embed = create_success_embed("Thresholds Updated", f"**CPU:** {cpu}%\n**RAM:** {ram}%")
    await ctx.send(embed=embed)

@bot.command(name='set-status')
@is_admin()
async def set_status(ctx, activity_type: str, *, name: str):
    types = {
        'playing': discord.ActivityType.playing,
        'watching': discord.ActivityType.watching,
        'listening': discord.ActivityType.listening,
        'streaming': discord.ActivityType.streaming,
    }
    if activity_type.lower() not in types:
        await ctx.send(embed=create_error_embed("Invalid Type", "Valid types: playing, watching, listening, streaming"))
        return
    await bot.change_presence(activity=discord.Activity(type=types[activity_type.lower()], name=name))
    embed = create_success_embed("Status Updated", f"Set to {activity_type}: {name}")
    await ctx.send(embed=embed)

@bot.command(name="myvps")
async def my_vps(ctx):
    user_id = str(ctx.author.id)
    vps_list = vps_data.get(user_id, [])

    # ─── No VPS Case ───────────────────────────────────────────
    if not vps_list:
        embed = create_error_embed(
            "❌ No VPS Found",
            f"You don’t have any **{BOT_NAME} VPS** yet."
        )
        embed.add_field(
            name="🚀 Quick Actions",
            value=(
                f"• `{PREFIX}manage` – Manage VPS\n"
                f"• Contact an admin to request a VPS"
            ),
            inline=False
        )
        await ctx.send(embed=embed)
        return

    # ─── Embed ────────────────────────────────────────────────
    embed = create_info_embed(
        title="🖥️ My VPS Dashboard",
        description="Your personal VPS overview"
    )

    total_vps = len(vps_list)
    running = suspended = whitelisted = 0
    vps_cards = []

    # ─── VPS Processing ───────────────────────────────────────
    for i, vps in enumerate(vps_list, start=1):
        node = get_node(vps.get("node_id"))
        node_name = node["name"] if node else "Unknown"

        config = vps.get("config", "Custom")
        ram = vps.get("ram", "0GB")
        cpu = vps.get("cpu", "0")
        storage = vps.get("storage", "0GB")

        if vps.get("suspended"):
            status = "⛔ SUSPENDED"
            suspended += 1
        elif vps.get("status") == "running":
            status = "🟢 RUNNING"
            running += 1
        else:
            status = "🔴 STOPPED"

        if vps.get("whitelisted"):
            whitelisted += 1

        # Build VPS card
        card = (
            f"**{i}.** `{vps['container_name']}`\n"
            f"{status} • `{config}`\n"
            f"⚙️ `{ram}` RAM • `{cpu}` CPU • `{storage}` Disk\n"
            f"📍 Node: `{node_name}`"
        )
        
        # Add expiration info if set
        if vps.get('expiration_date'):
            expiration_dt = datetime.fromisoformat(vps['expiration_date'])
            days_remaining = (expiration_dt - datetime.now()).days
            
            if days_remaining < 0:
                expiration_badge = "🔴 EXPIRED"
            elif days_remaining <= EXPIRATION_WARNING_DAYS:
                expiration_badge = "🟡 EXPIRING"
            else:
                expiration_badge = "🟢 ACTIVE"
            
            card += f"\n⏰ {expiration_badge} • Expires: `{expiration_dt.strftime('%Y-%m-%d')}`"
        
        vps_cards.append(card)

    # ─── Row 1 : Summary ──────────────────────────────────────
    embed.add_field(
        name="📊 Summary",
        value=(
            f"🖥️ `{total_vps}` VPS\n"
            f"🟢 `{running}` Running\n"
            f"⛔ `{suspended}` Suspended\n"
            f"✅ `{whitelisted}` Whitelisted"
        ),
        inline=True
    )

    embed.add_field(
        name="⚡ Quick Actions",
        value=(
            f"`{PREFIX}manage`\n"
            f"`{PREFIX}reinstall`\n"
            f"`{PREFIX}status`"
        ),
        inline=True
    )

    embed.add_field(
        name="🧭 Tip",
        value="Use **manage** to control your VPS",
        inline=True
    )

    # ─── VPS Cards (Full Width) ───────────────────────────────
    vps_text = "\n\n".join(vps_cards)
    for i in range(0, len(vps_text), 1024):
        embed.add_field(
            name="🖥️ Your VPS",
            value=vps_text[i:i + 1024],
            inline=False
        )

    embed.set_footer(text=f"Made by Froggy_live • VPS Control Panel")
    embed.timestamp = ctx.message.created_at

    await ctx.send(embed=embed)

@bot.command(name='incus-list', aliases=['containers'])
@is_admin()
async def incus_list(ctx, node_id: int = 1):
    try:
        result = await execute_incus("", "list", node_id=node_id)
        node = get_node(node_id)
        embed = create_info_embed(f"Incus Containers List on {node['name']}", result)
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(embed=create_error_embed("Error", str(e)))

class NodeSelectView(discord.ui.View):
    def __init__(self, ram: int, cpu: int, disk: int, user: discord.Member, ctx, expiry_days: int = None):
        super().__init__(timeout=300)
        self.ram = ram
        self.cpu = cpu
        self.disk = disk
        self.user = user
        self.ctx = ctx
        self.expiry_days = expiry_days if expiry_days and expiry_days > 0 else DEFAULT_VPS_EXPIRATION_DAYS
        nodes = get_nodes()
        options = []
        for n in nodes:
            # Show BOTH local and remote nodes for VPS creation (multi-node support)
            current_count = get_current_vps_count(n['id'])
            if current_count < n['total_vps']:
                node_type = "📍 Local" if n['is_local'] else "🌐 Remote"
                options.append(discord.SelectOption(label=f"{n['name']} {node_type}", value=str(n['id']), description=f"{n['location']} - Available: {n['total_vps'] - current_count}"))
        if not options:
            self.add_item(discord.ui.Select(placeholder="No available nodes", disabled=True))
        else:
            self.select = discord.ui.Select(placeholder="Select a Node for the VPS", options=options)
            self.select.callback = self.select_node
            self.add_item(self.select)

    async def select_node(self, interaction: discord.Interaction):
        if str(interaction.user.id) != str(self.ctx.author.id):
            await interaction.response.send_message(embed=create_error_embed("Access Denied", "Only the command author can select."), ephemeral=True)
            return
        node_id = int(self.select.values[0])
        self.select.disabled = True
        await interaction.response.edit_message(view=self)
        os_view = OSSelectView(self.ram, self.cpu, self.disk, self.user, self.ctx, node_id, self.expiry_days)
        await interaction.followup.send(embed=create_info_embed("Select OS", "Choose the OS for the VPS."), view=os_view)

class OSSelectView(discord.ui.View):
    def __init__(self, ram: int, cpu: int, disk: int, user: discord.Member, ctx, node_id: int, expiry_days: int = None):
        super().__init__(timeout=300)
        self.ram = ram
        self.cpu = cpu
        self.disk = disk
        self.user = user
        self.ctx = ctx
        self.node_id = node_id
        self.expiry_days = expiry_days if expiry_days and expiry_days > 0 else DEFAULT_VPS_EXPIRATION_DAYS
        self.select = discord.ui.Select(
            placeholder="Select an OS for the VPS",
            options=[discord.SelectOption(label=o["label"], value=o["value"]) for o in OS_OPTIONS]
        )
        self.select.callback = self.select_os
        self.add_item(self.select)

    async def select_os(self, interaction: discord.Interaction):
        if str(interaction.user.id) != str(self.ctx.author.id):
            await interaction.response.send_message(embed=create_error_embed("Access Denied", "Only the command author can select."), ephemeral=True)
            return
        os_version = self.select.values[0]
        self.select.disabled = True
        creating_embed = create_info_embed("Creating VPS", f"Deploying {os_version} VPS for {self.user.mention} on node {self.node_id}...")
        await interaction.response.edit_message(embed=creating_embed, view=self)
        user_id = str(self.user.id)
        # Create shorter container name with GLOBAL VPS ID
        username = self.user.name.lower().replace(" ", "-")[:15]  # Limit to 15 chars
        
        # Allocate a name that is free in both the database and Incus.
        container_name, global_vps_id = await zn_allocate_container_name(username, self.node_id)
        ram_mb = self.ram * 1024
        try:
            await execute_incus(container_name, f"init {os_version} {container_name} -s {DEFAULT_STORAGE_POOL}", node_id=self.node_id)
            await execute_incus(container_name, f"config set {container_name} limits.memory {ram_mb}MB", node_id=self.node_id)
            await execute_incus(container_name, f"config set {container_name} limits.cpu {self.cpu}", node_id=self.node_id)
            await execute_incus(container_name, f"config device set {container_name} root size={self.disk}GB", node_id=self.node_id)
            await apply_incus_config(container_name, self.node_id)
            await execute_incus(container_name, f"start {container_name}", node_id=self.node_id)
            await apply_internal_permissions(container_name, self.node_id)
            # Don't recreate port forwards here - VPS not in database yet
            # Port forwards will be handled by start_vps command
            
            # Generate strong password
            root_password = generate_strong_password()
            
            # Configure SSH and set password
            success, result = await configure_ssh(container_name, self.node_id, root_password)
            if not success:
                logger.warning(f"SSH configuration partially failed: {result}")
            
            # Execute HOST_MOTD command if configured
            if HOST_MOTD:
                try:
                    await execute_incus(container_name, f"exec {container_name} -- bash -c \"{HOST_MOTD}\"", node_id=self.node_id)
                    logger.info(f"HOST_MOTD executed on {container_name}")
                except Exception as e:
                    logger.warning(f"HOST_MOTD execution failed for {container_name}: {e}")
            
            config_str = f"{self.ram}GB RAM / {self.cpu} CPU / {self.disk}GB Disk"
            vps_info = {
                "container_name": container_name,
                "node_id": self.node_id,
                "ram": f"{self.ram}GB",
                "cpu": str(self.cpu),
                "storage": f"{self.disk}GB",
                "config": config_str,
                "os_version": os_version,
                "status": "running",
                "suspended": False,
                "whitelisted": False,
                "suspension_history": [],
                "created_at": datetime.now().isoformat(),
                "shared_with": [],
                "expiration_date": (datetime.now() + timedelta(days=self.expiry_days)).isoformat(),
                "root_password": root_password,
                "id": global_vps_id
            }
            logger.info(f"🆕 Creating VPS object: {vps_info['container_name']} for user {user_id}")
            if user_id not in vps_data:
                vps_data[user_id] = []
                logger.info(f"   Created new user entry in vps_data for {user_id}")
            vps_data[user_id].append(vps_info)
            logger.info(f"   ✅ VPS added to vps_data. Total VPS for user: {len(vps_data[user_id])}")
            logger.info(f"   Total users in vps_data: {len(vps_data)}")
            
            # Allocate 1 default port per user for SSH access
            try:
                with DB_LOCK:
                    conn = get_db()
                    # Check if user already has port allocation
                    existing = conn.execute(
                        "SELECT allocated_ports FROM port_allocations WHERE user_id = ?",
                        (str(user_id),)
                    ).fetchone()
                    
                    if not existing:
                        # Give new user 1 default port
                        conn.execute(
                            "INSERT INTO port_allocations (user_id, allocated_ports, last_modified) VALUES (?, 1, CURRENT_TIMESTAMP)",
                            (str(user_id),)
                        )
                        conn.commit()
                        logger.info(f"   ✅ Allocated 1 default port for user {user_id}")
                    conn.close()
            except Exception as e:
                logger.warning(f"Could not allocate port for user {user_id}: {e}")
            
            save_vps_data_immediate()
            logger.info(f"   ✅ save_vps_data_immediate() completed")
            
            # Auto-create SSH port forward (port 22)
            try:
                ssh_port = await create_port_forward(str(user_id), container_name, 22, self.node_id)
                logger.info(f"   ✅ Auto-created SSH port forward: port 22 → {ssh_port}")
                ssh_command = f"ssh root@{YOUR_SERVER_IP} -p {ssh_port}"
            except Exception as ssh_err:
                logger.warning(f"Could not auto-create SSH port forward: {ssh_err}")
                ssh_command = "SSH port forward creation failed - contact admin"
            
            if self.ctx.guild:
                vps_role = await get_or_create_vps_role(self.ctx.guild)
                if vps_role:
                    try:
                        await self.user.add_roles(vps_role, reason=f"{BOT_NAME} VPS ownership granted")
                    except discord.Forbidden:
                        logger.warning(f"Failed to assign VPS role to {self.user.name}")
            success_embed = create_success_embed("VPS Created Successfully")
            add_field(success_embed, "Owner", self.user.mention, True)
            add_field(success_embed, "VPS ID", f"#{global_vps_id}", True)
            add_field(success_embed, "Container", f"`{container_name}`", True)
            add_field(success_embed, "Node", get_node(self.node_id)['name'], True)
            add_field(success_embed, "Resources", f"**RAM:** {self.ram}GB\n**CPU:** {self.cpu} Cores\n**Storage:** {self.disk}GB", False)
            add_field(success_embed, "OS", os_version, True)
            add_field(success_embed, "SSH Configuration", "✅ Configured (PasswordAuth enabled)", True)
            add_field(success_embed, "SSH & Password", "✅ SSH configured for password authentication\n🔐 Root password generated and sent via DM\n📧 Check your DMs for SSH credentials!", False)
            add_field(success_embed, "Features", "Nesting, Privileged, FUSE, Kernel Modules (Docker Ready), Unprivileged Ports from 0", False)
            add_field(success_embed, "Disk Note", "Run `sudo resize2fs /` inside VPS if needed to expand filesystem.", False)
            await interaction.followup.send(embed=success_embed)
            dm_embed = create_success_embed("🎉 VPS Created Successfully!", f"Your new VPS is ready to use!")
            
            # VPS Details Section
            vps_details = f"""
**VPS ID:** #{global_vps_id}
**Container:** `{container_name}`
**Configuration:** {config_str}
**Operating System:** {os_version}
**Status:** 🟢 Running
**Created:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Expiration:** {(datetime.now() + timedelta(days=self.expiry_days)).strftime('%Y-%m-%d %H:%M:%S')} ({self.expiry_days} days)
"""
            add_field(dm_embed, "📊 VPS Details", vps_details.strip(), False)
            
            # Get all network interfaces - with timeout to prevent hanging
            try:
                networks = await asyncio.wait_for(
                    get_container_networks(container_name, self.node_id),
                    timeout=3.0
                )
            except asyncio.TimeoutError:
                logger.warning(f"Timeout getting networks for {container_name}")
                networks = {}
            
            if networks:
                # Format SSH access info with all real interfaces
                ssh_access_info = f"**🔑 Quick SSH Command (External):**\n```bash\n{ssh_command}\n```\n\n**🖥️ Available Connection Points (Internal):**\n"
                for interface, ip in sorted(networks.items()):
                    ssh_access_info += f"└─ **{interface}:** `ssh root@{ip}`\n"
                ssh_access_info += f"\n**🔑 Login Credentials:**\n"
                ssh_access_info += f"**Username:** `root`\n"
                ssh_access_info += f"**Password:** `{root_password}`\n"
                ssh_access_info += f"\n**⚠️ Important:** Save this password securely!"
            else:
                # If no interfaces found, still show credentials (important!)
                ssh_access_info = f"**🔑 SSH Command:**\n```bash\n{ssh_command}\n```\n\n**🔑 Login Credentials:**\n"
                ssh_access_info += f"**Username:** `root`\n"
                ssh_access_info += f"**Password:** `{root_password}`\n"
                ssh_access_info += f"\n**📡 Network Setup:**\n"
                ssh_access_info += "Your VPS is initializing its network interfaces.\n"
                ssh_access_info += "They will be available in a few seconds.\n"
                ssh_access_info += f"\n**⚠️ Important:** Save this password securely!"
            
            add_field(dm_embed, "🔐 SSH Credentials & Access", ssh_access_info, False)
            
            # SSH Features
            features_info = """✅ **SSH:** Password authentication enabled
✅ **SFTP:** File transfer available
✅ **Root:** Full root access granted
✅ **Ports:** All ports available for forwarding
✅ **Docker:** Nesting, privileged mode, FUSE enabled
✅ **Features:** Complete Linux container with full capabilities"""
            add_field(dm_embed, "⚙️ Features & Capabilities", features_info, False)
            
            # Support Section
            support_info = f"""**Need Help?**
• Use `{PREFIX}manage` to start/stop/reinstall your VPS
• Click 🔐 in manage to regenerate password
• Contact admin for issues or upgrades
• Check logs with: `journalctl -xe`"""
            add_field(dm_embed, "📞 Support & Management", support_info, False)
            try:
                await self.user.send(embed=dm_embed)
            except discord.Forbidden:
                await self.ctx.send(embed=create_info_embed("Notification Failed", f"Couldn't send DM to {self.user.mention}. Please ensure DMs are enabled."))
        except Exception as e:
            error_embed = create_error_embed("Creation Failed", f"Error: {str(e)}")
            await interaction.followup.send(embed=error_embed)

@bot.command(name='create')
@is_admin()
async def create_vps(ctx, ram: int, cpu: int, disk: int, user: discord.Member, expiry_days: int = None):
    if ram <= 0 or cpu <= 0 or disk <= 0:
        await ctx.send(embed=create_error_embed("Invalid Specs", "RAM, CPU, and Disk must be positive integers."))
        return
    
    # Validate expiry_days if provided
    if expiry_days is not None and expiry_days <= 0:
        await ctx.send(embed=create_error_embed("Invalid Expiry Days", "Expiry days must be a positive integer."))
        return
    
    expiry_text = f" with {expiry_days} days expiry" if expiry_days else f" with {DEFAULT_VPS_EXPIRATION_DAYS} days expiry (default)"
    embed = create_info_embed("VPS Creation", f"Creating VPS for {user.mention} with {ram}GB RAM, {cpu} CPU cores, {disk}GB Disk{expiry_text}.\nSelect node below.")
    view = NodeSelectView(ram, cpu, disk, user, ctx, expiry_days)
    await ctx.send(embed=embed, view=view)

class ReinstallOSSelectView(discord.ui.View):
    def __init__(self, parent_view, container_name, owner_id, actual_idx, ram_gb, cpu, storage_gb, node_id):
        super().__init__(timeout=300)
        self.parent_view = parent_view
        self.container_name = container_name
        self.owner_id = owner_id
        self.actual_idx = actual_idx
        self.ram_gb = ram_gb
        self.cpu = cpu
        self.storage_gb = storage_gb
        self.node_id = node_id
        self.select = discord.ui.Select(
            placeholder="Select an OS for the reinstall",
            options=[discord.SelectOption(label=o["label"], value=o["value"]) for o in OS_OPTIONS]
        )
        self.select.callback = self.select_os
        self.add_item(self.select)

    async def select_os(self, interaction: discord.Interaction):
        os_version = self.select.values[0]
        self.select.disabled = True
        creating_embed = create_info_embed("Reinstalling VPS", f"Deploying {os_version} for `{self.container_name}`...")
        await interaction.response.edit_message(embed=creating_embed, view=self)
        ram_mb = self.ram_gb * 1024
        
        # Generate new password for reinstall
        new_password = generate_strong_password()
        
        try:
            # No need to delete again; already deleted in confirmation
            await execute_incus(self.container_name, f"init {os_version} {self.container_name} -s {DEFAULT_STORAGE_POOL}", node_id=self.node_id)
            await execute_incus(self.container_name, f"config set {self.container_name} limits.memory {ram_mb}MB", node_id=self.node_id)
            await execute_incus(self.container_name, f"config set {self.container_name} limits.cpu {self.cpu}", node_id=self.node_id)
            await execute_incus(self.container_name, f"config device set {self.container_name} root size={self.storage_gb}GB", node_id=self.node_id)
            await apply_incus_config(self.container_name, self.node_id)
            await execute_incus(self.container_name, f"start {self.container_name}", node_id=self.node_id)
            await apply_internal_permissions(self.container_name, self.node_id)
            
            # Configure SSH and set new password
            success, result = await configure_ssh(self.container_name, self.node_id, new_password)
            if not success:
                logger.warning(f"SSH configuration partially failed: {result}")
            
            # Execute HOST_MOTD command if configured
            if HOST_MOTD:
                try:
                    await execute_incus(self.container_name, f"exec {self.container_name} -- bash -c \"{HOST_MOTD}\"", node_id=self.node_id)
                    logger.info(f"HOST_MOTD executed on {self.container_name}")
                except Exception as e:
                    logger.warning(f"HOST_MOTD execution failed for {self.container_name}: {e}")
            
            # Don't recreate port forwards here - save to database first
            target_vps = vps_data[self.owner_id][self.actual_idx]
            target_vps["os_version"] = os_version
            target_vps["status"] = "running"
            target_vps["suspended"] = False
            target_vps["created_at"] = datetime.now().isoformat()
            target_vps["root_password"] = new_password
            config_str = f"{self.ram_gb}GB RAM / {self.cpu} CPU / {self.storage_gb}GB Disk"
            target_vps["config"] = config_str
            # IMPORTANT: Preserve expiration date during reinstall
            # If expiration_date is missing or None, set it to current expiration + DEFAULT_VPS_EXPIRATION_DAYS
            if not target_vps.get('expiration_date'):
                # No expiration was set, so set it now
                target_vps['expiration_date'] = (datetime.now() + timedelta(days=DEFAULT_VPS_EXPIRATION_DAYS)).isoformat()
            # If expiration_date exists, keep it as is - don't reset on reinstall
            save_vps_data_immediate()
            
            # Recreate all port forwards (SSH and others) after reinstall - preserves all forwarding rules
            try:
                readded = await recreate_port_forwards(self.container_name)
                logger.info(f"✅ Recreated {readded} port forwards after reinstall for {self.container_name}")
            except Exception as e:
                logger.warning(f"Could not recreate port forwards after reinstall: {e}")
            success_embed = create_success_embed("Reinstall Complete", f"VPS `{self.container_name}` has been successfully reinstalled!")
            add_field(success_embed, "Resources", f"**RAM:** {self.ram_gb}GB\n**CPU:** {self.cpu} Cores\n**Storage:** {self.storage_gb}GB", False)
            add_field(success_embed, "OS", os_version, True)
            add_field(success_embed, "SSH Configuration", "✅ Configured (PasswordAuth enabled)\n🔐 New password generated and sent via DM", True)
            add_field(success_embed, "Features", "Nesting, Privileged, FUSE, Kernel Modules (Docker Ready), Unprivileged Ports from 0", False)
            add_field(success_embed, "Disk Note", "Run `sudo resize2fs /` inside VPS if needed to expand filesystem.", False)
            await interaction.followup.send(embed=success_embed, ephemeral=True)
            
            # Send DM to owner with new password
            try:
                owner = await bot.fetch_user(int(self.owner_id))
                dm_embed = create_success_embed("🔄 VPS Reinstalled Successfully!", f"Your VPS `{self.container_name}` is ready with a new operating system!")
                
                # VPS Details Section
                vps_details = f"""
**Container:** `{self.container_name}`
**New OS:** {os_version}
**Configuration:** {self.ram_gb}GB RAM / {self.cpu} CPU / {self.storage_gb}GB Disk
**Status:** 🟢 Running
**Reinstalled:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
                add_field(dm_embed, "📊 VPS Details", vps_details.strip(), False)
                
                # Get all network interfaces - with timeout to prevent hanging
                try:
                    networks = await asyncio.wait_for(
                        get_container_networks(self.container_name, self.node_id),
                        timeout=3.0
                    )
                except asyncio.TimeoutError:
                    logger.warning(f"Timeout getting networks for {self.container_name}")
                    networks = {}
                
                if networks:
                    # Get SSH port forward if available
                    try:
                        with DB_LOCK:
                            conn = get_db()
                            ssh_forward = conn.execute(
                                "SELECT host_port FROM port_forwards WHERE vps_container = ? AND vps_port = 22",
                                (self.container_name,)
                            ).fetchone()
                            conn.close()
                        
                        if ssh_forward:
                            ssh_port = ssh_forward[0]
                            ssh_command = f"ssh root@{YOUR_SERVER_IP} -p {ssh_port}"
                            ssh_access_info = f"**🔑 Quick SSH Command (External):**\n```bash\n{ssh_command}\n```\n\n**🖥️ Available Connection Points (Internal):**\n"
                        else:
                            ssh_access_info = "**🖥️ Available Connection Points:**\n"
                    except:
                        ssh_access_info = "**🖥️ Available Connection Points:**\n"
                    
                    for interface, ip in sorted(networks.items()):
                        ssh_access_info += f"└─ **{interface}:** `ssh root@{ip}`\n"
                    ssh_access_info += f"\n**🔑 New Login Credentials:**\n"
                    ssh_access_info += f"**Username:** `root`\n"
                    ssh_access_info += f"**Password:** `{new_password}`\n"
                    ssh_access_info += f"\n**⚠️ Important:** Save this password securely!"
                else:
                    # If no interfaces found, still show credentials (important!)
                    # Try to get SSH port forward
                    try:
                        with DB_LOCK:
                            conn = get_db()
                            ssh_forward = conn.execute(
                                "SELECT host_port FROM port_forwards WHERE vps_container = ? AND vps_port = 22",
                                (self.container_name,)
                            ).fetchone()
                            conn.close()
                        
                        if ssh_forward:
                            ssh_port = ssh_forward[0]
                            ssh_command = f"ssh root@{YOUR_SERVER_IP} -p {ssh_port}"
                            ssh_access_info = f"**🔑 SSH Command:**\n```bash\n{ssh_command}\n```\n\n"
                        else:
                            ssh_access_info = ""
                    except:
                        ssh_access_info = ""
                    
                    ssh_access_info += "**🔑 New Login Credentials:**\n"
                    ssh_access_info += f"**Username:** `root`\n"
                    ssh_access_info += f"**Password:** `{new_password}`\n"
                    ssh_access_info += f"\n**📡 Network Setup:**\n"
                    ssh_access_info += "Your VPS is initializing its network interfaces.\n"
                    ssh_access_info += "They will be available in a few seconds.\n"
                    ssh_access_info += f"\n**⚠️ Important:** Save this password securely!"
                
                add_field(dm_embed, "🔐 SSH Credentials & Access", ssh_access_info, False)
                
                # SSH Features
                features_info = """✅ **SSH:** Password authentication enabled
✅ **SFTP:** File transfer available
✅ **Root:** Full root access granted
✅ **Ports:** All ports available for forwarding
✅ **Docker:** Nesting, privileged mode, FUSE enabled
✅ **Fresh:** Clean OS installation ready to use"""
                add_field(dm_embed, "⚙️ Features & Capabilities", features_info, False)
                
                # Support Section
                support_info = f"""**Need Help?**
• Use `{PREFIX}manage` to manage your VPS
• Click 🔐 in manage to regenerate password
• Contact admin for issues or upgrades
• Your data from the previous OS has been wiped"""
                add_field(dm_embed, "📞 Support & Management", support_info, False)
                
                await owner.send(embed=dm_embed)
            except Exception as e:
                logger.warning(f"Failed to send reinstall DM to {self.owner_id}: {e}")
            
            self.stop()
        except Exception as e:
            error_embed = create_error_embed("Reinstall Failed", f"Error: {str(e)}")
            await interaction.followup.send(embed=error_embed, ephemeral=True)
            self.stop()

# ═══════════════════════════════════════════════════════════════════════════
# SSHX HELPERS
# ═══════════════════════════════════════════════════════════════════════════
import re as _re

SSHX_URL_RE = _re.compile(r"https://sshx\.io/s/[^\s]+")


async def _incus_bash(container_name: str, node_id: int, script: str, timeout: int = 180):
    """Run a bash script inside the container via `incus exec` (quoting-safe)."""
    out = await execute_incus(
        container_name,
        f"exec {container_name} -- bash -c {shlex.quote(script)}",
        timeout=timeout,
        node_id=node_id,
    )
    return out if isinstance(out, str) else ""


async def start_sshx(container_name: str, node_id: int) -> Optional[str]:
    """Install sshx (if missing), start it in the background and return the share link."""
    script = (
        "export DEBIAN_FRONTEND=noninteractive; "
        "if ! command -v sshx >/dev/null 2>&1; then "
        "  command -v curl >/dev/null 2>&1 || (apt-get update -qq && apt-get install -y -qq curl ca-certificates); "
        "  curl -sSf https://sshx.io/get | sh; "
        "fi; "
        "pkill -x sshx 2>/dev/null || true; "
        "rm -f /tmp/sshx.log; "
        "setsid nohup sshx -q > /tmp/sshx.log 2>&1 < /dev/null & "
        "for i in $(seq 1 20); do "
        "  grep -q 'sshx.io/s/' /tmp/sshx.log 2>/dev/null && break; sleep 1; "
        "done; "
        "cat /tmp/sshx.log"
    )
    out = await _incus_bash(container_name, node_id, script, timeout=240)
    match = SSHX_URL_RE.search(out)
    return match.group(0) if match else None


# ═══════════════════════════════════════════════════════════════════════════
# VPS PANEL EXTRA FEATURES (Restart, Network, Backup, Password, File Manager,
# SSH, Tunnel, AI Health, Change Password, Delete VPS, Refresh)
# ═══════════════════════════════════════════════════════════════════════════
import io as _io
import base64 as _b64
import posixpath as _pp

MAX_BACKUPS = 3
MAX_DOWNLOAD_BYTES = 5 * 1024 * 1024
TRYCLOUDFLARE_URL_RE = _re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
BACKUP_NAME_RE = _re.compile(r"bot-\d{8}-\d{6}")
SAFE_PASSWORD_RE = _re.compile(r"^[A-Za-z0-9!@#$%^&*_\-.+=]{8,64}$")
PROTECTED_DELETE_EXACT = {
    "/", "/bin", "/boot", "/dev", "/etc", "/home", "/lib", "/lib32", "/lib64",
    "/opt", "/proc", "/root", "/run", "/sbin", "/srv", "/sys", "/usr", "/var",
}
PROTECTED_DELETE_TREES = ("/proc", "/sys", "/dev", "/boot", "/bin", "/sbin", "/lib", "/lib32", "/lib64")


def _clean_path(raw: str, base: str = "/root") -> str:
    """Normalize a user supplied path (absolute, or relative to `base`)."""
    raw = (raw or "").strip()
    if not raw:
        raw = base
    if any(ch in raw for ch in ("\x00", "\n", "\r")):
        raise ValueError("Invalid characters in path.")
    if not raw.startswith("/"):
        raw = _pp.join(base, raw)
    return _pp.normpath(raw)


def _is_protected_path(path: str) -> bool:
    if path in PROTECTED_DELETE_EXACT:
        return True
    return any(path == t or path.startswith(t + "/") for t in PROTECTED_DELETE_TREES)


def _find_vps(container_name: str):
    """Return (owner_id, vps_dict) for a container name, or (None, None)."""
    for owner_id, lst in vps_data.items():
        for v in lst:
            if v.get('container_name') == container_name:
                return owner_id, v
    return None, None


def _fmt_seconds(seconds: int) -> str:
    seconds = max(0, int(seconds))
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m, _ = divmod(rem, 60)
    parts = []
    if d:
        parts.append(f"{d}d")
    if h or d:
        parts.append(f"{h}h")
    parts.append(f"{m}m")
    return " ".join(parts)


async def vps_restart(container_name: str, node_id: int) -> str:
    """Restart a VPS (starts it if it is stopped). Returns 'restarted' or 'started'."""
    action = "restarted"
    try:
        await execute_incus(container_name, f"restart {container_name}", timeout=180, node_id=node_id)
    except Exception as e:
        err = str(e).lower()
        if "already stopped" in err or "not running" in err or "is stopped" in err:
            await execute_incus(container_name, f"start {container_name}", timeout=120, node_id=node_id)
            action = "started"
        else:
            raise
    owner_id, vps = _find_vps(container_name)
    if vps is not None:
        vps['status'] = 'running'
        save_vps_data_immediate()
    await apply_internal_permissions(container_name, node_id)
    readded = await recreate_port_forwards(container_name)
    return f"{action}|{readded}"


async def vps_backup(container_name: str, node_id: int):
    """Create an Incus snapshot and keep only the newest MAX_BACKUPS bot snapshots."""
    name = datetime.now().strftime("bot-%Y%m%d-%H%M%S")
    await execute_incus(container_name, f"snapshot {container_name} {name}", timeout=300, node_id=node_id)
    info = await execute_incus(container_name, f"info {container_name}", timeout=60, node_id=node_id)
    info = info if isinstance(info, str) else ""
    names = sorted(set(BACKUP_NAME_RE.findall(info)))
    if name not in names:
        names.append(name)
        names.sort()
    removed = 0
    for old in names[:-MAX_BACKUPS]:
        try:
            await execute_incus(container_name, f"delete {container_name}/{old}", timeout=120, node_id=node_id)
            removed += 1
        except Exception as e:
            logger.warning(f"Could not prune old backup {old} of {container_name}: {e}")
    kept = names[-MAX_BACKUPS:]
    return name, kept, removed


async def vps_network_info(container_name: str, node_id: int) -> Dict[str, Any]:
    script = (
        "echo \"IFACES<<\"; ip -4 -o addr show 2>/dev/null | awk '$2!=\"lo\" {print $2\" \"$4}'; echo \">>\"; "
        "echo \"PUBLIC=$(curl -s -m 5 https://api.ipify.org 2>/dev/null || wget -qO- -T 5 https://api.ipify.org 2>/dev/null)\"; "
        "echo \"NET=$(timeout 4 bash -c 'echo > /dev/tcp/1.1.1.1/53' >/dev/null 2>&1 && echo up || echo down)\"; "
        "echo \"DNS=$(getent hosts google.com >/dev/null 2>&1 && echo ok || echo fail)\"; "
        "exit 0"
    )
    out = await _incus_bash(container_name, node_id, script, timeout=60)
    info: Dict[str, Any] = {"ifaces": [], "public": "", "net": "down", "dns": "fail"}
    in_if = False
    for line in out.splitlines():
        line = line.strip()
        if line == "IFACES<<":
            in_if = True
            continue
        if line == ">>":
            in_if = False
            continue
        if in_if and line:
            info["ifaces"].append(line)
        elif line.startswith("PUBLIC="):
            info["public"] = line.split("=", 1)[1].strip()
        elif line.startswith("NET="):
            info["net"] = line.split("=", 1)[1].strip()
        elif line.startswith("DNS="):
            info["dns"] = line.split("=", 1)[1].strip()
    return info


HEALTH_SCRIPT = (
    "echo \"LOAD=$(cut -d' ' -f1-3 /proc/loadavg)\"; "
    "echo \"CPUS=$(nproc 2>/dev/null || echo 1)\"; "
    "awk '/MemTotal/{t=$2}/MemAvailable/{a=$2}END{printf \"MEM=%d %d\\n\", t/1024, (t-a)/1024}' /proc/meminfo; "
    "awk '/SwapTotal/{t=$2}/SwapFree/{f=$2}END{printf \"SWAP=%d %d\\n\", t/1024, (t-f)/1024}' /proc/meminfo; "
    "df -P / 2>/dev/null | awk 'NR==2 {gsub(\"%\",\"\",$5); print \"DISK=\"$2\" \"$3\" \"$5}'; "
    "echo \"UPTIME=$(cut -d. -f1 /proc/uptime)\"; "
    "echo \"SSH=$( (pgrep -x sshd >/dev/null 2>&1 && echo up) || echo down)\"; "
    "echo \"ZOMBIES=$(ps -eo stat --no-headers 2>/dev/null | grep -c '^Z')\"; "
    "echo \"PROCS=$(ps -e --no-headers 2>/dev/null | wc -l)\"; "
    "echo \"NET=$(timeout 4 bash -c 'echo > /dev/tcp/1.1.1.1/53' >/dev/null 2>&1 && echo up || echo down)\"; "
    "echo \"FAILED=$(systemctl --failed --no-legend 2>/dev/null | wc -l)\"; "
    "echo \"TOP:\"; ps -eo comm,%cpu,%mem --sort=-%cpu --no-headers 2>/dev/null | head -3; "
    "exit 0"
)


def _parse_health_output(out: str) -> Dict[str, Any]:
    data: Dict[str, Any] = {"_top": []}
    in_top = False
    for line in (out or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if line == "TOP:":
            in_top = True
            continue
        if in_top:
            data["_top"].append(line)
        elif "=" in line:
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip()
    return data


def _num(value, default=0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _health_analysis(d: Dict[str, Any]):
    """Rule based health analysis. Returns (score, label, color, lines, tips)."""
    score = 100
    lines: List[str] = []
    tips: List[str] = []

    cpus = max(1, int(_num(d.get("CPUS"), 1)))
    load_parts = (d.get("LOAD") or "0 0 0").split()
    load1 = _num(load_parts[0]) if load_parts else 0.0
    ratio = load1 / cpus
    if ratio >= 1.5:
        score -= 25
        icon = "🔴"
        tips.append("CPU load is very high - check heavy processes with `top` or `htop`.")
    elif ratio >= 1.0:
        score -= 10
        icon = "🟡"
        tips.append("CPU load is high - something is using a lot of CPU.")
    else:
        icon = "🟢"
    lines.append(f"{icon} **CPU Load:** {' / '.join(load_parts[:3])} ({cpus} core{'s' if cpus != 1 else ''})")

    mem = (d.get("MEM") or "0 0").split()
    mem_total = _num(mem[0]) if len(mem) > 0 else 0.0
    mem_used = _num(mem[1]) if len(mem) > 1 else 0.0
    mem_pct = (mem_used / mem_total * 100) if mem_total > 0 else 0.0
    if mem_pct >= 90:
        score -= 25
        icon = "🔴"
        tips.append("RAM is almost full - stop unused apps or ask for more RAM.")
    elif mem_pct >= 80:
        score -= 10
        icon = "🟡"
        tips.append("RAM usage is high.")
    else:
        icon = "🟢"
    lines.append(f"{icon} **RAM:** {int(mem_used)}/{int(mem_total)} MB ({mem_pct:.0f}%)")

    swap = (d.get("SWAP") or "0 0").split()
    swap_total = _num(swap[0]) if len(swap) > 0 else 0.0
    swap_used = _num(swap[1]) if len(swap) > 1 else 0.0
    if swap_total > 0 and swap_used / swap_total > 0.5:
        score -= 5
        tips.append("Swap is heavily used - the VPS is running low on memory.")

    disk = (d.get("DISK") or "0 0 0").split()
    disk_total_kb = _num(disk[0]) if len(disk) > 0 else 0.0
    disk_used_kb = _num(disk[1]) if len(disk) > 1 else 0.0
    disk_pct = _num(disk[2]) if len(disk) > 2 else 0.0
    if disk_pct >= 90:
        score -= 25
        icon = "🔴"
        tips.append("Disk is almost full - delete old files/logs (`apt clean`, `journalctl --vacuum-size=100M`).")
    elif disk_pct >= 80:
        score -= 10
        icon = "🟡"
        tips.append("Disk usage is getting high.")
    else:
        icon = "🟢"
    lines.append(f"{icon} **Disk:** {disk_used_kb / 1048576:.1f}/{disk_total_kb / 1048576:.1f} GB ({disk_pct:.0f}%)")

    if d.get("NET") == "up":
        lines.append("🟢 **Internet:** Connected")
    else:
        score -= 15
        lines.append("🔴 **Internet:** No connection")
        tips.append("VPS has no internet access - check the network / DNS settings.")

    if d.get("SSH") == "up":
        lines.append("🟢 **SSH Service:** Running")
    else:
        score -= 15
        lines.append("🔴 **SSH Service:** Not running")
        tips.append("SSH is down - click **Change Password** to reconfigure and restart SSH.")

    failed = int(_num(d.get("FAILED"), 0))
    if failed > 0:
        score -= 5
        lines.append(f"🟡 **Failed services:** {failed}")
        tips.append("Some systemd services failed - check with `systemctl --failed`.")

    zombies = int(_num(d.get("ZOMBIES"), 0))
    if zombies > 5:
        score -= 5
        lines.append(f"🟡 **Zombie processes:** {zombies}")
        tips.append("Many zombie processes - restart the VPS to clear them.")

    score = max(0, min(100, score))
    if score >= 85:
        label, color = "🟢 Excellent", 0x00ff88
    elif score >= 65:
        label, color = "🟡 Fair", 0xffaa00
    else:
        label, color = "🔴 Critical", 0xff3366
    if not tips:
        tips.append("Everything looks healthy. No action needed.")
    return score, label, color, lines, tips


async def start_tunnel(container_name: str, node_id: int, port: int) -> Optional[str]:
    """Install cloudflared (if missing), start a quick tunnel to localhost:port and return the URL."""
    port = int(port)
    script = (
        "export DEBIAN_FRONTEND=noninteractive; "
        "if ! command -v cloudflared >/dev/null 2>&1; then "
        "  command -v curl >/dev/null 2>&1 || (apt-get update -qq && apt-get install -y -qq curl ca-certificates); "
        "  case \"$(uname -m)\" in x86_64) A=amd64;; aarch64|arm64) A=arm64;; armv7l|armhf) A=arm;; *) A=amd64;; esac; "
        "  curl -fsSL -o /usr/local/bin/cloudflared "
        "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-$A "
        "  && chmod +x /usr/local/bin/cloudflared; "
        "fi; "
        "pkill -x cloudflared 2>/dev/null || true; "
        "rm -f /tmp/cloudflared.log; "
        f"setsid nohup cloudflared tunnel --no-autoupdate --url http://localhost:{port} > /tmp/cloudflared.log 2>&1 < /dev/null & "
        "for i in $(seq 1 40); do "
        "  grep -q 'trycloudflare.com' /tmp/cloudflared.log 2>/dev/null && break; sleep 1; "
        "done; "
        "cat /tmp/cloudflared.log 2>/dev/null; exit 0"
    )
    out = await _incus_bash(container_name, node_id, script, timeout=300)
    match = TRYCLOUDFLARE_URL_RE.search(out)
    return match.group(0) if match else None


async def perform_vps_delete(owner_id: str, container_name: str, node_id: int, guild=None) -> str:
    """Delete the container, DB rows and in-memory entry. Raises if the container could not be removed."""
    try:
        await execute_incus(container_name, f"delete {container_name} --force", timeout=180, node_id=node_id)
        node_result = "Container deleted successfully."
    except Exception as e:
        err = str(e).lower()
        if any(x in err for x in ("not found", "does not exist", "no such")):
            node_result = "Container not found (database cleaned)."
        else:
            raise

    with DB_LOCK:
        conn = get_db()
        try:
            conn.execute("DELETE FROM vps WHERE container_name = ?", (container_name,))
            conn.execute("DELETE FROM port_forwards WHERE vps_container = ?", (container_name,))
            conn.commit()
        finally:
            conn.close()

    lst = vps_data.get(owner_id)
    if lst is not None:
        lst[:] = [v for v in lst if v.get('container_name') != container_name]
        if not lst:
            del vps_data[owner_id]
            if guild is not None:
                try:
                    member = guild.get_member(int(owner_id)) or await guild.fetch_member(int(owner_id))
                    role = await get_or_create_vps_role(guild)
                    if member and role and role in member.roles:
                        await member.remove_roles(role, reason="No VPS ownership")
                except Exception as e:
                    logger.warning(f"Failed to remove VPS role from {owner_id}: {e}")
    save_vps_data_immediate()
    return node_result


class ChangePasswordModal(discord.ui.Modal, title="🔑 Change Root Password"):
    new_password = discord.ui.TextInput(
        label="New password (leave empty for random)",
        placeholder="8-64 chars: letters, numbers and ! @ # $ % ^ & * _ - . + =",
        required=False,
        max_length=64,
    )

    def __init__(self, container_name: str, node_id: int):
        super().__init__(timeout=300)
        self.container_name = container_name
        self.node_id = node_id

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        pw = (self.new_password.value or "").strip() or generate_strong_password()
        if not SAFE_PASSWORD_RE.fullmatch(pw):
            await interaction.followup.send(embed=create_error_embed(
                "Invalid Password",
                "Password must be 8-64 characters and may only contain letters, numbers and `! @ # $ % ^ & * _ - . + =`"
            ), ephemeral=True)
            return
        try:
            ok, result = await configure_ssh(self.container_name, self.node_id, pw)
            if ok:
                embed = create_success_embed("Password Changed", f"New root password set for `{self.container_name}`")
                add_field(embed, "🔐 New Password", f"`{pw}`\n*Save this password securely!*", False)
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.followup.send(embed=create_error_embed("Change Failed", str(result)[:900]), ephemeral=True)
        except Exception as e:
            logger.error(f"Change password error for {self.container_name}: {e}", exc_info=True)
            await interaction.followup.send(embed=create_error_embed("Error", str(e)[:900]), ephemeral=True)

    async def on_error(self, interaction: discord.Interaction, error: Exception):
        logger.error(f"ChangePasswordModal error: {error}", exc_info=True)
        try:
            if interaction.response.is_done():
                await interaction.followup.send(embed=create_error_embed("Error", str(error)[:500]), ephemeral=True)
            else:
                await interaction.response.send_message(embed=create_error_embed("Error", str(error)[:500]), ephemeral=True)
        except Exception:
            pass


class TunnelModal(discord.ui.Modal, title="🔄 Start Tunnel"):
    port = discord.ui.TextInput(
        label="Port inside the VPS to expose",
        default="80",
        placeholder="e.g. 80, 3000, 8080",
        max_length=5,
    )

    def __init__(self, container_name: str, node_id: int):
        super().__init__(timeout=300)
        self.container_name = container_name
        self.node_id = node_id

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            port = int(self.port.value.strip())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            await interaction.followup.send(embed=create_error_embed("Invalid Port", "Port must be a number between 1 and 65535."), ephemeral=True)
            return
        await interaction.followup.send(embed=create_info_embed("Tunnel", "Setting up Cloudflare tunnel... (first time can take ~30s)"), ephemeral=True)
        try:
            link = await start_tunnel(self.container_name, self.node_id, port)
            if not link:
                await interaction.followup.send(embed=create_error_embed(
                    "Tunnel Failed",
                    "Could not get a tunnel link. Check that the VPS has internet access and that a service is listening on that port."
                ), ephemeral=True)
                return
            embed = create_success_embed("🔄 Tunnel Ready", f"Port `{port}` of `{self.container_name}` is now public at:")
            add_field(embed, "Link", link, False)
            embed.set_footer(text="⚠️ Anyone with this link can reach that port. Click Tunnel again to get a new link.")
            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as e:
            logger.error(f"Tunnel error for {self.container_name}: {e}", exc_info=True)
            await interaction.followup.send(embed=create_error_embed("Tunnel Error", str(e)[:500]), ephemeral=True)

    async def on_error(self, interaction: discord.Interaction, error: Exception):
        logger.error(f"TunnelModal error: {error}", exc_info=True)
        try:
            if interaction.response.is_done():
                await interaction.followup.send(embed=create_error_embed("Error", str(error)[:500]), ephemeral=True)
            else:
                await interaction.response.send_message(embed=create_error_embed("Error", str(error)[:500]), ephemeral=True)
        except Exception:
            pass


class FMPathModal(discord.ui.Modal):
    """Modal used by the File Manager buttons (list / download / upload / mkdir / delete)."""
    TITLES = {
        'list': "📂 List Directory",
        'download': "⬇️ Download File",
        'upload': "⬆️ Upload From URL",
        'mkdir': "📁 New Folder",
        'delete': "🗑️ Delete File / Folder",
    }

    def __init__(self, fm_view, action: str):
        super().__init__(title=self.TITLES[action], timeout=300)
        self.fm = fm_view
        self.action = action
        if action == 'upload':
            label = "Destination folder"
        elif action == 'list':
            label = "Folder path"
        elif action == 'mkdir':
            label = "New folder path"
        else:
            label = "File path"
        default = fm_view.cwd if action in ('list', 'upload') else None
        self.path = discord.ui.TextInput(label=label, default=default, placeholder="/root", max_length=300)
        self.add_item(self.path)
        self.url = None
        if action == 'upload':
            self.url = discord.ui.TextInput(label="File URL (http/https)", placeholder="https://example.com/file.zip", max_length=500)
            self.add_item(self.url)

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        fm = self.fm
        try:
            path = _clean_path(self.path.value, fm.cwd)
        except ValueError as e:
            await interaction.followup.send(embed=create_error_embed("Invalid Path", str(e)), ephemeral=True)
            return
        q = shlex.quote(path)
        try:
            if self.action == 'list':
                script = (
                    f"if [ -d {q} ]; then echo '__DIR__'; fi; "
                    f"ls -lAh --group-directories-first -- {q} 2>&1 | head -60; exit 0"
                )
                out = await _incus_bash(fm.container_name, fm.node_id, script, timeout=60)
                is_dir = out.startswith("__DIR__")
                if is_dir:
                    fm.cwd = path
                    out = out[len("__DIR__"):].lstrip("\n")
                if len(out) > 1800:
                    out = out[:1800] + "\n... (truncated)"
                embed = create_info_embed(f"📂 {path}", f"```\n{out or '(empty)'}\n```")
                await interaction.followup.send(embed=embed, ephemeral=True)

            elif self.action == 'download':
                script = (
                    f"if [ ! -f {q} ]; then echo NOTFILE; exit 0; fi; "
                    f"s=$(stat -c %s {q}); "
                    f"if [ \"$s\" -gt {MAX_DOWNLOAD_BYTES} ]; then echo \"TOOBIG $s\"; exit 0; fi; "
                    f"echo OK; base64 -w0 -- {q}; exit 0"
                )
                out = await _incus_bash(fm.container_name, fm.node_id, script, timeout=180)
                first, _, rest = out.partition("\n")
                first = first.strip()
                if first == "NOTFILE":
                    await interaction.followup.send(embed=create_error_embed("Not Found", f"`{path}` is not a file."), ephemeral=True)
                elif first.startswith("TOOBIG"):
                    await interaction.followup.send(embed=create_error_embed("Too Large", f"File is bigger than {MAX_DOWNLOAD_BYTES // (1024 * 1024)} MB limit."), ephemeral=True)
                elif first == "OK":
                    data = _b64.b64decode(rest.strip()) if rest.strip() else b""
                    filename = _pp.basename(path) or "file"
                    await interaction.followup.send(
                        content=f"⬇️ `{path}` ({len(data)} bytes)",
                        file=discord.File(_io.BytesIO(data), filename=filename),
                        ephemeral=True,
                    )
                else:
                    await interaction.followup.send(embed=create_error_embed("Download Failed", out[:500] or "Unknown error"), ephemeral=True)

            elif self.action == 'upload':
                url = (self.url.value or "").strip()
                if not _re.match(r"^https?://\S+$", url):
                    await interaction.followup.send(embed=create_error_embed("Invalid URL", "URL must start with http:// or https://"), ephemeral=True)
                    return
                qu = shlex.quote(url)
                script = (
                    f"mkdir -p {q} && cd {q} && "
                    f"if command -v wget >/dev/null 2>&1; then wget -q --timeout=30 {qu}; "
                    f"elif command -v curl >/dev/null 2>&1; then curl -fsSLO --max-time 300 {qu}; "
                    f"else echo 'NO_DOWNLOADER'; fi; exit 0"
                )
                out = await _incus_bash(fm.container_name, fm.node_id, script, timeout=360)
                if "NO_DOWNLOADER" in out:
                    await interaction.followup.send(embed=create_error_embed("Upload Failed", "Neither wget nor curl is installed in the VPS."), ephemeral=True)
                else:
                    fm.cwd = path
                    await interaction.followup.send(embed=create_success_embed("Upload Done", f"File downloaded into `{path}`.\nUse **List** to check it."), ephemeral=True)

            elif self.action == 'mkdir':
                await _incus_bash(fm.container_name, fm.node_id, f"mkdir -p -- {q}", timeout=60)
                await interaction.followup.send(embed=create_success_embed("Folder Created", f"`{path}`"), ephemeral=True)

            elif self.action == 'delete':
                if _is_protected_path(path):
                    await interaction.followup.send(embed=create_error_embed("Protected Path", f"`{path}` is a protected system path and cannot be deleted."), ephemeral=True)
                    return
                await _incus_bash(fm.container_name, fm.node_id, f"rm -rf -- {q}", timeout=120)
                await interaction.followup.send(embed=create_success_embed("Deleted", f"`{path}` has been deleted."), ephemeral=True)
        except Exception as e:
            logger.error(f"File manager error ({self.action}) on {fm.container_name}: {e}", exc_info=True)
            await interaction.followup.send(embed=create_error_embed("File Manager Error", str(e)[:500]), ephemeral=True)

    async def on_error(self, interaction: discord.Interaction, error: Exception):
        logger.error(f"FMPathModal error: {error}", exc_info=True)
        try:
            if interaction.response.is_done():
                await interaction.followup.send(embed=create_error_embed("Error", str(error)[:500]), ephemeral=True)
            else:
                await interaction.response.send_message(embed=create_error_embed("Error", str(error)[:500]), ephemeral=True)
        except Exception:
            pass


class FileManagerView(discord.ui.View):
    """Ephemeral file manager for one VPS."""
    def __init__(self, opener_id, container_name: str, node_id: int):
        super().__init__(timeout=300)
        self.opener_id = str(opener_id)
        self.container_name = container_name
        self.node_id = node_id
        self.cwd = "/root"

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.opener_id:
            await interaction.response.send_message(embed=create_error_embed("Access Denied", "This is not your file manager!"), ephemeral=True)
            return False
        return True

    @discord.ui.button(label="📂 List", style=discord.ButtonStyle.primary, row=0)
    async def fm_list(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FMPathModal(self, 'list'))

    @discord.ui.button(label="⬇️ Download", style=discord.ButtonStyle.success, row=0)
    async def fm_download(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FMPathModal(self, 'download'))

    @discord.ui.button(label="⬆️ Upload (URL)", style=discord.ButtonStyle.success, row=0)
    async def fm_upload(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FMPathModal(self, 'upload'))

    @discord.ui.button(label="📁 New Folder", style=discord.ButtonStyle.secondary, row=1)
    async def fm_mkdir(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FMPathModal(self, 'mkdir'))

    @discord.ui.button(label="🗑️ Delete", style=discord.ButtonStyle.danger, row=1)
    async def fm_delete(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FMPathModal(self, 'delete'))


class DeleteVPSConfirmView(discord.ui.View):
    """Confirmation for the panel's Delete VPS button."""
    def __init__(self, opener_id, owner_id: str, container_name: str, node_id: int, panel_message=None):
        super().__init__(timeout=60)
        self.opener_id = str(opener_id)
        self.owner_id = str(owner_id)
        self.container_name = container_name
        self.node_id = node_id
        self.panel_message = panel_message

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if str(interaction.user.id) != self.opener_id:
            await interaction.response.send_message(embed=create_error_embed("Access Denied", "Only the user who clicked Delete can confirm."), ephemeral=True)
            return False
        return True

    @discord.ui.button(label="✅ Yes, Delete Forever", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.stop()
        try:
            await interaction.edit_original_response(
                embed=create_info_embed("🗑️ Deleting VPS", f"Removing `{self.container_name}`..."), view=None)
            node_result = await perform_vps_delete(self.owner_id, self.container_name, self.node_id, interaction.guild)
            logger.info(f"VPS {self.container_name} deleted from panel by {interaction.user.id}")
            embed = create_success_embed("✅ VPS Deleted", f"`{self.container_name}` has been permanently deleted.")
            add_field(embed, "Result", node_result, False)
            await interaction.edit_original_response(embed=embed, view=None)
            if self.panel_message is not None:
                try:
                    await self.panel_message.edit(
                        embed=create_error_embed("VPS Deleted", f"`{self.container_name}` no longer exists."), view=None)
                except Exception:
                    pass
        except Exception as e:
            logger.error(f"Panel delete failed for {self.container_name}: {e}", exc_info=True)
            await interaction.edit_original_response(embed=create_error_embed("Delete Failed", str(e)[:900]), view=None)

    @discord.ui.button(label="❌ Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        await interaction.response.edit_message(embed=create_info_embed("Cancelled", "VPS was not deleted."), view=None)



class ManageView(discord.ui.View):
    def __init__(self, user_id, vps_list, is_shared=False, owner_id=None, is_admin=False, actual_index: Optional[int] = None):
        super().__init__(timeout=600)  # ZenXCloud: 10 minutes
        self.message = None
        self.user_id = user_id
        self.vps_list = vps_list[:]
        self.selected_index = None
        self.is_shared = is_shared
        self.owner_id = owner_id or user_id
        self.is_admin = is_admin
        self.actual_index = actual_index
        self.indices = list(range(len(vps_list)))
        if self.is_shared and self.actual_index is None:
            raise ValueError("actual_index required for shared views")
        if len(vps_list) > 1:
            options = [
                discord.SelectOption(
                    label=f"VPS {i+1} ({v.get('config', 'Custom')})",
                    description=f"Status: {v.get('status', 'unknown')}",
                    value=str(i)
                ) for i, v in enumerate(vps_list)
            ]
            self.select = discord.ui.Select(placeholder="Select a VPS to manage", options=options)
            self.select.callback = self.select_vps
            self.add_item(self.select)
            self.initial_embed = create_embed("VPS Management", "Select a VPS from the dropdown menu below.", 0x1a1a1a)
            add_field(self.initial_embed, "Available VPS", "\n".join([f"**VPS {i+1}:** `{v['container_name']}` - Status: `{v.get('status', 'unknown').upper()}`" for i, v in enumerate(vps_list)]), False)
        else:
            self.selected_index = 0
            self.initial_embed = None
            self.add_action_buttons()

    def start_live(self):
        """ZenXCloud: refresh CPU/RAM/Disk on the menu every 6 seconds."""
        self._live_task = asyncio.create_task(self._live_loop())

    async def _live_loop(self):
        try:
            for _ in range(110):  # ~11 min safety cap (view timeout is 10 min)
                await asyncio.sleep(6)
                if self.is_finished():
                    break
                msg = getattr(self, "message", None)
                if msg is None or self.selected_index is None:
                    continue
                try:
                    fresh = await msg.channel.fetch_message(msg.id)
                    title = fresh.embeds[0].title if fresh.embeds else ""
                    if not (title or "").startswith("VPS Management - VPS"):
                        continue  # another screen (reinstall/progress) is showing - don't overwrite
                    embed = await self.create_vps_embed(self.selected_index)
                    await fresh.edit(embed=embed, view=self)
                except discord.NotFound:
                    break
                except Exception as e:
                    logger.debug(f"live refresh error: {e}")
        except asyncio.CancelledError:
            pass

    async def on_timeout(self):
        """ZenXCloud: manage menu is removed automatically after 10 minutes."""
        t = getattr(self, "_live_task", None)
        if t:
            t.cancel()
        msg = getattr(self, "message", None)
        if msg:
            try:
                await msg.delete()
            except Exception:
                pass

    async def get_initial_embed(self):
        if self.initial_embed is not None:
            return self.initial_embed
        self.initial_embed = await self.create_vps_embed(self.selected_index)
        return self.initial_embed

    async def create_vps_embed(self, index):
        vps = self.vps_list[index]
        node = get_node(vps['node_id'])
        node_name = node['name'] if node else "Unknown"
        status = vps.get('status', 'unknown')
        suspended = vps.get('suspended', False)
        whitelisted = vps.get('whitelisted', False)
        status_color = 0x00ff88 if status == 'running' and not suspended else 0xffaa00 if suspended else 0xff3366
        container_name = vps['container_name']
        stats = await get_container_stats(container_name, vps['node_id'])
        # Use stored VPS status, not stats status (stats status may be unknown for remote nodes)
        status_text = f"{status.upper()}"
        if suspended:
            status_text += " (SUSPENDED)"
        if whitelisted:
            status_text += " (WHITELISTED)"
        owner_text = ""
        if self.is_admin and self.owner_id != self.user_id:
            try:
                owner_user = await bot.fetch_user(int(self.owner_id))
                owner_text = f"\n**Owner:** {owner_user.mention}"
            except:
                owner_text = f"\n**Owner ID:** {self.owner_id}"
        embed = create_embed(
            f"VPS Management - VPS {index + 1}",
            f"Managing container: `{container_name}` on node {node_name}{owner_text}",
            status_color
        )
        resource_info = f"**Configuration:** {vps.get('config', 'Custom')}\n"
        resource_info += f"{ZN_E['statusonline'] if status == 'running' and not suspended else ZN_E['offline']} **Status:** `{status_text}`\n"
        alloc_ram, alloc_cpu, alloc_disk = await zn_resolve_allocation(vps)
        resource_info += f"{ZN_E['ram']} **RAM:** {alloc_ram}\n"
        resource_info += f"{ZN_E['cpu']} **CPU:** {alloc_cpu} vCPU\n"
        resource_info += f"{ZN_E['disk']} **Storage:** {alloc_disk}\n"
        resource_info += f"{ZN_E['linux']} **OS:** {vps.get('os_version', 'ubuntu:22.04')}\n"
        resource_info += f"{ZN_E['clock']} **Uptime:** {stats['uptime']}"
        add_field(embed, f"{ZN_E['rgnodes_server']} Allocated Resources", resource_info, False)
        
        # Add expiration info
        if vps.get('expiration_date'):
            expiration_dt = datetime.fromisoformat(vps['expiration_date'])
            days_remaining = (expiration_dt - datetime.now()).days
            
            if days_remaining < 0:
                expiration_status = f"{ZN_E['attention']} EXPIRED"
                expiration_color = 0xff3366
            elif days_remaining <= EXPIRATION_WARNING_DAYS:
                expiration_status = f"{ZN_E['nexo_warning']} EXPIRING SOON"
                expiration_color = 0xffaa00
            else:
                expiration_status = f"{ZN_E['checkmark']} ACTIVE"
                expiration_color = 0x00ff88
            
            expiration_info = f"**Status:** {expiration_status}\n"
            expiration_info += f"**Expires:** {expiration_dt.strftime('%Y-%m-%d %H:%M:%S')}\n"
            expiration_info += f"**Days Left:** {max(0, days_remaining)} days"
            add_field(embed, f"{ZN_E['clock']} Expiration", expiration_info, False)
        else:
            add_field(embed, f"{ZN_E['clock']} Expiration", "No expiration date set", False)
        
        if suspended:
            add_field(embed, f"{ZN_E['attention']} Suspended", "This VPS is suspended. Contact an admin to unsuspend.", False)
        if whitelisted:
            add_field(embed, f"{ZN_E['checkmark']} Whitelisted", "This VPS is exempt from auto-suspension.", False)
        
        # Safely build live stats (handle unknown values)
        cpu_usage = f"{stats.get('cpu', 0):.1f}%" if stats.get('cpu') is not None else "Unknown"
        ram_data = stats.get('ram', {})
        ram_used = ram_data.get('used', 0) if isinstance(ram_data, dict) else 0
        ram_total = ram_data.get('total', 0) if isinstance(ram_data, dict) else 0
        ram_pct = ram_data.get('pct', 0.0) if isinstance(ram_data, dict) else 0.0
        ram_str = f"{ram_used}/{ram_total} MB ({ram_pct:.1f}%)" if ram_total > 0 else "Unknown"
        disk_usage = stats.get('disk', 'Unknown')
        if not disk_usage or str(disk_usage).lower() in ('unknown', 'none', 'null'):
            disk_usage = f"{alloc_disk} allocated"
        
        live_stats = (
            f"{ZN_E['rgnodes_cpu']} **CPU Usage:** {cpu_usage}\n"
            f"{ZN_E['rgnodes_ram']} **Memory:** {ram_str}\n"
            f"{ZN_E['rgnodes_disk']} **Disk:** {disk_usage}"
        )
        try:
            _cpu_v = float(stats.get('cpu') or 0.0)
            live_stats = (
                f"{ZN_E['rgnodes_cpu']} **CPU Usage:** {cpu_usage}\n{create_progress_bar(_cpu_v, 100, 12)}\n"
                f"{ZN_E['rgnodes_ram']} **Memory:** {ram_str}\n{create_progress_bar(ram_pct, 100, 12)}\n"
                f"{ZN_E['rgnodes_disk']} **Disk:** {disk_usage}"
            )
        except Exception:
            pass
        add_field(embed, f"{ZN_E['rgnodes_network']} Live Usage  {ZN_E['statusonline']} LIVE (auto-refresh 6s)", live_stats, False)
        add_field(embed, f"{ZN_E['rgnodes_docker']} Controls", "Use the buttons below to manage your VPS", False)
        return embed

    def _add_btn(self, label, style, action, row, emoji=None):
        btn = discord.ui.Button(
            label=label, style=style, row=row,
            emoji=discord.PartialEmoji.from_str(emoji) if emoji else None,
        )
        btn.callback = lambda inter, a=action: self.action_callback(inter, a)
        self.add_item(btn)

    def add_action_buttons(self):
        S = discord.ButtonStyle
        # Row 0
        if not self.is_shared and not self.is_admin:
            self._add_btn("Reinstall", S.danger, 'reinstall', 0, emoji=ZN_E["x_delete"])
        self._add_btn("Start", S.success, 'start', 0, emoji=ZN_E["online"])
        self._add_btn("Stop", S.secondary, 'stop', 0, emoji=ZN_E["offline"])
        self._add_btn("Restart", S.primary, 'restart', 0, emoji=ZN_E["zapp"])
        self._add_btn("Stats", S.secondary, 'stats', 0, emoji=ZN_E["statusonline"])
        # Row 1
        self._add_btn("Network", S.primary, 'network', 1, emoji=ZN_E["network"])
        self._add_btn("Backup", S.success, 'backup', 1, emoji=ZN_E["backup"])
        self._add_btn("Password", S.primary, 'show_password', 1, emoji=ZN_E["lock"])
        self._add_btn("Change Password", S.primary, 'change_password', 1, emoji=ZN_E["lock"])
        self._add_btn("File Manager", S.primary, 'file_manager', 1, emoji=ZN_E["note"])
        # Row 2
        self._add_btn("SSH", S.primary, 'ssh_forward', 2, emoji=ZN_E["rgnodes_ssh"])
        self._add_btn("SSHX", S.primary, 'sshx', 2, emoji=ZN_E["link"])
        self._add_btn("Cloudflared", S.primary, 'cloudflared', 2, emoji=ZN_E["public"])
        self._add_btn("Pinggy", S.primary, 'pinggy', 2, emoji=ZN_E["link"])
        self._add_btn("Ports", S.primary, 'ports', 2, emoji=ZN_E["network"])
        # Row 3
        self._add_btn("AI Health", S.success, 'ai_health', 3, emoji=ZN_E["cpu"])
        if not self.is_shared:
            self._add_btn("Delete VPS", S.danger, 'delete_vps', 3, emoji=ZN_E["x_delete"])
        self._add_btn("Refresh", S.secondary, 'refresh', 3, emoji=ZN_E["arrow"])

    async def select_vps(self, interaction: discord.Interaction):
        if str(interaction.user.id) != self.user_id and not self.is_admin:
            await interaction.response.send_message(embed=create_error_embed("Access Denied", "This is not your VPS!"), ephemeral=True)
            return
        self.selected_index = int(self.select.values[0])
        await interaction.response.defer()
        new_embed = await self.create_vps_embed(self.selected_index)
        self.clear_items()
        self.add_action_buttons()
        await interaction.edit_original_response(embed=new_embed, view=self)

    EXTRA_ACTIONS = ('restart', 'network', 'backup', 'show_password', 'file_manager', 'ai_health', 'delete_vps')

    async def _handle_pre_defer(self, interaction: discord.Interaction, action: str):
        """Actions that must answer the interaction directly (modals) or refresh the panel."""
        if str(interaction.user.id) != self.user_id:
            await interaction.response.send_message(embed=create_error_embed("Access Denied", "This is not your VPS!"), ephemeral=True)
            return
        if self.selected_index is None:
            await interaction.response.send_message(embed=create_error_embed("No VPS Selected", "Please select a VPS first."), ephemeral=True)
            return
        try:
            actual_idx = self.actual_index if self.is_shared else self.indices[self.selected_index]
            target_vps = vps_data[self.owner_id][actual_idx]
        except (KeyError, IndexError):
            await interaction.response.send_message(embed=create_error_embed("VPS Not Found", "This VPS no longer exists."), ephemeral=True)
            return

        if action == 'refresh':
            try:
                await interaction.response.defer()
                new_embed = await self.create_vps_embed(self.selected_index)
                await interaction.edit_original_response(embed=new_embed, view=self)
            except Exception as e:
                logger.error(f"Refresh failed: {e}", exc_info=True)
            return

        if target_vps.get('suspended', False) and not self.is_admin:
            await interaction.response.send_message(embed=create_error_embed("Access Denied", "This VPS is suspended. Contact an admin to unsuspend."), ephemeral=True)
            return
        if target_vps.get('status', 'stopped') != 'running':
            await interaction.response.send_message(embed=create_error_embed("VPS Not Running", "Start the VPS first."), ephemeral=True)
            return
        container_name = target_vps['container_name']
        node_id = target_vps['node_id']
        if action == 'change_password':
            await interaction.response.send_modal(ChangePasswordModal(container_name, node_id))
        elif action in ('tunnel', 'cloudflared'):
            await interaction.response.send_modal(TunnelModal(container_name, node_id))
        elif action == 'pinggy':
            await interaction.response.send_modal(PinggyTunnelModal(container_name, node_id))
        elif action == 'ports':
            await interaction.response.send_modal(PortForwardModal(container_name, node_id, str(self.owner_id)))

    async def _handle_extra(self, interaction: discord.Interaction, action: str, target_vps: dict):
        """Restart / Network / Backup / Password / File Manager / AI Health / Delete VPS."""
        container_name = target_vps['container_name']
        node_id = target_vps['node_id']
        if str(interaction.user.id) != self.user_id:
            await interaction.followup.send(embed=create_error_embed("Access Denied", "This is not your VPS!"), ephemeral=True)
            return
        running = target_vps.get('status', 'stopped') == 'running'
        if action in ('network', 'file_manager', 'ai_health') and not running:
            await interaction.followup.send(embed=create_error_embed("VPS Not Running", "Start the VPS first."), ephemeral=True)
            return

        try:
            if action == 'restart':
                await interaction.followup.send(embed=create_info_embed("Restarting", f"Restarting `{container_name}`..."), ephemeral=True)
                result = await vps_restart(container_name, node_id)
                what, _, readded = result.partition("|")
                await interaction.followup.send(embed=create_success_embed(
                    "VPS Restarted" if what == "restarted" else "VPS Started",
                    f"VPS `{container_name}` is running! Re-added {readded} port forwards."), ephemeral=True)
                try:
                    await interaction.edit_original_response(embed=await self.create_vps_embed(self.selected_index), view=self)
                except Exception:
                    pass

            elif action == 'network':
                info = await vps_network_info(container_name, node_id)
                embed = create_info_embed("🌐 Network", f"Network details for `{container_name}`")
                ifaces = "\n".join(f"`{line}`" for line in info["ifaces"]) or "No interfaces found"
                add_field(embed, "Interfaces", ifaces, False)
                add_field(embed, "Public IP (outgoing)", info["public"] or "Unknown", True)
                add_field(embed, "Internet", "🟢 Connected" if info["net"] == "up" else "🔴 Offline", True)
                add_field(embed, "DNS", "🟢 Working" if info["dns"] == "ok" else "🔴 Failing", True)
                forwards = [f for f in get_user_forwards(str(self.owner_id)) if f.get('vps_container') == container_name]
                if forwards:
                    text = "\n".join(f"`{YOUR_SERVER_IP}:{f['host_port']}` → VPS:{f['vps_port']}" for f in forwards[:10])
                    if len(forwards) > 10:
                        text += f"\n... and {len(forwards) - 10} more"
                else:
                    text = "No port forwards"
                add_field(embed, "Port Forwards", text, False)
                await interaction.followup.send(embed=embed, ephemeral=True)

            elif action == 'backup':
                await interaction.followup.send(embed=create_info_embed("Backup", f"Creating backup of `{container_name}`... this can take a while."), ephemeral=True)
                name, kept, removed = await vps_backup(container_name, node_id)
                embed = create_success_embed("💾 Backup Created", f"Snapshot `{name}` created for `{container_name}`.")
                add_field(embed, f"Stored backups (last {MAX_BACKUPS})", "\n".join(f"`{n}`" for n in kept), False)
                if removed:
                    add_field(embed, "Cleanup", f"Removed {removed} old backup(s).", False)
                await interaction.followup.send(embed=embed, ephemeral=True)

            elif action == 'show_password':
                pw = target_vps.get('root_password')
                if pw:
                    embed = create_info_embed("🔑 Root Password", f"Login details for `{container_name}`")
                    add_field(embed, "Username", "`root`", True)
                    add_field(embed, "Password", f"`{pw}`", True)
                    embed.set_footer(text="⚠️ Keep this private - do not share your password!")
                else:
                    embed = create_warning_embed("No Password Saved", "No password is stored for this VPS. Click **Change Password** to set one.")
                await interaction.followup.send(embed=embed, ephemeral=True)

            elif action == 'file_manager':
                fm = FileManagerView(interaction.user.id, container_name, node_id)
                embed = create_info_embed("📁 File Manager", f"Managing files of `{container_name}`\nCurrent folder: `{fm.cwd}`")
                await interaction.followup.send(embed=embed, view=fm, ephemeral=True)

            elif action == 'ai_health':
                await interaction.followup.send(embed=create_info_embed("🩺 AI Health", "Analyzing your VPS..."), ephemeral=True)
                out = await _incus_bash(container_name, node_id, HEALTH_SCRIPT, timeout=90)
                data = _parse_health_output(out)
                score, label, color, lines, tips = _health_analysis(data)
                embed = create_embed("🩺 AI Health Report", f"**Health Score:** `{score}/100` - {label}", color)
                add_field(embed, "Checks", "\n".join(lines), False)
                extra = []
                if data.get("UPTIME"):
                    extra.append(f"**Uptime:** {_fmt_seconds(int(_num(data['UPTIME'])))}")
                if data.get("PROCS"):
                    extra.append(f"**Processes:** {data['PROCS']}")
                if extra:
                    add_field(embed, "System", "\n".join(extra), True)
                if data["_top"]:
                    top_lines = []
                    for row in data["_top"]:
                        parts = row.split()
                        if len(parts) >= 3:
                            top_lines.append(f"`{parts[0][:15]}` CPU {parts[1]}% • RAM {parts[2]}%")
                    if top_lines:
                        add_field(embed, "Top Processes", "\n".join(top_lines), True)
                add_field(embed, "💡 Recommendations", "\n".join(f"• {t}" for t in tips), False)
                await interaction.followup.send(embed=embed, ephemeral=True)

            elif action == 'delete_vps':
                if self.is_shared:
                    await interaction.followup.send(embed=create_error_embed("Access Denied", "Only the VPS owner or an admin can delete this VPS!"), ephemeral=True)
                    return
                confirm_embed = create_warning_embed(
                    "⚠️ Delete VPS",
                    f"This will **permanently delete** `{container_name}` with all its data and port forwards.\n\n"
                    f"This action cannot be undone. Are you sure?")
                view = DeleteVPSConfirmView(interaction.user.id, str(self.owner_id), container_name, node_id, interaction.message)
                await interaction.followup.send(embed=confirm_embed, view=view, ephemeral=True)
        except Exception as e:
            logger.error(f"Panel action '{action}' failed for {container_name}: {e}", exc_info=True)
            await interaction.followup.send(embed=create_error_embed("Action Failed", str(e)[:900]), ephemeral=True)

    async def action_callback(self, interaction: discord.Interaction, action: str):
        if action in ('change_password', 'tunnel', 'cloudflared', 'pinggy', 'ports', 'refresh'):
            await self._handle_pre_defer(interaction, action)
            return
        # Defer immediately to prevent interaction timeout (3-second window)
        try:
            await interaction.response.defer(ephemeral=True)
        except:
            # Already responded or interaction expired
            return
        
        if str(interaction.user.id) != self.user_id and not self.is_admin:
            await interaction.followup.send(embed=create_error_embed("Access Denied", "This is not your VPS!"), ephemeral=True)
            return
        if self.selected_index is None:
            await interaction.followup.send(embed=create_error_embed("No VPS Selected", "Please select a VPS first."), ephemeral=True)
            return
        actual_idx = self.actual_index if self.is_shared else self.indices[self.selected_index]
        target_vps = vps_data[self.owner_id][actual_idx]
        suspended = target_vps.get('suspended', False)
        if suspended and not self.is_admin and action != 'stats':
            await interaction.followup.send(embed=create_error_embed("Access Denied", "This VPS is suspended. Contact an admin to unsuspend."), ephemeral=True)
            return
        container_name = target_vps["container_name"]
        node_id = target_vps['node_id']
        if action == 'stats':
            try:
                stats = await get_container_stats(container_name, node_id)
                stats_embed = create_info_embed("📈 Live Statistics", f"Real-time stats for `{container_name}`")
                add_field(stats_embed, "Status", f"`{stats['status'].upper()}`", True)
                add_field(stats_embed, "CPU", f"{stats['cpu']:.1f}%", True)
                add_field(stats_embed, "Memory", f"{stats['ram']['used']}/{stats['ram']['total']} MB ({stats['ram']['pct']:.1f}%)", True)
                add_field(stats_embed, "Disk", stats['disk'], True)
                add_field(stats_embed, "Uptime", stats['uptime'], True)
                await interaction.followup.send(embed=stats_embed, ephemeral=True)
            except Exception as e:
                await interaction.followup.send(embed=create_error_embed("Stats Failed", str(e)), ephemeral=True)
            return
        if action == 'reinstall':
            if self.is_shared or self.is_admin:
                await interaction.followup.send(embed=create_error_embed("Access Denied", "Only the VPS owner can reinstall!"), ephemeral=True)
                return
            if suspended:
                await interaction.followup.send(embed=create_error_embed("Cannot Reinstall", "Unsuspend the VPS first."), ephemeral=True)
                return
            ram_gb = int(target_vps['ram'].replace('GB', ''))
            cpu = int(target_vps['cpu'])
            storage_gb = int(target_vps['storage'].replace('GB', ''))
            confirm_embed = create_warning_embed("Reinstall Warning",
                f"⚠️ **WARNING:** This will erase all data on VPS `{container_name}` and reinstall a fresh OS.\n\n"
                f"This action cannot be undone. Continue?")
            class ConfirmView(discord.ui.View):
                def __init__(self, parent_view, container_name, owner_id, actual_idx, ram_gb, cpu, storage_gb, node_id):
                    super().__init__(timeout=60)
                    self.parent_view = parent_view
                    self.container_name = container_name
                    self.owner_id = owner_id
                    self.actual_idx = actual_idx
                    self.ram_gb = ram_gb
                    self.cpu = cpu
                    self.storage_gb = storage_gb
                    self.node_id = node_id

                @discord.ui.button(label="Confirm", style=discord.ButtonStyle.danger)
                async def confirm(self, inter: discord.Interaction, item: discord.ui.Button):
                    await inter.response.defer(ephemeral=True)
                    try:
                        await inter.followup.send(embed=create_info_embed("Deleting Container", f"Forcefully removing container `{self.container_name}`..."), ephemeral=True)
                        await execute_incus(self.container_name, f"delete {self.container_name} --force", node_id=self.node_id)
                        os_view = ReinstallOSSelectView(self.parent_view, self.container_name, self.owner_id, self.actual_idx, self.ram_gb, self.cpu, self.storage_gb, self.node_id)
                        await inter.followup.send(embed=create_info_embed("Select OS", "Choose the new OS for reinstallation."), view=os_view, ephemeral=True)
                    except Exception as e:
                        await inter.followup.send(embed=create_error_embed("Delete Failed", f"Error: {str(e)}"), ephemeral=True)

                @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
                async def cancel(self, inter: discord.Interaction, item: discord.ui.Button):
                    new_embed = await self.parent_view.create_vps_embed(self.parent_view.selected_index)
                    await inter.response.edit_message(embed=new_embed, view=self.parent_view)

            await interaction.followup.send(embed=confirm_embed, view=ConfirmView(self, container_name, self.owner_id, actual_idx, ram_gb, cpu, storage_gb, node_id), ephemeral=True)
            return
        
        if action in self.EXTRA_ACTIONS:
            await self._handle_extra(interaction, action, target_vps)
            return

        suspended = target_vps.get('suspended', False)
        if suspended:
            target_vps['suspended'] = False
            save_vps_data_immediate()
        if action == 'start':
            try:
                # Check current status to avoid "already running" error
                current_status = target_vps.get('status', 'stopped')
                if current_status == 'running':
                    await interaction.followup.send(embed=create_info_embed("Already Running", f"VPS `{container_name}` is already running."), ephemeral=True)
                    return
                
                await execute_incus(container_name, f"start {container_name}", node_id=node_id)
                target_vps["status"] = "running"
                save_vps_data_immediate()
                await apply_internal_permissions(container_name, node_id)
                readded = await recreate_port_forwards(container_name)
                await interaction.followup.send(embed=create_success_embed("VPS Started", f"VPS `{container_name}` is now running! Re-added {readded} port forwards."), ephemeral=True)
            except Exception as e:
                # If error is "already running", update status
                error_str = str(e).lower()
                if "already running" in error_str:
                    target_vps["status"] = "running"
                    save_vps_data_immediate()
                    await interaction.followup.send(embed=create_success_embed("VPS Started", f"VPS `{container_name}` is running!"), ephemeral=True)
                else:
                    await interaction.followup.send(embed=create_error_embed("Start Failed", str(e)), ephemeral=True)
        elif action == 'stop':
            try:
                # Check current status to avoid "not running" error
                current_status = target_vps.get('status', 'stopped')
                if current_status == 'stopped':
                    await interaction.followup.send(embed=create_info_embed("Already Stopped", f"VPS `{container_name}` is already stopped."), ephemeral=True)
                    return
                
                await execute_incus(container_name, f"stop {container_name}", timeout=120, node_id=node_id)
                target_vps["status"] = "stopped"
                save_vps_data_immediate()
                await interaction.followup.send(embed=create_success_embed("VPS Stopped", f"VPS `{container_name}` has been stopped!"), ephemeral=True)
            except Exception as e:
                # If error is "not running", update status
                error_str = str(e).lower()
                if "not running" in error_str or "is not running" in error_str:
                    target_vps["status"] = "stopped"
                    save_vps_data_immediate()
                    await interaction.followup.send(embed=create_success_embed("VPS Stopped", f"VPS `{container_name}` is stopped!"), ephemeral=True)
                else:
                    await interaction.followup.send(embed=create_error_embed("Stop Failed", str(e)), ephemeral=True)
        elif action == 'sshx':
            if suspended:
                await interaction.followup.send(embed=create_error_embed("Access Denied", "Cannot access suspended VPS."), ephemeral=True)
                return
            if target_vps.get('status', 'stopped') != 'running':
                await interaction.followup.send(embed=create_error_embed("VPS Not Running", "Start the VPS before using SSHX."), ephemeral=True)
                return
            await interaction.followup.send(embed=create_info_embed("SSHX", "Setting up sshx inside the VPS... (first time can take ~30s)"), ephemeral=True)
            try:
                link = await start_sshx(container_name, node_id)
                if not link:
                    await interaction.followup.send(embed=create_error_embed("SSHX Failed", "Could not get an sshx link. Check that the VPS has internet access and try again."), ephemeral=True)
                else:
                    embed = create_success_embed("🌐 SSHX Ready", f"Open this link in your browser to get a terminal for `{container_name}`:")
                    add_field(embed, "Link", link, False)
                    embed.set_footer(text="⚠️ Anyone with this link has full access to your VPS - keep it private!")
                    await interaction.followup.send(embed=embed, ephemeral=True)
                    logger.info(f"SSHX link generated for {container_name}")
            except Exception as e:
                logger.error(f"SSHX error for {container_name}: {e}", exc_info=True)
                await interaction.followup.send(embed=create_error_embed("SSHX Error", str(e)[:500]), ephemeral=True)
        elif action == 'ssh_forward':
            if suspended:
                await interaction.followup.send(embed=create_error_embed("Access Denied", "Cannot access suspended VPS."), ephemeral=True)
                return
            await interaction.followup.send(embed=create_info_embed("SSH Access", "Generating SSH connection..."), ephemeral=True)
            try:
                # Check if VPS is running first
                current_status = target_vps.get('status', 'stopped')
                if current_status != 'running':
                    await interaction.followup.send(embed=create_error_embed("VPS Not Running", "Start the VPS before accessing SSH."), ephemeral=True)
                    return
                
                # Check if SSH port forward already exists for this VPS
                with DB_LOCK:
                    conn = get_db()
                    existing_forward = conn.execute(
                        "SELECT host_port FROM port_forwards WHERE vps_container = ? AND vps_port = 22",
                        (container_name,)
                    ).fetchone()
                    conn.close()
                
                host_port = None
                if existing_forward:
                    # Reuse existing port forward
                    host_port = existing_forward[0]
                    logger.info(f"Reusing existing SSH port forward for {container_name}: {host_port}")
                else:
                    # Create new SSH port forward
                    logger.info(f"Creating new SSH port forward for {container_name}")
                    host_port = await create_port_forward(self.owner_id, container_name, 22, node_id)
                    
                    if not host_port:
                        await interaction.followup.send(embed=create_error_embed("Port Forward Failed", "Could not allocate port for SSH access."), ephemeral=True)
                        return
                
                # Send SSH command via DM
                ssh_command = f"ssh root@{YOUR_SERVER_IP} -p {host_port}"
                
                try:
                    user = await bot.fetch_user(int(self.owner_id))
                    embed = discord.Embed(
                        title="🔐 SSH Access - Port Forward Ready",
                        description="Use this command to access your VPS:",
                        color=discord.Color.green()
                    )
                    embed.add_field(
                        name="SSH Command",
                        value=f"```bash\n{ssh_command}\n```",
                        inline=False
                    )
                    embed.add_field(
                        name="Server",
                        value=YOUR_SERVER_IP,
                        inline=True
                    )
                    embed.add_field(
                        name="Port",
                        value=str(host_port),
                        inline=True
                    )
                    embed.add_field(
                        name="Container",
                        value=container_name,
                        inline=False
                    )
                    embed.add_field(
                        name="Username",
                        value="root",
                        inline=True
                    )
                    embed.add_field(
                        name="Password",
                        value=target_vps.get('root_password', 'Check VPS details'),
                        inline=True
                    )
                    embed.set_footer(text="⚠️ Keep this private - do not share your SSH details!")
                    
                    await user.send(embed=embed)
                    await interaction.followup.send(
                        embed=create_success_embed(
                            "✅ SSH Access Ready",
                            f"Port forward created! SSH command sent to DM.\n\n**Port**: {host_port}"
                        ),
                        ephemeral=True
                    )
                    logger.info(f"SSH port forward {host_port} sent to user {self.owner_id} for {container_name}")
                except discord.Forbidden:
                    # If DM fails, show in channel
                    await interaction.followup.send(
                        embed=create_success_embed(
                            "✅ SSH Access Ready",
                            f"```bash\n{ssh_command}\n```\n**Port**: {host_port}"
                        ),
                        ephemeral=True
                    )
            except Exception as e:
                logger.error(f"SSH port forward error: {e}", exc_info=True)
                await interaction.followup.send(embed=create_error_embed("SSH Error", str(e)[:500]), ephemeral=True)
        elif action == 'regen_password':
            if suspended:
                await interaction.followup.send(embed=create_error_embed("Access Denied", "Cannot regenerate password for suspended VPS."), ephemeral=True)
                return
            try:
                # Generate new strong password
                new_password = generate_strong_password()
                
                # Configure SSH and set new password
                success, result = await configure_ssh(container_name, node_id, new_password)
                if success:
                    password_embed = create_success_embed("Password Regenerated", f"New root password generated for `{container_name}`")
                    add_field(password_embed, "🔐 New Password", f"`{new_password}`\n*Save this password securely!*", False)
                    add_field(password_embed, "ℹ️ Note", "You can now SSH into your VPS with the new password.", False)
                    await interaction.followup.send(embed=password_embed, ephemeral=True)
                else:
                    await interaction.followup.send(embed=create_error_embed("Regen Failed", str(result)), ephemeral=True)
            except Exception as e:
                await interaction.followup.send(embed=create_error_embed("Error", f"Failed to regenerate password: {str(e)}"), ephemeral=True)
        new_embed = await self.create_vps_embed(self.selected_index)
        await interaction.edit_original_response(embed=new_embed, view=self)

def find_owned_vps(ctx, identifier):
    """Resolve a VPS by container name or numeric VPS ID, enforcing owner/admin access."""
    uid = str(ctx.author.id)
    is_staff = (
        uid == str(MAIN_ADMIN_ID)
        or uid in admin_data.get("admins", [])
        or zn_member_has_owner_role(ctx.author)
    )
    for owner_id, items in vps_data.items():
        for item in items:
            if str(item.get("container_name", "")).lower() == str(identifier).lower() or str(item.get("id", "")) == str(identifier):
                if owner_id != uid and not is_staff:
                    return None, None, "You can only control your own VPS."
                return owner_id, item, None
    return None, None, "VPS not found. Use your VPS ID or container name."


@bot.command(name="start")
async def start_vps_command(ctx, vps: str):
    owner, item, error = find_owned_vps(ctx, vps)
    if error:
        return await ctx.send(embed=create_error_embed("Start Failed", error))
    if item.get("suspended"):
        return await ctx.send(embed=create_error_embed("VPS Suspended", "This VPS is suspended. Contact an administrator."))
    try:
        await execute_incus(item["container_name"], f"start {item['container_name']}", node_id=int(item.get("node_id", 1)))
        item["status"] = "running"
        save_vps_data_immediate()
        await recreate_port_forwards(item["container_name"])
        await ctx.send(embed=create_success_embed("VPS Started", f"`{item['container_name']}` is now running."))
    except Exception as exc:
        await ctx.send(embed=create_error_embed("Start Failed", str(exc)))


@bot.command(name="stop")
async def stop_vps_command(ctx, vps: str):
    owner, item, error = find_owned_vps(ctx, vps)
    if error:
        return await ctx.send(embed=create_error_embed("Stop Failed", error))
    try:
        await execute_incus(item["container_name"], f"stop {item['container_name']} --force", node_id=int(item.get("node_id", 1)))
        item["status"] = "stopped"
        save_vps_data_immediate()
        await ctx.send(embed=create_success_embed("VPS Stopped", f"`{item['container_name']}` has been stopped."))
    except Exception as exc:
        await ctx.send(embed=create_error_embed("Stop Failed", str(exc)))


@bot.command(name="status")
async def status_command(ctx, vps: str = None):
    if not vps:
        uid = str(ctx.author.id)
        if uid != str(MAIN_ADMIN_ID) and uid not in admin_data.get("admins", []):
            return await ctx.send(embed=create_error_embed("Usage", f"Use `{PREFIX}status <your-vps-id>` to check your VPS."))
        return await system_status(ctx)
    owner, item, error = find_owned_vps(ctx, vps)
    if error:
        return await ctx.send(embed=create_error_embed("Status Failed", error))
    try:
        actual = await get_container_status(item["container_name"], int(item.get("node_id", 1)))
        item["status"] = actual
        save_vps_data_immediate()
        await ctx.send(embed=create_info_embed("VPS Status", f"**VPS:** `{item['container_name']}`\n**Status:** `{actual.upper()}`\n**RAM:** {item['ram']}\n**CPU:** {item['cpu']}\n**Disk:** {item['storage']}"))
    except Exception as exc:
        await ctx.send(embed=create_error_embed("Status Failed", str(exc)))


@bot.command(name="sshx", aliases=["ssh"])
async def ssh_access_command(ctx, vps: str):
    owner, item, error = find_owned_vps(ctx, vps)
    if error:
        return await ctx.send(embed=create_error_embed("SSH Access", error))
    forwards = get_user_forwards(owner)
    ssh_forward = next((x for x in forwards if x.get("vps_container") == item["container_name"] and int(x.get("vps_port", 0)) == 22), None)
    if not ssh_forward:
        return await ctx.send(embed=create_error_embed("SSH Unavailable", "SSH port forwarding (22) was not found. Contact an administrator."))
    ssh_cmd = f"ssh root@{YOUR_SERVER_IP} -p {ssh_forward['host_port']}"
    try:
        dm = create_success_embed("SSH Connection Details", f"Connect to `{item['container_name']}` using the command below.")
        add_field(dm, "SSH Command", f"```bash\n{ssh_cmd}\n```", False)
        add_field(dm, "Username", "`root`", True)
        add_field(dm, "Port", f"`{ssh_forward['host_port']}`", True)
        await ctx.author.send(embed=dm)
        await ctx.send(embed=create_success_embed("SSH Details Sent", "I sent your SSH command in a private DM."))
    except discord.Forbidden:
        await ctx.send(embed=create_error_embed("DM Closed", "Enable DMs from this server so I can send SSH details privately."))


@bot.command(name="password", aliases=["change-password", "changepassword"])
async def change_vps_password_command(ctx, vps: str, *, new_password: str = None):
    owner, item, error = find_owned_vps(ctx, vps)
    if error:
        return await ctx.send(embed=create_error_embed("Password Change Failed", error))
    password = (new_password or "").strip() or generate_strong_password()
    if not SAFE_PASSWORD_RE.fullmatch(password):
        return await ctx.send(embed=create_error_embed("Invalid Password", "Password must be 8-64 allowed characters."))
    try:
        ok, result = await configure_ssh(item["container_name"], int(item.get("node_id", 1)), password)
        if not ok:
            return await ctx.send(embed=create_error_embed("Password Change Failed", str(result)))
        try:
            await ctx.author.send(embed=create_success_embed("VPS Password Updated", f"VPS: `{item['container_name']}`\nNew root password: `{password}`"))
            await ctx.send(embed=create_success_embed("Password Updated", "The new root password was sent to your DMs."))
        except discord.Forbidden:
            await ctx.send(embed=create_warning_embed("Password Updated", f"Your password is: `{password}`\nPlease keep it private and delete this message after saving it."))
    except Exception as exc:
        await ctx.send(embed=create_error_embed("Password Change Failed", str(exc)))


@bot.command(name="backup", aliases=["vps-backup"])
async def backup_vps_command(ctx, vps: str):
    owner, item, error = find_owned_vps(ctx, vps)
    if error:
        return await ctx.send(embed=create_error_embed("Backup Failed", error))
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    snapshot = f"backup-{stamp}"
    try:
        await execute_incus(item["container_name"], f"snapshot {item['container_name']} {snapshot}", node_id=int(item.get("node_id", 1)), timeout=300)
        await ctx.send(embed=create_success_embed("VPS Backup Created", f"Snapshot `{snapshot}` created for `{item['container_name']}`.\nThis is stored on the VPS node; download/export it separately for off-node protection."))
    except Exception as exc:
        await ctx.send(embed=create_error_embed("Backup Failed", str(exc)))


@bot.command(name='manage', aliases=['m'])
async def manage_vps_legacy(ctx, user: discord.Member = None):
    if user:
        if str(ctx.author.id) != str(MAIN_ADMIN_ID) and str(ctx.author.id) not in admin_data.get("admins", []):
            await ctx.send(embed=create_error_embed("Access Denied", "Only admins can manage other users' VPS."))
            return
        user_id = str(user.id)
        vps_list = vps_data.get(user_id, [])
        if not vps_list:
            await ctx.send(embed=create_error_embed("No VPS Found", f"{user.mention} doesn't have any {BOT_NAME} VPS."))
            return
        view = ManageView(str(ctx.author.id), vps_list, is_admin=True, owner_id=user_id)
        view.message = await ctx.send(embed=create_info_embed(f"Managing {user.name}'s VPS", f"Managing VPS for {user.mention}"), view=view)
        view.start_live()
    else:
        user_id = str(ctx.author.id)
        vps_list = vps_data.get(user_id, [])
        if not vps_list:
            embed = create_error_embed("No VPS Found", f"You don't have any {BOT_NAME} VPS. Contact an admin to create one.")
            add_field(embed, "Quick Actions", f"• `{PREFIX}manage` - Manage VPS\n• Contact admin for VPS creation", False)
            await ctx.send(embed=embed)
            return
        view = ManageView(user_id, vps_list)
        embed = await view.get_initial_embed()
        view.message = await ctx.send(embed=embed, view=view)
        view.start_live()

async def get_node_status(node_id: int) -> str:
    node = get_node(node_id)
    if not node:
        return "❓ Unknown"
    if node['is_local']:
        return "🟢 Online (Local)"
    # Remote nodes - check connectivity but don't spam errors
    try:
        response = requests.get(f"{node['url']}/api/ping", params={'api_key': node['api_key']}, timeout=5)
        if response.status_code == 200:
            return "🟢 Online"
        else:
            return "🔴 Offline (Network unreachable)"
    except requests.exceptions.ConnectionError:
        return "🔴 Unreachable (Network issue)"
    except requests.exceptions.Timeout:
        return "🔴 No response"
    except Exception:
        return "🔴 Offline"


def get_host_disk_usage():
    """Get host disk usage - cross-platform compatible"""
    try:
        import platform
        system = platform.system()
        
        if system == "Windows":
            # Windows: Use wmic or psutil
            try:
                import psutil
                disk = psutil.disk_usage('/')
                return f"{disk.used // (1024**3)} GB / {disk.total // (1024**3)} GB ({disk.percent}%)"
            except ImportError:
                # Fallback for Windows without psutil
                try:
                    result = subprocess.run(['wmic', 'LogicalDisk', 'get', 'Size,FreeSpace'], 
                                          capture_output=True, text=True, timeout=5)
                    lines = result.stdout.strip().split('\n')
                    if len(lines) > 1:
                        values = lines[1].split()
                        if len(values) >= 2:
                            size = int(values[0]) // (1024**3)
                            free = int(values[1]) // (1024**3)
                            used = size - free
                            percent = (used / size * 100) if size > 0 else 0
                            return f"{used} GB / {size} GB ({percent:.0f}%)"
                except:
                    pass
                return "Unknown"
        else:
            # Linux/Unix: Use df command
            result = subprocess.run(['df', '-h', '/'], capture_output=True, text=True, timeout=10)
            lines = result.stdout.splitlines()
            if len(lines) > 1:
                parts = lines[1].split()
                if len(parts) >= 5:
                    used = parts[2]
                    size = parts[1]
                    perc = parts[4]
                    return f"{used}/{size} ({perc})"
            return "Unknown"
    except Exception as e:
        logger.debug(f"Error getting disk usage: {e}")
        return "Unknown"


async def get_host_stats(node_id: int) -> Dict:
    node = get_node(node_id)
    if node['is_local']:
        return {
            "cpu": get_host_cpu_usage(),
            "ram": get_host_ram_usage(),
            "disk": get_host_disk_usage()
        }
    else:
        url = f"{node['url']}/api/get_host_stats"
        params = {"api_key": node["api_key"]}
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            stats = response.json()
            # Fallbacks if remote API doesn't provide
            stats['disk'] = stats.get('disk', 'Unknown')
            return stats
        except Exception as e:
            # Remote node unreachable - don't spam error logs
            logger.debug(f"Remote node {node['name']} stats unavailable: {type(e).__name__}")
            return {"cpu": 0.0, "ram": 0.0, "disk": "Unknown"}


@bot.command(name='vps-list')
@is_admin()
async def vps_list(ctx, node_id: int = 1):
    node = get_node(node_id)
    if not node:
        await ctx.send(embed=create_error_embed("Node Not Found", f"Node ID {node_id} not found."))
        return

    # Get node status
    status = await get_node_status(node_id)
    is_online = status.startswith("🟢")

    # Get node resource stats (will use defaults if offline)
    stats = await get_host_stats(node_id)
    cpu_usage = stats.get('cpu', 0.0)
    ram_usage = stats.get('ram', 0.0)
    disk_usage = stats.get('disk', 'Unknown')

    # Resources field text (modern: compact inline stats with progress-like emojis)
    if is_online:
        resources_text = (
            f"**CPU** {cpu_usage:.0f}% {'█' * int(cpu_usage / 5) + '░' * (20 - int(cpu_usage / 5))} "
            f"\n**RAM** {ram_usage:.0f}% {'█' * int(ram_usage / 5) + '░' * (20 - int(ram_usage / 5))} "
            f"\n**Disk** {disk_usage}"
        )
    else:
        resources_text = "⚠️ Resources unavailable (Offline)"

    # Get VPS capacity
    current_vps = get_current_vps_count(node_id)
    total_capacity = node['total_vps']
    capacity_percent = (current_vps / total_capacity * 100) if total_capacity > 0 else 0
    capacity_text = f"{current_vps}/{total_capacity} ({capacity_percent:.0f}%)"

    conn = get_db()
    cur = conn.cursor()
    cur.execute('SELECT * FROM vps WHERE node_id = ?', (node_id,))
    rows = cur.fetchall()
    conn.close()

    total_vps = len(rows)

    # Modern counters: use more intuitive emojis and clean layout
    running = 0
    stopped = 0
    suspended = 0
    other = 0
    vps_info = []
    for i, row in enumerate(rows, 1):
        vps = dict(row)
        user_id = vps['user_id']
        try:
            user = await bot.fetch_user(int(user_id))
            username = user.name
        except:
            username = f"Unknown ({user_id})"

        status = vps.get('status', 'unknown')
        suspended_flag = vps.get('suspended', False)

        # Count logic: suspended first, then status if not suspended
        if suspended_flag:
            suspended += 1
        elif status == 'running':
            running += 1
        elif status == 'stopped':
            stopped += 1
        else:
            other += 1

        # Modern emoji: vibrant and status-specific
        status_emoji = "🟢" if status == 'running' and not suspended_flag else "🟡" if suspended_flag else "🔴"
        vps_status = status.upper()
        if suspended_flag:
            vps_status += " (SUSPENDED)"
        if vps.get('whitelisted', False):
            vps_status += " (WHITELISTED)"
        config = vps.get('config', 'Custom')
        
        # Add expiration info
        expiration_info = ""
        if vps.get('expiration_date'):
            expiration_dt = datetime.fromisoformat(vps['expiration_date'])
            days_remaining = (expiration_dt - datetime.now()).days
            if days_remaining < 0:
                expiration_info = " | 🔴 EXPIRED"
            elif days_remaining <= EXPIRATION_WARNING_DAYS:
                expiration_info = f" | 🟡 EXPIRES({days_remaining}d)"
            else:
                expiration_info = f" | 🟢 ({days_remaining}d)"
        else:
            expiration_info = " | ⏰ No exp"
        
        vps_info.append(f"{status_emoji} **{i}.** {username} • `{vps['container_name']}`\n _{vps_status} | {config}{expiration_info}_")

    # Create main embed (modern: gradient-inspired colors, clean typography)
    color = 0x10b981 if is_online else 0xef4444  # Teal green / Soft red for modern feel
    embed = create_embed(
        title=f"🖥️ VPS Dashboard - {node['name']}",
        description=f"**ID:** `{node_id}` | **Region:** {node['location']}\n*Updated: <t:{int(datetime.now().timestamp())}:R>*",
        color=color
    )
    embed.set_thumbnail(url=node.get('thumbnail_url', None))

    # Inline status and capacity for compact top row
    add_field(embed, "📡 **Status**", status, True)
    add_field(embed, "🗄️ **Capacity**", capacity_text, True)

    # Resources field with modern bar visualization
    add_field(embed, "📊 **Resources**", resources_text, False)

    # Summary field (modern: compact bullet-like with inline emojis)
    summary_text = (
        f"**Total:** {total_vps} 📊\n"
        f"**Running:** {running} 🟢\n"
        f"**Stopped:** {stopped} ⏸️\n"
        f"**Suspended:** {suspended} 🟡"
    )
    if other > 0:
        summary_text += f"\n**Other:** {other} ⚠️"
    add_field(embed, "📈 **Summary**", summary_text, True)

    # VPS List - chunked embeds with modern pagination
    if vps_info:
        chunk_size = 6  # Smaller chunks for cleaner mobile-friendly embeds
        chunks = [vps_info[i:i + chunk_size] for i in range(0, len(vps_info), chunk_size)]
        first_chunk_text = "\n".join(chunks[0])
        add_field(embed, "📋 **Active VPS (1/{len(chunks)})**", f"```{first_chunk_text}```", False)

        # Paginated follow-ups with consistent styling
        for idx, chunk in enumerate(chunks[1:], 2):
            page_embed = create_embed(
                title=f"🖥️ VPS Dashboard - {node['name']} (Page {idx}/{len(chunks)})",
                description=f"**ID:** `{node_id}` | **Region:** {node['location']}\n*Updated: <t:{int(datetime.now().timestamp())}:R>*",
                color=color
            )
            chunk_text = "\n".join(chunk)
            add_field(page_embed, "📋 **VPS List**", f"```{chunk_text}```", False)
            page_embed.set_footer(text=f"Made by Froggy_live • {len(vps_info)} VPS shown")
            await ctx.send(embed=page_embed)
    else:
        add_field(embed, "📋 **VPS List**", "No deployments yet. Launch one! 🚀", False)

    embed.set_footer(text=f"Made by Froggy_live • Total: {len(vps_info)} VPS")
    await ctx.send(embed=embed)

@bot.command(name='list-all')
@is_admin()
async def list_all_vps(ctx):
    total_vps = 0
    total_users = len(vps_data)
    running_vps = 0
    stopped_vps = 0
    suspended_vps = 0
    whitelisted_vps = 0
    vps_info = []
    user_summary = []
    for user_id, vps_list in vps_data.items():
        try:
            user = await bot.fetch_user(int(user_id))
            user_vps_count = len(vps_list)
            user_running = sum(1 for vps in vps_list if vps.get('status') == 'running' and not vps.get('suspended', False))
            user_stopped = sum(1 for vps in vps_list if vps.get('status') == 'stopped')
            user_suspended = sum(1 for vps in vps_list if vps.get('suspended', False))
            user_whitelisted = sum(1 for vps in vps_list if vps.get('whitelisted', False))
            total_vps += user_vps_count
            running_vps += user_running
            stopped_vps += user_stopped
            suspended_vps += user_suspended
            whitelisted_vps += user_whitelisted
            user_summary.append(f"**{user.name}** ({user.mention}) - {user_vps_count} VPS ({user_running} running, {user_suspended} suspended, {user_whitelisted} whitelisted)")
            for i, vps in enumerate(vps_list):
                node = get_node(vps['node_id'])
                node_name = node['name'] if node else "Unknown"
                status_emoji = "🟢" if vps.get('status') == 'running' and not vps.get('suspended', False) else "🟡" if vps.get('suspended', False) else "🔴"
                status_text = vps.get('status', 'unknown').upper()
                if vps.get('suspended', False):
                    status_text += " (SUSPENDED)"
                if vps.get('whitelisted', False):
                    status_text += " (WHITELISTED)"
                
                # Add expiration info
                expiration_text = ""
                if vps.get('expiration_date'):
                    expiration_dt = datetime.fromisoformat(vps['expiration_date'])
                    days_remaining = (expiration_dt - datetime.now()).days
                    if days_remaining < 0:
                        expiration_text = " • 🔴 EXPIRED"
                    elif days_remaining <= EXPIRATION_WARNING_DAYS:
                        expiration_text = f" • 🟡 EXPIRING({days_remaining}d)"
                    else:
                        expiration_text = f" • 🟢 ({days_remaining}d)"
                else:
                    expiration_text = " • ⏰ No exp"
                
                vps_info.append(f"{status_emoji} **{user.name}** - VPS {i+1}: `{vps['container_name']}` - {vps.get('config', 'Custom')} - {status_text} (Node: {node_name}){expiration_text}")
        except discord.NotFound:
            vps_info.append(f"❓ Unknown User ({user_id}) - {len(vps_list)} VPS")
    embed = create_embed("All VPS Information", "Complete overview of all VPS deployments and user statistics", 0x1a1a1a)
    add_field(embed, "System Overview", f"**Total Users:** {total_users}\n**Total VPS:** {total_vps}\n**Running:** {running_vps}\n**Stopped:** {stopped_vps}\n**Suspended:** {suspended_vps}\n**Whitelisted:** {whitelisted_vps}", False)
    await ctx.send(embed=embed)
    if user_summary:
        embed = create_embed("User Summary", f"Summary of all users and their VPS", 0x1a1a1a)
        summary_text = "\n".join(user_summary)
        chunks = [summary_text[i:i+1024] for i in range(0, len(summary_text), 1024)]
        for idx, chunk in enumerate(chunks, 1):
            add_field(embed, f"Users (Part {idx})", chunk, False)
        await ctx.send(embed=embed)
    if vps_info:
        vps_text = "\n".join(vps_info)
        chunks = [vps_text[i:i+1024] for i in range(0, len(vps_text), 1024)]
        for idx, chunk in enumerate(chunks, 1):
            embed = create_embed(f"VPS Details (Part {idx})", "List of all VPS deployments", 0x1a1a1a)
            add_field(embed, "VPS List", chunk, False)
            await ctx.send(embed=embed)

@bot.command(name='manage-shared')
async def manage_shared_vps(ctx, owner: discord.Member, vps_number: int):
    owner_id = str(owner.id)
    user_id = str(ctx.author.id)
    if owner_id not in vps_data or vps_number < 1 or vps_number > len(vps_data[owner_id]):
        await ctx.send(embed=create_error_embed("Invalid VPS", "Invalid VPS number or owner doesn't have a VPS."))
        return
    vps = vps_data[owner_id][vps_number - 1]
    if user_id not in vps.get("shared_with", []):
        await ctx.send(embed=create_error_embed("Access Denied", "You do not have access to this VPS."))
        return
    view = ManageView(user_id, [vps], is_shared=True, owner_id=owner_id, actual_index=vps_number - 1)
    embed = await view.get_initial_embed()
    view.message = await ctx.send(embed=embed, view=view)
    view.start_live()

@bot.command(name='share-user')
async def share_user(ctx, shared_user: discord.Member, vps_number: int):
    user_id = str(ctx.author.id)
    shared_user_id = str(shared_user.id)
    if user_id not in vps_data or vps_number < 1 or vps_number > len(vps_data[user_id]):
        await ctx.send(embed=create_error_embed("Invalid VPS", "Invalid VPS number or you don't have a VPS."))
        return
    vps = vps_data[user_id][vps_number - 1]
    if "shared_with" not in vps:
        vps["shared_with"] = []
    if shared_user_id in vps["shared_with"]:
        await ctx.send(embed=create_error_embed("Already Shared", f"{shared_user.mention} already has access to this VPS!"))
        return
    vps["shared_with"].append(shared_user_id)
    save_vps_data_immediate()
    await ctx.send(embed=create_success_embed("VPS Shared", f"VPS #{vps_number} shared with {shared_user.mention}!"))
    try:
        await shared_user.send(embed=create_embed("VPS Access Granted", f"You have access to VPS #{vps_number} from {ctx.author.mention}. Use `{PREFIX}manage-shared {ctx.author.mention} {vps_number}`", 0x00ff88))
    except discord.Forbidden:
        await ctx.send(embed=create_info_embed("Notification Failed", f"Could not DM {shared_user.mention}"))

@bot.command(name='share-ruser')
async def revoke_share(ctx, shared_user: discord.Member, vps_number: int):
    user_id = str(ctx.author.id)
    shared_user_id = str(shared_user.id)
    if user_id not in vps_data or vps_number < 1 or vps_number > len(vps_data[user_id]):
        await ctx.send(embed=create_error_embed("Invalid VPS", "Invalid VPS number or you don't have a VPS."))
        return
    vps = vps_data[user_id][vps_number - 1]
    if "shared_with" not in vps:
        vps["shared_with"] = []
    if shared_user_id not in vps["shared_with"]:
        await ctx.send(embed=create_error_embed("Not Shared", f"{shared_user.mention} doesn't have access to this VPS!"))
        return
    vps["shared_with"].remove(shared_user_id)
    save_vps_data_immediate()
    await ctx.send(embed=create_success_embed("Access Revoked", f"Access to VPS #{vps_number} revoked from {shared_user.mention}!"))
    try:
        await shared_user.send(embed=create_embed("VPS Access Revoked", f"Your access to VPS #{vps_number} by {ctx.author.mention} has been revoked.", 0xff3366))
    except discord.Forbidden:
        await ctx.send(embed=create_info_embed("Notification Failed", f"Could not DM {shared_user.mention}"))

@bot.command(name='ports-add-user')
@is_admin()
async def ports_add_user(ctx, amount: int, user: discord.Member):
    if amount <= 0:
        await ctx.send(embed=create_error_embed("Invalid Amount", "Amount must be a positive integer."))
        return
    user_id = str(user.id)
    allocate_ports(user_id, amount)
    embed = create_success_embed("Ports Allocated", f"Allocated {amount} port slots to {user.mention}.")
    add_field(embed, "Quota", f"Total: {get_user_allocation(user_id)} slots", False)
    await ctx.send(embed=embed)
    try:
        dm_embed = create_info_embed("Port Slots Allocated", f"You have been granted {amount} additional port forwarding slots by an admin.\nUse `{PREFIX}ports list` to view your quota and active forwards.")
        await user.send(embed=dm_embed)
    except discord.Forbidden:
        await ctx.send(embed=create_info_embed("DM Failed", f"Could not notify {user.mention} via DM."))

@bot.command(name='ports-remove-user')
@is_admin()
async def ports_remove_user(ctx, amount: int, user: discord.Member):
    if amount <= 0:
        await ctx.send(embed=create_error_embed("Invalid Amount", "Amount must be a positive integer."))
        return
    user_id = str(user.id)
    current = get_user_allocation(user_id)
    if amount > current:
        amount = current
    deallocate_ports(user_id, amount)
    remaining = get_user_allocation(user_id)
    embed = create_success_embed("Ports Deallocated", f"Removed {amount} port slots from {user.mention}.")
    add_field(embed, "Remaining Quota", f"{remaining} slots", False)
    await ctx.send(embed=embed)
    try:
        dm_embed = create_warning_embed("Port Slots Reduced", f"Your port forwarding quota has been reduced by {amount} slots by an admin.\nRemaining: {remaining} slots.")
        await user.send(embed=dm_embed)
    except discord.Forbidden:
        await ctx.send(embed=create_info_embed("DM Failed", f"Could not notify {user.mention} via DM."))

@bot.command(name='ports-revoke')
@is_admin()
async def ports_revoke(ctx, forward_id: int):
    success, user_id = await remove_port_forward(forward_id, is_admin=True)
    if success and user_id:
        try:
            user = await bot.fetch_user(int(user_id))
            dm_embed = create_warning_embed("Port Forward Revoked", f"One of your port forwards (ID: {forward_id}) has been revoked by an admin.")
            await user.send(embed=dm_embed)
        except:
            pass
        await ctx.send(embed=create_success_embed("Revoked", f"Port forward ID {forward_id} revoked."))
    else:
        await ctx.send(embed=create_error_embed("Failed", "Port forward ID not found or removal failed."))

@bot.command(name='ports')
async def ports_command(ctx, subcmd: str = None, *args):
    user_id = str(ctx.author.id)
    allocated = get_user_allocation(user_id)
    used = get_user_used_ports(user_id)
    available = allocated - used
    if subcmd is None:
        embed = create_info_embed("Port Forwarding Help", f"**Your Quota:** Allocated: {allocated}, Used: {used}, Available: {available}")
        add_field(embed, "Commands", f"{PREFIX}ports add <vps_num> <port>\n{PREFIX}ports list\n{PREFIX}ports remove <id>", False)
        await ctx.send(embed=embed)
        return
    if subcmd == 'add':
        if len(args) < 2:
            await ctx.send(embed=create_error_embed("Usage", f"Usage: {PREFIX}ports add <vps_number> <vps_port>"))
            return
        try:
            vps_num = int(args[0])
            vps_port = int(args[1])
            if vps_port < 1 or vps_port > 65535:
                raise ValueError
        except ValueError:
            await ctx.send(embed=create_error_embed("Invalid Input", "VPS number and port must be positive integers (port: 1-65535)."))
            return
        vps_list = vps_data.get(user_id, [])
        if vps_num < 1 or vps_num > len(vps_list):
            await ctx.send(embed=create_error_embed("Invalid VPS", f"Invalid VPS number (1-{len(vps_list)}). Use {PREFIX}myvps to list."))
            return
        vps = vps_list[vps_num - 1]
        container = vps['container_name']
        node_id = vps['node_id']
        if used >= allocated:
            await ctx.send(embed=create_error_embed("Quota Exceeded", f"No available slots. Allocated: {allocated}, Used: {used}. Contact admin for more."))
            return
        host_port = await create_port_forward(user_id, container, vps_port, node_id)
        if host_port:
            embed = create_success_embed("Port Forward Created", f"VPS #{vps_num} port {vps_port} (TCP/UDP) forwarded to host port {host_port}.")
            add_field(embed, "Access", f"External: {YOUR_SERVER_IP}:{host_port} → VPS:{vps_port} (TCP & UDP)", False)
            add_field(embed, "Quota Update", f"Used: {used + 1}/{allocated}", False)
            await ctx.send(embed=embed)
        else:
            await ctx.send(embed=create_error_embed("Failed", "Could not assign host port. Try again later."))
    elif subcmd == 'list':
        forwards = get_user_forwards(user_id)
        embed = create_info_embed("Your Port Forwards", f"**Quota:** Allocated: {allocated}, Used: {used}, Available: {available}")
        if not forwards:
            add_field(embed, "Forwards", "No active port forwards.", False)
        else:
            text = []
            for f in forwards:
                vps_num = next((i+1 for i, v in enumerate(vps_data.get(user_id, [])) if v['container_name'] == f['vps_container']), 'Unknown')
                created = datetime.fromisoformat(f['created_at']).strftime('%Y-%m-%d %H:%M')
                text.append(f"**ID {f['id']}** - VPS #{vps_num}: {f['vps_port']} (TCP/UDP) → {f['host_port']} (Created: {created})")
            add_field(embed, "Active Forwards", "\n".join(text[:10]), False)
            if len(forwards) > 10:
                add_field(embed, "Note", f"Showing 10 of {len(forwards)}. Remove unused with {PREFIX}ports remove <id>.")
        await ctx.send(embed=embed)
    elif subcmd == 'remove':
        if len(args) < 1:
            await ctx.send(embed=create_error_embed("Usage", f"Usage: {PREFIX}ports remove <forward_id>"))
            return
        try:
            fid = int(args[0])
        except ValueError:
            await ctx.send(embed=create_error_embed("Invalid ID", "Forward ID must be an integer."))
            return
        success, _ = await remove_port_forward(fid)
        if success:
            embed = create_success_embed("Removed", f"Port forward {fid} removed (TCP & UDP).")
            add_field(embed, "Quota Update", f"Used: {used - 1}/{allocated}", False)
            await ctx.send(embed=embed)
        else:
            await ctx.send(embed=create_error_embed("Not Found", "Forward ID not found. Use !ports list."))
    else:
        await ctx.send(embed=create_error_embed("Invalid Subcommand", f"Use: add <vps_num> <port>, list, remove <id>"))

class ConfirmDeleteView(discord.ui.View):
    """Confirmation dialog for VPS deletion"""
    def __init__(self, admin_id: str, vps_id: int, container_name: str, vps_number: int):
        super().__init__(timeout=60)  # 60 seconds to confirm
        self.admin_id = admin_id  # Admin who initiated the delete command
        self.vps_id = vps_id
        self.container_name = container_name
        self.vps_number = vps_number
        self.confirmed = False
    
    @discord.ui.button(label="✅ Confirm Delete", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Allow only the admin who initiated the delete command to confirm
        if str(interaction.user.id) != self.admin_id:
            await interaction.response.send_message(
                embed=create_error_embed("Access Denied", "Only the admin who initiated the deletion can confirm!"),
                ephemeral=True
            )
            return
        
        self.confirmed = True
        await interaction.response.defer()
        self.stop()
    
    @discord.ui.button(label="❌ Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Allow only the admin who initiated the delete command to cancel
        if str(interaction.user.id) != self.admin_id:
            await interaction.response.send_message(
                embed=create_error_embed("Access Denied", "Only the admin who initiated the deletion can cancel!"),
                ephemeral=True
            )
            return
        
        await interaction.response.send_message(
            embed=create_info_embed("Deletion Cancelled", f"VPS deletion for {self.container_name} has been cancelled."),
            ephemeral=True
        )
        self.stop()

@bot.command(name='delete-vps')
@is_admin()
async def delete_vps(ctx, user: discord.Member, vps_number: int, *, reason: str = "No reason"):
    user_id = str(user.id)

    if user_id not in vps_data or vps_number < 1 or vps_number > len(vps_data[user_id]):
        await ctx.send(embed=create_error_embed(
            "Invalid VPS",
            "Invalid VPS number or user doesn't have that VPS."
        ))
        return

    vps = vps_data[user_id][vps_number - 1]
    container_name = vps["container_name"]
    vps_id = vps.get("id", vps_number)
    node_id = vps.get("node_id", 1)

    # Create confirmation embed with clearer info
    confirm_embed = create_embed("⚠️ Confirm VPS Deletion", f"Are you sure you want to delete this VPS?", 0xff3366)
    add_field(confirm_embed, "VPS Details", 
        f"**VPS ID:** #{vps_id}\n"
        f"**Container:** `{container_name}`\n"
        f"**Owner:** {user.mention}\n"
        f"**Config:** {vps.get('config', 'Custom')}\n"
        f"**Status:** {vps.get('status', 'unknown').upper()}", 
        False)
    add_field(confirm_embed, "Action", "Click **✅ Confirm Delete** to permanently delete this VPS, or **❌ Cancel** to abort.", False)
    add_field(confirm_embed, "Reason", reason, False)
    
    confirmation_view = ConfirmDeleteView(str(ctx.author.id), vps_id, container_name, vps_number)
    confirmation_msg = await ctx.send(embed=confirm_embed, view=confirmation_view)
    
    # Wait for confirmation
    await confirmation_view.wait()
    
    if not confirmation_view.confirmed:
        return  # User cancelled or timeout
    
    # Proceed with deletion
    await ctx.send(embed=create_info_embed(
        "🗑️ Deleting VPS",
        f"Removing VPS #{vps_id} for {user.mention}..."
    ))

    node_result = "Not checked"

    # 1️⃣ Try deleting container
    try:
        await execute_incus(container_name, f"delete {container_name} --force", node_id=node_id)
        node_result = "Container deleted successfully."
    except Exception as e:
        err = str(e).lower()
        if any(x in err for x in ["not found", "does not exist", "no such container"]):
            node_result = "Container not found (force DB cleanup)."
        else:
            node_result = f"Container delete failed: {e}"

    # 2️⃣ DELETE FROM DATABASE
    conn = get_db()
    cur = conn.cursor()

    cur.execute("DELETE FROM vps WHERE container_name = ?", (container_name,))
    cur.execute("DELETE FROM port_forwards WHERE vps_container = ?", (container_name,))

    conn.commit()
    conn.close()

    # 3️⃣ Remove from memory
    del vps_data[user_id][vps_number - 1]
    if not vps_data[user_id]:
        del vps_data[user_id]

        # Remove VPS role if needed
        if ctx.guild:
            role = await get_or_create_vps_role(ctx.guild)
            if role and role in user.roles:
                try:
                    await user.remove_roles(role, reason="No VPS ownership")
                except discord.Forbidden:
                    logger.warning(f"Failed to remove VPS role from {user.name}")

    save_vps_data_immediate()

    # 4️⃣ Success embed
    embed = create_success_embed("✅ VPS Deleted Successfully")
    add_field(embed, "VPS ID", f"#{vps_id}", True)
    add_field(embed, "Owner", user.mention, True)
    add_field(embed, "Container", container_name, False)
    add_field(embed, "Node Result", node_result, False)
    add_field(embed, "Reason", reason, False)

    await ctx.send(embed=embed)

@bot.command(name='add-resources')
@is_admin()
async def add_resources(ctx, vps_id: str, ram: int = None, cpu: int = None, disk: int = None):
    if ram is None and cpu is None and disk is None:
        await ctx.send(embed=create_error_embed("Missing Parameters", "Please specify at least one resource to add (ram, cpu, or disk)"))
        return
    found_vps = None
    user_id = None
    vps_index = None
    for uid, vps_list in vps_data.items():
        for i, vps in enumerate(vps_list):
            if vps['container_name'] == vps_id:
                found_vps = vps
                user_id = uid
                vps_index = i
                break
        if found_vps:
            break
    if not found_vps:
        await ctx.send(embed=create_error_embed("VPS Not Found", f"No VPS found with ID: `{vps_id}`"))
        return
    node_id = found_vps['node_id']
    was_running = found_vps.get('status') == 'running' and not found_vps.get('suspended', False)
    disk_changed = disk is not None
    if was_running:
        await ctx.send(embed=create_info_embed("Stopping VPS", f"Stopping VPS `{vps_id}` to apply resource changes..."))
        try:
            await execute_incus(vps_id, "stop {vps_id}", node_id=node_id)
            found_vps['status'] = 'stopped'
            save_vps_data_immediate()
        except Exception as e:
            await ctx.send(embed=create_error_embed("Stop Failed", f"Error stopping VPS: {str(e)}"))
            return
    changes = []
    try:
        current_ram_gb = int(found_vps['ram'].replace('GB', ''))
        current_cpu = int(found_vps['cpu'])
        current_disk_gb = int(found_vps['storage'].replace('GB', ''))
        new_ram_gb = current_ram_gb
        new_cpu = current_cpu
        new_disk_gb = current_disk_gb
        if ram is not None and ram > 0:
            new_ram_gb += ram
            ram_mb = new_ram_gb * 1024
            await execute_incus(vps_id, f"config set {vps_id} limits.memory {ram_mb}MB", node_id=node_id)
            changes.append(f"RAM: +{ram}GB (New total: {new_ram_gb}GB)")
        if cpu is not None and cpu > 0:
            new_cpu += cpu
            await execute_incus(vps_id, f"config set {vps_id} limits.cpu {new_cpu}", node_id=node_id)
            changes.append(f"CPU: +{cpu} cores (New total: {new_cpu} cores)")
        if disk is not None and disk > 0:
            new_disk_gb += disk
            await execute_incus(vps_id, f"config device set {vps_id} root size={new_disk_gb}GB", node_id=node_id)
            changes.append(f"Disk: +{disk}GB (New total: {new_disk_gb}GB)")
        found_vps['ram'] = f"{new_ram_gb}GB"
        found_vps['cpu'] = str(new_cpu)
        found_vps['storage'] = f"{new_disk_gb}GB"
        found_vps['config'] = f"{new_ram_gb}GB RAM / {new_cpu} CPU / {new_disk_gb}GB Disk"
        vps_data[user_id][vps_index] = found_vps
        save_vps_data_immediate()
        if was_running:
            await execute_incus(vps_id, f"start {vps_id}", node_id=node_id)
            found_vps['status'] = 'running'
            save_vps_data_immediate()
            await apply_internal_permissions(vps_id, node_id)
            await recreate_port_forwards(vps_id)
        embed = create_success_embed("Resources Added", f"Successfully added resources to VPS `{vps_id}`")
        add_field(embed, "Changes Applied", "\n".join(changes), False)
        if disk_changed:
            add_field(embed, "Disk Note", "Run `sudo resize2fs /` inside the VPS to expand the filesystem.", False)
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(embed=create_error_embed("Resource Addition Failed", f"Error: {str(e)}"))


async def system_status(ctx):
    """
    Show complete system status including:
    - Bot uptime
    - Total nodes & their status
    - Running/stopped nodes count
    - Total RAM/CPU/DISK allocated vs free
    - Total VPS & users
    - Running/stopped/suspended VPS counts
    - Total admin users
    - Whitelisted VPS
    """
    
    # Start timing for response time
    start_time = time.time()
    
    # Get bot uptime
    bot_start_time = datetime.now() - datetime.fromtimestamp(start_time - bot.latency)
    bot_uptime = str(bot_start_time).split('.')[0]  # Remove microseconds
    
    # Get total nodes
    nodes = get_nodes()
    total_nodes = len(nodes)
    
    # Node status counters
    running_nodes = 0
    stopped_nodes = 0
    local_nodes = 0
    remote_nodes = 0
    
    # Node resource tracking
    total_node_cpu_allocated = 0
    total_node_ram_allocated = 0
    total_node_disk_allocated = 0
    total_node_cpu_free = 0
    total_node_ram_free = 0
    total_node_disk_free = 0
    
    # VPS counters
    total_vps = 0
    total_users = len(vps_data)
    running_vps = 0
    stopped_vps = 0
    suspended_vps = 0
    whitelisted_vps = 0
    
    # Admin counters
    total_admins = len(admin_data.get("admins", []))
    
    # Port statistics
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT SUM(allocated_ports) FROM port_allocations")
    total_ports_allocated = cur.fetchone()[0] or 0
    cur.execute("SELECT COUNT(*) FROM port_forwards")
    total_ports_used = cur.fetchone()[0] or 0
    conn.close()
    
    # Resource counters for all VPS
    total_ram_allocated = 0
    total_cpu_allocated = 0
    total_disk_allocated = 0
    
    # Process all VPS data
    for user_id, vps_list in vps_data.items():
        total_vps += len(vps_list)
        
        for vps in vps_list:
            # Count status
            if vps.get('suspended', False):
                suspended_vps += 1
            elif vps.get('status') == 'running':
                running_vps += 1
            else:
                stopped_vps += 1
            
            # Count whitelisted
            if vps.get('whitelisted', False):
                whitelisted_vps += 1
            
            # Calculate allocated resources
            try:
                ram_gb = int(vps['ram'].replace('GB', ''))
                total_ram_allocated += ram_gb
            except:
                pass
            
            try:
                cpu_cores = int(vps['cpu'])
                total_cpu_allocated += cpu_cores
            except:
                pass
            
            try:
                disk_gb = int(vps['storage'].replace('GB', ''))
                total_disk_allocated += disk_gb
            except:
                pass
    
    # Check node status and calculate free resources
    node_statuses = []
    
    for node in nodes:
        # Determine node type
        if node['is_local']:
            local_nodes += 1
            node_type = "🖥️ Local"
        else:
            remote_nodes += 1
            node_type = "🌐 Remote"
        
        # Check node status
        if node['is_local']:
            status = "🟢 Online"
            running_nodes += 1
            
            # Get local resources (approximate) - cross-platform
            try:
                import platform
                system = platform.system()
                
                if system == "Windows":
                    # Windows: Use psutil
                    try:
                        import psutil
                        mem = psutil.virtual_memory()
                        total_ram_gb = mem.total / (1024**3)
                        free_ram_gb = mem.available / (1024**3)
                        
                        cpu_count = psutil.cpu_count()
                        total_cpu = cpu_count if cpu_count else 0
                        
                        disk = psutil.disk_usage('C:\\' if 'C:\\' else '/')
                        total_disk = disk.total / (1024**3)
                    except ImportError:
                        # Fallback for Windows without psutil
                        try:
                            result = subprocess.run(['wmic', 'OS', 'get', 'TotalVisibleMemorySize,FreePhysicalMemory'], 
                                                  capture_output=True, text=True, timeout=5)
                            lines = result.stdout.strip().split('\n')
                            if len(lines) > 1:
                                values = lines[1].split()
                                total_ram_gb = int(values[0]) / (1024**2)
                                free_ram_gb = int(values[1]) / (1024**2)
                            else:
                                total_ram_gb = 0
                                free_ram_gb = 0
                            
                            result = subprocess.run(['wmic', 'os', 'get', 'numberofprocessors'], 
                                                  capture_output=True, text=True, timeout=5)
                            total_cpu = int(result.stdout.strip().split('\n')[-1]) if result.stdout else 0
                            
                            total_disk = 0  # Approximate
                        except:
                            total_ram_gb = 0
                            free_ram_gb = 0
                            total_cpu = 0
                            total_disk = 0
                else:
                    # Linux/Unix: Use traditional commands
                    # Get system memory
                    mem_result = subprocess.run(['free', '-m'], capture_output=True, text=True, timeout=10)
                    mem_lines = mem_result.stdout.splitlines()
                    if len(mem_lines) > 1:
                        mem = mem_lines[1].split()
                        total_ram_mb = int(mem[1])
                        used_ram_mb = int(mem[2])
                        free_ram_mb = total_ram_mb - used_ram_mb
                        total_ram_gb = total_ram_mb / 1024
                        free_ram_gb = free_ram_mb / 1024
                    else:
                        total_ram_gb = 0
                        free_ram_gb = 0
                    
                    # Get CPU cores
                    cpu_result = subprocess.run(['nproc'], capture_output=True, text=True, timeout=10)
                    total_cpu = int(cpu_result.stdout.strip()) if cpu_result.stdout.strip() else 0
                    
                    # Get disk space
                    disk_result = subprocess.run(['df', '-h', '/'], capture_output=True, text=True, timeout=10)
                    disk_lines = disk_result.stdout.splitlines()
                    if len(disk_lines) > 1:
                        disk_parts = disk_lines[1].split()
                        total_disk_str = disk_parts[1]
                        # Convert to GB
                        if 'T' in total_disk_str:
                            total_disk = float(total_disk_str.replace('T', '')) * 1024
                        elif 'G' in total_disk_str:
                            total_disk = float(total_disk_str.replace('G', ''))
                        elif 'M' in total_disk_str:
                            total_disk = float(total_disk_str.replace('M', '')) / 1024
                        else:
                            total_disk = 0
                    else:
                        total_disk = 0
                
                # Calculate free resources (simplified - actual would need more complex logic)
                free_cpu = max(0, total_cpu - (total_cpu_allocated // total_nodes)) if total_nodes > 0 else 0
                free_disk = max(0, total_disk - (total_disk_allocated // total_nodes)) if total_nodes > 0 else 0
                
                # Update totals
                if total_ram_gb > 0:
                    total_node_ram_allocated += total_ram_gb - free_ram_gb
                    total_node_ram_free += free_ram_gb
                if total_cpu > 0:
                    total_node_cpu_allocated += total_cpu - free_cpu
                    total_node_cpu_free += free_cpu
                if total_disk > 0:
                    total_node_disk_allocated += total_disk - free_disk
                    total_node_disk_free += free_disk
                
            except Exception as e:
                logger.debug(f"Error getting local node resources: {e}")
                status = "⚠️ Unknown"
                # Don't reset to 0, just skip this node's resources
        else:
            # Check remote node status
            try:
                response = requests.get(f"{node['url']}/api/ping", params={'api_key': node['api_key']}, timeout=5)
                if response.status_code == 200:
                    status = "🟢 Online"
                    running_nodes += 1
                else:
                    status = "🔴 Offline"
                    stopped_nodes += 1
            except:
                status = "🔴 Offline"
                stopped_nodes += 1
        
        # Get current VPS count on this node
        node_vps_count = get_current_vps_count(node['id'])
        capacity = node['total_vps']
        usage_percentage = (node_vps_count / capacity * 100) if capacity > 0 else 0
        
        node_statuses.append(
            f"**{node['name']}** ({node_type})\n"
            f"📍 {node['location']} • 📊 {node_vps_count}/{capacity} VPS ({usage_percentage:.0f}%)\n"
            f"Status: {status}"
        )
    
    # Calculate response time
    response_time = (time.time() - start_time) * 1000
    
    # Create main embed
    embed = create_embed(
        title="📊 System Status Dashboard",
        description=f"**{BOT_NAME}** - Complete System Overview\n*Generated in {response_time:.0f}ms*",
        color=0x1a1a1a
    )
    
    # Bot & Uptime Section
    add_field(embed, "🤖 Bot Status", 
        f"**Uptime:** {bot_uptime}\n"
        f"**Latency:** {round(bot.latency * 1000)}ms\n"
        f"**Version:** {BOT_VERSION}\n"
        f"**Developer:** {BOT_DEVELOPER}", 
        True)
    
    # Nodes Section
    add_field(embed, "🌐 Nodes Overview",
        f"**Total Nodes:** {total_nodes}\n"
        f"**Running:** {running_nodes} 🟢\n"
        f"**Stopped:** {stopped_nodes} 🔴\n"
        f"**Local/Remote:** {local_nodes}/{remote_nodes}",
        True)
    
    # VPS & Users Section
    add_field(embed, "👥 Users & VPS",
        f"**Total Users:** {total_users}\n"
        f"**Total VPS:** {total_vps}\n"
        f"**Running:** {running_vps} 🟢\n"
        f"**Stopped:** {stopped_vps} 🔴\n"
        f"**Suspended:** {suspended_vps} 🟡\n"
        f"**Whitelisted:** {whitelisted_vps} ✅",
        True)
    
    # Resources Section - Allocated vs Free
    add_field(embed, "💾 Resource Allocation",
        f"**RAM Allocated:** {total_ram_allocated} GB\n"
        f"**RAM Free:** {total_node_ram_free:.1f} GB\n"
        f"**CPU Allocated:** {total_cpu_allocated} Cores\n"
        f"**CPU Free:** {total_node_cpu_free:.1f} Cores\n"
        f"**Disk Allocated:** {total_disk_allocated} GB\n"
        f"**Disk Free:** {total_node_disk_free:.1f} GB",
        True)
    
    # System & Admin Section
    add_field(embed, "⚙️ System Information",
        f"**Total Admins:** {total_admins}\n"
        f"**Main Admin:** <@{MAIN_ADMIN_ID}>\n"
        f"**Ports Allocated:** {total_ports_allocated}\n"
        f"**Ports In Use:** {total_ports_used}\n"
        f"**Ports Available:** {total_ports_allocated - total_ports_used}",
        True)
    
    # Node Details Section (if any nodes exist)
    if node_statuses:
        # Split node statuses into chunks if too long
        node_text = "\n\n".join(node_statuses)
        chunks = [node_text[i:i+1024] for i in range(0, len(node_text), 1024)]
        
        for idx, chunk in enumerate(chunks, 1):
            title = "📡 Node Details" if idx == 1 else f"📡 Node Details (Part {idx})"
            add_field(embed, title, chunk, False)
    
    # Expiration Status Section
    expiring_soon_count = 0
    expired_count = 0
    active_exp_count = 0
    no_exp_count = 0
    
    for user_id, vps_list in vps_data.items():
        for vps in vps_list:
            if vps.get('expiration_date'):
                expiration_dt = datetime.fromisoformat(vps['expiration_date'])
                days_remaining = (expiration_dt - datetime.now()).days
                if days_remaining < 0:
                    expired_count += 1
                elif days_remaining <= EXPIRATION_WARNING_DAYS:
                    expiring_soon_count += 1
                else:
                    active_exp_count += 1
            else:
                no_exp_count += 1
    
    add_field(embed, "⏰ VPS Expiration Status",
        f"**🟢 Active:** {active_exp_count} VPS\n"
        f"**🟡 Expiring Soon:** {expiring_soon_count} VPS\n"
        f"**🔴 Expired:** {expired_count} VPS\n"
        f"**🔵 No Expiration:** {no_exp_count} VPS",
        True)
    
    # System Health Indicator
    health_status = "✅ Excellent"
    health_color = 0x00ff88
    
    if running_nodes == 0:
        health_status = "🔴 Critical - No nodes running"
        health_color = 0xff3366
    elif stopped_nodes > 0:
        health_status = "🟡 Warning - Some nodes offline"
        health_color = 0xffaa00
    elif total_vps == 0:
        health_status = "ℹ️ No VPS deployed"
        health_color = 0x00ccff
    
    add_field(embed, "🏥 System Health", health_status, False)
    
    # Footer with current time
    embed.set_footer(text=f"Made by Froggy_live • System Status • Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                    icon_url=BOT_ICON_URL or get_bot_logo_url())
    
    await ctx.send(embed=embed)


@bot.command(name='status-summary')
@is_admin()
async def status_summary(ctx):
    """
    Quick summary of system status
    """
    # Get quick stats
    nodes = get_nodes()
    total_nodes = len(nodes)
    running_nodes = 0
    
    for node in nodes:
        if node['is_local']:
            running_nodes += 1
        else:
            try:
                response = requests.get(f"{node['url']}/api/ping", params={'api_key': node['api_key']}, timeout=3)
                if response.status_code == 200:
                    running_nodes += 1
            except:
                pass
    
    total_vps = sum(len(vps_list) for vps_list in vps_data.values())
    total_users = len(vps_data)
    
    # Count VPS status
    running_vps = 0
    stopped_vps = 0
    suspended_vps = 0
    
    for vps_list in vps_data.values():
        for vps in vps_list:
            if vps.get('suspended', False):
                suspended_vps += 1
            elif vps.get('status') == 'running':
                running_vps += 1
            else:
                stopped_vps += 1
    
    embed = create_success_embed(
        "📈 Quick Status Summary",
        f"**Nodes:** {running_nodes}/{total_nodes} 🟢\n"
        f"**VPS:** {total_vps} total\n"
        f"• Running: {running_vps} 🟢\n"
        f"• Stopped: {stopped_vps} 🔴\n"
        f"• Suspended: {suspended_vps} 🟡\n"
        f"**Users:** {total_users} 👥\n"
        f"**Bot Latency:** {round(bot.latency * 1000)}ms"
    )
    
    embed.set_footer(text=f"Use '{PREFIX}status' for detailed information")
    await ctx.send(embed=embed)

@bot.command(name='admin-add')
@is_main_admin()
async def admin_add(ctx, user: discord.Member):
    user_id = str(user.id)
    if user_id == str(MAIN_ADMIN_ID) or user.id in OWNER_USER_IDS:
        await ctx.send(embed=create_error_embed("Already Admin", "This user is already an owner/main admin!"))
        return
    if user_id in admin_data.get("admins", []):
        await ctx.send(embed=create_error_embed("Already Admin", f"{user.mention} is already an admin!"))
        return
    admin_data["admins"].append(user_id)
    save_admin_data()
    await ctx.send(embed=create_success_embed("Admin Added", f"{user.mention} is now an admin!"))
    try:
        await user.send(embed=create_embed("🎉 Admin Role Granted", f"You are now an admin by {ctx.author.mention}", 0x00ff88))
    except discord.Forbidden:
        await ctx.send(embed=create_info_embed("Notification Failed", f"Could not DM {user.mention}"))

@bot.command(name='admin-remove')
@is_main_admin()
async def admin_remove(ctx, user: discord.Member):
    user_id = str(user.id)
    if user_id == str(MAIN_ADMIN_ID) or user.id in OWNER_USER_IDS:
        await ctx.send(embed=create_error_embed("Cannot Remove", "You cannot remove an owner/main admin!"))
        return
    if user_id not in admin_data.get("admins", []):
        await ctx.send(embed=create_error_embed("Not Admin", f"{user.mention} is not an admin!"))
        return
    admin_data["admins"].remove(user_id)
    save_admin_data()
    await ctx.send(embed=create_success_embed("Admin Removed", f"{user.mention} is no longer an admin!"))
    try:
        await user.send(embed=create_embed("⚠️ Admin Role Revoked", f"Your admin role was removed by {ctx.author.mention}", 0xff3366))
    except discord.Forbidden:
        await ctx.send(embed=create_info_embed("Notification Failed", f"Could not DM {user.mention}"))

@bot.command(name='admin-list')
@is_main_admin()
async def admin_list(ctx):
    admins = admin_data.get("admins", [])
    main_admin = await bot.fetch_user(MAIN_ADMIN_ID)
    embed = create_embed("👑 Admin Team", "Current administrators:", 0x1a1a1a)
    add_field(embed, "🔰 Main Admin", f"{main_admin.mention} (ID: {MAIN_ADMIN_ID})", False)
    if admins:
        admin_list = []
        for admin_id in admins:
            try:
                admin_user = await bot.fetch_user(int(admin_id))
                admin_list.append(f"• {admin_user.mention} (ID: {admin_id})")
            except:
                admin_list.append(f"• Unknown User (ID: {admin_id})")
        admin_text = "\n".join(admin_list)
        add_field(embed, "🛡️ Admins", admin_text, False)
    else:
        add_field(embed, "🛡️ Admins", "No additional admins", False)
    await ctx.send(embed=embed)

@bot.command(name="userinfo")
@is_admin()
async def user_info(ctx, user: discord.Member):
    user_id = str(user.id)
    vps_list = vps_data.get(user_id, [])

    # ─── Embed ─────────────────────────────────────────────────
    embed = create_embed(
        title="👤 User Dashboard",
        description=f"Statistics & resources for {user.mention}",
        color=0x1A1A1A
    )

    # ─── Row 1 : User Info ─────────────────────────────────────
    embed.add_field(
        name="👤 User",
        value=(
            f"**Name:** `{user.name}`\n"
            f"**ID:** `{user.id}`\n"
            f"**Joined:** `{user.joined_at.strftime('%Y-%m-%d') if user.joined_at else 'Unknown'}`"
        ),
        inline=True
    )

    is_admin_user = user_id == str(MAIN_ADMIN_ID) or user_id in admin_data.get("admins", [])
    embed.add_field(
        name="🛡️ Admin",
        value="✅ Yes" if is_admin_user else "❌ No",
        inline=True
    )

    embed.add_field(
        name="🖥️ VPS Count",
        value=f"`{len(vps_list)}` VPS",
        inline=True
    )

    # ─── If VPS Exists ─────────────────────────────────────────
    if vps_list:
        total_ram = total_cpu = total_storage = 0
        running = suspended = whitelisted = 0

        vps_lines = []

        for i, vps in enumerate(vps_list, start=1):
            node = get_node(vps.get("node_id"))
            node_name = node["name"] if node else "Unknown"

            ram = int(vps.get("ram", "0GB").replace("GB", ""))
            storage = int(vps.get("storage", "0GB").replace("GB", ""))
            cpu = int(vps.get("cpu", 0))

            total_ram += ram
            total_storage += storage
            total_cpu += cpu

            if vps.get("suspended"):
                status = "⛔ SUSPENDED"
                suspended += 1
            elif vps.get("status") == "running":
                status = "🟢 RUNNING"
                running += 1
            else:
                status = "🔴 STOPPED"

            if vps.get("whitelisted"):
                whitelisted += 1

            vps_lines.append(
                f"**{i}.** `{vps['container_name']}`\n"
                f"{status} | `{ram}GB` RAM • `{cpu}` CPU • `{storage}GB` Disk\n"
                f"📍 Node: `{node_name}`" + 
                (f"\n⏰ {('🔴 EXPIRED' if (datetime.fromisoformat(vps['expiration_date']) - datetime.now()).days < 0 else '🟡 EXPIRING' if (datetime.fromisoformat(vps['expiration_date']) - datetime.now()).days <= EXPIRATION_WARNING_DAYS else '🟢 ACTIVE')} • {(datetime.fromisoformat(vps['expiration_date']).strftime('%Y-%m-%d'))} ({max(0, (datetime.fromisoformat(vps['expiration_date']) - datetime.now()).days)}d)" if vps.get('expiration_date') else "\n⏰ No expiration set")
            )

        # ─── Row 2 : VPS Summary ────────────────────────────────
        embed.add_field(
            name="📊 VPS Summary",
            value=(
                f"🖥️ `{len(vps_list)}` Total\n"
                f"🟢 `{running}` Running\n"
                f"⛔ `{suspended}` Suspended\n"
                f"✅ `{whitelisted}` Whitelisted"
            ),
            inline=True
        )

        embed.add_field(
            name="📈 Resources",
            value=(
                f"**RAM:** `{total_ram} GB`\n"
                f"**CPU:** `{total_cpu} Cores`\n"
                f"**Disk:** `{total_storage} GB`"
            ),
            inline=True
        )

        port_quota = get_user_allocation(user_id)
        port_used = get_user_used_ports(user_id)

        embed.add_field(
            name="🌐 Ports",
            value=f"`{port_used}/{port_quota}` Used",
            inline=True
        )

        # ─── VPS List (Split if needed) ────────────────────────
        vps_text = "\n\n".join(vps_lines)
        for i in range(0, len(vps_text), 1024):
            embed.add_field(
                name="📋 VPS List",
                value=vps_text[i:i + 1024],
                inline=False
            )

    else:
        embed.add_field(
            name="🖥️ VPS",
            value="❌ No VPS assigned",
            inline=False
        )

    embed.set_footer(text="Made by Froggy_live • User Resource Dashboard")
    embed.timestamp = ctx.message.created_at

    await ctx.send(embed=embed)

@bot.command(name="serverstats")
@is_admin()
async def server_stats(ctx):
    # ─── Counts ────────────────────────────────────────────────
    total_users = len(vps_data)
    total_admins = len(admin_data.get("admins", [])) + 1
    total_vps = sum(len(vps_list) for vps_list in vps_data.values())

    total_ram = total_cpu = total_storage = 0
    running_vps = suspended_vps = stopped_vps = 0
    whitelisted_vps = 0

    # ─── VPS Data ──────────────────────────────────────────────
    for vps_list in vps_data.values():
        for vps in vps_list:
            total_ram += int(vps.get("ram", "0GB").replace("GB", ""))
            total_storage += int(vps.get("storage", "0GB").replace("GB", ""))
            total_cpu += int(vps.get("cpu", 0))

            if vps.get("status") == "running":
                if vps.get("suspended", False):
                    suspended_vps += 1
                else:
                    running_vps += 1
            else:
                stopped_vps += 1

            if vps.get("whitelisted", False):
                whitelisted_vps += 1

    # ─── Ports ─────────────────────────────────────────────────
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT SUM(allocated_ports) FROM port_allocations")
    total_ports_allocated = cur.fetchone()[0] or 0

    cur.execute("SELECT COUNT(*) FROM port_forwards")
    total_ports_used = cur.fetchone()[0] or 0
    conn.close()

    # ─── Embed ─────────────────────────────────────────────────
    embed = create_embed(
        title="📊 Server Statistics",
        description="**Live Infrastructure Dashboard**",
        color=0x1A1A1A
    )

    # ── Row 1 ──────────────────────────────────────────────────
    embed.add_field(
        name="👥 Users",
        value=f"`{total_users}` Users\n`{total_admins}` Admins",
        inline=True
    )

    embed.add_field(
        name="🖥️ VPS",
        value=(
            f"Total: `{total_vps}`\n"
            f"🟢 `{running_vps}` Running\n"
            f"⛔ `{suspended_vps}` Suspended"
        ),
        inline=True
    )

    embed.add_field(
        name="📌 Status",
        value=(
            f"🔴 `{stopped_vps}` Stopped\n"
            f"✅ `{whitelisted_vps}` Whitelisted"
        ),
        inline=True
    )

    # ── Row 2 ──────────────────────────────────────────────────
    embed.add_field(
        name="📈 RAM",
        value=f"`{total_ram} GB`",
        inline=True
    )

    embed.add_field(
        name="⚙️ CPU",
        value=f"`{total_cpu} Cores`",
        inline=True
    )

    embed.add_field(
        name="💾 Storage",
        value=f"`{total_storage} GB`",
        inline=True
    )

    # ─── Expiration Counts ─────────────────────────────────────
    expiring_soon_count = 0
    expired_count = 0
    active_exp_count = 0
    no_exp_count = 0
    
    for vps_list in vps_data.values():
        for vps in vps_list:
            if vps.get('expiration_date'):
                expiration_dt = datetime.fromisoformat(vps['expiration_date'])
                days_remaining = (expiration_dt - datetime.now()).days
                if days_remaining < 0:
                    expired_count += 1
                elif days_remaining <= EXPIRATION_WARNING_DAYS:
                    expiring_soon_count += 1
                else:
                    active_exp_count += 1
            else:
                no_exp_count += 1

    # ── Row 3 ──────────────────────────────────────────────────
    embed.add_field(
        name="⏰ Expiration",
        value=(
            f"🟢 `{active_exp_count}` Active\n"
            f"🟡 `{expiring_soon_count}` Expiring Soon\n"
            f"🔴 `{expired_count}` Expired\n"
            f"🔵 `{no_exp_count}` No Exp"
        ),
        inline=True
    )

    embed.add_field(
        name="🌐 Ports Allocated",
        value=f"`{total_ports_allocated}`",
        inline=True
    )

    embed.add_field(
        name="🔌 Ports In Use",
        value=f"`{total_ports_used}`",
        inline=True
    )

    # ── Row 4 ──────────────────────────────────────────────────

    # ── Row 4 ──────────────────────────────────────────────────
    embed.add_field(
        name="📊 Port Utilization",
        value=(
            f"`{total_ports_used}/{total_ports_allocated}`"
            if total_ports_allocated else "`N/A`"
        ),
        inline=True
    )

    embed.set_footer(text="Made by Froggy_live • Real-Time Monitoring")
    embed.timestamp = ctx.message.created_at

    await ctx.send(embed=embed)

@bot.command(name='vpsinfo')
@is_admin()
async def vps_info(ctx, container_name: str = None):
    if not container_name:
        all_vps = []
        for user_id, vps_list in vps_data.items():
            try:
                user = await bot.fetch_user(int(user_id))
                for i, vps in enumerate(vps_list):
                    node = get_node(vps['node_id'])
                    node_name = node['name'] if node else "Unknown"
                    status_text = vps.get('status', 'unknown').upper()
                    if vps.get('suspended', False):
                        status_text += " (SUSPENDED)"
                    if vps.get('whitelisted', False):
                        status_text += " (WHITELISTED)"
                    
                    # Add expiration info
                    expiration_text = ""
                    if vps.get('expiration_date'):
                        expiration_dt = datetime.fromisoformat(vps['expiration_date'])
                        days_remaining = (expiration_dt - datetime.now()).days
                        if days_remaining < 0:
                            expiration_text = " • 🔴 EXPIRED"
                        elif days_remaining <= EXPIRATION_WARNING_DAYS:
                            expiration_text = f" • 🟡 EXPIRING ({days_remaining}d)"
                        else:
                            expiration_text = f" • 🟢 ({days_remaining}d)"
                    
                    all_vps.append(f"**{user.name}** - VPS {i+1}: `{vps['container_name']}` - {status_text} (Node: {node_name}){expiration_text}")
            except:
                pass
        vps_text = "\n".join(all_vps)
        chunks = [vps_text[i:i+1024] for i in range(0, len(vps_text), 1024)]
        for idx, chunk in enumerate(chunks, 1):
            embed = create_embed(f"🖥️ All VPS (Part {idx}/{len(chunks)})", f"Complete list of all VPS deployments with expiration status", 0x2ecc71)
            add_field(embed, "VPS Inventory", chunk, False)
            embed.set_footer(text=f"Made by Froggy_live • VPS Information System")
            await ctx.send(embed=embed)
    else:
        found_vps = None
        found_user = None
        for user_id, vps_list in vps_data.items():
            for vps in vps_list:
                if vps['container_name'] == container_name:
                    found_vps = vps
                    found_user = await bot.fetch_user(int(user_id))
                    break
            if found_vps:
                break
        if not found_vps:
            await ctx.send(embed=create_error_embed("VPS Not Found", f"No VPS found with container name: `{container_name}`"))
            return
        node = get_node(found_vps['node_id'])
        node_name = node['name'] if node else "Unknown"
        
        # Determine status color based on expiration and suspension
        status_color = 0x1a1a1a
        if found_vps.get('suspended', False):
            status_color = 0xffaa00
        elif found_vps.get('expiration_date'):
            expiration_dt = datetime.fromisoformat(found_vps['expiration_date'])
            days_remaining = (expiration_dt - datetime.now()).days
            if days_remaining < 0:
                status_color = 0xff3366
            elif days_remaining <= EXPIRATION_WARNING_DAYS:
                status_color = 0xffaa00
            else:
                status_color = 0x2ecc71
        
        suspended_text = " (SUSPENDED)" if found_vps.get('suspended', False) else ""
        whitelisted_text = " (WHITELISTED)" if found_vps.get('whitelisted', False) else ""
        embed = create_embed(f"🖥️ VPS Information - {container_name}", f"Detailed VPS profile owned by {found_user.mention}{suspended_text}{whitelisted_text}", status_color)
        
        add_field(embed, "👤 Owner", f"**Name:** {found_user.name}\n**ID:** `{found_user.id}`\n**Mention:** {found_user.mention}", False)
        
        add_field(embed, "🌐 Location & Node", f"**Node:** {node_name}\n**Node Type:** {'� Local' if node.get('is_local') else '🌐 Remote'}\n**Node ID:** `{found_vps.get('node_id', 1)}`", True)
        
        add_field(embed, "�📊 Specifications", f"**RAM:** `{found_vps['ram']}`\n**CPU:** `{found_vps['cpu']}` Cores\n**Storage:** `{found_vps['storage']}`\n**Config:** {found_vps.get('config', 'Custom')}", True)
        
        # Status information
        status_info = f"**Current Status:** `{found_vps.get('status', 'unknown').upper()}`\n"
        status_info += f"**Suspended:** {'🟡 Yes' if found_vps.get('suspended', False) else '🟢 No'}\n"
        status_info += f"**Whitelisted:** {'✅ Yes' if found_vps.get('whitelisted', False) else '❌ No'}\n"
        status_info += f"**Created:** `{found_vps.get('created_at', 'Unknown')}`"
        add_field(embed, "📈 Status", status_info, False)
        
        # Expiration information
        if found_vps.get('expiration_date'):
            expiration_dt = datetime.fromisoformat(found_vps['expiration_date'])
            days_remaining = (expiration_dt - datetime.now()).days
            
            if days_remaining < 0:
                exp_status = "🔴 EXPIRED"
                exp_color = "FF3366"
            elif days_remaining <= EXPIRATION_WARNING_DAYS:
                exp_status = "🟡 EXPIRING SOON"
                exp_color = "FFAA00"
            else:
                exp_status = "🟢 ACTIVE"
                exp_color = "2ECC71"
            
            exp_info = f"**Status:** {exp_status}\n"
            exp_info += f"**Expires On:** `{expiration_dt.strftime('%Y-%m-%d %H:%M:%S')}`\n"
            exp_info += f"**Days Remaining:** `{max(0, days_remaining)}` days\n"
            exp_info += f"**Time Left:** `{max(0, days_remaining)} days` from today"
            add_field(embed, "⏰ Expiration", exp_info, False)
        else:
            add_field(embed, "⏰ Expiration", f"**Status:** 🔵 No expiration date set\n**Action:** Use `{PREFIX}set-expiration` to configure", False)
        
        if found_vps.get('shared_with'):
            shared_users = []
            for shared_id in found_vps['shared_with']:
                try:
                    shared_user = await bot.fetch_user(int(shared_id))
                    shared_users.append(f"• {shared_user.mention} (`{shared_id}`)")
                except:
                    shared_users.append(f"• Unknown User (`{shared_id}`)")
            shared_text = "\n".join(shared_users)
            add_field(embed, "🔗 Shared Access", shared_text, False)
        
        # Port forwarding info
        conn = get_db()
        cur = conn.cursor()
        cur.execute('SELECT COUNT(*) FROM port_forwards WHERE vps_container = ?', (container_name,))
        port_count = cur.fetchone()[0]
        cur.execute('SELECT * FROM port_forwards WHERE vps_container = ? LIMIT 5', (container_name,))
        ports = cur.fetchall()
        conn.close()
        
        if port_count > 0:
            port_info = f"**Total:** `{port_count}` forwarded ports (TCP & UDP)\n"
            if ports:
                port_info += "**Active Forwards:**\n"
                for p in ports:
                    port_info += f"  • `{p['host_port']}` → VPS:`{p['vps_port']}`\n"
                if port_count > 5:
                    port_info += f"  • ... +{port_count - 5} more"
            add_field(embed, "🌐 Port Forwarding", port_info, False)
        else:
            add_field(embed, "🌐 Port Forwarding", "**Status:** No active port forwards", False)
        
        # OS information
        add_field(embed, "🐧 Operating System", f"`{found_vps.get('os_version', 'ubuntu:22.04')}`", True)
        
        embed.set_footer(text=f"Made by Froggy_live • VPS Information System • Container: {container_name}")
        await ctx.send(embed=embed)

@bot.command(name='restart-vps')
@is_admin()
async def restart_vps(ctx, container_name: str):
    node_id = find_node_id_for_container(container_name)
    await ctx.send(embed=create_info_embed("Restarting VPS", f"Restarting VPS `{container_name}`..."))
    try:
        await execute_incus(container_name, f"restart {container_name}", node_id=node_id)
        for user_id, vps_list in vps_data.items():
            for vps in vps_list:
                if vps['container_name'] == container_name:
                    vps['status'] = 'running'
                    save_vps_data_immediate()
                    break
        await apply_internal_permissions(container_name, node_id)
        await recreate_port_forwards(container_name)
        await ctx.send(embed=create_success_embed("VPS Restarted", f"VPS `{container_name}` has been restarted successfully!"))
    except Exception as e:
        await ctx.send(embed=create_error_embed("Restart Failed", f"Error: {str(e)}"))

@bot.command(name='exec')
@is_admin()
async def execute_command(ctx, container_name: str, *, command: str):
    node_id = find_node_id_for_container(container_name)
    await ctx.send(embed=create_info_embed("Executing Command", f"Running command in VPS `{container_name}`..."))
    try:
        output = await execute_incus(container_name, f"exec {container_name} -- bash -c \"{command}\"", node_id=node_id)
        embed = create_embed(f"Command Output - {container_name}", f"Command: `{command}`", 0x1a1a1a)
        if output.strip():
            if len(output) > 1000:
                output = output[:1000] + "\n... (truncated)"
            add_field(embed, "📤 Output", f"```\n{output}\n```", False)
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(embed=create_error_embed("Execution Failed", f"Error: {str(e)}"))

@bot.command(name='stop-vps-all')
@is_admin()
async def stop_all_vps(ctx):
    embed = create_warning_embed("Stopping All VPS", "⚠️ **WARNING:** This will stop ALL running VPS on all nodes.\n\nThis action cannot be undone. Continue?")
    class ConfirmView(discord.ui.View):
        def __init__(self):
            super().__init__(timeout=60)

        @discord.ui.button(label="Stop All VPS", style=discord.ButtonStyle.danger)
        async def confirm(self, interaction: discord.Interaction, item: discord.ui.Button):
            await interaction.response.defer()
            try:
                stopped_count = 0
                nodes = get_nodes()
                for node in nodes:
                    if node['is_local']:
                        proc = await asyncio.create_subprocess_exec(
                            "incus", "stop", "--all", "--force",
                            stdout=asyncio.subprocess.PIPE,
                            stderr=asyncio.subprocess.PIPE
                        )
                        stdout, stderr = await proc.communicate()
                        if proc.returncode != 0:
                            logger.error(f"Failed to stop all on local node: {stderr.decode()}")
                            continue
                    else:
                        url = f"{node['url']}/api/execute"
                        data = {"command": "incus stop --all --force"}
                        params = {"api_key": node["api_key"]}
                        response = requests.post(url, json=data, params=params)
                        if response.status_code != 200:
                            logger.error(f"Failed to stop all on node {node['name']}")
                            continue
                    for user_id, vps_list in vps_data.items():
                        for vps in vps_list:
                            if vps.get('node_id') == node['id'] and vps.get('status') == 'running':
                                vps['status'] = 'stopped'
                                vps['suspended'] = False
                                stopped_count += 1
                save_vps_data_immediate()
                embed = create_success_embed("All VPS Stopped", f"Successfully stopped {stopped_count} VPS across all nodes.")
                await interaction.followup.send(embed=embed)
            except Exception as e:
                embed = create_error_embed("Error", f"Error stopping VPS: {str(e)}")
                await interaction.followup.send(embed=embed)

        @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
        async def cancel(self, interaction: discord.Interaction, item: discord.ui.Button):
            await interaction.response.edit_message(embed=create_info_embed("Operation Cancelled", "The stop all VPS operation has been cancelled."))

    await ctx.send(embed=embed, view=ConfirmView())

@bot.command(name='cpu-monitor')
@is_admin()
async def resource_monitor_control(ctx, action: str = "status"):
    global resource_monitor_active
    if action.lower() == "status":
        status = "Active" if resource_monitor_active else "Inactive"
        embed = create_embed("Resource Monitor Status", f"Resource monitoring is currently **{status}** (logs only; no auto-stop)", 0x00ccff if resource_monitor_active else 0xffaa00)
        add_field(embed, "Thresholds", f"{CPU_THRESHOLD}% CPU / {RAM_THRESHOLD}% RAM usage", True)
        add_field(embed, "Check Interval", f"60 seconds (all nodes)", True)
        await ctx.send(embed=embed)
    elif action.lower() == "enable":
        resource_monitor_active = True
        await ctx.send(embed=create_success_embed("Resource Monitor Enabled", "Resource monitoring has been enabled."))
    elif action.lower() == "disable":
        resource_monitor_active = False
        await ctx.send(embed=create_warning_embed("Resource Monitor Disabled", "Resource monitoring has been disabled."))
    else:
        await ctx.send(embed=create_error_embed("Invalid Action", f"Use: `{PREFIX}cpu-monitor <status|enable|disable>`"))

@bot.command(name='resize-vps')
@is_admin()
async def resize_vps(ctx, container_name: str, ram: int = None, cpu: int = None, disk: int = None):
    if ram is None and cpu is None and disk is None:
        await ctx.send(embed=create_error_embed("Missing Parameters", "Please specify at least one resource to resize (ram, cpu, or disk)"))
        return
    found_vps = None
    user_id = None
    vps_index = None
    for uid, vps_list in vps_data.items():
        for i, vps in enumerate(vps_list):
            if vps['container_name'] == container_name:
                found_vps = vps
                user_id = uid
                vps_index = i
                break
        if found_vps:
            break
    if not found_vps:
        await ctx.send(embed=create_error_embed("VPS Not Found", f"No VPS found with container name: `{container_name}`"))
        return
    node_id = found_vps['node_id']
    was_running = found_vps.get('status') == 'running' and not found_vps.get('suspended', False)
    disk_changed = disk is not None
    if was_running:
        await ctx.send(embed=create_info_embed("Stopping VPS", f"Stopping VPS `{container_name}` to apply resource changes..."))
        try:
            await execute_incus(container_name, f"stop {container_name}", node_id=node_id)
            found_vps['status'] = 'stopped'
            save_vps_data_immediate()
        except Exception as e:
            await ctx.send(embed=create_error_embed("Stop Failed", f"Error stopping VPS: {str(e)}"))
            return
    changes = []
    try:
        new_ram = int(found_vps['ram'].replace('GB', ''))
        new_cpu = int(found_vps['cpu'])
        new_disk = int(found_vps['storage'].replace('GB', ''))
        if ram is not None and ram > 0:
            new_ram = ram
            ram_mb = ram * 1024
            await execute_incus(container_name, f"config set {container_name} limits.memory {ram_mb}MB", node_id=node_id)
            changes.append(f"RAM: {ram}GB")
        if cpu is not None and cpu > 0:
            new_cpu = cpu
            await execute_incus(container_name, f"config set {container_name} limits.cpu {cpu}", node_id=node_id)
            changes.append(f"CPU: {cpu} cores")
        if disk is not None and disk > 0:
            new_disk = disk
            await execute_incus(container_name, f"config device set {container_name} root size={disk}GB", node_id=node_id)
            changes.append(f"Disk: {disk}GB")
        found_vps['ram'] = f"{new_ram}GB"
        found_vps['cpu'] = str(new_cpu)
        found_vps['storage'] = f"{new_disk}GB"
        found_vps['config'] = f"{new_ram}GB RAM / {new_cpu} CPU / {new_disk}GB Disk"
        vps_data[user_id][vps_index] = found_vps
        save_vps_data_immediate()
        if was_running:
            await execute_incus(container_name, f"start {container_name}", node_id=node_id)
            found_vps['status'] = 'running'
            save_vps_data_immediate()
            await apply_internal_permissions(container_name, node_id)
            await recreate_port_forwards(container_name)
        embed = create_success_embed("VPS Resized", f"Successfully resized resources for VPS `{container_name}`")
        add_field(embed, "Changes Applied", "\n".join(changes), False)
        if disk_changed:
            add_field(embed, "Disk Note", "Run `sudo resize2fs /` inside the VPS to expand the filesystem.", False)
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(embed=create_error_embed("Resize Failed", f"Error: {str(e)}"))

@bot.command(name='clone-vps')
@is_admin()
async def clone_vps(ctx, container_name: str, new_name: str = None):
    if not new_name:
        timestamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        new_name = f"{BOT_NAME.lower()}-{container_name}-clone-{timestamp}"
    node_id = find_node_id_for_container(container_name)
    await ctx.send(embed=create_info_embed("Cloning VPS", f"Cloning VPS `{container_name}` to `{new_name}`..."))
    try:
        found_vps = None
        user_id = None
        for uid, vps_list in vps_data.items():
            for vps in vps_list:
                if vps['container_name'] == container_name:
                    found_vps = vps
                    user_id = uid
                    break
            if found_vps:
                break
        if not found_vps:
            await ctx.send(embed=create_error_embed("VPS Not Found", f"No VPS found with container name: `{container_name}`"))
            return
        await execute_incus(container_name, f"copy {container_name} {new_name}", node_id=node_id)
        await apply_incus_config(new_name, node_id)
        await execute_incus(new_name, f"start {new_name}", node_id=node_id)
        await apply_internal_permissions(new_name, node_id)
        await recreate_port_forwards(new_name)
        if user_id not in vps_data:
            vps_data[user_id] = []
        new_vps = found_vps.copy()
        new_vps['container_name'] = new_name
        new_vps['status'] = 'running'
        new_vps['suspended'] = False
        new_vps['whitelisted'] = False
        new_vps['suspension_history'] = []
        new_vps['created_at'] = datetime.now().isoformat()
        new_vps['shared_with'] = []
        new_vps['id'] = None
        vps_data[user_id].append(new_vps)
        save_vps_data_immediate()
        embed = create_success_embed("VPS Cloned", f"Successfully cloned VPS `{container_name}` to `{new_name}`")
        add_field(embed, "New VPS Details", f"**RAM:** {new_vps['ram']}\n**CPU:** {new_vps['cpu']} Cores\n**Storage:** {new_vps['storage']}", False)
        add_field(embed, "Features", "Nesting, Privileged, FUSE, Kernel Modules (Docker Ready), Unprivileged Ports from 0", False)
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(embed=create_error_embed("Clone Failed", f"Error: {str(e)}"))

@bot.command(name='migrate-vps')
@is_admin()
async def migrate_vps(ctx, container_name: str, target_node_id: int):
    node_id = find_node_id_for_container(container_name)
    target_node = get_node(target_node_id)
    if not target_node:
        await ctx.send(embed=create_error_embed("Invalid Node", "Target node not found."))
        return
    await ctx.send(embed=create_info_embed("Migrating VPS", f"Migrating VPS `{container_name}` to node {target_node['name']}..."))
    try:
        await execute_incus(container_name, f"stop {container_name}", node_id=node_id)
        temp_name = f"{BOT_NAME.lower()}-{container_name}-temp-{int(time.time())}"
        await execute_incus(container_name, f"copy {container_name} {temp_name} -s {DEFAULT_STORAGE_POOL}", node_id=target_node_id)
        await execute_incus(container_name, f"delete {container_name} --force", node_id=node_id)
        await execute_incus(temp_name, f"rename {temp_name} {container_name}", node_id=target_node_id)
        await apply_incus_config(container_name, target_node_id)
        await execute_incus(container_name, f"start {container_name}", node_id=target_node_id)
        await apply_internal_permissions(container_name, target_node_id)
        await recreate_port_forwards(container_name)
        for user_id, vps_list in vps_data.items():
            for vps in vps_list:
                if vps['container_name'] == container_name:
                    vps['node_id'] = target_node_id
                    vps['status'] = 'running'
                    vps['suspended'] = False
                    save_vps_data_immediate()
                    break
        await ctx.send(embed=create_success_embed("VPS Migrated", f"Successfully migrated VPS `{container_name}` to node {target_node['name']}"))
    except Exception as e:
        await ctx.send(embed=create_error_embed("Migration Failed", f"Error: {str(e)}"))

@bot.command(name='vps-stats')
@is_admin()
async def vps_stats(ctx, container_name: str):
    node_id = find_node_id_for_container(container_name)
    await ctx.send(embed=create_info_embed("Gathering Statistics", f"Collecting statistics for VPS `{container_name}`..."))
    try:
        stats = await get_container_stats(container_name, node_id)
        embed = create_embed(f"📊 VPS Statistics - {container_name}", f"Resource usage statistics", 0x1a1a1a)
        add_field(embed, "📈 Status", f"**{stats['status'].upper()}**", False)
        add_field(embed, "💻 CPU Usage", f"**{stats['cpu']:.1f}%**", True)
        add_field(embed, "🧠 Memory Usage", f"**{stats['ram']['used']}/{stats['ram']['total']} MB ({stats['ram']['pct']:.1f}%)**", True)
        add_field(embed, "💾 Disk Usage", f"**{stats['disk']}**", True)
        add_field(embed, "⏱️ Uptime", f"**{stats['uptime']}**", True)
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(embed=create_error_embed("Statistics Failed", f"Error: {str(e)}"))


@bot.command(name='node-check')
@is_admin()
async def node_check(ctx, node_id: int):
    """Check node status and available storage pools"""
    node = get_node(node_id)
    if not node:
        await ctx.send(embed=create_error_embed("Node Not Found", f"Node ID {node_id} not found."))
        return
    
    embed = create_info_embed(f"Node Check - {node['name']}", 
                             f"Checking status and configuration of node {node['name']}...")
    
    # Check if node is reachable
    status = await get_node_status(node_id)
    add_field(embed, "📡 Connection Status", status, False)
    
    if status.startswith("🟢"):
        # Try to get storage pools
        try:
            pools_output = await execute_incus("", "storage list", node_id=node_id, timeout=30)
            add_field(embed, "💾 Available Storage Pools", f"```{pools_output}```", False)
            
            # Try to get default profile
            try:
                profile_output = await execute_incus("", "profile list", node_id=node_id, timeout=30)
                add_field(embed, "📋 Available Profiles", f"```{profile_output[:500]}...```", False)
            except Exception as e:
                add_field(embed, "📋 Profiles", f"Error: {str(e)[:200]}", False)
                
        except Exception as e:
            add_field(embed, "💾 Storage Pools", f"Error: {str(e)[:200]}", False)
        
        # Check remote API endpoint
        try:
            test_response = requests.get(f"{node['url']}/api/ping", params={'api_key': node['api_key']}, timeout=5)
            add_field(embed, "🔌 API Endpoint", f"✅ Reachable\nURL: {node['url']}", False)
        except Exception as e:
            add_field(embed, "🔌 API Endpoint", f"❌ Unreachable\nError: {str(e)[:200]}", False)
    else:
        add_field(embed, "⚠️ Status", "Node is offline or unreachable", False)
    
    await ctx.send(embed=embed)

@bot.command(name='vps-network')
@is_admin()
async def vps_network(ctx, container_name: str, action: str, value: str = None):
    node_id = find_node_id_for_container(container_name)
    if action.lower() not in ["list", "add", "remove", "limit"]:
        await ctx.send(embed=create_error_embed("Invalid Action", f"Use: `{PREFIX}vps-network <container> <list|add|remove|limit> [value]`"))
        return
    try:
        if action.lower() == "list":
            output = await execute_incus(container_name, f"exec {container_name} -- ip addr", node_id=node_id)
            if len(output) > 1000:
                output = output[:1000] + "\n... (truncated)"
            embed = create_embed(f"🌐 Network Interfaces - {container_name}", "Network configuration", 0x1a1a1a)
            add_field(embed, "Interfaces", f"```\n{output}\n```", False)
            await ctx.send(embed=embed)
        elif action.lower() == "limit" and value:
            await execute_incus(container_name, f"config device set {container_name} eth0 limits.egress {value}", node_id=node_id)
            await execute_incus(container_name, f"config device set {container_name} eth0 limits.ingress {value}", node_id=node_id)
            await ctx.send(embed=create_success_embed("Network Limited", f"Set network limit to {value} for `{container_name}`"))
        elif action.lower() == "add" and value:
            await execute_incus(container_name, f"config device add {container_name} eth1 nic nictype=bridged parent={value}", node_id=node_id)
            await ctx.send(embed=create_success_embed("Network Added", f"Added network interface to VPS `{container_name}` with bridge `{value}`"))
        elif action.lower() == "remove" and value:
            await execute_incus(container_name, f"config device remove {container_name} {value}", node_id=node_id)
            await ctx.send(embed=create_success_embed("Network Removed", f"Removed network interface `{value}` from VPS `{container_name}`"))
        else:
            await ctx.send(embed=create_error_embed("Invalid Parameters", "Please provide valid parameters for the action"))
    except Exception as e:
        await ctx.send(embed=create_error_embed("Network Management Failed", f"Error: {str(e)}"))

@bot.command(name='vps-processes')
@is_admin()
async def vps_processes(ctx, container_name: str):
    node_id = find_node_id_for_container(container_name)
    await ctx.send(embed=create_info_embed("Gathering Processes", f"Listing processes in VPS `{container_name}`..."))
    try:
        output = await execute_incus(container_name, f"exec {container_name} -- ps aux", node_id=node_id)
        if len(output) > 1000:
            output = output[:1000] + "\n... (truncated)"
        embed = create_embed(f"⚙️ Processes - {container_name}", "Running processes", 0x1a1a1a)
        add_field(embed, "Process List", f"```\n{output}\n```", False)
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(embed=create_error_embed("Process Listing Failed", f"Error: {str(e)}"))

@bot.command(name='vps-logs')
@is_admin()
async def vps_logs(ctx, container_name: str, lines: int = 50):
    node_id = find_node_id_for_container(container_name)
    await ctx.send(embed=create_info_embed("Gathering Logs", f"Fetching last {lines} lines from VPS `{container_name}`..."))
    try:
        output = await execute_incus(container_name, f"exec {container_name} -- journalctl -n {lines}", node_id=node_id)
        if len(output) > 1000:
            output = output[:1000] + "\n... (truncated)"
        embed = create_embed(f"📋 Logs - {container_name}", f"Last {lines} log lines", 0x1a1a1a)
        add_field(embed, "System Logs", f"```\n{output}\n```", False)
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(embed=create_error_embed("Log Retrieval Failed", f"Error: {str(e)}"))

@bot.command(name='vps-uptime')
@is_admin()
async def vps_uptime(ctx, container_name: str):
    node_id = find_node_id_for_container(container_name)
    uptime = await get_container_uptime(container_name, node_id)
    embed = create_info_embed("VPS Uptime", f"Uptime for `{container_name}`: {uptime}")
    await ctx.send(embed=embed)

@bot.command(name='vps-password')
@is_admin()
async def vps_password(ctx, container_name: str = None):
    """View or manage VPS root passwords"""
    if not container_name:
        # Show all passwords for all VPS
        password_list = []
        for user_id, vps_list in vps_data.items():
            try:
                user = await bot.fetch_user(int(user_id))
                for vps in vps_list:
                    password = vps.get('root_password', 'Not Set')
                    if password == 'Not Set':
                        password_display = "❌ Not Set"
                    else:
                        password_display = f"🔐 `{password}`"
                    password_list.append(f"**{user.name}** - `{vps['container_name']}`: {password_display}")
            except:
                pass
        
        if not password_list:
            await ctx.send(embed=create_info_embed("No Passwords", "No VPS passwords found in database."))
            return
        
        password_text = "\n".join(password_list)
        chunks = [password_text[i:i+1024] for i in range(0, len(password_text), 1024)]
        for idx, chunk in enumerate(chunks, 1):
            embed = create_embed(f"🔐 VPS Root Passwords (Part {idx}/{len(chunks)})", "Root passwords for all VPS", 0xff6b6b)
            add_field(embed, "Passwords", chunk, False)
            add_field(embed, "⚠️ Security Notice", "These passwords are sensitive. Do not share them publicly.", False)
            embed.set_footer(text=f"Made by Froggy_live • Password Management")
            await ctx.send(embed=embed)
    else:
        # Show password for specific VPS
        found_vps = None
        found_user = None
        for user_id, vps_list in vps_data.items():
            for vps in vps_list:
                if vps['container_name'] == container_name:
                    found_vps = vps
                    found_user = await bot.fetch_user(int(user_id))
                    break
            if found_vps:
                break
        
        if not found_vps:
            await ctx.send(embed=create_error_embed("VPS Not Found", f"No VPS found with container name: `{container_name}`"))
            return
        
        password = found_vps.get('root_password', 'Not Set')
        if password == 'Not Set':
            embed = create_info_embed("Password Not Set", f"VPS `{container_name}` does not have a stored password.")
        else:
            embed = create_success_embed("VPS Password", f"Root password for VPS `{container_name}`")
            add_field(embed, "Owner", f"{found_user.mention}", True)
            add_field(embed, "Container", f"`{container_name}`", True)
            add_field(embed, "🔐 Password", f"`{password}`", False)
            add_field(embed, "Usage", f"SSH as `root` with this password", False)
        
        embed.set_footer(text=f"Made by Froggy_live • Password Information")
        await ctx.send(embed=embed)

@bot.command(name='suspend-vps')
@is_admin()
async def suspend_vps(ctx, container_name: str, *, reason: str = "Admin action"):
    node_id = find_node_id_for_container(container_name)
    found = False
    for uid, lst in vps_data.items():
        for vps in lst:
            if vps['container_name'] == container_name:
                if vps.get('status') != 'running':
                    await ctx.send(embed=create_error_embed("Cannot Suspend", "VPS must be running to suspend."))
                    return
                try:
                    await execute_incus(container_name, f"stop {container_name}", node_id=node_id)
                    vps['status'] = 'stopped'
                    vps['suspended'] = True
                    if 'suspension_history' not in vps:
                        vps['suspension_history'] = []
                    vps['suspension_history'].append({
                        'time': datetime.now().isoformat(),
                        'reason': reason,
                        'by': f"{ctx.author.name} ({ctx.author.id})"
                    })
                    save_vps_data_immediate()
                except Exception as e:
                    await ctx.send(embed=create_error_embed("Suspend Failed", str(e)))
                    return
                try:
                    owner = await bot.fetch_user(int(uid))
                    embed = create_warning_embed("🚨 VPS Suspended", f"Your VPS `{container_name}` has been suspended by an admin.\n\n**Reason:** {reason}\n\nContact an admin to unsuspend.")
                    await owner.send(embed=embed)
                except Exception as dm_e:
                    logger.error(f"Failed to DM owner {uid}: {dm_e}")
                await ctx.send(embed=create_success_embed("VPS Suspended", f"VPS `{container_name}` suspended. Reason: {reason}"))
                found = True
                break
        if found:
            break
    if not found:
        await ctx.send(embed=create_error_embed("Not Found", f"VPS `{container_name}` not found."))

@bot.command(name='unsuspend-vps')
@is_admin()
async def unsuspend_vps(ctx, container_name: str):
    node_id = find_node_id_for_container(container_name)
    found = False
    for uid, lst in vps_data.items():
        for vps in lst:
            if vps['container_name'] == container_name:
                if not vps.get('suspended', False):
                    await ctx.send(embed=create_error_embed("Not Suspended", "VPS is not suspended."))
                    return
                try:
                    vps['suspended'] = False
                    vps['status'] = 'running'
                    await execute_incus(container_name, f"start {container_name}", node_id=node_id)
                    await apply_internal_permissions(container_name, node_id)
                    await recreate_port_forwards(container_name)
                    save_vps_data_immediate()
                    await ctx.send(embed=create_success_embed("VPS Unsuspended", f"VPS `{container_name}` unsuspended and started."))
                    found = True
                except Exception as e:
                    await ctx.send(embed=create_error_embed("Start Failed", str(e)))
                try:
                    owner = await bot.fetch_user(int(uid))
                    embed = create_success_embed("🟢 VPS Unsuspended", f"Your VPS `{container_name}` has been unsuspended by an admin.\nYou can now manage it again.")
                    await owner.send(embed=embed)
                except Exception as dm_e:
                    logger.error(f"Failed to DM owner {uid} about unsuspension: {dm_e}")
                break
        if found:
            break
    if not found:
        await ctx.send(embed=create_error_embed("Not Found", f"VPS `{container_name}` not found."))

@bot.command(name='suspension-logs')
@is_admin()
async def suspension_logs(ctx, container_name: str = None):
    if container_name:
        found = None
        for lst in vps_data.values():
            for vps in lst:
                if vps['container_name'] == container_name:
                    found = vps
                    break
            if found:
                break
        if not found:
            await ctx.send(embed=create_error_embed("Not Found", f"VPS `{container_name}` not found."))
            return
        history = found.get('suspension_history', [])
        if not history:
            await ctx.send(embed=create_info_embed("No Suspensions", f"No suspension history for `{container_name}`."))
            return
        embed = create_embed("Suspension History", f"For `{container_name}`")
        text = []
        for h in sorted(history, key=lambda x: x['time'], reverse=True)[:10]:
            t = datetime.fromisoformat(h['time']).strftime('%Y-%m-%d %H:%M:%S')
            text.append(f"**{t}** - {h['reason']} (by {h['by']})")
        add_field(embed, "History", "\n".join(text), False)
        if len(history) > 10:
            add_field(embed, "Note", "Showing last 10 entries.")
        await ctx.send(embed=embed)
    else:
        all_logs = []
        for uid, lst in vps_data.items():
            for vps in lst:
                h = vps.get('suspension_history', [])
                for event in sorted(h, key=lambda x: x['time'], reverse=True):
                    t = datetime.fromisoformat(event['time']).strftime('%Y-%m-%d %H:%M')
                    all_logs.append(f"**{t}** - VPS `{vps['container_name']}` (Owner: <@{uid}>) - {event['reason']} (by {event['by']})")
        if not all_logs:
            await ctx.send(embed=create_info_embed("No Suspensions", "No suspension events recorded."))
            return
        logs_text = "\n".join(all_logs)
        chunks = [logs_text[i:i+1024] for i in range(0, len(logs_text), 1024)]
        for idx, chunk in enumerate(chunks, 1):
            embed = create_embed(f"Suspension Logs (Part {idx})", f"Global suspension events (newest first)")
            add_field(embed, "Events", chunk, False)
            await ctx.send(embed=embed)

@bot.command(name='apply-permissions')
@is_admin()
async def apply_permissions(ctx, container_name: str):
    node_id = find_node_id_for_container(container_name)
    await ctx.send(embed=create_info_embed("Applying Permissions", f"Applying advanced permissions to `{container_name}`..."))
    try:
        status = await get_container_status(container_name, node_id)
        was_running = status == 'running'
        if was_running:
            await execute_incus(container_name, f"stop {container_name}", node_id=node_id)
        await apply_incus_config(container_name, node_id)
        await execute_incus(container_name, f"start {container_name}", node_id=node_id)
        await apply_internal_permissions(container_name, node_id)
        await recreate_port_forwards(container_name)
        for user_id, vps_list in vps_data.items():
            for vps in vps_list:
                if vps['container_name'] == container_name:
                    vps['status'] = 'running'
                    vps['suspended'] = False
                    save_vps_data_immediate()
                    break
        await ctx.send(embed=create_success_embed("Permissions Applied", f"Advanced permissions applied to VPS `{container_name}`. Docker-ready with unprivileged ports!"))
    except Exception as e:
        await ctx.send(embed=create_error_embed("Apply Failed", f"Error: {str(e)}"))

@bot.command(name='resource-check')
@is_admin()
async def resource_check(ctx):
    suspended_count = 0
    embed = create_info_embed("Resource Check", "Checking all running VPS for high resource usage...")
    msg = await ctx.send(embed=embed)
    for user_id, vps_list in vps_data.items():
        for vps in vps_list:
            if vps.get('status') == 'running' and not vps.get('suspended', False) and not vps.get('whitelisted', False):
                container = vps['container_name']
                node_id = vps['node_id']
                stats = await get_container_stats(container, node_id)
                cpu = stats['cpu']
                ram = stats['ram']['pct']
                if cpu > CPU_THRESHOLD or ram > RAM_THRESHOLD:
                    reason = f"High resource usage: CPU {cpu:.1f}%, RAM {ram:.1f}% (threshold: {CPU_THRESHOLD}% CPU / {RAM_THRESHOLD}% RAM)"
                    logger.warning(f"Suspending {container}: {reason}")
                    try:
                        await execute_incus(container, f"stop {container}", node_id=node_id)
                        vps['status'] = 'stopped'
                        vps['suspended'] = True
                        if 'suspension_history' not in vps:
                            vps['suspension_history'] = []
                        vps['suspension_history'].append({
                            'time': datetime.now().isoformat(),
                            'reason': reason,
                            'by': 'Manual Resource Check'
                        })
                        save_vps_data_immediate()
                        try:
                            owner = await bot.fetch_user(int(user_id))
                            warn_embed = create_warning_embed("🚨 VPS Auto-Suspended", f"Your VPS `{container}` has been suspended due to high resource usage.\n\n**Reason:** {reason}\n\nContact admin to unsuspend and address the issue.")
                            await owner.send(embed=warn_embed)
                        except Exception as dm_e:
                            logger.error(f"Failed to DM owner {user_id}: {dm_e}")
                        suspended_count += 1
                    except Exception as e:
                        logger.error(f"Failed to suspend {container}: {e}")
    final_embed = create_info_embed("Resource Check Complete", f"Checked all VPS. Suspended {suspended_count} high-usage VPS.")
    await msg.edit(embed=final_embed)

@bot.command(name='whitelist-vps')
@is_admin()
async def whitelist_vps(ctx, container_name: str, action: str):
    if action.lower() not in ['add', 'remove']:
        await ctx.send(embed=create_error_embed("Invalid Action", f"Use: `{PREFIX}whitelist-vps <container> <add|remove>`"))
        return
    found = False
    for user_id, vps_list in vps_data.items():
        for vps in vps_list:
            if vps['container_name'] == container_name:
                if action.lower() == 'add':
                    vps['whitelisted'] = True
                    msg = "added to whitelist (exempt from auto-suspension)"
                else:
                    vps['whitelisted'] = False
                    msg = "removed from whitelist"
                save_vps_data_immediate()
                await ctx.send(embed=create_success_embed("Whitelist Updated", f"VPS `{container_name}` {msg}."))
                found = True
                break
        if found:
            break
    if not found:
        await ctx.send(embed=create_error_embed("Not Found", f"VPS `{container_name}` not found."))

@bot.command(name='backup-db')
@is_admin()
async def backup_db(ctx):
    try:
        backup_database()
        backup_files = sorted(DB_BACKUP_DIR.glob("vps_backup_*.db"))
        latest = backup_files[-1].name if backup_files else "backup"
        await ctx.send(
            embed=create_success_embed(
                "DB Backup Created",
                f"Consistent SQLite backup created: `{latest}`"
            )
        )
    except Exception as e:
        await ctx.send(embed=create_error_embed("Backup Failed", f"Error: {str(e)}"))

@bot.command(name='repair-ports')
@is_admin()
async def repair_ports(ctx, container_name: str):
    await ctx.send(embed=create_info_embed("Repairing Ports", f"Re-adding port forward devices for `{container_name}`..."))
    try:
        readded = await recreate_port_forwards(container_name)
        await ctx.send(embed=create_success_embed("Ports Repaired", f"Re-added {readded} port forwards for `{container_name}`."))
    except Exception as e:
        await ctx.send(embed=create_error_embed("Repair Failed", f"Error: {str(e)}"))

@bot.command(name='set-expiration')
@is_admin()
async def set_expiration(ctx, container_name: str, days: int):
    """Set VPS expiration date (admin only)"""
    if days <= 0:
        await ctx.send(embed=create_error_embed("Invalid Days", "Days must be a positive number."))
        return
    
    found_vps = None
    user_id = None
    vps_index = None
    
    for uid, vps_list in vps_data.items():
        for i, vps in enumerate(vps_list):
            if vps['container_name'] == container_name:
                found_vps = vps
                user_id = uid
                vps_index = i
                break
        if found_vps:
            break
    
    if not found_vps:
        await ctx.send(embed=create_error_embed("VPS Not Found", f"No VPS found with container name: `{container_name}`"))
        return
    
    # Calculate expiration date
    expiration_date = (datetime.now() + timedelta(days=days)).isoformat()
    found_vps['expiration_date'] = expiration_date
    vps_data[user_id][vps_index] = found_vps
    save_vps_data_immediate()
    
    # Get owner info
    try:
        owner = await bot.fetch_user(int(user_id))
        owner_mention = owner.mention
    except:
        owner_mention = f"User {user_id}"
    
    embed = create_success_embed("Expiration Date Set", 
        f"VPS `{container_name}` expiration date set for {days} days from now")
    add_field(embed, "Owner", owner_mention, True)
    add_field(embed, "Expires On", datetime.fromisoformat(expiration_date).strftime('%Y-%m-%d %H:%M:%S'), True)
    add_field(embed, "Days Remaining", str(days), True)
    
    await ctx.send(embed=embed)
    
    # Notify owner
    try:
        owner = await bot.fetch_user(int(user_id))
        dm_embed = create_info_embed("⏰ VPS Expiration Date Set",
            f"Your VPS `{container_name}` will expire in {days} days.\n\n"
            f"**Expires:** {datetime.fromisoformat(expiration_date).strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            f"Contact admin to renew your VPS before it expires.")
        await owner.send(embed=dm_embed)
    except:
        pass

@bot.command(name='renew-vps')
@is_admin()
async def renew_vps(ctx, container_name: str, additional_days: int = None):
    """Renew VPS expiration date (admin only)"""
    if additional_days is None:
        additional_days = DEFAULT_VPS_EXPIRATION_DAYS
    
    if additional_days <= 0:
        await ctx.send(embed=create_error_embed("Invalid Days", "Days must be a positive number."))
        return
    
    found_vps = None
    user_id = None
    vps_index = None
    
    for uid, vps_list in vps_data.items():
        for i, vps in enumerate(vps_list):
            if vps['container_name'] == container_name:
                found_vps = vps
                user_id = uid
                vps_index = i
                break
        if found_vps:
            break
    
    if not found_vps:
        await ctx.send(embed=create_error_embed("VPS Not Found", f"No VPS found with container name: `{container_name}`"))
        return
    
    # Get current expiration or use today
    if found_vps.get('expiration_date'):
        current_expiration = datetime.fromisoformat(found_vps['expiration_date'])
    else:
        current_expiration = datetime.now()
    
    # Calculate new expiration date
    new_expiration_date = (current_expiration + timedelta(days=additional_days)).isoformat()
    found_vps['expiration_date'] = new_expiration_date
    
    # Unsuspend if it was suspended due to expiration
    if found_vps.get('suspended', False):
        found_vps['suspended'] = False
    
    vps_data[user_id][vps_index] = found_vps
    save_vps_data_immediate()
    
    # Get owner info
    try:
        owner = await bot.fetch_user(int(user_id))
        owner_mention = owner.mention
    except:
        owner_mention = f"User {user_id}"
    
    embed = create_success_embed("VPS Renewed", 
        f"VPS `{container_name}` has been renewed")
    add_field(embed, "Owner", owner_mention, True)
    add_field(embed, "Added Days", str(additional_days), True)
    add_field(embed, "Previous Expiration", current_expiration.strftime('%Y-%m-%d %H:%M:%S'), True)
    add_field(embed, "New Expiration", datetime.fromisoformat(new_expiration_date).strftime('%Y-%m-%d %H:%M:%S'), True)
    
    await ctx.send(embed=embed)
    
    # Notify owner
    try:
        owner = await bot.fetch_user(int(user_id))
        dm_embed = create_success_embed("✅ VPS Renewed",
            f"Your VPS `{container_name}` has been renewed!\n\n"
            f"**New Expiration:** {datetime.fromisoformat(new_expiration_date).strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            f"Thank you for using {BOT_NAME}!")
        await owner.send(embed=dm_embed)
    except:
        pass

@bot.command(name='vps-expiration')
@is_admin()
async def check_expiration(ctx, container_name: str = None):
    """Check VPS expiration status (admin only)"""
    if container_name:
        # Check specific VPS
        found_vps = None
        user_id = None
        
        for uid, vps_list in vps_data.items():
            for vps in vps_list:
                if vps['container_name'] == container_name:
                    found_vps = vps
                    user_id = uid
                    break
            if found_vps:
                break
        
        if not found_vps:
            await ctx.send(embed=create_error_embed("VPS Not Found", f"No VPS found with container name: `{container_name}`"))
            return
        
        # Get owner info
        try:
            owner = await bot.fetch_user(int(user_id))
            owner_mention = owner.mention
        except:
            owner_mention = f"User {user_id}"
        
        embed = create_info_embed("VPS Expiration Status", f"Details for `{container_name}`")
        add_field(embed, "Owner", owner_mention, True)
        add_field(embed, "Container", f"`{container_name}`", True)
        
        if found_vps.get('expiration_date'):
            expiration_dt = datetime.fromisoformat(found_vps['expiration_date'])
            days_remaining = (expiration_dt - datetime.now()).days
            
            if days_remaining < 0:
                status = "🔴 EXPIRED"
                color = 0xff3366
            elif days_remaining <= EXPIRATION_WARNING_DAYS:
                status = "🟡 EXPIRING SOON"
                color = 0xffaa00
            else:
                status = "🟢 ACTIVE"
                color = 0x00ff88
            
            embed.color = color
            add_field(embed, "Status", status, True)
            add_field(embed, "Expiration Date", expiration_dt.strftime('%Y-%m-%d %H:%M:%S'), True)
            add_field(embed, "Days Remaining", str(max(0, days_remaining)), True)
        else:
            add_field(embed, "Status", "🔵 NO EXPIRATION SET", False)
        
        await ctx.send(embed=embed)
    else:
        # List all VPS with expiration status
        embed = create_info_embed("📋 All VPS Expiration Status", "Global expiration overview")
        
        expiring_soon = []
        expired = []
        active = []
        no_expiration = []
        
        for user_id, vps_list in vps_data.items():
            try:
                owner = await bot.fetch_user(int(user_id))
                owner_name = owner.name
            except:
                owner_name = f"Unknown ({user_id})"
            
            for vps in vps_list:
                if vps.get('expiration_date'):
                    expiration_dt = datetime.fromisoformat(vps['expiration_date'])
                    days_remaining = (expiration_dt - datetime.now()).days
                    
                    status_line = f"**{owner_name}** - `{vps['container_name']}`\n" \
                                 f"Expires: {expiration_dt.strftime('%Y-%m-%d')} ({days_remaining} days)"
                    
                    if days_remaining < 0:
                        expired.append(status_line)
                    elif days_remaining <= EXPIRATION_WARNING_DAYS:
                        expiring_soon.append(status_line)
                    else:
                        active.append(status_line)
                else:
                    no_expiration.append(f"**{owner_name}** - `{vps['container_name']}`")
        
        if expiring_soon:
            add_field(embed, "🟡 Expiring Soon", "\n\n".join(expiring_soon), False)
        if expired:
            add_field(embed, "🔴 Expired", "\n\n".join(expired), False)
        if active:
            add_field(embed, "🟢 Active", "\n\n".join(active[:10]), False)
            if len(active) > 10:
                add_field(embed, "Note", f"Showing 10 of {len(active)} active VPS", False)
        if no_expiration:
            add_field(embed, "🔵 No Expiration Set", "\n".join(no_expiration[:5]), False)
            if len(no_expiration) > 5:
                add_field(embed, "Note", f"Total {len(no_expiration)} VPS without expiration date", False)
        
        await ctx.send(embed=embed)

@bot.command(name='about')
async def about(ctx):
    total_users = len(vps_data)
    total_vps = sum(len(vps_list) for vps_list in vps_data.values())
    latency = round(bot.latency * 1000)
    main_admin = await bot.fetch_user(MAIN_ADMIN_ID)
    embed = create_info_embed(f"About {BOT_NAME}", f"Bot information and statistics")
    add_field(embed, "Bot Name", BOT_NAME, True)
    add_field(embed, "Main Owner", main_admin.mention, True)
    add_field(embed, "Developer", BOT_DEVELOPER, True)
    add_field(embed, "Ping", f"{latency}ms", True)
    add_field(embed, "Version", BOT_VERSION, True)
    add_field(embed, "Total VPS", str(total_vps), True)
    add_field(embed, "Total Users", str(total_users), True)
    await ctx.send(embed=embed)


@bot.command(name='quickhelp')
async def quick_help(ctx):
    """Show quick reference for common tasks"""
    user_id = str(ctx.author.id)
    is_admin_user = user_id == str(MAIN_ADMIN_ID) or user_id in admin_data.get("admins", [])
    
    embed = create_info_embed("🚀 Quick Help Reference", 
        f"Quick reference for common tasks. Use `{PREFIX}help` for complete command list.")
    
    # Common user tasks
    add_field(embed, "👤 For Users", 
        f"• `{PREFIX}myvps` - List your VPS\n"
        f"• `{{PREFIX}}start`, `{{PREFIX}}stop`, `{{PREFIX}}status` - VPS controls\n"
        f"• `{PREFIX}ports` - Manage port forwarding\n"
        f"• `{PREFIX}share-user @user 1` - Share VPS #1\n"
        f"• `{PREFIX}about` - Bot information", False)
    
    # VPS management
    add_field(embed, "🖥️ VPS Control", 
        f"• Use `{{PREFIX}}start <vps>` to start VPS\n"
        f"• Use `{{PREFIX}}stop <vps>` to stop VPS\n"
        f"• Use `{{PREFIX}}sshx <vps>` for SSH access\n"
        f"• Use `{{PREFIX}}status <vps>` for VPS status\n"
        f"• Use `{{PREFIX}}backup <vps>` to create a VPS snapshot", False)
    
    # Troubleshooting
    add_field(embed, "🔧 Common Issues", 
        f"• Ports not working? Use `{PREFIX}repair-ports <container>` (admin)\n"
        "• VPS suspended? Contact admin to unsuspend\n"
        "• Need more resources? Contact admin for upgrade\n"
        "• SSH not working? Try reinstall with different OS", False)
    
    if is_admin_user:
        add_field(embed, "🛡️ Admin Quick Actions", 
            f"• `{PREFIX}create 2 2 20 @user` - Create 2GB/2CPU/20GB VPS\n"
            f"• `{PREFIX}userinfo @user` - Check user details\n"
            f"• `{PREFIX}node list` - List all nodes\n"
            f"• `{PREFIX}serverstats` - System overview\n"
            f"• `{PREFIX}suspend-vps <container> <reason>` - Suspend VPS", False)
    
    embed.set_footer(text=f"Made by Froggy_live • Use {PREFIX}help for complete command list")
    await ctx.send(embed=embed)

@bot.command(name='help-search')
async def help_search(ctx, *, search_term: str = None):
    """Search for commands"""
    if not search_term:
        await show_help(ctx)
        return
    
    search_term = search_term.lower()
    user_id = str(ctx.author.id)
    is_admin_user = user_id == str(MAIN_ADMIN_ID) or user_id in admin_data.get("admins", [])
    is_main_admin_user = user_id == str(MAIN_ADMIN_ID)
    
    # Build complete command list based on permissions
    all_commands = []
    
    # User commands (always available)
    user_categories = ["user", "vps", "ports", "system", "bot"]
    for cat in user_categories:
        all_commands.extend(LegacyHelpView(ctx).command_categories[cat]["commands"])
    
    # Admin commands
    if is_admin_user:
        all_commands.extend(LegacyHelpView(ctx).command_categories["admin"]["commands"])
        all_commands.extend(LegacyHelpView(ctx).command_categories["nodes"]["commands"])
    
    # Main admin commands
    if is_main_admin_user:
        all_commands.extend(LegacyHelpView(ctx).command_categories["main_admin"]["commands"])
    
    # Search through commands
    matches = []
    for cmd, desc in all_commands:
        if (search_term in cmd.lower() or search_term in desc.lower()):
            matches.append((cmd, desc))
    
    if not matches:
        embed = create_info_embed("🔍 No Results Found",
            f"No commands found matching '{search_term}'. Try a different search term.")
        await ctx.send(embed=embed)
        return
    
    # Show results
    embed = create_info_embed(f"🔍 Search Results for '{search_term}'",
        f"Found {len(matches)} command(s) matching your search.")
    
    # Group matches by category
    results_text = "\n".join([f"**{cmd}** - {desc}" for cmd, desc in matches[:15]])
    add_field(embed, "Matching Commands", results_text, False)
    
    if len(matches) > 15:
        add_field(embed, "Note", f"Showing 15 of {len(matches)} matches. Try a more specific search.", False)
    
    embed.set_footer(text=f"Made by Froggy_live • Use {PREFIX}help for complete list")
    await ctx.send(embed=embed)    

@bot.command(name='node')
@is_admin()
async def node_cmd(ctx, sub: str, *args):
    if sub == 'create':
        await ctx.send("Enter node name:")
        def check(m):
            return m.author == ctx.author and m.channel == ctx.channel
        name = (await bot.wait_for('message', check=check)).content.strip()
        await ctx.send("Enter location:")
        location = (await bot.wait_for('message', check=check)).content.strip()
        await ctx.send("Enter total VPS capacity:")
        total_vps_str = (await bot.wait_for('message', check=check)).content.strip()
        try:
            total_vps = int(total_vps_str)
        except ValueError:
            await ctx.send(embed=create_error_embed("Invalid Input", "Total VPS must be an integer."))
            return
        await ctx.send("Enter tags (comma separated):")
        tags_str = (await bot.wait_for('message', check=check)).content.strip()
        tags = [t.strip() for t in tags_str.split(',') if t.strip()]
        tags_json = json.dumps(tags)
        await ctx.send("Enter node URL (e.g., http://ip:port or https://ip:port) or leave blank for local:")
        url_str = (await bot.wait_for('message', check=check)).content.strip()
        
        # Normalize URL if provided
        if url_str:
            if not url_str.startswith('http://') and not url_str.startswith('https://'):
                url_str = f'http://{url_str}'
            url = url_str
        else:
            url = None
        
        is_local = 1 if not url else 0
        api_key = None if is_local else ''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=32))
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute('INSERT INTO nodes (name, location, total_vps, tags, api_key, url, is_local) VALUES (?, ?, ?, ?, ?, ?, ?)',
                        (name, location, total_vps, tags_json, api_key, url, is_local))
            conn.commit()
            node_id = cur.lastrowid
            embed = create_success_embed("Node Created", f"ID: {node_id}\nName: {name}\nLocation: {location}\nCapacity: {total_vps}\nTags: {', '.join(tags)}")
            if not is_local:
                add_field(embed, "API Key", api_key, False)
                add_field(embed, "URL", url, False)
                add_field(embed, "Setup", f"Run `python node-agent.py --api_key={api_key} --port=PORT` on the node server.")
            await ctx.send(embed=embed)
        except sqlite3.IntegrityError:
            await ctx.send(embed=create_error_embed("Error", "Node name already exists."))
        conn.close()
    elif sub == 'list':
        nodes = get_nodes()
        embed = create_info_embed("Nodes List", "")
        for n in nodes:
            status = "Local" if n['is_local'] else "Down"
            if not n['is_local']:
                try:
                    response = requests.get(f"{n['url']}/api/ping", params={'api_key': n['api_key']}, timeout=5)
                    status = "Up" if response.status_code == 200 else "Down"
                except:
                    pass
            field = f"ID: {n['id']}\nName: {n['name']}\nLocation: {n['location']}\nCapacity: {n['total_vps']}\nTags: {', '.join(n['tags'])}\nStatus: {status}"
            if not n['is_local']:
                field += f"\nURL: {n['url']}"
            add_field(embed, f"Node {n['id']}", field, False)
        await ctx.send(embed=embed)
    elif sub == 'edit':
        if not args:
            await ctx.send(embed=create_error_embed("Usage", f"{PREFIX}node edit <id>"))
            return
        try:
            node_id = int(args[0])
        except ValueError:
            await ctx.send(embed=create_error_embed("Invalid ID", "Node ID must be an integer."))
            return
        node = get_node(node_id)
        if not node:
            await ctx.send(embed=create_error_embed("Not Found", "Node not found."))
            return
        await ctx.send(f"Editing node {node['name']}. Enter new name ( . to skip):")
        def check(m):
            return m.author == ctx.author and m.channel == ctx.channel
        new_name = (await bot.wait_for('message', check=check)).content.strip()
        if new_name != '.':
            node['name'] = new_name
        await ctx.send("New location ( . to skip):")
        new_loc = (await bot.wait_for('message', check=check)).content.strip()
        if new_loc != '.':
            node['location'] = new_loc
        await ctx.send("New total VPS capacity ( . to skip):")
        new_total = (await bot.wait_for('message', check=check)).content.strip()
        if new_total != '.':
            node['total_vps'] = int(new_total)
        await ctx.send("New tags (comma separated, . to skip):")
        new_tags = (await bot.wait_for('message', check=check)).content.strip()
        if new_tags != '.':
            node['tags'] = [t.strip() for t in new_tags.split(',') if t.strip()]
        
        # NEW: Add conversion option between Local and Dynamic
        if node['is_local']:
            await ctx.send("Convert Local Node to Dynamic URL-based Node? (y/n):")
            convert = (await bot.wait_for('message', check=check)).content.strip().lower()
            if convert == 'y':
                await ctx.send("Enter node URL (e.g., http://ip:port or https://ip:port):")
                url_str = (await bot.wait_for('message', check=check)).content.strip()
                if not url_str:
                    await ctx.send(embed=create_error_embed("Error", "URL cannot be empty for dynamic node."))
                    return
                
                # Normalize URL - add http:// if not present
                if not url_str.startswith('http://') and not url_str.startswith('https://'):
                    url_str = f'http://{url_str}'
                
                node['url'] = url_str
                node['is_local'] = 0
                node['api_key'] = ''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=32))
                await ctx.send(f"✅ Node converted to Dynamic!\n\n**URL:** `{url_str}`\n**Generated API Key:** `{node['api_key']}`\n\n**Setup Command:**\n```\npython node-agent.py --api_key={node['api_key']} --port=PORT\n```")
        else:
            await ctx.send("Convert Dynamic Node to Local? (y/n):")
            convert = (await bot.wait_for('message', check=check)).content.strip().lower()
            if convert == 'y':
                node['url'] = None
                node['api_key'] = None
                node['is_local'] = 1
                await ctx.send("✅ Node converted to Local!")
            else:
                await ctx.send("New URL ( . to skip):")
                new_url = (await bot.wait_for('message', check=check)).content.strip()
                if new_url != '.':
                    # Normalize URL - add http:// if not present
                    if not new_url.startswith('http://') and not new_url.startswith('https://'):
                        new_url = f'http://{new_url}'
                    node['url'] = new_url
                await ctx.send("Regenerate API key? (y/n):")
                regen = (await bot.wait_for('message', check=check)).content.strip().lower()
                if regen == 'y':
                    node['api_key'] = ''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=32))
        
        conn = get_db()
        cur = conn.cursor()
        cur.execute('UPDATE nodes SET name=?, location=?, total_vps=?, tags=?, api_key=?, url=?, is_local=? WHERE id=?',
                    (node['name'], node['location'], node['total_vps'], json.dumps(node['tags']), node.get('api_key'), node.get('url'), node['is_local'], node_id))
        conn.commit()
        conn.close()
        embed = create_success_embed("Node Updated", f"ID: {node_id}\nName: {node['name']}\nLocation: {node['location']}\nCapacity: {node['total_vps']}\nTags: {', '.join(node['tags'])}\nType: {'Local' if node['is_local'] else 'Dynamic'}")
        if not node['is_local']:
            add_field(embed, "API Key", node['api_key'], False)
            add_field(embed, "URL", node['url'], False)
        await ctx.send(embed=embed)
    
    # NEW: Add delete subcommand
    elif sub == 'delete':
        if not args:
            await ctx.send(embed=create_error_embed("Usage", f"{PREFIX}node delete <id> [force]"))
            return
        
        try:
            node_id = int(args[0])
        except ValueError:
            await ctx.send(embed=create_error_embed("Invalid ID", "Node ID must be an integer."))
            return
        
        force = False
        if len(args) > 1 and args[1].lower() == 'force':
            force = True
        elif len(args) > 1:
            await ctx.send(embed=create_error_embed("Invalid Argument", "Optional argument must be 'force'."))
            return
        
        node = get_node(node_id)
        if not node:
            await ctx.send(embed=create_error_embed("Not Found", "Node not found."))
            return
        
        # Check if this is the local node
        if node['is_local']:
            await ctx.send(embed=create_error_embed("Cannot Delete", "Cannot delete the local node."))
            return
        
        # Check if node has any VPS assigned
        vps_count = get_current_vps_count(node_id)
        if not force and vps_count > 0:
            await ctx.send(embed=create_error_embed("Cannot Delete", 
                f"Node has {vps_count} VPS assigned. Migrate or delete them first, or use 'force' to delete all VPS and the node."))
            return
        
        # Prepare warning message
        warning_msg = f"Are you sure you want to delete node **{node['name']}** (ID: {node_id})?\n\n"
        warning_msg += f"**Location:** {node['location']}\n"
        warning_msg += f"**Tags:** {', '.join(node['tags'])}\n\n"
        if force and vps_count > 0:
            warning_msg += f"**WARNING: Force mode will delete all {vps_count} VPS on this node first!**\n\n"
        warning_msg += "This action cannot be undone!"
        
        embed = create_warning_embed("⚠️ Delete Node", warning_msg)
        
        class ConfirmDelete(discord.ui.View):
            def __init__(self, node_id, node_name, force, vps_count):
                super().__init__(timeout=60)
                self.node_id = node_id
                self.node_name = node_name
                self.force = force
                self.vps_count = vps_count
            
            @discord.ui.button(label="Delete Node", style=discord.ButtonStyle.danger)
            async def confirm(self, inter: discord.Interaction, item: discord.ui.Button):
                if str(inter.user.id) != str(ctx.author.id):
                    await inter.response.send_message(
                        embed=create_error_embed("Access Denied", "Only the command author can confirm."),
                        ephemeral=True
                    )
                    return
                
                await inter.response.defer()
                
                conn = get_db()
                cur = conn.cursor()
                
                if self.force and self.vps_count > 0:
                    # Force delete all VPS on this node
                    cur.execute('DELETE FROM vps WHERE node_id = ?', (self.node_id,))
                
                # Delete the node from database
                cur.execute('DELETE FROM nodes WHERE id = ?', (self.node_id,))
                
                conn.commit()
                conn.close()
                
                msg = f"Node **{self.node_name}** (ID: {self.node_id}) has been deleted."
                if self.force and self.vps_count > 0:
                    msg += f" All {self.vps_count} VPS on the node were also deleted."
                
                success_embed = create_success_embed("Node Deleted", msg)
                await inter.followup.send(embed=success_embed)
                self.stop()
            
            @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
            async def cancel(self, inter: discord.Interaction, item: discord.ui.Button):
                if str(inter.user.id) != str(ctx.author.id):
                    await inter.response.send_message(
                        embed=create_error_embed("Access Denied", "Only the command author can cancel."),
                        ephemeral=True
                    )
                    return
                
                await inter.response.edit_message(
                    embed=create_info_embed("Deletion Cancelled", "Node deletion was cancelled."),
                    view=None
                )
                self.stop()
        
        await ctx.send(embed=embed, view=ConfirmDelete(node_id, node['name'], force, vps_count))
    
    elif sub == 'status':
        # New: Check node status
        if not args:
            await ctx.send(embed=create_error_embed("Usage", f"{PREFIX}node status <id>"))
            return
        
        try:
            node_id = int(args[0])
        except ValueError:
            await ctx.send(embed=create_error_embed("Invalid ID", "Node ID must be an integer."))
            return
        
        node = get_node(node_id)
        if not node:
            await ctx.send(embed=create_error_embed("Not Found", "Node not found."))
            return
        
        embed = create_info_embed(f"Node Status - {node['name']}")
        
        if node['is_local']:
            status = "🟢 Local Node"
            cpu_usage = get_host_cpu_usage()
            ram_usage = get_host_ram_usage()
            add_field(embed, "Status", status, True)
            add_field(embed, "CPU Usage", f"{cpu_usage:.1f}%", True)
            add_field(embed, "RAM Usage", f"{ram_usage:.1f}%", True)
        else:
            try:
                response = requests.get(f"{node['url']}/api/ping", params={'api_key': node['api_key']}, timeout=5)
                if response.status_code == 200:
                    status = "🟢 Online"
                    try:
                        stats_response = requests.get(f"{node['url']}/api/get_host_stats", 
                                                    params={'api_key': node['api_key']}, 
                                                    timeout=5)
                        if stats_response.status_code == 200:
                            stats = stats_response.json()
                            cpu_usage = stats.get('cpu', 0.0)
                            ram_usage = stats.get('ram', 0.0)
                            add_field(embed, "CPU Usage", f"{cpu_usage:.1f}%", True)
                            add_field(embed, "RAM Usage", f"{ram_usage:.1f}%", True)
                    except:
                        cpu_usage = "Unknown"
                        ram_usage = "Unknown"
                else:
                    status = "🔴 Offline"
            except:
                status = "🔴 Offline"
            
            add_field(embed, "Status", status, True)
        
        vps_count = get_current_vps_count(node_id)
        capacity = node['total_vps']
        usage_percentage = (vps_count / capacity * 100) if capacity > 0 else 0
        
        add_field(embed, "VPS Capacity", f"{vps_count}/{capacity} ({usage_percentage:.1f}%)", True)
        add_field(embed, "Location", node['location'], True)
        add_field(embed, "Tags", ", ".join(node['tags']), True)
        
        if not node['is_local']:
            add_field(embed, "URL", node['url'], False)
        
        await ctx.send(embed=embed)
    
    elif sub == 'regen-key':
        # NEW: Regenerate API key for dynamic node
        if not args:
            await ctx.send(embed=create_error_embed("Usage", f"{PREFIX}node regen-key <id>"))
            return
        
        try:
            node_id = int(args[0])
        except ValueError:
            await ctx.send(embed=create_error_embed("Invalid ID", "Node ID must be an integer."))
            return
        
        node = get_node(node_id)
        if not node:
            await ctx.send(embed=create_error_embed("Not Found", "Node not found."))
            return
        
        # Check if node is local
        if node['is_local']:
            await ctx.send(embed=create_error_embed("Error", "Cannot regenerate API key for Local nodes. Only Dynamic nodes have API keys."))
            return
        
        # Confirm regeneration
        warning_embed = create_warning_embed("⚠️ Regenerate API Key", 
            f"You are about to regenerate the API key for node **{node['name']}**.\n\n"
            f"**Current API Key:** `{node['api_key']}`\n\n"
            f"**This action will:**\n"
            f"• Generate a new 32-character API key\n"
            f"• Invalidate the old API key\n"
            f"• Require updating the remote node agent\n\n"
            f"Are you sure you want to continue?")
        
        class ConfirmRegenKey(discord.ui.View):
            def __init__(self, node_id, node):
                super().__init__(timeout=60)
                self.node_id = node_id
                self.node = node
            
            @discord.ui.button(label="Regenerate Key", style=discord.ButtonStyle.danger)
            async def confirm(self, inter: discord.Interaction, item: discord.ui.Button):
                if str(inter.user.id) != str(ctx.author.id):
                    await inter.response.send_message(
                        embed=create_error_embed("Access Denied", "Only the command author can confirm."),
                        ephemeral=True
                    )
                    return
                
                await inter.response.defer()
                
                # Generate new API key
                new_api_key = ''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=32))
                
                # Update database
                conn = get_db()
                cur = conn.cursor()
                cur.execute('UPDATE nodes SET api_key=? WHERE id=?', (new_api_key, self.node_id))
                conn.commit()
                conn.close()
                
                # Create success embed with new key
                success_embed = create_success_embed("✅ API Key Regenerated", 
                    f"Node **{self.node['name']}** (ID: {self.node_id})")
                
                add_field(success_embed, "Old API Key", f"`{self.node['api_key']}`", False)
                add_field(success_embed, "New API Key", f"`{new_api_key}`", False)
                add_field(success_embed, "Node URL", self.node['url'], True)
                
                setup_command = f"python node-agent.py --api_key={new_api_key} --port=PORT"
                add_field(success_embed, "Update Remote Agent", 
                    f"SSH to the remote server and restart with:\n```\n{setup_command}\n```", False)
                
                add_field(success_embed, "⚠️ Important", 
                    "The old API key is now invalid. Update your remote node agent immediately.", False)
                
                await inter.followup.send(embed=success_embed)
                self.stop()
            
            @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
            async def cancel(self, inter: discord.Interaction, item: discord.ui.Button):
                if str(inter.user.id) != str(ctx.author.id):
                    await inter.response.send_message(
                        embed=create_error_embed("Access Denied", "Only the command author can cancel."),
                        ephemeral=True
                    )
                    return
                
                await inter.response.edit_message(
                    embed=create_info_embed("Cancelled", "API key regeneration was cancelled."),
                    view=None
                )
                self.stop()
        
        await ctx.send(embed=warning_embed, view=ConfirmRegenKey(node_id, node))
    
    else:
        # Show help for node command
        embed = create_info_embed("Node Management", 
            f"Manage multi-node infrastructure for {BOT_NAME}")

class LegacyHelpView(discord.ui.View):
    def __init__(self, ctx):
        super().__init__(timeout=300)
        self.ctx = ctx
        self.current_category = "user"
        # Command categories
        self.command_categories = {
            "user": {
                "name": "👤 User Commands",
                "commands": [
                    (f"{PREFIX}ping", "Check bot latency"),
                    (f"{PREFIX}uptime", "Show host uptime"),
                    (f"{PREFIX}myvps", "List your VPS"),
                    (f"{PREFIX}start <vps>", "Start your VPS"),
                    (f"{PREFIX}share-user @user <vps_number>", "Share VPS access"),
                    (f"{PREFIX}share-ruser @user <vps_number>", "Revoke VPS access"),
                    (f"{PREFIX}manage-shared @owner <vps_number>", "Manage shared VPS"),
                    (f"{PREFIX}ticket", "Open a support ticket"),
                    (f"{PREFIX}oslist", "Show all available operating systems"),
                    (f"{PREFIX}ticket-panel", "Post the ticket button panel (Admin only)")
                ]
            },
            "vps": {
                "name": "🖥️ VPS Management",
                "commands": [
                    (f"{PREFIX}myvps", "List your VPS"),
                    (f"{PREFIX}vpsinfo [vps-id]", "Get VPS information by ID"),
                    (f"{PREFIX}vps-stats <vps-id>", "Get VPS resource stats"),
                    (f"{PREFIX}vps-uptime <vps-id>", "Get VPS uptime"),
                    (f"{PREFIX}vps-processes <vps-id>", "List running processes in VPS"),
                    (f"{PREFIX}vps-logs <vps-id> [lines]", "View VPS logs"),
                    (f"{PREFIX}restart-vps <vps-id>", "Restart VPS"),
                    (f"{PREFIX}clone-vps <vps-id> [new_name]", "Clone VPS by ID"),
                    (f"{PREFIX}vps-password <vps-id>", "Get/reset VPS root password"),
                    (f"{PREFIX}vps-network <vps-id>", "Show VPS network configuration"),
                    (f"{PREFIX}status <vps-id>", "Get VPS status (running/stopped)")
                ]
            },
            "ports": {
                "name": "🔌 Port Forwarding",
                "commands": [
                    (f"{PREFIX}ports [add <vps_num> <port> | list | remove <id>]", "Manage port forwards (TCP/UDP)"),
                    (f"{PREFIX}ports-add-user <amount> @user", "Allocate port slots to user (Admin only)"),
                    (f"{PREFIX}ports-remove-user <amount> @user", "Deallocate port slots from user (Admin only)"),
                    (f"{PREFIX}ports-revoke <id>", "Revoke specific port forward (Admin only)")
                ]
            },
            "system": {
                "name": "⚙️ System Commands",
                "commands": [
                    (f"{PREFIX}serverstats", "Server statistics"),
                    (f"{PREFIX}resource-check", "Check and suspend high-usage VPS (Admin only)"),
                    (f"{PREFIX}cpu-monitor <status|enable|disable>", "Resource monitor control (logging only)"),
                    (f"{PREFIX}thresholds", "View resource thresholds"),
                    (f"{PREFIX}set-threshold <cpu> <ram>", "Set resource thresholds (Admin only)"),
                    (f"{PREFIX}set-status <type> <name>", "Set bot status (Admin only)")
                ]
            },
            "nodes": {
                "name": "🌐 Node Management",
                "commands": [
                    (f"{PREFIX}node create", "Create a new node (Admin only)"),
                    (f"{PREFIX}node list", "List all nodes (Admin only)"),
                    (f"{PREFIX}node status <id>", "Check node status (Admin only)"),
                    (f"{PREFIX}node edit <id>", "Edit node details or convert Local↔Dynamic (Admin only)"),
                    (f"{PREFIX}node regen-key <id>", "Regenerate API key for Dynamic node (Admin only)"),
                    (f"{PREFIX}node delete <id>", "Delete a node (Admin only)"),
                    (f"{PREFIX}node migrate <from> <to>", "Migrate VPS between nodes (Admin only)"),
                    (f"{PREFIX}incus-list [node_id]", "List Incus instances on node (Admin only)")
                ],
                "admin_only": True
            },
            "bot": {
                "name": "🤖 Bot Control",
                "commands": [
                    (f"{PREFIX}ping", "Check bot latency"),
                    (f"{PREFIX}uptime", "Show host uptime"),
                    (f"{PREFIX}help", "Show this help menu"),
                    (f"{PREFIX}set-status <type> <name>", "Set bot status (Admin only)")
                ]
            },
            "admin": {
                "name": "🛡️ Admin Commands",
                "commands": [
                    (f"{PREFIX}incus-list", "List all Incus instances"),
                    (f"{PREFIX}create <ram_gb> <cpu_cores> <disk_gb> @user [expiry_days]", "Create VPS with OS selection (optional expiry in days)"),
                    (f"{PREFIX}delete-vps @user <vps-id> [reason]", "Delete user's VPS by ID"),
                    (f"{PREFIX}add-resources <vps-id> [ram] [cpu] [disk]", "Add resources to VPS"),
                    (f"{PREFIX}resize-vps <vps-id> [ram] [cpu] [disk]", "Resize VPS resources"),
                    (f"{PREFIX}suspend-vps <vps-id> [reason]", "Suspend VPS by ID"),
                    (f"{PREFIX}unsuspend-vps <vps-id>", "Unsuspend VPS by ID"),
                    (f"{PREFIX}suspension-logs [vps-id]", "View suspension logs"),
                    (f"{PREFIX}whitelist-vps <vps-id> <add|remove>", "Whitelist VPS from auto-suspend"),
                    (f"{PREFIX}userinfo @user", "User information"),
                    (f"{PREFIX}list-all", "List all VPS"),
                    (f"{PREFIX}exec <vps-id> <command>", "Execute command in VPS"),
                    (f"{PREFIX}stop-vps-all", "Stop all VPS on system"),
                    (f"{PREFIX}migrate-vps <vps-id> <pool>", "Migrate VPS to different storage pool"),
                    (f"{PREFIX}vps-network <vps-id> <action> [value]", "Network management and configuration"),
                    (f"{PREFIX}apply-permissions <vps-id>", "Apply Docker-ready permissions to VPS"),
                    (f"{PREFIX}vps-password <vps-id>", "Get/reset VPS password by ID"),
                    (f"{PREFIX}node-check <node_id>", "Check node health and status"),
                    (f"{PREFIX}status <vps-id>", "Get VPS status"),
                    (f"{PREFIX}status-summary", "Get summary of all VPS status"),
                    (f"{PREFIX}repair-ports", "Repair port forwarding configuration"),
                    (f"{PREFIX}resource-check", "Check and suspend high-usage VPS")
                ],
                "admin_only": True
            },
            "expiration": {
                "name": "⏰ VPS Expiration",
                "commands": [
                    (f"{PREFIX}set-expiration <vps-id> <days>", "Set VPS expiration date (Admin only)"),
                    (f"{PREFIX}renew-vps <vps-id> [days]", "Renew VPS expiration (Admin only)"),
                    (f"{PREFIX}vps-expiration [vps-id]", "Check VPS expiration status (Admin only)")
                ],
                "admin_only": True
            },
            "maintenance": {
                "name": "🔧 Maintenance & Monitoring",
                "commands": [
                    (f"{PREFIX}cpu-monitor <status|enable|disable>", "Resource monitor control (logging only)"),
                    (f"{PREFIX}backup-db", "Backup VPS database (Admin only)"),
                    (f"{PREFIX}repair-ports", "Repair port forwarding configuration (Admin only)"),
                    (f"{PREFIX}node-check <node_id>", "Check node health and status (Admin only)"),
                    (f"{PREFIX}resource-check", "Check and suspend high-usage VPS (Admin only)")
                ],
                "admin_only": True
            },
            "main_admin": {
                "name": "👑 Main Admin Commands",
                "commands": [
                    (f"{PREFIX}admin-add @user", "Add admin"),
                    (f"{PREFIX}admin-remove @user", "Remove admin"),
                    (f"{PREFIX}admin-list", "List admins")
                ],
                "admin_only": True,
                "main_admin_only": True
            }
        }
        self.update_select()
        self.update_embed()
        self.add_item(self.select)

    def update_select(self):
        """Update the category selection dropdown based on user permissions"""
        self.select = discord.ui.Select(placeholder="Select Category", options=[])
        user_id = str(self.ctx.author.id)
        is_admin_user = user_id == str(MAIN_ADMIN_ID) or user_id in admin_data.get("admins", [])
        is_main_admin_user = user_id == str(MAIN_ADMIN_ID)
       
        # Add all categories that user has access to
        options = []
        # Always show basic categories
        basic_categories = ["user", "vps", "ports", "system", "bot"]
        for category in basic_categories:
            options.append(discord.SelectOption(
                label=self.command_categories[category]["name"],
                value=category,
                emoji=self.get_category_emoji(category)
            ))
       
        # Add nodes category if admin
        if is_admin_user:
            options.append(discord.SelectOption(
                label=self.command_categories["nodes"]["name"],
                value="nodes",
                emoji=self.get_category_emoji("nodes")
            ))
       
        # Add admin categories if user has permissions
        if is_admin_user:
            options.append(discord.SelectOption(
                label=self.command_categories["admin"]["name"],
                value="admin",
                emoji=self.get_category_emoji("admin")
            ))
            options.append(discord.SelectOption(
                label=self.command_categories["expiration"]["name"],
                value="expiration",
                emoji=self.get_category_emoji("expiration")
            ))
            options.append(discord.SelectOption(
                label=self.command_categories["maintenance"]["name"],
                value="maintenance",
                emoji=self.get_category_emoji("maintenance")
            ))
       
        if is_main_admin_user:
            options.append(discord.SelectOption(
                label=self.command_categories["main_admin"]["name"],
                value="main_admin",
                emoji=self.get_category_emoji("main_admin")
            ))
       
        self.select.options = options
        self.select.callback = self.select_callback
   
    async def select_callback(self, interaction: discord.Interaction):
        """Handle category selection"""
        if interaction.user != self.ctx.author:
            await interaction.response.send_message("This menu is not for you!", ephemeral=True)
            return
        
        self.current_category = interaction.data['values'][0]
        self.update_embed()
        await interaction.response.edit_message(embed=self.embed, view=self)

    def get_category_emoji(self, category):
        """Get emoji for each category"""
        emojis = {
            "user": "👤",
            "vps": "🖥️",
            "ports": "🔌",
            "system": "⚙️",
            "bot": "🤖",
            "nodes": "🌐",
            "admin": "🛡️",
            "expiration": "⏰",
            "maintenance": "🔧",
            "main_admin": "👑"
        }
        return emojis.get(category, "📁")
   
    def update_embed(self):
        """Update the embed based on current category and user permissions"""
        category_data = self.command_categories[self.current_category]
        # Create embed with category-specific styling
        colors = {
            "user": 0x3498db, # Blue
            "vps": 0x2ecc71, # Green
            "ports": 0xe74c3c, # Red
            "system": 0xf39c12, # Orange
            "bot": 0x9b59b6, # Purple
            "nodes": 0x1abc9c, # Teal
            "admin": 0xe67e22, # Carrot
            "expiration": 0xff6b6b, # Coral red for expiration
            "maintenance": 0x34495e, # Dark gray for maintenance
            "main_admin": 0xf1c40f # Yellow
        }
        color = colors.get(self.current_category, 0x1a1a1a)
       
        title = f"📚 {BOT_NAME} Command Help - {category_data['name']}"
        description = f"**{category_data['name']}**\nUse the dropdown below to switch categories."
       
        # Add helpful tips based on category
        tips = {
            "user": f"Tip: Use `{PREFIX}myvps` to see all your VPS and `{PREFIX}start`, `{PREFIX}stop`, and `{PREFIX}status` to control them.",
            "vps": f"Tip: Use `{PREFIX}start`, `{PREFIX}stop`, and `{PREFIX}status` to control your VPS from Discord.",
            "ports": "Tip: Port forwards work for both TCP and UDP protocols.",
            "system": "Tip: Set thresholds to monitor resource usage across nodes.",
            "nodes": f"Tip: Use `{PREFIX}node list` to see all available nodes and their status.",
            "admin": f"Tip: Always check `{PREFIX}userinfo @user` before modifying VPS.",
            "expiration": "Tip: VPS are automatically suspended when they expire. Renew them to unsuspend.",
            "maintenance": f"Tip: Use `{PREFIX}backup-db` regularly to backup your VPS database.",
            "main_admin": "Tip: Be careful when adding/removing admin privileges."
        }
       
        if self.current_category in tips:
            description += f"\n\n💡 {tips[self.current_category]}"
       
        self.embed = create_embed(title, description, color)
       
        # Add commands to embed
        commands_text = "\n".join([f"**{cmd}** - {desc}" for cmd, desc in category_data["commands"]])
        add_field(self.embed, "Commands", commands_text, False)
       
        # Add appropriate footer based on category
        footers = {
            "user": f"{BOT_NAME} VPS Manager • User Commands • Need help? Contact admin",
            "vps": f"{BOT_NAME} VPS Manager • VPS Management • Cloning",
            "ports": f"{BOT_NAME} VPS Manager • Port Forwarding • TCP/UDP Support",
            "system": f"{BOT_NAME} VPS Manager • System Monitoring • Resource Management",
            "nodes": f"{BOT_NAME} VPS Manager • Multi-Node Management • Distributed Infrastructure",
            "bot": f"{BOT_NAME} VPS Manager • Bot Control • Status Management",
            "admin": f"{BOT_NAME} VPS Manager • Admin Panel • Restricted Access",
            "expiration": f"{BOT_NAME} VPS Manager • VPS Expiration • Auto-Suspension",
            "maintenance": f"{BOT_NAME} VPS Manager • System Maintenance • Database Backup & Repair",
            "main_admin": f"{BOT_NAME} VPS Manager • Main Admin • Full System Control"
        }
       
        self.embed.set_footer(text=footers.get(self.current_category, f"{BOT_NAME} VPS Manager"))


@bot.command(name='help')
async def show_help(ctx, *, arg: str = None):
    """Display the paginated ZenXCloud help menu."""
    if arg:
        term = arg.strip()
        if term.lower() in ('full', 'all', 'legacy', 'a-z', 'az'):
            view = LegacyHelpView(ctx)
            return await ctx.send(embed=view.embed, view=view)
        return await help_search(ctx, search_term=term)
    view = HelpView(ctx)
    await ctx.send(embed=view.embeds[view.page], view=view)


# Command aliases for typos and convenience
@bot.command(name='mangage')
async def manage_typo(ctx):
    await ctx.send(embed=create_info_embed("Command Correction", f"Did you mean `{PREFIX}manage`? Use the correct command."))


@bot.command(name='commands')
async def commands_alias(ctx):
    """Alias for help command"""
    await show_help(ctx)


@bot.command(name='stats')
async def stats_alias(ctx):
    if str(ctx.author.id) == str(MAIN_ADMIN_ID) or str(ctx.author.id) in admin_data.get("admins", []):
        await server_stats(ctx)
    else:
        await ctx.send(embed=create_error_embed("Access Denied", "This command requires admin privileges."))


@bot.command(name='info')
async def info_alias(ctx, user: discord.Member = None):
    if str(ctx.author.id) == str(MAIN_ADMIN_ID) or str(ctx.author.id) in admin_data.get("admins", []):
        if user:
            await user_info(ctx, user)
        else:
            await ctx.send(embed=create_error_embed("Usage", f"Please specify a user: `{PREFIX}info @user`"))
    else:
        await ctx.send(embed=create_error_embed("Access Denied", "This command requires admin privileges."))


# ═══════════════════════════════════════════════════════════════════════════
# ZENXCLOUD - TICKET SYSTEM (persistent buttons, survives restarts)
# ═══════════════════════════════════════════════════════════════════════════
ZN_TICKET_CATEGORY = "Tickets"

def zn_is_admin_id(uid) -> bool:
    uid = str(uid)
    return uid == str(MAIN_ADMIN_ID) or uid in admin_data.get("admins", [])

def zn_ticket_owner(channel) -> Optional[str]:
    topic = getattr(channel, "topic", None) or ""
    if topic.startswith("zn-ticket:"):
        return topic.split(":", 1)[1].split("|")[0]
    return None

async def zn_open_ticket(guild: discord.Guild, user: discord.Member):
    """Create a private ticket channel. Returns (channel, existed)."""
    for ch in guild.text_channels:
        if zn_ticket_owner(ch) == str(user.id):
            return ch, True
    category = discord.utils.get(guild.categories, name=ZN_TICKET_CATEGORY)
    if category is None:
        category = await guild.create_category(ZN_TICKET_CATEGORY)
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        user: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True, read_message_history=True),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, read_message_history=True),
    }
    admin_ids = {str(MAIN_ADMIN_ID)} | set(admin_data.get("admins", []))
    for aid in admin_ids:
        try:
            m = guild.get_member(int(aid))
        except (TypeError, ValueError):
            m = None
        if m:
            overwrites[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
    safe = sanitize_username_for_container(user.name) or str(user.id)
    channel = await guild.create_text_channel(
        f"ticket-{safe}"[:90], category=category, overwrites=overwrites,
        topic=f"zn-ticket:{user.id}", reason=f"{BOT_NAME} ticket for {user}")
    e = create_embed(f"🎫 {BOT_NAME} Support Ticket",
                     f"Hello {user.mention}! Apni problem detail me likho, admin jaldi reply karega.\n\n"
                     f"**VPS issue?** VPS ID / container name zaroor likhna.", COLOR_INFO)
    await channel.send(content=user.mention, embed=e, view=ZNTicketControlView())
    return channel, False

class ZNTicketPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Open Ticket", emoji="🎫", style=discord.ButtonStyle.primary, custom_id="zn_ticket_open")
    async def open_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.guild:
            return await interaction.response.send_message("Server me use karo.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        try:
            ch, existed = await zn_open_ticket(interaction.guild, interaction.user)
        except discord.Forbidden:
            return await interaction.followup.send("❌ Bot ko Manage Channels permission chahiye.", ephemeral=True)
        await interaction.followup.send(
            f"{'Tumhara ticket pehle se open hai' if existed else '✅ Ticket ban gaya'}: {ch.mention}", ephemeral=True)

class ZNTicketControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Claim", emoji="🙋", style=discord.ButtonStyle.success, custom_id="zn_ticket_claim")
    async def claim_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not zn_is_admin_id(interaction.user.id) and not zn_member_has_owner_role(interaction.user):
            return await interaction.response.send_message("Sirf admin claim kar sakta hai.", ephemeral=True)
        await interaction.response.send_message(f"🙋 {interaction.user.mention} ne ye ticket claim kiya.")

    @discord.ui.button(label="Close Ticket", emoji="🔒", style=discord.ButtonStyle.danger, custom_id="zn_ticket_close")
    async def close_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        owner = zn_ticket_owner(interaction.channel)
        if owner is None:
            return await interaction.response.send_message("Ye ticket channel nahi hai.", ephemeral=True)
        if str(interaction.user.id) != owner and not zn_is_admin_id(interaction.user.id) and not zn_member_has_owner_role(interaction.user):
            return await interaction.response.send_message("Sirf ticket owner ya admin close kar sakta hai.", ephemeral=True)
        await interaction.response.send_message("🔒 Ticket 5 seconds me close ho raha hai...")
        await asyncio.sleep(5)
        try:
            await interaction.channel.delete(reason=f"Ticket closed by {interaction.user}")
        except Exception as e:
            logger.warning(f"Ticket close failed: {e}")

_zn_views_registered = False

@bot.listen('on_ready')
async def zn_register_persistent_views():
    global _zn_views_registered
    if not _zn_views_registered:
        bot.add_view(ZNTicketPanelView())
        bot.add_view(ZNTicketControlView())
        _zn_views_registered = True
        logger.info("ZenXCloud ticket views registered")

@bot.command(name='ticket-panel')
@is_admin()
async def zn_ticket_panel(ctx):
    e = create_embed(f"🎫 {BOT_NAME} Support",
                     "Koi problem hai? Niche button dabao, private ticket khul jayega.", COLOR_INFO)
    await ctx.send(embed=e, view=ZNTicketPanelView())

@bot.command(name='ticket')
async def zn_ticket_cmd(ctx):
    if not ctx.guild:
        return await ctx.send(embed=create_error_embed("Server Only", "Ticket server me hi khul sakta hai."))
    try:
        ch, existed = await zn_open_ticket(ctx.guild, ctx.author)
    except discord.Forbidden:
        return await ctx.send(embed=create_error_embed("Missing Permission", "Bot ko Manage Channels permission chahiye."))
    await ctx.send(embed=create_success_embed("Ticket", f"{'Pehle se open hai' if existed else 'Ticket ban gaya'}: {ch.mention}"))

@bot.command(name='close')
async def zn_close_cmd(ctx):
    owner = zn_ticket_owner(ctx.channel)
    if owner is None:
        return await ctx.send(embed=create_error_embed("Not a Ticket", "Ye command sirf ticket channel me chalta hai."))
    if str(ctx.author.id) != owner and not zn_is_admin_id(ctx.author.id) and not zn_member_has_owner_role(ctx.author):
        return await ctx.send(embed=create_error_embed("Access Denied", "Sirf ticket owner ya admin."))
    await ctx.send("🔒 Ticket 5 seconds me close ho raha hai...")
    await asyncio.sleep(5)
    await ctx.channel.delete(reason=f"Ticket closed by {ctx.author}")

@bot.command(name='oslist')
async def zn_oslist(ctx):
    lines = [f"**{o['label']}** → `{o['value']}`" for o in OS_OPTIONS]
    await ctx.send(embed=create_info_embed(f"{BOT_NAME} - Available OS ({len(lines)})", "\n".join(lines)))

# ═══════════════════════════════════════════════════════════════════════════
# ZENXCLOUD INVITE PLANS + AUTO ANTI-ABUSE (MINING / OVERLOAD)
# ═══════════════════════════════════════════════════════════════════════════

INVITE_CLAIM_ROLE_ID = int(os.getenv('INVITE_CLAIM_ROLE_ID', '1580808162540388523'))
ANTI_ABUSE_LOG_CHANNEL_ID = int(os.getenv('ANTI_ABUSE_LOG_CHANNEL_ID', '1573662545271857202'))
OVERLOAD_CPU_THRESHOLD = int(os.getenv('OVERLOAD_CPU_THRESHOLD', '70'))
OVERLOAD_RAM_THRESHOLD = int(os.getenv('OVERLOAD_RAM_THRESHOLD', '70'))
OVERLOAD_STRIKES_REQUIRED = int(os.getenv('OVERLOAD_STRIKES_REQUIRED', '3'))

# Invite -> free VPS plan table. Highest threshold reached is the plan given.
INVITE_TIERS = [
    {"invites": 1,  "ram": 12, "cpu": 1, "disk": 40},
    {"invites": 2,  "ram": 16, "cpu": 2, "disk": 50},
    {"invites": 3,  "ram": 24, "cpu": 2, "disk": 60},
    {"invites": 4,  "ram": 32, "cpu": 3, "disk": 70},
    {"invites": 6,  "ram": 36, "cpu": 4, "disk": 80},
    {"invites": 8,  "ram": 40, "cpu": 4, "disk": 90},
    {"invites": 10, "ram": 44, "cpu": 5, "disk": 100},
    {"invites": 12, "ram": 48, "cpu": 5, "disk": 120},
    {"invites": 14, "ram": 52, "cpu": 6, "disk": 140},
    {"invites": 16, "ram": 56, "cpu": 6, "disk": 160},
    {"invites": 18, "ram": 60, "cpu": 7, "disk": 180},
    {"invites": 22, "ram": 64, "cpu": 8, "disk": 200, "max": True},
]

MINER_KEYWORDS = [
    "xmrig", "xmr-stak", "xmr-stak-rx", "minerd", "cpuminer", "cpuminer-multi",
    "cgminer", "bfgminer", "ethminer", "nbminer", "lolminer", "t-rex", "trex",
    "gminer", "kawpowminer", "srbminer", "wildrig", "teamredminer", "phoenixminer",
    "nanominer", "silentminer", "xmrig-proxy", "dero-miner", "gr-miner", "minergate",
    "randomx", "cryptonight", "stratum+tcp", "stratum+ssl", "stratum+udp",
    "--coin", "pool.minexmr", "minexmr", "supportxmr", "nanopool", "2miners",
]

WALLET_PATTERNS = [
    r"\b[48][0-9AB][1-9A-HJ-NP-Za-km-z]{93,105}\b",          # Monero
    r"\b(?:bc1[a-zA-HJ-NP-Z0-9]{25,62}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})\b",  # Bitcoin
    r"\b0x[a-fA-F0-9]{40}\b",                                  # Ethereum / EVM
    r"\b(?:L|M)[a-km-zA-HJ-NP-Z1-9]{26,33}\b",                 # Litecoin
    r"\bD[5-9A-HJ-NP-U][1-9A-HJ-NP-Za-km-z]{32}\b",            # Dogecoin
]

_zn_invite_cache: Dict[int, Dict[str, int]] = {}
_zn_abuse_monitor_started = False
_zn_overload_strikes: Dict[str, int] = {}


def zn_init_extra_tables():
    """Create tables used by the invite plans and abuse monitor."""
    with DB_LOCK:
        conn = get_db()
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS invite_claims (
                    user_id TEXT PRIMARY KEY,
                    tier_invites INTEGER NOT NULL,
                    invites_at_claim INTEGER NOT NULL,
                    container_name TEXT,
                    claimed_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS invite_joins (
                    guild_id TEXT NOT NULL,
                    inviter_id TEXT NOT NULL,
                    member_id TEXT NOT NULL,
                    code TEXT,
                    joined_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (guild_id, member_id)
                )
            """)
            conn.commit()
        finally:
            conn.close()


try:
    zn_init_extra_tables()
except Exception as _e:
    logger.error(f"Could not create invite/abuse tables: {_e}")


def zn_tier_for_invites(count: int):
    """Return the highest plan the invite count qualifies for, or None."""
    tier = None
    for t in INVITE_TIERS:
        if count >= t["invites"]:
            tier = t
    return tier


def zn_next_tier(count: int):
    for t in INVITE_TIERS:
        if count < t["invites"]:
            return t
    return None


def zn_tier_lines(current: int = -1) -> str:
    lines = []
    for t in INVITE_TIERS:
        mark = ZN_E["checkmark"] if current >= t["invites"] else ZN_E["remove"]
        suffix = " (MAX)" if t.get("max") else ""
        lines.append(
            f"{mark} **{t['invites']} invites{suffix}** → "
            f"{ZN_E['ram']} {t['ram']}GB RAM · {ZN_E['cpu']} {t['cpu']} CPU · {ZN_E['disk']} {t['disk']}GB NVMe"
        )
    return "\n".join(lines)


def zn_tier_text(tier) -> str:
    return (
        f"{ZN_E['ram']} **{tier['ram']} GB RAM**\n"
        f"{ZN_E['cpu']} **{tier['cpu']} Core(s) CPU**\n"
        f"{ZN_E['disk']} **{tier['disk']} GB NVMe**"
    )


def zn_get_free_node():
    """The 'free node' is the local node (name containing 'free' wins)."""
    nodes = get_nodes()
    for n in nodes:
        if "free" in str(n.get("name") or "").lower():
            return n
    for n in nodes:
        if n.get("is_local"):
            return n
    return nodes[0] if nodes else None


def zn_node_capacity(node):
    """Return (used, total). total <= 0 means unlimited."""
    total = int(node.get("total_vps") or 0)
    return get_current_vps_count(node["id"]), total


def zn_node_has_room(node) -> bool:
    used, total = zn_node_capacity(node)
    return total <= 0 or used < total


def zn_available_nodes():
    """Nodes that can still host a VPS, free/local node first."""
    nodes = [n for n in get_nodes() if zn_node_has_room(n)]
    free = zn_get_free_node()
    if free:
        nodes.sort(key=lambda n: 0 if n["id"] == free["id"] else 1)
    return nodes


def zn_eligible_plans(invites: int):
    """Invite plans the user has unlocked (lowest → highest)."""
    return [t for t in INVITE_TIERS if invites >= t["invites"]]


_zn_provision_locks: Dict[str, asyncio.Lock] = {}


def zn_provision_lock(user_id) -> asyncio.Lock:
    """One provisioning operation per user at a time (prevents duplicate VPS)."""
    key = str(user_id)
    lock = _zn_provision_locks.get(key)
    if lock is None:
        lock = asyncio.Lock()
        _zn_provision_locks[key] = lock
    return lock


def zn_next_vps_id() -> int:
    """Next id SQLite will hand out (AUTOINCREMENT seq), never reuses ids."""
    with DB_LOCK:
        conn = get_db()
        try:
            row = conn.execute("SELECT seq FROM sqlite_sequence WHERE name='vps'").fetchone()
            seq = int(row[0]) if row and row[0] is not None else 0
            mx = int(conn.execute("SELECT COALESCE(MAX(id), 0) FROM vps").fetchone()[0] or 0)
            return max(seq, mx) + 1
        finally:
            conn.close()


def zn_reserved_container_names() -> set:
    with DB_LOCK:
        conn = get_db()
        try:
            return {str(r[0]) for r in conn.execute("SELECT container_name FROM vps")}
        finally:
            conn.close()


async def zn_existing_container_names(node_id) -> set:
    """All instance names that already exist on the node (Incus side)."""
    try:
        out = await execute_incus("", "list --format csv", node_id=node_id, timeout=30)
        names = set()
        for line in str(out or "").splitlines():
            name = line.split(",")[0].strip()
            if name:
                names.add(name)
        return names
    except Exception as e:
        logger.debug(f"Could not list Incus instances on node {node_id}: {e}")
        return set()


async def zn_allocate_container_name(username: str, node_id) -> tuple:
    """Pick a container name that is free in both the DB and Incus."""
    base = sanitize_username_for_container(
        (username or "").lower().replace(" ", "-")[:15]
    ) or "vps"
    used = zn_reserved_container_names() | await zn_existing_container_names(node_id)
    candidate_id = zn_next_vps_id()
    while True:
        name = f"{base}-vps-{candidate_id}"
        if name not in used:
            return name, candidate_id
        candidate_id += 1


def zn_get_claim(user_id: int):
    with DB_LOCK:
        conn = get_db()
        try:
            row = conn.execute(
                "SELECT * FROM invite_claims WHERE user_id = ?", (str(user_id),)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()


def zn_save_claim(user_id: int, tier, invites: int, container_name: str):
    with DB_LOCK:
        conn = get_db()
        try:
            conn.execute("""
                INSERT INTO invite_claims (user_id, tier_invites, invites_at_claim, container_name, claimed_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    tier_invites = excluded.tier_invites,
                    invites_at_claim = excluded.invites_at_claim,
                    container_name = excluded.container_name,
                    claimed_at = excluded.claimed_at
            """, (str(user_id), tier["invites"], invites, container_name, datetime.now().isoformat()))
            conn.commit()
        finally:
            conn.close()


def zn_delete_claim(user_id: int):
    with DB_LOCK:
        conn = get_db()
        try:
            conn.execute("DELETE FROM invite_claims WHERE user_id = ?", (str(user_id),))
            conn.commit()
        finally:
            conn.close()


async def zn_refresh_invites(guild) -> bool:
    try:
        if guild is None or guild.me is None or not guild.me.guild_permissions.manage_guild:
            return False
        invites = await guild.invites()
        _zn_invite_cache[guild.id] = {i.code: (i.uses or 0) for i in invites}
        return True
    except Exception as e:
        logger.debug(f"Invite cache refresh failed for {getattr(guild, 'id', '?')}: {e}")
        return False


async def zn_get_invite_count(guild, user_id: int) -> int:
    """Count invites for a member: live Discord invite uses + locally tracked joins."""
    live = None
    try:
        if guild.me and guild.me.guild_permissions.manage_guild:
            invites = await guild.invites()
            live = sum((i.uses or 0) for i in invites if i.inviter and i.inviter.id == int(user_id))
            _zn_invite_cache[guild.id] = {i.code: (i.uses or 0) for i in invites}
    except Exception as e:
        logger.debug(f"Live invite count unavailable: {e}")
        live = None
    tracked = 0
    try:
        with DB_LOCK:
            conn = get_db()
            try:
                tracked = conn.execute(
                    "SELECT COUNT(*) FROM invite_joins WHERE guild_id = ? AND inviter_id = ?",
                    (str(guild.id), str(user_id)),
                ).fetchone()[0]
            finally:
                conn.close()
    except Exception as e:
        logger.debug(f"Tracked invite count failed: {e}")
    if live is None:
        return int(tracked or 0)
    return int(max(live, tracked or 0))


@bot.listen('on_ready')
async def zn_invite_abuse_startup():
    """Warm the invite cache and start the abuse monitor once."""
    global _zn_abuse_monitor_started
    for guild in bot.guilds:
        await zn_refresh_invites(guild)
    if not _zn_abuse_monitor_started:
        _zn_abuse_monitor_started = True
        bot.loop.create_task(zn_abuse_monitor())
        logger.info("ZenXCloud invite plans + anti-abuse monitor started")


@bot.event
async def on_member_join(member):
    """Track which invite brought a member in (fallback when Manage Server exists)."""
    guild = member.guild
    if guild is None:
        return
    if guild.id not in _zn_invite_cache:
        await zn_refresh_invites(guild)
        return
    try:
        invites = await guild.invites()
    except Exception:
        return
    old = _zn_invite_cache.get(guild.id, {})
    used = None
    for inv in invites:
        if (inv.uses or 0) > old.get(inv.code, 0):
            used = inv
            break
    _zn_invite_cache[guild.id] = {i.code: (i.uses or 0) for i in invites}
    if used is None or used.inviter is None:
        return
    try:
        with DB_LOCK:
            conn = get_db()
            try:
                conn.execute(
                    "INSERT OR IGNORE INTO invite_joins (guild_id, inviter_id, member_id, code, joined_at) VALUES (?, ?, ?, ?, ?)",
                    (str(guild.id), str(used.inviter.id), str(member.id), used.code, datetime.now().isoformat()),
                )
                conn.commit()
            finally:
                conn.close()
        logger.info(f"Invite tracked: {used.inviter} invited {member} ({used.code})")
    except Exception as e:
        logger.debug(f"Could not store invite join: {e}")


async def zn_send_abuse_log(embed) -> None:
    try:
        channel = bot.get_channel(ANTI_ABUSE_LOG_CHANNEL_ID)
        if channel is None:
            channel = await bot.fetch_channel(ANTI_ABUSE_LOG_CHANNEL_ID)
        await channel.send(embed=embed)
    except Exception as e:
        logger.warning(f"Anti-abuse log channel {ANTI_ABUSE_LOG_CHANNEL_ID} unavailable: {e}")


async def zn_suspend_vps_record(vps, reason: str, by: str) -> None:
    container = vps["container_name"]
    node_id = vps.get("node_id", 1)
    try:
        await execute_incus(container, f"stop {container}", node_id=node_id)
    except Exception as e:
        logger.error(f"Failed to stop {container} during abuse suspension: {e}")
    vps["status"] = "stopped"
    vps["suspended"] = True
    if "suspension_history" not in vps:
        vps["suspension_history"] = []
    vps["suspension_history"].append({
        "time": datetime.now().isoformat(),
        "reason": reason,
        "by": by,
    })
    save_vps_data_immediate()


async def zn_dm_owner(owner_id, embed) -> None:
    try:
        user = bot.get_user(int(owner_id)) or await bot.fetch_user(int(owner_id))
        await user.send(embed=embed)
    except Exception as e:
        logger.debug(f"Could not DM owner {owner_id}: {e}")


async def zn_scan_miner(container: str, node_id: int):
    """Inspect processes inside a VPS for mining software. Returns dict or None."""
    script = (
        'for p in /proc/[0-9]*; do '
        '[ -r "$p/cmdline" ] || continue; '
        'pid=${p#/proc/}; '
        'cmd=$(tr "\\0" " " < "$p/cmdline" 2>/dev/null); '
        '[ -n "$cmd" ] && echo "$pid $cmd"; '
        'done'
    )
    try:
        out = await execute_incus(
            container, f"exec {container} -- sh -c {shlex.quote(script)}",
            timeout=30, node_id=node_id,
        )
    except Exception as e:
        logger.debug(f"Miner scan failed on {container}: {e}")
        return None
    text = str(out or "")
    low = text.lower()
    hits = [k for k in MINER_KEYWORDS if k in low]
    if not hits:
        return None
    wallet = None
    for pat in WALLET_PATTERNS:
        m = re.search(pat, text)
        if m:
            wallet = m.group(0)
            break
    pool = None
    m = re.search(r'stratum\+[a-z]+://[^\s"\']+', text, re.I)
    if m:
        pool = m.group(0)
    evidence_lines = []
    for line in text.splitlines():
        ll = line.lower()
        if any(k in ll for k in hits if len(k) > 3):
            evidence_lines.append(line.strip()[:180])
        if len(evidence_lines) >= 4:
            break
    return {
        "keywords": hits[:6],
        "wallet": wallet,
        "pool": pool,
        "evidence": "\n".join(evidence_lines) or "(process matched)",
    }


async def zn_abuse_monitor():
    """Background loop: detect miners and sustained CPU/RAM overload."""
    await bot.wait_until_ready()
    await asyncio.sleep(15)
    tick = 0
    while not bot.is_closed():
        tick += 1
        do_mining_scan = (tick % 2 == 1)
        for uid, vps_list in list(vps_data.items()):
            for vps in list(vps_list):
                try:
                    container = vps.get("container_name")
                    if not container:
                        continue
                    if vps.get("suspended") or vps.get("whitelisted") or vps.get("status") != "running":
                        _zn_overload_strikes.pop(container, None)
                        continue
                    node_id = vps.get("node_id", 1)
                    node = get_node(node_id)
                    if not node or not node.get("is_local"):
                        continue

                    if do_mining_scan:
                        det = await zn_scan_miner(container, node_id)
                        if det:
                            wallet = det.get("wallet") or "not found in process command line"
                            reason = "Mining software detected (anti-mining protection)"
                            await zn_suspend_vps_record(vps, reason, "Anti-Mining Monitor")
                            embed = create_error_embed(
                                f"{ZN_E['attention']} Anti-Mining: VPS Suspended",
                                f"**User:** <@{uid}> (`{uid}`)\n"
                                f"**VPS:** `{container}` (ID #{vps.get('id', '?')})\n"
                                f"**Node:** {node.get('name')}\n"
                                f"**Detected:** {', '.join(det['keywords'])}\n"
                                f"**Wallet Address:** `{wallet}`\n"
                                f"**Pool:** `{det.get('pool') or 'n/a'}`\n"
                                f"**Action:** VPS stopped & suspended"
                            )
                            add_field(embed, "Evidence", f"```{truncate_text(det.get('evidence') or '', 900)}```", False)
                            await zn_send_abuse_log(embed)
                            dm = create_error_embed(
                                f"{ZN_E['attention']} VPS Suspended - Mining Detected",
                                f"Your VPS `{container}` has been suspended because mining software was detected.\n\n"
                                f"**Wallet Address Found:** `{wallet}`\n"
                                f"**Pool:** `{det.get('pool') or 'n/a'}`\n\n"
                                f"Open a ticket with `{PREFIX}ticket` to resolve this."
                            )
                            await zn_dm_owner(uid, dm)
                            logger.warning(f"ANTI-MINING: suspended {container} for user {uid}; wallet={wallet}")
                            continue

                    stats = await zn_live_stats(container)
                    if not stats:
                        continue
                    cpu = float(stats.get("cpu") or 0.0)
                    ram_pct = float((stats.get("ram") or {}).get("pct") or 0.0)
                    if cpu >= OVERLOAD_CPU_THRESHOLD or ram_pct >= OVERLOAD_RAM_THRESHOLD:
                        _zn_overload_strikes[container] = _zn_overload_strikes.get(container, 0) + 1
                        strike = _zn_overload_strikes[container]
                        logger.warning(
                            f"OVERLOAD: {container} CPU {cpu:.1f}% RAM {ram_pct:.1f}% "
                            f"(strike {strike}/{OVERLOAD_STRIKES_REQUIRED})"
                        )
                        if strike >= OVERLOAD_STRIKES_REQUIRED:
                            reason = (
                                f"Auto-suspended: sustained overload "
                                f"(CPU {cpu:.1f}%, RAM {ram_pct:.1f}%, limit {OVERLOAD_CPU_THRESHOLD}%)"
                            )
                            await zn_suspend_vps_record(vps, reason, "Anti-Overload Monitor")
                            _zn_overload_strikes.pop(container, None)
                            embed = create_warning_embed(
                                f"{ZN_E['nexo_warning']} Anti-Overload: VPS Suspended",
                                f"**User:** <@{uid}> (`{uid}`)\n"
                                f"**VPS:** `{container}` (ID #{vps.get('id', '?')})\n"
                                f"**Node:** {node.get('name')}\n"
                                f"**CPU:** {cpu:.1f}% (limit {OVERLOAD_CPU_THRESHOLD}%)\n"
                                f"**RAM:** {ram_pct:.1f}% (limit {OVERLOAD_RAM_THRESHOLD}%)\n"
                                f"**Action:** VPS stopped & suspended after {OVERLOAD_STRIKES_REQUIRED} checks"
                            )
                            await zn_send_abuse_log(embed)
                            dm = create_warning_embed(
                                f"{ZN_E['nexo_warning']} VPS Overloaded - Suspended",
                                f"Your VPS `{container}` was overloaded and has been suspended.\n\n"
                                f"**CPU:** {cpu:.1f}%\n**RAM:** {ram_pct:.1f}%\n\n"
                                f"Please open a ticket with `{PREFIX}ticket` to resolve this."
                            )
                            await zn_dm_owner(uid, dm)
                            logger.warning(f"ANTI-OVERLOAD: suspended {container} for user {uid}")
                    else:
                        _zn_overload_strikes[container] = 0
                except Exception as e:
                    logger.debug(f"Abuse monitor error on {vps.get('container_name')}: {e}")
        await asyncio.sleep(60)


async def zn_provision_vps(guild, member, node_id: int, os_version: str, tier, source: str = "invite"):
    """Create a VPS from an invite plan and persist it. Returns vps_info dict."""
    user_id = str(member.id)
    lock = zn_provision_lock(user_id)
    async with lock:
        if source == "invite" and zn_get_claim(member.id):
            raise RuntimeError(
                "You already claimed your invite VPS. Use the redeem command to view or upgrade it."
            )
        return await _zn_provision_vps_locked(guild, member, node_id, os_version, tier, source)


async def _zn_provision_vps_locked(guild, member, node_id: int, os_version: str, tier, source: str = "invite"):
    ram, cpu, disk = tier["ram"], tier["cpu"], tier["disk"]
    user_id = str(member.id)
    username = member.name.lower().replace(" ", "-")[:15]
    container_name, global_vps_id = await zn_allocate_container_name(username, node_id)
    ram_mb = ram * 1024
    created = False
    try:
        for _attempt in range(10):
            try:
                await execute_incus(
                    container_name,
                    f"init {os_version} {container_name} -s {DEFAULT_STORAGE_POOL}",
                    node_id=node_id, timeout=900,
                )
                break
            except Exception as init_err:
                if "already exists" not in str(init_err).lower():
                    raise
                logger.warning(
                    f"Container name {container_name} already exists; picking another name"
                )
                container_name, global_vps_id = await zn_allocate_container_name(username, node_id)
        else:
            raise RuntimeError("Could not find a free container name after several attempts")
        created = True
        await execute_incus(container_name, f"config set {container_name} limits.memory {ram_mb}MB", node_id=node_id)
        await execute_incus(container_name, f"config set {container_name} limits.cpu {cpu}", node_id=node_id)
        await execute_incus(container_name, f"config device set {container_name} root size={disk}GB", node_id=node_id)
        await apply_incus_config(container_name, node_id)
        await execute_incus(container_name, f"start {container_name}", node_id=node_id)
        await apply_internal_permissions(container_name, node_id)

        root_password = generate_strong_password()
        try:
            ok, res = await configure_ssh(container_name, node_id, root_password)
            if not ok:
                logger.warning(f"SSH setup partially failed for {container_name}: {res}")
        except Exception as e:
            logger.warning(f"SSH setup failed for {container_name}: {e}")

        if HOST_MOTD:
            try:
                await execute_incus(
                    container_name,
                    f"exec {container_name} -- bash -c {shlex.quote(HOST_MOTD)}",
                    node_id=node_id,
                )
            except Exception as e:
                logger.debug(f"HOST_MOTD failed on {container_name}: {e}")

        vps_info = {
            "container_name": container_name,
            "node_id": node_id,
            "ram": f"{ram}GB",
            "cpu": str(cpu),
            "storage": f"{disk}GB",
            "config": f"{ram}GB RAM / {cpu} CPU / {disk}GB Disk",
            "os_version": os_version,
            "status": "running",
            "suspended": False,
            "whitelisted": False,
            "suspension_history": [],
            "created_at": datetime.now().isoformat(),
            "shared_with": [],
            "expiration_date": (datetime.now() + timedelta(days=DEFAULT_VPS_EXPIRATION_DAYS)).isoformat(),
            "root_password": root_password,
            "id": global_vps_id,
            "source": source,
        }
        vps_data.setdefault(user_id, []).append(vps_info)
        try:
            with DB_LOCK:
                conn = get_db()
                try:
                    conn.execute(
                        "INSERT OR IGNORE INTO port_allocations (user_id, allocated_ports, last_modified) VALUES (?, 1, CURRENT_TIMESTAMP)",
                        (user_id,),
                    )
                    conn.commit()
                finally:
                    conn.close()
        except Exception as e:
            logger.debug(f"Port allocation failed for {user_id}: {e}")
        save_vps_data_immediate()

        ssh_port = None
        try:
            ssh_port = await create_port_forward(user_id, container_name, 22, node_id)
        except Exception as e:
            logger.warning(f"Could not create SSH forward for {container_name}: {e}")

        dm = create_success_embed(
            f"{ZN_E['gift']} Invite Plan VPS Created!",
            f"Your free VPS is ready.\n\n**Plan:** {tier['invites']} invites\n{zn_tier_text(tier)}",
        )
        add_field(dm, "Container", f"`{container_name}`", True)
        add_field(dm, "OS", os_version, True)
        add_field(dm, "SSH", f"`ssh root@{YOUR_SERVER_IP} -p {ssh_port or 'pending'}`", False)
        add_field(dm, "Root Password", f"`{root_password}`", False)
        try:
            await member.send(embed=dm)
        except Exception:
            pass
        return vps_info
    except Exception:
        if created:
            try:
                await execute_incus(container_name, f"delete {container_name} --force", node_id=node_id, timeout=120)
            except Exception as cleanup_err:
                logger.warning(f"Cleanup failed for {container_name}: {cleanup_err}")
        raise


async def zn_upgrade_vps(vps, tier) -> None:
    container = vps["container_name"]
    node_id = vps.get("node_id", 1)
    ram, cpu, disk = tier["ram"], tier["cpu"], tier["disk"]
    await execute_incus(container, f"config set {container} limits.memory {ram * 1024}MB", node_id=node_id)
    await execute_incus(container, f"config set {container} limits.cpu {cpu}", node_id=node_id)
    try:
        await execute_incus(container, f"config device set {container} root size={disk}GB", node_id=node_id)
    except Exception as e:
        logger.warning(f"Disk grow failed for {container}: {e}")
    vps["ram"] = f"{ram}GB"
    vps["cpu"] = str(cpu)
    vps["storage"] = f"{disk}GB"
    vps["config"] = f"{ram}GB RAM / {cpu} CPU / {disk}GB Disk"
    save_vps_data_immediate()


class ZNRedeemOSSelectView(discord.ui.View):
    def __init__(self, ctx, member, tier, node, invites: int):
        super().__init__(timeout=300)
        self.ctx = ctx
        self.member = member
        self.tier = tier
        self.node = node
        self.invites = invites
        self.select = discord.ui.Select(
            placeholder="Select an OS for your free VPS",
            options=[discord.SelectOption(label=o["label"], value=o["value"]) for o in OS_OPTIONS],
        )
        self.select.callback = self.select_os
        self.add_item(self.select)

    async def select_os(self, interaction: discord.Interaction):
        if interaction.user.id != self.member.id:
            return await interaction.response.send_message(
                embed=create_error_embed("Access Denied", "Only the command author can select."), ephemeral=True)
        os_version = self.select.values[0]
        self.select.disabled = True
        await interaction.response.defer()
        try:
            info = await zn_provision_vps(
                interaction.guild, self.member, self.node["id"], os_version, self.tier, source="invite"
            )
        except Exception as e:
            logger.error(f"Invite VPS creation failed: {e}", exc_info=True)
            return await interaction.edit_original_response(
                embed=create_error_embed("VPS Creation Failed", f"{e}"), view=None)
        zn_save_claim(self.member.id, self.tier, self.invites, info["container_name"])
        embed = create_success_embed(
            "✅ Free VPS Created",
            f"**Owner:** {self.member.mention}\n"
            f"**Plan:** {self.tier['invites']} invites\n{zn_tier_text(self.tier)}\n"
            f"**OS:** `{os_version}`\n"
            f"**Container:** `{info['container_name']}`\n"
            f"**Node:** {self.node['name']}\n\n"
            f"SSH details were sent to your DMs. Use `{PREFIX}manage` to manage it.",
        )
        await interaction.edit_original_response(embed=embed, view=None)



class ZNPlanSelectView(discord.ui.View):
    """Step 1/3 of VPS creation — choose an unlocked invite plan."""

    def __init__(self, ctx, member, invites: int, plans):
        super().__init__(timeout=300)
        self.ctx = ctx
        self.member = member
        self.invites = invites
        self.plans = plans
        best = plans[-1]
        options = []
        for t in plans:
            suffix = " (MAX)" if t.get("max") else ""
            options.append(discord.SelectOption(
                label=f"{t['invites']} invites{suffix} — {t['ram']}GB / {t['cpu']} CPU / {t['disk']}GB",
                value=str(t["invites"]),
                description=f"{t['ram']} GB RAM · {t['cpu']} vCPU · {t['disk']} GB NVMe",
            ))
        self.select = discord.ui.Select(
            placeholder="Step 1/3 — choose your plan",
            options=options[:25],
        )
        self.select.callback = self.on_plan
        self.add_item(self.select)

    def build_embed(self):
        return create_info_embed(
            f"{ZN_E['gift']} Create VPS — Step 1/3 · Plan",
            f"You have **{self.invites}** invites.\n\n"
            f"{zn_tier_lines(self.invites)}\n\n"
            "Pick any plan you have unlocked, then choose a node and an OS.",
        )

    async def on_plan(self, interaction: discord.Interaction):
        if interaction.user.id != self.member.id:
            return await interaction.response.send_message(
                embed=create_error_embed("Access Denied", "Only the command author can do this."),
                ephemeral=True,
            )
        invites = int(self.select.values[0])
        tier = next((t for t in self.plans if t["invites"] == invites), self.plans[-1])
        nodes = zn_available_nodes()
        if not nodes:
            return await interaction.response.send_message(
                embed=create_error_embed("No Node Available", "Every VPS node is currently full. Please try again later."),
                ephemeral=True,
            )
        view = ZNNodeSelectView(self.ctx, self.member, self.invites, tier, nodes)
        await interaction.response.edit_message(embed=view.build_embed(), view=view)


class ZNNodeSelectView(discord.ui.View):
    """Step 2/3 of VPS creation — choose a node."""

    def __init__(self, ctx, member, invites: int, tier, nodes):
        super().__init__(timeout=300)
        self.ctx = ctx
        self.member = member
        self.invites = invites
        self.tier = tier
        self.nodes = nodes
        free = zn_get_free_node()
        free_id = free["id"] if free else None
        options = []
        for n in nodes:
            used, total = zn_node_capacity(n)
            cap = f"{used}/{total} used" if total > 0 else f"{used} used · unlimited"
            loc = n.get("location") or "Unknown"
            options.append(discord.SelectOption(
                label=str(n["name"]),
                value=str(n["id"]),
                description=f"{cap} · {loc}",
            ))
        self.select = discord.ui.Select(
            placeholder="Step 2/3 — choose a node",
            options=options[:25],
        )
        self.select.callback = self.on_node
        self.add_item(self.select)

    def build_embed(self):
        return create_info_embed(
            f"{ZN_E['rgnodes_server']} Create VPS — Step 2/3 · Node",
            f"**Plan:** {self.tier['invites']} invites\n{zn_tier_text(self.tier)}\n\n"
            "Choose the node to deploy on.",
        )

    async def on_node(self, interaction: discord.Interaction):
        if interaction.user.id != self.member.id:
            return await interaction.response.send_message(
                embed=create_error_embed("Access Denied", "Only the command author can do this."),
                ephemeral=True,
            )
        node_id = int(self.select.values[0])
        node = next((n for n in self.nodes if n["id"] == node_id), None)
        if node is None or not zn_node_has_room(node):
            return await interaction.response.send_message(
                embed=create_error_embed("Node Full", "That node just filled up. Go back and pick another."),
                ephemeral=True,
            )
        view = ZNOSSelectView(self.ctx, self.member, self.invites, self.tier, node)
        await interaction.response.edit_message(embed=view.build_embed(), view=view)


class ZNOSSelectView(discord.ui.View):
    """Step 3/3 of VPS creation — choose an OS and deploy."""

    def __init__(self, ctx, member, invites: int, tier, node):
        super().__init__(timeout=300)
        self.ctx = ctx
        self.member = member
        self.invites = invites
        self.tier = tier
        self.node = node
        self.select = discord.ui.Select(
            placeholder="Step 3/3 — choose an OS",
            options=[discord.SelectOption(label=o["label"], value=o["value"]) for o in OS_OPTIONS][:25],
        )
        self.select.callback = self.on_os
        self.add_item(self.select)

    def build_embed(self):
        return create_info_embed(
            f"{ZN_E['rgnodes_deploy']} Create VPS — Step 3/3 · OS",
            f"**Plan:** {self.tier['invites']} invites\n{zn_tier_text(self.tier)}\n"
            f"**Node:** {self.node['name']}\n\n"
            "Pick the operating system for your VPS. It will be created right after this.",
        )

    async def on_os(self, interaction: discord.Interaction):
        if interaction.user.id != self.member.id:
            return await interaction.response.send_message(
                embed=create_error_embed("Access Denied", "Only the command author can do this."),
                ephemeral=True,
            )
        os_version = self.select.values[0]
        if zn_get_claim(self.member.id):
            return await interaction.response.send_message(
                embed=create_error_embed(
                    "Already Claimed",
                    f"You already have an invite VPS. Use `{PREFIX}redeem` to view or upgrade it."),
                ephemeral=True,
            )
        try:
            current_invites = await zn_get_invite_count(interaction.guild, self.member.id)
        except Exception:
            current_invites = self.invites
        if current_invites < self.tier["invites"]:
            logger.warning(
                f"Redeem denied: user {self.member.id} has {current_invites} invites "
                f"but tried to claim the {self.tier['invites']}-invite plan"
            )
            return await interaction.response.send_message(
                embed=create_error_embed(
                    "Invite Plan Required",
                    f"The **{self.tier['invites']} invites** plan needs "
                    f"**{self.tier['invites']}** invites, but you currently have "
                    f"**{current_invites}**.\n\n{zn_tier_lines(current_invites)}"),
                ephemeral=True,
            )
        if not zn_node_has_room(self.node):
            return await interaction.response.send_message(
                embed=create_error_embed("Node Full", "That node is full now. Please start over."),
                ephemeral=True,
            )
        self.select.disabled = True
        await interaction.response.defer()
        try:
            info = await zn_provision_vps(
                interaction.guild, self.member, self.node["id"], os_version, self.tier, source="invite"
            )
        except Exception as e:
            logger.error(f"Invite VPS creation failed: {e}", exc_info=True)
            return await interaction.edit_original_response(
                embed=create_error_embed("VPS Creation Failed", f"{e}"), view=None)
        zn_save_claim(self.member.id, self.tier, self.invites, info["container_name"])
        embed = create_success_embed(
            f"{ZN_E['gift']} VPS Created",
            f"**Owner:** {self.member.mention}\n"
            f"**Plan:** {self.tier['invites']} invites\n{zn_tier_text(self.tier)}\n"
            f"**OS:** `{os_version}`\n"
            f"**Container:** `{info['container_name']}`\n"
            f"**Node:** {self.node['name']}\n\n"
            f"SSH details were sent to your DMs. Use `{PREFIX}manage` to control it.",
        )
        await interaction.edit_original_response(embed=embed, view=None)


async def zn_launch_create_wizard(ctx, member, invites: int):
    """Start the plan → node → OS creation wizard."""
    plans = zn_eligible_plans(invites)
    if not plans:
        return await ctx.send(embed=create_error_embed(
            "Not Enough Invites",
            f"You have **{invites}** invites. You need at least **1** invite to create a VPS.\n\n"
            f"{zn_tier_lines(invites)}"))
    if not zn_available_nodes():
        return await ctx.send(embed=create_error_embed(
            "No Node Available", "Every VPS node is currently full. Please try again later."))
    view = ZNPlanSelectView(ctx, member, invites, plans)
    await ctx.send(embed=view.build_embed(), view=view)


@bot.command(name='redeem')
async def zn_redeem(ctx):
    if not ctx.guild:
        return await ctx.send(embed=create_error_embed("Server Only", "Redeem works inside the server only."))
    member = ctx.author
    role = ctx.guild.get_role(INVITE_CLAIM_ROLE_ID)
    if role is None:
        return await ctx.send(embed=create_error_embed(
            "Role Not Found", f"Claim role `{INVITE_CLAIM_ROLE_ID}` does not exist in this server. Contact an admin."))
    if role not in member.roles:
        return await ctx.send(embed=create_error_embed(
            "Role Required", f"You need the {role.mention} role to claim a free VPS."))

    count = await zn_get_invite_count(ctx.guild, member.id)
    tier = zn_tier_for_invites(count)
    if tier is None:
        logger.warning(
            f"Redeem denied: user {member.id} ({member}) has {count} invites "
            f"and does not meet any invite plan"
        )
        return await ctx.send(embed=create_error_embed(
            "Invite Plan Required",
            f"You have **{count}** invites. A role alone does not give a free VPS — "
            f"you need at least **1** invite to claim.\n\n{zn_tier_lines(count)}"))
    logger.info(
        f"Redeem started: user {member.id} ({member}) has {count} invites → "
        f"{tier['invites']}-invite plan"
    )

    if not zn_available_nodes():
        return await ctx.send(embed=create_error_embed(
            "No Node Available", "No VPS node currently has free capacity. Please try again later."))

    claim = zn_get_claim(member.id)
    if claim:
        existing = None
        for vps in vps_data.get(str(member.id), []):
            if vps.get("container_name") == claim.get("container_name"):
                existing = vps
                break
        if existing:
            if tier["invites"] > int(claim.get("tier_invites", 0)):
                try:
                    await zn_upgrade_vps(existing, tier)
                except Exception as e:
                    return await ctx.send(embed=create_error_embed("Upgrade Failed", str(e)))
                zn_save_claim(member.id, tier, count, existing["container_name"])
                return await ctx.send(embed=create_success_embed(
                    "⬆️ Plan Upgraded",
                    f"Your VPS `{existing['container_name']}` was upgraded to the **{tier['invites']} invites** plan.\n\n"
                    f"{zn_tier_text(tier)}"))
            nxt = zn_next_tier(count)
            need = (nxt["invites"] - count) if nxt else 0
            return await ctx.send(embed=create_info_embed(
                "Already Claimed",
                f"You already claimed the **{claim.get('tier_invites')} invites** plan (`{existing['container_name']}`).\n\n"
                + (f"Invite **{need}** more to upgrade to **{nxt['invites']} invites**." if nxt else "You are already on the MAX tier.")
            ))
        zn_delete_claim(member.id)

    await zn_launch_create_wizard(ctx, member, count)


@bot.command(name='invites')
async def zn_invites_cmd(ctx):
    if not ctx.guild:
        return await ctx.send(embed=create_error_embed("Server Only", "Use this inside the server."))
    count = await zn_get_invite_count(ctx.guild, ctx.author.id)
    tier = zn_tier_for_invites(count)
    nxt = zn_next_tier(count)
    claim = zn_get_claim(ctx.author.id)
    embed = create_info_embed(
        "📨 Your Invites",
        f"**Invites:** {count}\n"
        f"**Current plan:** {tier['invites'] if tier else 0} invites\n"
        f"**Next tier:** {nxt['invites'] if nxt else 'MAX'}\n"
        f"**Claimed:** {claim['container_name'] if claim else 'not yet'}\n\n{zn_tier_lines(count)}",
    )
    await ctx.send(embed=embed)


@bot.command(name='plans')
async def zn_plans_cmd(ctx):
    embed = create_info_embed("🎁 Invite Plans", zn_tier_lines(-1))
    embed.set_footer(text=f"Use {PREFIX}redeem to claim · {BOT_NAME}")
    await ctx.send(embed=embed)


# ═══════════════════════════════════════════════════════════════════════════
# INVITE-PLAN AUDIT / CLEANUP  (role alone never grants a free VPS)
# ═══════════════════════════════════════════════════════════════════════════

def zn_all_claims():
    with DB_LOCK:
        conn = get_db()
        try:
            return [dict(r) for r in conn.execute(
                "SELECT * FROM invite_claims ORDER BY claimed_at")]
        finally:
            conn.close()


def zn_find_vps_container(container_name: str):
    for _uid, lst in vps_data.items():
        for v in lst:
            if v.get("container_name") == container_name:
                return v
    return None


async def zn_remove_vps_completely(vps, by: str) -> str:
    """Stop, delete the Incus instance, remove the DB row and its invite claim."""
    cname = vps.get("container_name")
    node_id = vps.get("node_id", 1)
    errors = []
    try:
        await execute_incus(cname, f"stop {cname}", node_id=node_id, timeout=60)
    except Exception as e:
        logger.debug(f"stop {cname} during cleanup: {e}")
    try:
        await execute_incus(cname, f"delete {cname} --force", node_id=node_id, timeout=120)
    except Exception as e:
        errors.append(str(e))
        logger.warning(f"delete {cname} during cleanup failed: {e}")
    for uid, lst in list(vps_data.items()):
        vps_data[uid] = [x for x in lst if x.get("container_name") != cname]
        if not vps_data[uid]:
            vps_data.pop(uid, None)
    with DB_LOCK:
        conn = get_db()
        try:
            conn.execute("DELETE FROM vps WHERE container_name = ?", (cname,))
            conn.execute("DELETE FROM invite_claims WHERE container_name = ?", (cname,))
            conn.commit()
        finally:
            conn.close()
    save_vps_data_immediate()
    logger.warning(f"FREE-PLAN CLEANUP: deleted {cname} ({by})")
    return "deleted" if not errors else "partially deleted: " + "; ".join(errors)


@bot.command(name='freeplans')
@is_admin()
async def zn_freeplans_cmd(ctx, action: str = 'list', confirm: str = None):
    """Audit invite-plan VPSes. Usage: freeplans [list|delete|purge] [CONFIRM]."""
    if not ctx.guild:
        return await ctx.send(embed=create_error_embed("Server Only", "Use this inside the server."))
    action = (action or 'list').lower()
    claims = zn_all_claims()
    audit = []
    for c in claims:
        uid = str(c.get("user_id"))
        cname = c.get("container_name")
        tier = int(c.get("tier_invites") or 0)
        try:
            count = await zn_get_invite_count(ctx.guild, int(uid))
        except Exception:
            count = 0
        vps = zn_find_vps_container(cname)
        audit.append({
            "uid": uid, "container": cname, "tier": tier, "count": count,
            "vps": vps, "valid": bool(vps) and count >= tier,
        })

    lines = []
    for a in audit:
        if a["vps"] is None:
            state = "❌ missing VPS"
        elif a["valid"]:
            state = f"✅ valid ({a['count']}/{a['tier']} invites)"
        else:
            state = f"❌ needs {a['tier']}, has {a['count']}"
        lines.append(f"<@{a['uid']}> · `{a['container']}` — {state}")
    if not lines:
        lines = ["No invite-plan VPS claims found."]

    deleted = []
    if action in ("delete", "clean", "purge"):
        if action == "purge":
            if str(ctx.author.id) != str(MAIN_ADMIN_ID) and ctx.author.id not in OWNER_USER_IDS:
                return await ctx.send(embed=create_error_embed(
                    "Access Denied", "Only an owner/main admin can purge all invite VPSes."))
            if (confirm or "").upper() != "CONFIRM":
                return await ctx.send(embed=create_error_embed(
                    "Confirmation Required",
                    f"This deletes **every** invite-plan VPS. Run `{PREFIX}freeplans purge CONFIRM` to proceed."))
            targets = audit
        else:
            targets = [a for a in audit if not a["valid"]]
            # non-staff VPS containers that have no invite claim at all
            claimed = {a["container"] for a in audit}
            staff = set(admin_data.get("admins", [])) | {str(MAIN_ADMIN_ID)} | {str(x) for x in OWNER_USER_IDS}
            for uid, lst in list(vps_data.items()):
                if uid in staff:
                    continue
                for v in lst:
                    if v.get("container_name") not in claimed:
                        targets.append({"uid": uid, "container": v["container_name"],
                                        "tier": None, "count": None, "vps": v, "valid": False})
        for a in targets:
            vps = a.get("vps") or zn_find_vps_container(a["container"])
            if vps is not None:
                result = await zn_remove_vps_completely(vps, f"{ctx.author} via freeplans {action}")
            else:
                with DB_LOCK:
                    conn = get_db()
                    try:
                        conn.execute("DELETE FROM invite_claims WHERE container_name = ?", (a["container"],))
                        conn.commit()
                    finally:
                        conn.close()
                result = "claim removed (no VPS)"
            deleted.append(f"`{a['container']}` — {result}")

    embed = create_info_embed(
        "🧹 Invite-Plan Audit",
        "\n".join(lines) + ("\n\n**Deleted:**\n" + "\n".join(deleted) if deleted else ""),
    )
    embed.set_footer(text=f"role alone ≠ plan · {BOT_NAME}")
    await ctx.send(embed=embed)


# ═══════════════════════════════════════════════════════════════════════════
# ZENXCLOUD MANAGE GUI EXTRAS (allocation fallback, Pinggy, port forwards)
# ═══════════════════════════════════════════════════════════════════════════

def _zn_clean_alloc(value):
    s = str(value or "").strip()
    if s.lower() in ("", "?", "unknown", "none", "null", "0", "0gb", "0mb"):
        return None
    return s


def _zn_fmt_mem(value):
    s = str(value or "").strip()
    m = re.match(r"^(\d+)\s*(MB|MIB|GB|GIB)$", s, re.I)
    if not m:
        return s
    n = int(m.group(1))
    unit = m.group(2).upper()
    if unit.startswith("M"):
        gb = n / 1024
        return f"{gb:.0f} GB" if gb >= 1 else f"{n} MB"
    return f"{n} GB"


async def zn_resolve_allocation(vps):
    """Return (ram, cpu, disk) strings, recovering missing values from config or Incus."""
    ram = _zn_clean_alloc(vps.get("ram"))
    cpu = _zn_clean_alloc(vps.get("cpu"))
    disk = _zn_clean_alloc(vps.get("storage"))
    cfg = str(vps.get("config") or "")
    m = re.search(r"(\d+)\s*GB\s*RAM\s*/\s*(\d+)\s*(?:CPU|Cores?)\s*/\s*(\d+)\s*GB", cfg, re.I)
    if m:
        ram = ram or f"{m.group(1)}GB"
        cpu = cpu or m.group(2)
        disk = disk or f"{m.group(3)}GB"
    if not (ram and cpu and disk):
        try:
            container = vps.get("container_name")
            node_id = int(vps.get("node_id", 1))
            out = await execute_incus(
                container, f"query /1.0/instances/{container}?recursion=1",
                timeout=10, node_id=node_id,
            )
            inst = json.loads(out) if isinstance(out, str) else {}
            ec = inst.get("expanded_config") or {}
            root = (inst.get("expanded_devices") or {}).get("root") or {}
            ram = ram or ec.get("limits.memory")
            cpu = cpu or ec.get("limits.cpu")
            disk = disk or root.get("size")
        except Exception as e:
            logger.debug(f"Allocation fallback failed for {vps.get('container_name')}: {e}")
    ram_s = _zn_fmt_mem(ram) if ram else "Unknown"
    cpu_s = str(cpu) if cpu else "Unknown"
    disk_s = str(disk) if disk else "Unknown"
    return ram_s, cpu_s, disk_s


PINGGY_URL_RE = re.compile(r"(?:https?|tcp)://[^\s]*pinggy[^\s]*", re.I)


async def start_pinggy_tunnel(container_name: str, node_id: int, port: int) -> Optional[str]:
    """Install an SSH client if needed and start a free Pinggy tunnel to localhost:port."""
    port = int(port)
    script = (
        "export DEBIAN_FRONTEND=noninteractive; "
        "if ! command -v ssh >/dev/null 2>&1; then "
        "  if command -v apt-get >/dev/null 2>&1; then apt-get update -qq && apt-get install -y -qq openssh-client; "
        "  elif command -v apk >/dev/null 2>&1; then apk add --no-cache openssh-client; "
        "  elif command -v dnf >/dev/null 2>&1; then dnf install -y openssh-clients; "
        "  elif command -v yum >/dev/null 2>&1; then yum install -y openssh-clients; "
        "  elif command -v pacman >/dev/null 2>&1; then pacman -Sy --noconfirm openssh; "
        "  fi; "
        "fi; "
        "pkill -f 'a.pinggy.io' 2>/dev/null || true; "
        "rm -f /tmp/pinggy.log; "
        f"setsid nohup ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null "
        f"-p 443 -R0:localhost:{port} a.pinggy.io > /tmp/pinggy.log 2>&1 < /dev/null & "
        "for i in $(seq 1 30); do "
        "  grep -Eq '(https?|tcp)://[^ ]*pinggy[^ ]*' /tmp/pinggy.log 2>/dev/null && break; sleep 1; "
        "done; "
        "cat /tmp/pinggy.log"
    )
    out = await _incus_bash(container_name, node_id, script, timeout=240)
    match = PINGGY_URL_RE.search(out or "")
    return match.group(0) if match else None


class PinggyTunnelModal(discord.ui.Modal, title="🛰️ Pinggy Tunnel"):
    port = discord.ui.TextInput(
        label="Port inside the VPS to expose",
        default="80",
        placeholder="e.g. 80, 3000, 8080",
        max_length=5,
    )

    def __init__(self, container_name: str, node_id: int):
        super().__init__(timeout=300)
        self.container_name = container_name
        self.node_id = node_id

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            port = int(self.port.value.strip())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            return await interaction.followup.send(
                embed=create_error_embed("Invalid Port", "Port must be a number between 1 and 65535."), ephemeral=True)
        await interaction.followup.send(
            embed=create_info_embed("🛰️ Pinggy", "Starting Pinggy tunnel... (first time can take ~30s)"), ephemeral=True)
        try:
            link = await start_pinggy_tunnel(self.container_name, self.node_id, port)
            if not link:
                return await interaction.followup.send(embed=create_error_embed(
                    "Pinggy Failed",
                    "Could not get a Pinggy link. Check the VPS has internet access and a service is listening on that port."
                ), ephemeral=True)
            embed = create_success_embed(
                "🛰️ Pinggy Tunnel Ready",
                f"Port `{port}` of `{self.container_name}` is now public at:")
            add_field(embed, "Link", link, False)
            embed.set_footer(text="⚠️ Anyone with this link can reach that port. Click Pinggy again for a new link.")
            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as e:
            logger.error(f"Pinggy error for {self.container_name}: {e}", exc_info=True)
            await interaction.followup.send(embed=create_error_embed("Pinggy Error", str(e)[:500]), ephemeral=True)


class PortForwardModal(discord.ui.Modal, title="📡 Create Port Forward"):
    port = discord.ui.TextInput(
        label="Port inside the VPS",
        default="22",
        placeholder="e.g. 22 (SSH), 80 (HTTP), 25565 (Minecraft)",
        max_length=5,
    )

    def __init__(self, container_name: str, node_id: int, owner_id: str):
        super().__init__(timeout=300)
        self.container_name = container_name
        self.node_id = node_id
        self.owner_id = str(owner_id)

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            port = int(self.port.value.strip())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            return await interaction.followup.send(
                embed=create_error_embed("Invalid Port", "Port must be a number between 1 and 65535."), ephemeral=True)
        try:
            existing = None
            for f in get_user_forwards(self.owner_id):
                if f.get("vps_container") == self.container_name and int(f.get("vps_port", 0)) == port:
                    existing = f
                    break
            if existing:
                host_port = int(existing["host_port"])
                created = False
            else:
                host_port = await create_port_forward(self.owner_id, self.container_name, port, self.node_id)
                created = True
            if not host_port:
                return await interaction.followup.send(
                    embed=create_error_embed("Port Forward Failed", "No free host port could be allocated."), ephemeral=True)
            embed = create_success_embed(
                "📡 Port Forward Ready",
                f"`{YOUR_SERVER_IP}:{host_port}` → `{self.container_name}:{port}`")
            add_field(embed, "Address", f"`{YOUR_SERVER_IP}:{host_port}`", True)
            add_field(embed, "VPS Port", f"`{port}`", True)
            add_field(embed, "Status", "♻️ Existing forward reused" if not created else "✅ New forward created", True)
            forwards = [f for f in get_user_forwards(self.owner_id) if f.get("vps_container") == self.container_name]
            if forwards:
                listing = "\n".join(
                    f"`{YOUR_SERVER_IP}:{f['host_port']}` → VPS:{f['vps_port']}" for f in forwards[:12])
                add_field(embed, "All forwards for this VPS", listing, False)
            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as e:
            logger.error(f"Port forward error for {self.container_name}: {e}", exc_info=True)
            await interaction.followup.send(embed=create_error_embed("Port Forward Error", str(e)[:500]), ephemeral=True)



# ═══════════════════════════════════════════════════════════════════════════
# ZENXCLOUD HELP (paginated) + zen* command aliases + advanced fetchers
# ═══════════════════════════════════════════════════════════════════════════

HELP_BRAND_FOOTER = f"ZENXCLOUD v{BOT_VERSION} • Modified by @nova.phantom.361735"


class HelpView(discord.ui.View):
    """Two-page ZenXCloud help menu."""

    def __init__(self, ctx, page: int = 0):
        super().__init__(timeout=300)
        self.ctx = ctx
        self.embeds = [self._page_getting_started(), self._page_features()]
        self.page = max(0, min(int(page), len(self.embeds) - 1))
        self._sync_buttons()

    # ── pages ────────────────────────────────────────────────────────────
    def _base_embed(self, subtitle: str, description: str) -> discord.Embed:
        embed = discord.Embed(
            title=f"ZENXCLOUD · {subtitle}",
            description=description,
            color=COLOR_PRIMARY,
        )
        try:
            embed.set_thumbnail(url=BOT_THUMBNAIL_URL or get_bot_logo_url())
        except Exception:
            pass
        return embed

    def _page_getting_started(self) -> discord.Embed:
        embed = self._base_embed(
            "Getting started",
            "First steps, self-service creation and your daily commands.\n\n"
            f"New here? `{PREFIX}vps create` gives you a server in about a minute.",
        )
        entries = [
            (ZN_E["hosting"], "help", "This menu — browse or search every command (A-Z)"),
            (ZN_E["zapp"], "quickhelp", "One-screen cheat sheet of the essentials"),
            (ZN_E["ping"], "ping", "Check bot latency and status"),
            (ZN_E["clock"], "uptime", "Host uptime, load average and resource bars"),
            (ZN_E["zenlogo"], "about", "Bot version and statistics (typewriter intro)"),
            (ZN_E["nametag"], "myinfo [@user]", "Info about a user or the bot"),
            (ZN_E["rgnodes_deploy"], "vps create", "Deploy your own VPS (self-service)"),
            (ZN_E["rgnodes_vps"], "vps info", "Your servers, specs and expiry"),
        ]
        for emoji, name, desc in entries:
            embed.add_field(name=f"{emoji}  {name}", value=desc, inline=False)
        embed.set_footer(text=f"{HELP_BRAND_FOOTER} • Page 1/2")
        return embed

    def _page_features(self) -> discord.Embed:
        embed = self._base_embed(
            "Commands & features",
            "Invite rewards, full VPS control, tickets and live data fetchers.\n\n"
            f"Tip: `{PREFIX}help <word>` searches every command.",
        )
        entries = [
            (ZN_E["gift"], "plans", "Invite reward tiers — 1 to 22 invites (MAX tier)"),
            (ZN_E["purchase"], "redeem", "Claim your free invite VPS (role required)"),
            (ZN_E["link"], "invites", "Your invite count, current plan and next tier"),
            (ZN_E["rgnodes_server"], "vps info", "Your servers, specs, live usage and expiry"),
            (ZN_E["rgnodes_docker"], "manage", "Full panel — start, stop, restart, SSH, SSHX, Pinggy, Cloudflared, ports, backup, password"),
            (ZN_E["network"], "fetch <user|vps|host|node|invites|all>", "Advanced live data fetchers"),
            (ZN_E["ticket"], "ticket", "Open a private support ticket"),
        ]
        for emoji, name, desc in entries:
            embed.add_field(name=f"{emoji}  {name}", value=desc, inline=False)
        embed.set_footer(text=f"{HELP_BRAND_FOOTER} • Page 2/2")
        return embed

    # ── navigation ───────────────────────────────────────────────────────
    def _sync_buttons(self):
        self.clear_items()
        prev_btn = discord.ui.Button(
            label="◀ Previous", style=discord.ButtonStyle.secondary,
            disabled=self.page <= 0, row=0,
        )
        indicator = discord.ui.Button(
            label=f"Page {self.page + 1}/{len(self.embeds)}",
            style=discord.ButtonStyle.primary, disabled=True, row=0,
        )
        next_btn = discord.ui.Button(
            label="Next ▶", style=discord.ButtonStyle.secondary,
            disabled=self.page >= len(self.embeds) - 1, row=0,
        )
        prev_btn.callback = self._prev
        next_btn.callback = self._next
        self.add_item(prev_btn)
        self.add_item(indicator)
        self.add_item(next_btn)

    async def _guard(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message(
                embed=create_error_embed("Not Your Menu", "Run the command yourself to browse help."),
                ephemeral=True,
            )
            return False
        return True

    async def _prev(self, interaction: discord.Interaction):
        if not await self._guard(interaction):
            return
        self.page = max(0, self.page - 1)
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.embeds[self.page], view=self)

    async def _next(self, interaction: discord.Interaction):
        if not await self._guard(interaction):
            return
        self.page = min(len(self.embeds) - 1, self.page + 1)
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.embeds[self.page], view=self)


async def zn_parse_member(ctx, target):
    if not target:
        return ctx.author
    try:
        return await commands.MemberConverter().convert(ctx, target)
    except commands.BadArgument:
        return None


@bot.command(name='myinfo', aliases=['whoami'])
async def zen_info(ctx, target: str = None):
    """Compact user/bot info card."""
    member = await zn_parse_member(ctx, target) if target else ctx.author
    if member is None:
        return await ctx.send(embed=create_error_embed("User Not Found", "Mention a user or give their ID."))
    uid = str(member.id)
    is_staff = (
        str(ctx.author.id) == str(MAIN_ADMIN_ID)
        or str(ctx.author.id) in admin_data.get("admins", [])
        or zn_member_has_owner_role(ctx.author)
    )
    if uid != str(ctx.author.id) and not is_staff:
        return await ctx.send(embed=create_error_embed("Access Denied", "You can only view your own info."))
    vps_list = vps_data.get(uid, [])
    invites = await zn_get_invite_count(ctx.guild, member.id) if ctx.guild else 0
    tier = zn_tier_for_invites(invites)
    nxt = zn_next_tier(invites)
    joined = member.joined_at.strftime("%Y-%m-%d") if getattr(member, "joined_at", None) else "Unknown"
    embed = create_info_embed(
        "👤 User Info",
        f"**Name:** `{member}`\n"
        f"**ID:** `{member.id}`\n"
        f"**Joined:** `{joined}`\n"
        f"**VPS:** `{len(vps_list)}`\n"
        f"**Invites:** `{invites}`\n"
        f"**Invite plan:** `{tier['invites'] if tier else 0}` invites\n"
        f"**Next tier:** `{nxt['invites'] if nxt else 'MAX'}`",
    )
    await ctx.send(embed=embed)


@bot.group(name='vps', invoke_without_command=True)
async def zen_vps_group(ctx):
    """Self-service VPS commands."""
    embed = create_info_embed(
        "🖥️ VPS",
        f"**`{PREFIX}vps create`** — deploy a free invite VPS\n"
        f"**`{PREFIX}vps info`** — your servers, specs and expiry\n"
        f"**`{PREFIX}vps manage`** — open the control panel\n\n"
        f"See `{PREFIX}help` for everything else.",
    )
    await ctx.send(embed=embed)


@zen_vps_group.command(name='create', aliases=['deploy', 'new'])
async def zen_vps_create(ctx):
    """Deploy a VPS through the invite plan flow."""
    await zn_redeem.callback(ctx)


@zen_vps_group.command(name='info', aliases=['list', 'mine'])
async def zen_vps_info(ctx):
    """List your VPS with specs and expiry."""
    await my_vps.callback(ctx)


@zen_vps_group.command(name='manage', aliases=['panel'])
async def zen_vps_manage(ctx):
    """Open the full manage panel."""
    await manage_vps_legacy.callback(ctx)


@bot.command(name='fetch')
async def zen_fetch(ctx, what: str = 'all', target: str = None):
    """Advanced live data fetchers: user, vps, host, node, invites, all."""
    what = (what or 'all').lower()
    uid = str(ctx.author.id)
    is_staff = (
        uid == str(MAIN_ADMIN_ID)
        or uid in admin_data.get("admins", [])
        or zn_member_has_owner_role(ctx.author)
    )

    if what in ('host', 'system', 'server'):
        try:
            hs = await get_host_stats(1)
        except Exception as e:
            return await ctx.send(embed=create_error_embed("Host Fetch Failed", str(e)[:500]))
        cpu = float(hs.get("cpu") or 0.0)
        ram = float(hs.get("ram") or 0.0)
        disk = hs.get("disk", "Unknown")
        load = "Unknown"
        try:
            load = " · ".join(f"{x:.2f}" for x in os.getloadavg())
        except Exception:
            pass
        embed = create_info_embed("🛰️ Host Fetch", f"**Uptime:** {get_uptime()}\n**Load average:** `{load}`")
        add_field(embed, "CPU", f"{create_progress_bar(cpu)}", True)
        add_field(embed, "RAM", f"{create_progress_bar(ram)}", True)
        add_field(embed, "Disk", str(disk), True)
        return await ctx.send(embed=embed)

    if what in ('node', 'nodes'):
        if not is_staff:
            return await ctx.send(embed=create_error_embed("Access Denied", "Node fetchers are admin-only."))
        nodes = get_nodes()
        if not nodes:
            return await ctx.send(embed=create_info_embed("🌐 Nodes", "No nodes configured."))
        lines = []
        for n in nodes:
            used = get_current_vps_count(int(n["id"]))
            cap = int(n.get("total_vps") or 0)
            kind = "🏠 local" if n.get("is_local") else "🌍 remote"
            loc = n.get("location") or "—"
            lines.append(
                f"**#{n['id']} {n.get('name', 'node')}** — {kind} · `{loc}`\n"
                f"VPS `{used}/{cap}`"
            )
        return await ctx.send(embed=create_info_embed("🌐 Node Fetcher", "\n\n".join(lines)))

    if what in ('user', 'member'):
        member = await zn_parse_member(ctx, target) if target else ctx.author
        if member is None:
            return await ctx.send(embed=create_error_embed("User Not Found", "Mention a user or give their ID."))
        if str(member.id) != uid and not is_staff:
            return await ctx.send(embed=create_error_embed("Access Denied", "You can only fetch your own profile."))
        vps_list = vps_data.get(str(member.id), [])
        invites = await zn_get_invite_count(ctx.guild, member.id) if ctx.guild else 0
        tier = zn_tier_for_invites(invites)
        embed = create_info_embed(
            "👤 User Fetcher",
            f"**User:** {member.mention} (`{member.id}`)\n"
            f"**VPS:** `{len(vps_list)}`\n"
            f"**Invites:** `{invites}`\n"
            f"**Plan:** `{tier['invites'] if tier else 0}` invites",
        )
        roles = [r.mention for r in getattr(member, "roles", []) if r.name != "@everyone"][:10]
        if roles:
            add_field(embed, "Roles", " ".join(roles), False)
        return await ctx.send(embed=embed)

    if what in ('invites', 'invite'):
        member = await zn_parse_member(ctx, target) if target else ctx.author
        if member is None:
            return await ctx.send(embed=create_error_embed("User Not Found", "Mention a user or give their ID."))
        if str(member.id) != uid and not is_staff:
            return await ctx.send(embed=create_error_embed("Access Denied", "You can only fetch your own invites."))
        count = await zn_get_invite_count(ctx.guild, member.id) if ctx.guild else 0
        tier = zn_tier_for_invites(count)
        nxt = zn_next_tier(count)
        claim = zn_get_claim(member.id)
        embed = create_info_embed(
            "📨 Invite Fetcher",
            f"**User:** {member.mention}\n"
            f"**Invites:** `{count}`\n"
            f"**Plan:** `{tier['invites'] if tier else 0}` invites\n"
            f"**Next tier:** `{nxt['invites'] if nxt else 'MAX'}`"
            + (f"\n**Claimed VPS:** `{claim['container_name']}`" if claim else ""),
        )
        add_field(embed, "All tiers", zn_tier_lines(count), False)
        return await ctx.send(embed=embed)

    if what in ('vps', 'server', 'container'):
        if not target:
            return await ctx.send(embed=create_error_embed("Usage", f"`{PREFIX}fetch vps <vps-id|container-name>`"))
        owner, item, error = find_owned_vps(ctx, target)
        if error:
            return await ctx.send(embed=create_error_embed("VPS Fetch Failed", error))
        node_id = int(item.get("node_id", 1))
        try:
            stats = await get_container_stats(item["container_name"], node_id)
        except Exception as e:
            stats = {}
            logger.debug(f"fetch vps stats failed: {e}")
        ram_s, cpu_s, disk_s = await zn_resolve_allocation(item)
        ram_obj = stats.get("ram") or {}
        ram_pct = float(ram_obj.get("pct") or 0.0) if isinstance(ram_obj, dict) else 0.0
        cpu_pct = float(stats.get("cpu") or 0.0)
        node = get_node(node_id) or {}
        embed = create_info_embed(
            "🖥️ VPS Fetcher",
            f"**Container:** `{item['container_name']}`\n"
            f"**Owner:** <@{owner}>\n"
            f"**Node:** {node.get('name', node_id)}\n"
            f"**Status:** `{stats.get('status', item.get('status', 'unknown'))}`\n"
            f"**Plan:** {ram_s} RAM · {cpu_s} vCPU · {disk_s} disk\n"
            f"**Suspended:** {'⚠️ yes' if item.get('suspended') else '✅ no'}",
        )
        add_field(embed, "CPU", create_progress_bar(cpu_pct), True)
        add_field(embed, "RAM", create_progress_bar(ram_pct), True)
        add_field(embed, "Uptime", str(stats.get("uptime") or "Unknown"), True)
        return await ctx.send(embed=embed)

    # all / digest
    try:
        hs = await get_host_stats(1)
        cpu = float(hs.get("cpu") or 0.0)
        ram = float(hs.get("ram") or 0.0)
    except Exception:
        cpu = ram = 0.0
    my_vps_list = vps_data.get(uid, [])
    invites = await zn_get_invite_count(ctx.guild, ctx.author.id) if ctx.guild else 0
    tier = zn_tier_for_invites(invites)
    embed = create_info_embed(
        "📡 ZenFetcher · All",
        f"**Host CPU:** {create_progress_bar(cpu)}\n"
        f"**Host RAM:** {create_progress_bar(ram)}\n"
        f"**Your VPS:** `{len(my_vps_list)}`\n"
        f"**Your invites:** `{invites}` · **plan:** `{tier['invites'] if tier else 0}` invites\n\n"
        f"Use `{PREFIX}fetch user|vps|host|node|invites <target>` for detail.",
    )
    await ctx.send(embed=embed)



# Run the bot
if __name__ == "__main__":
    if not DISCORD_TOKEN or DISCORD_TOKEN == 'your_discord_bot_token_here':
        logger.error("❌ ERROR: No valid Discord token found!")
        logger.error("Please update your .env file with a valid Discord bot token.")
        logger.error("DISCORD_TOKEN in .env is currently set to: " + str(DISCORD_TOKEN))
        exit(1)
    try:
        bot.run(DISCORD_TOKEN)
    except discord.errors.LoginFailure as e:
        logger.error(f"❌ ERROR: Failed to login with Discord token: {e}")
        logger.error("Please check your DISCORD_TOKEN in the .env file.")
        exit(1)

