#!/bin/bash
set -e

# BotC Stream Deck - One-time setup for Wi-Fi Setup Hotspot & Portal
# Run directly on the Raspberry Pi as the normal user (e.g. botc):
#   ./deploy/setup-wifi-portal.sh

if [ "$EUID" -eq 0 ]; then
    echo "Bitte NICHT als root/sudo ausführen! Führe das Skript als normaler Benutzer (z.B. botc) aus."
    exit 1
fi

echo "--> 1. Installiere dnsmasq-base (für NetworkManager Hotspot DHCP)..."
sudo apt update
sudo apt install -y dnsmasq-base

echo "--> 2. Konfiguriere passwortlose sudo-Rechte für nmcli & rfkill..."
NMCLI_BIN="$(command -v nmcli || echo /usr/bin/nmcli)"
RFKILL_BIN="$(command -v rfkill || echo /usr/sbin/rfkill)"

SUDOERS_TMP="$(mktemp)"
trap 'rm -f "$SUDOERS_TMP"' EXIT
echo "$USER ALL=(ALL) NOPASSWD: $NMCLI_BIN, $RFKILL_BIN" > "$SUDOERS_TMP"

sudo install -m 0440 "$SUDOERS_TMP" /etc/sudoers.d/botc-wifi
sudo visudo -cf /etc/sudoers.d/botc-wifi

echo "--> Fertig! Starte bei Bedarf den Dienst neu: systemctl --user restart botc-deck.service"
