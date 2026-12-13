#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
  echo "Run as root: sudo bash uninstall.sh"
  exit 1
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "This will stop/remove the ZenXCloud bot service."
read -rp "Also remove Docker? [y/N]: " RM_DOCKER
read -rp "Also remove Incus? (DANGEROUS: deletes containers/VMs) [y/N]: " RM_INCUS
read -rp "Remove bot files in $ROOT_DIR? [y/N]: " RM_FILES

systemctl disable --now zenxcloud-bot 2>/dev/null || true
rm -f /etc/systemd/system/zenxcloud-bot.service
systemctl daemon-reload

if [[ "${RM_DOCKER:-N}" =~ ^[Yy]$ ]]; then
  systemctl disable --now docker 2>/dev/null || true
  apt-get remove -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin || true
fi

if [[ "${RM_INCUS:-N}" =~ ^[Yy]$ ]]; then
  echo "Removing Incus..."
  apt-get remove -y incus incus-base incus-client incus-ui-canonical || true
fi

if [[ "${RM_FILES:-N}" =~ ^[Yy]$ ]]; then
  rm -rf "$ROOT_DIR"
  echo "Files removed."
fi

echo "Uninstall complete."
