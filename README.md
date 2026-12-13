# ZenXCloud Discord VPS Bot

Discord bot for managing VPS hosting on Incus (LXC containers / KVM VMs) with Docker VPS support, admin panel, tickets, anti-abuse, and paid/free plan flows.

## Quick Install (1 command)

```bash
sudo bash install.sh
```

The installer will ask for:
- Discord bot token
- Main admin user ID
- Owner/admin IDs
- Command prefix (default `zc?`)
- Server public IP
- Logo URL/path (optional)
- Tunnel/public URL (optional)
- Payment UPI (optional)

It can install:
- **LXC/Incus** (containers + KVM VM support when `/dev/kvm` is available)
- **Docker**
- **Both** (recommended)

It also sets up the Python venv, `.env`, and a `systemd` service (`zenxcloud-bot`).

## Manual Install

```bash
apt update && apt install -y python3 python3-venv python3-pip git curl
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env
python3 bot.py
```

## LXC / KVM / Docker

- **LXC container VPS**: managed by Incus (`incus`)
- **KVM VM VPS**: managed by Incus VM (`incus --vm`) — requires host KVM support (`/dev/kvm`)
- **Docker VPS**: Incus container with nesting enabled so Docker can run inside

The bot create command supports: `lxc`, `kvm`, `docker`.

## Emoji Upload (optional)

Put images in `./emojis/` (png/jpg/gif/webp, <=256KB), then:

```bash
python3 emoji_uploader.py --token YOUR_BOT_TOKEN --guild YOUR_GUILD_ID --dir ./emojis
```

Or choose the emoji upload option during `install.sh`.

## Uninstall

```bash
sudo bash uninstall.sh
```

## Service

```bash
systemctl status zenxcloud-bot
journalctl -u zenxcloud-bot -f
systemctl restart zenxcloud-bot
```

## Security

- Never commit `.env` or `vps.db`.
- Rotate any bot token/password that was shared publicly.
