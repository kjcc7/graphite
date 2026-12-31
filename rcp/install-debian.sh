#!/usr/bin/env bash
# Instalacja RCP na Debianie 12/13 lub Ubuntu 24.04 (np. kontener LXC w Proxmoxie).
# Uruchom jako root. Ponowne uruchomienie aktualizuje program i zachowuje dane.
set -euo pipefail

REPO="${RCP_REPO:-https://github.com/kjcc7/graphite.git}"
BRANCH="${RCP_BRANCH:-claude/vibrant-brahmagupta-gyoys1}"
DIR=/opt/rcp
DATA=/var/lib/rcp

[ "$(id -u)" = 0 ] || { echo "Uruchom jako root."; exit 1; }
# Zabezpieczenie przed wklejeniem w powłoce samego Proxmoxa zamiast w kontenerze.
if command -v pveversion >/dev/null; then
  echo "To jest host Proxmox. Utwórz kontener LXC i uruchom instalator w jego konsoli."
  exit 1
fi

apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git python3-venv ca-certificates >/dev/null

id rcp >/dev/null 2>&1 || useradd --system --home-dir "$DATA" --shell /usr/sbin/nologin rcp
install -d -o rcp -g rcp -m 700 "$DATA"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
git clone -q --depth 1 --branch "$BRANCH" "$REPO" "$TMP/src"
install -d "$DIR"
rm -rf "$DIR/app"
cp -r "$TMP/src/rcp/app" "$TMP/src/rcp/requirements.txt" "$DIR/"
[ -x "$DIR/.venv/bin/python" ] || python3 -m venv "$DIR/.venv"
"$DIR/.venv/bin/python" -m pip install -q --disable-pip-version-check -r "$DIR/requirements.txt"

cat > /etc/systemd/system/rcp.service <<UNIT
[Unit]
Description=RCP - czas pracy
After=network-online.target
Wants=network-online.target

[Service]
User=rcp
WorkingDirectory=$DIR
Environment=RCP_DATA_DIR=$DATA PYTHONDONTWRITEBYTECODE=1
ExecStart=$DIR/.venv/bin/python -m app
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable -q rcp
systemctl restart rcp

for _ in $(seq 20); do
  [ -s "$DATA/admin_password.txt" ] && break
  sleep 1
done
systemctl is-active -q rcp || { journalctl -u rcp -n 30 --no-pager; exit 1; }
echo
echo "Gotowe. Na iPadzie otwórz:  http://$(hostname -I | awk '{print $1}'):8000"
echo "Użytkownik: admin"
echo "Hasło:      $(cat "$DATA/admin_password.txt")"
