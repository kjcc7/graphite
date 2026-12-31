"""Minimalny terminal ZKTeco po TCP – mówi prawdziwym protokołem, bez sprzętu.

Wzorowany na ZMM220_TFT z firmware 8.0.4.1: rozpoznawanie twarzy, pusta nazwa urządzenia,
72-bajtowe rekordy użytkowników i 40-bajtowe rekordy odbić.
"""
import socketserver
import struct
import threading
from datetime import datetime

from zk.base import ZK, make_commkey

OK, UNAUTH, DATA = 2000, 2005, 1501
SESSION = 4321


def encode_time(t: datetime) -> int:
    return ZK("127.0.0.1")._ZK__encode_time(t)


class FakeDevice:
    def __init__(self, comm_key=0):
        self.comm_key = comm_key
        self.users = []  # (uid, user_id, nazwa, karta)
        self.logs = []  # (user_id, datetime albo surowa liczba, status, punch)
        self.now = datetime.now
        self.commands = []
        self.drop_connections = 0
        device = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                device.serve(self.request)

        class Server(socketserver.ThreadingTCPServer):
            daemon_threads = True
            allow_reuse_address = True

        self.server = Server(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def serve(self, sock):
        while True:
            top = sock.recv(8, 0x100)  # MSG_WAITALL
            if len(top) < 8:
                return
            body = sock.recv(struct.unpack("<HHI", top)[2], 0x100)
            command, _, _, reply_id = struct.unpack("<4H", body[:8])
            self.commands.append(command)
            if self.drop_connections > 0:
                self.drop_connections -= 1
                return
            code, data = self.answer(command, body[8:])
            packet = struct.pack("<4H", code, 0, SESSION, reply_id) + data
            sock.sendall(struct.pack("<HHI", 0x5050, 0x7D82, len(packet)) + packet)

    def answer(self, command, data):
        if command == 1000:
            return (UNAUTH if self.comm_key else OK), b""
        if command == 1102:
            return (OK if data == make_commkey(self.comm_key, SESSION) else UNAUTH), b""
        if command == 11:
            key = data.rstrip(b"\0")
            values = {b"~DeviceName": b"", b"~SerialNumber": b"SN123", b"~Platform": b"ZMM220_TFT"}
            return OK, key + b"=" + values.get(key, b"") + b"\0"
        if command == 1100:
            return OK, b"Ver 8.0.4.1-20171116\0"
        if command == 201:
            return OK, struct.pack("<I", encode_time(self.now()))
        if command == 50:
            fields = [0] * 20
            fields[4], fields[8], fields[16] = len(self.users), len(self.logs), 100000
            return OK, struct.pack("23i", *fields, 2, 0, 400)  # + liczba twarzy
        if command == 1503:
            inner = struct.unpack("<h", data[1:3])[0]
            blob = self.user_blob() if inner == 9 else self.log_blob()
            return DATA, struct.pack("<I", len(blob)) + blob
        return OK, b""

    def user_blob(self):
        return b"".join(
            struct.pack("<HB8s24sIx7sx24s", uid, 0, b"", name.encode(), card, b"", user_id.encode())
            for uid, user_id, name, card in self.users
        )

    def log_blob(self):
        return b"".join(
            struct.pack("<H24sBIB8s", 0, user_id.encode(), status,
                        ts if isinstance(ts, int) else encode_time(ts), punch, b"")
            for user_id, ts, status, punch in self.logs
        )
