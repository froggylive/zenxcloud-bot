#!/usr/bin/env bash
set -euo pipefail

# ZenXCloud installer (Ubuntu/Debian)
# Usage: sudo bash install.sh

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
info(){ echo -e "${GREEN}[+]${NC} $*"; }
warn(){ echo -e "${YELLOW}[!]${NC} $*"; }
err(){ echo -e "${RED}[x]${NC} $*"; }

if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
  err "Run as root: sudo bash install.sh"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd 2>/dev/null || pwd)"
if [[ -f "$SCRIPT_DIR/bot.py" && -f "$SCRIPT_DIR/requirements.txt" ]]; then
  ROOT_DIR="$SCRIPT_DIR"
else
  REPO_URL="https://github.com/froggylive/zenxcloud-bot.git"
  ROOT_DIR="/opt/zenxcloud-bot"
  echo "[+] Cloning ZenXCloud to $ROOT_DIR ..."
  apt-get update -y >/dev/null 2>&1 || true
  apt-get install -y git >/dev/null 2>&1 || true
  if [[ -d "$ROOT_DIR/.git" ]]; then
    git -C "$ROOT_DIR" pull --ff-only || true
  else
    git clone "$REPO_URL" "$ROOT_DIR"
  fi
fi
cd "$ROOT_DIR"

echo ""
echo "============================================="
echo "        ZenXCloud Bot Installer"
echo "============================================="
echo ""

read -rp "Discord Bot Token: " DISCORD_TOKEN
read -rp "Main Admin User ID: " MAIN_ADMIN_ID
read -rp "Owner/Admin User IDs (comma separated, optional): " OWNER_USER_IDS
read -rp "Command Prefix [zc?]: " COMMAND_PREFIX
COMMAND_PREFIX=${COMMAND_PREFIX:-zc?}
read -rp "Server public IP (for SSH command display) [127.0.0.1]: " YOUR_SERVER_IP
YOUR_SERVER_IP=${YOUR_SERVER_IP:-127.0.0.1}
read -rp "Bot logo URL or local path (optional): " LOGO_INPUT
read -rp "Tunnel/Panel public URL (optional, shown to users): " TUNNEL_URL
read -rp "Payment UPI (optional): " PAYMENT_UPI
read -rp "Bot name [ZenXCloud]: " BOT_NAME
BOT_NAME=${BOT_NAME:-ZenXCloud}

echo ""
echo "Install options:"
echo "  1) Install LXC/Incus (containers)"
echo "  2) Install Docker"
echo "  3) Install both (LXC/Incus + Docker)"
echo "  4) Skip runtime install (bot only)"
read -rp "Choose [3]: " INSTALL_OPT
INSTALL_OPT=${INSTALL_OPT:-3}

info "Installing system packages..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3 python3-venv python3-pip git curl ca-certificates rsync sqlite3 openssh-client jq

install_incus() {
  info "Installing Incus..."
  if ! command -v incus >/dev/null 2>&1; then
    curl -fsSL https://pkgs.zabbly.com/get/incus-stable | bash
    apt-get install -y incus || apt-get install -y incus-base || true
  fi
  if command -v incus >/dev/null 2>&1; then
    info "Initializing Incus..."
    incus admin init --auto || true
    incus storage list >/dev/null 2>&1 || true
    incus storage show default >/dev/null 2>&1 || incus storage create default dir || true
    incus network show incusbr0 >/dev/null 2>&1 || incus network create incusbr0 ipv4.address=10.52.192.1/24 ipv4.nat=true ipv6.address=none || true
    incus profile device show default 2>/dev/null | grep -q "root:" || incus profile device add default root disk path=/ pool=default || true
    incus profile device show default 2>/dev/null | grep -q "eth0:" || incus profile device add default eth0 nic network=incusbr0 name=eth0 || true
    info "Incus ready."
  else
    warn "Incus install failed; you can retry later."
  fi
}

install_docker() {
  info "Installing Docker..."
  if ! command -v docker >/dev/null 2>&1; then
    curl -fsSL https://get.docker.com | sh
  fi
  systemctl enable --now docker || true
  info "Docker ready."
}

case "$INSTALL_OPT" in
  1) install_incus ;;
  2) install_docker ;;
  3) install_incus; install_docker ;;
  4) info "Skipping runtime install." ;;
  *) warn "Unknown option, skipping runtime install." ;;
esac

info "Setting up Python venv..."
python3 -m venv venv
. venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

info "Writing .env..."
if [[ ! -f .env ]]; then
  cp .env.example .env
fi

set_env() {
  local key="$1" value="$2"
  python3 - "$key" "$value" <<'PY'
import sys, re
from pathlib import Path
key, value = sys.argv[1], sys.argv[2]
p = Path('.env')
s = p.read_text() if p.exists() else ''
pat = re.compile(rf'^{re.escape(key)}=.*$', re.M)
line = f"{key}={value}"
if pat.search(s):
    s = pat.sub(line, s)
else:
    s = (s.rstrip() + '\n' + line + '\n') if s.strip() else (line + '\n')
p.write_text(s)
PY
}

set_env DISCORD_TOKEN "$DISCORD_TOKEN"
set_env MAIN_ADMIN_ID "$MAIN_ADMIN_ID"
set_env OWNER_USER_IDS "$OWNER_USER_IDS"
set_env COMMAND_PREFIX "$COMMAND_PREFIX"
set_env YOUR_SERVER_IP "$YOUR_SERVER_IP"
set_env BOT_NAME "$BOT_NAME"
set_env PAYMENT_UPI "${PAYMENT_UPI:-Ask admin in ticket}"
[[ -n "${TUNNEL_URL:-}" ]] && set_env TUNNEL_URL "$TUNNEL_URL"

# Logo
if [[ -n "${LOGO_INPUT:-}" ]]; then
  if [[ "$LOGO_INPUT" =~ ^https?:// ]]; then
    info "Downloading logo..."
    curl -fsSL "$LOGO_INPUT" -o zenxcloud_logo.gif || warn "Logo download failed."
  elif [[ -f "$LOGO_INPUT" ]]; then
    cp "$LOGO_INPUT" zenxcloud_logo.gif
  else
    warn "Logo path/URL not found."
  fi
fi

chmod 600 .env

info "Creating systemd service..."
SERVICE_USER="root"
SERVICE_WORKDIR="$ROOT_DIR"
cat > /etc/systemd/system/zenxcloud-bot.service <<SERVICE
[Unit]
Description=ZenXCloud Discord Bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${SERVICE_USER}
WorkingDirectory=${SERVICE_WORKDIR}
ExecStart=${SERVICE_WORKDIR}/venv/bin/python ${SERVICE_WORKDIR}/bot.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
SERVICE

systemctl daemon-reload
systemctl enable --now zenxcloud-bot

echo ""
read -rp "Upload custom emojis to a Discord server now? [y/N]: " DO_EMOJI
DO_EMOJI=${DO_EMOJI:-N}
if [[ "$DO_EMOJI" =~ ^[Yy]$ ]]; then
  read -rp "Guild/Server ID to upload emojis to: " GUILD_ID
  if [[ -n "${GUILD_ID:-}" ]]; then
    info "Running emoji uploader..."
    . venv/bin/activate
    python3 emoji_uploader.py --token "$DISCORD_TOKEN" --guild "$GUILD_ID" --dir ./emojis || warn "Emoji upload failed."
  fi
fi

echo ""
info "Install complete."
echo "  Service: systemctl status zenxcloud-bot"
echo "  Logs:    journalctl -u zenxcloud-bot -f"
echo "  Bot dir: $ROOT_DIR"
echo ""
warn "Security: revoke any tokens/passwords you shared in chat."
