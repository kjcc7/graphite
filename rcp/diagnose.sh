#!/usr/bin/env bash
# Diagnoza połączenia z zegarem. Niczego nie zmienia; nie pokazuje hasła ani klucza.
cd "${RCP_DIR:-/opt/rcp}" || exit 1
export RCP_DATA_DIR="${RCP_DATA_DIR:-/var/lib/rcp}" PYTHONDONTWRITEBYTECODE=1
"${RCP_PYTHON:-.venv/bin/python}" - <<'PY'
import logging, socket, subprocess
logging.disable(logging.CRITICAL)
from app.config import store
from app.device import ZkDeviceClient

s = store.get()
ip, port = s.device_ip, s.device_port
print("=== DIAGNOZA ZEGARA ===")
print(f"Adres w aplikacji: {ip}:{port}, symulator: {'TAK' if s.mock_mode else 'nie'}, "
      f"Comm Key: {'ustawiony' if s.comm_key else '0'}")
try:
    socket.create_connection((ip, port), 4).close()
    print("1. Port:  otwarty")
except OSError as exc:
    print(f"1. Port:  NIE ODPOWIADA ({exc})")
try:
    line = subprocess.run(["ip", "neigh", "show", ip], capture_output=True, text=True).stdout
    mac = line.split("lladdr ")[1].split()[0] if "lladdr " in line else "brak (nic nie odpowiada pod tym adresem)"
except OSError:
    mac = "nie można sprawdzić"
print(f"2. MAC:   {mac}")
for number, proto in ((3, "tcp"), (4, "udp")):
    try:
        info = ZkDeviceClient(s.model_copy(update={"device_protocol": proto, "device_timeout": 5})).info()
        print(f"{number}. {proto.upper()}:   DZIAŁA, {info.platform}, logów: {info.logs}")
    except Exception as exc:
        print(f"{number}. {proto.upper()}:   BŁĄD: {exc}")
print("=== KONIEC ===")
PY
