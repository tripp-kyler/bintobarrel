"""Modbus TCP: temperature modules, meters and PLCs that speak Modbus. This client only knows the four Modbus
read commands (01 coils, 02 discrete inputs, 03 holding registers, 04 input registers); it can't send a write.

address: "10.0.5.40" or "10.0.5.40:502". Options: {"unit": 1}.
Tags: "hr:100" (holding register 100, counting from 0), "ir:5", "co:3", "di:7", or the classic 40101 / 30006
/ 00004 / 10008 style (counting from 1). Add a type for values longer than one register:
"hr:100:float", "hr:100:int32", "hr:100:uint32", "hr:100:int16" (default uint16), and ":ws" if the device
sends the low word first, e.g. "hr:100:float:ws"."""
import socket
import struct
import threading

from . import Driver, ReadError

TABLES = {"co": 1, "di": 2, "hr": 3, "ir": 4}
CLASSIC = {"0": "co", "1": "di", "3": "ir", "4": "hr"}
WORDS = {"uint16": 1, "int16": 1, "uint32": 2, "int32": 2, "float": 2, "float32": 2, "bool": 1}


def parse(tag):
    """'hr:100:float:ws' -> ('hr', 100, 'float', True). Raises ValueError on anything else."""
    parts = tag.strip().lower().split(":")
    if parts[0].isdigit() and len(parts[0]) in (5, 6):  # 40101 -> hr:100
        table, addr = CLASSIC.get(parts[0][0]), int(parts[0][1:]) - 1
        rest = parts[1:]
    else:
        table, addr, rest = parts[0], int(parts[1]) if len(parts) > 1 else -1, parts[2:]
    if table not in TABLES or addr < 0 or addr > 65535:
        raise ValueError(f"Not a Modbus address: {tag}")
    typ = next((p for p in rest if p in WORDS), "bool" if table in ("co", "di") else "uint16")
    return table, addr, typ, "ws" in rest


class ModbusDriver(Driver):
    def __init__(self, address, options=None):
        super().__init__(address, options)
        host, _, port = address.strip().partition(":")
        self.host, self.port = host, int(port or self.options.get("port", 502))
        self.unit = int(self.options.get("unit", 1))
        self.timeout = float(self.options.get("timeout", 5))
        self.sock = None
        self.tid = 0
        self.lock = threading.Lock()

    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)

    def _request(self, fn, addr, count):
        if fn not in (1, 2, 3, 4):  # read commands only, always
            raise PermissionError("The Bin to Bottle agent only reads from equipment.")
        with self.lock:
            self.tid = (self.tid + 1) % 65536
            pdu = struct.pack(">BHH", fn, addr, count)
            self.sock.sendall(struct.pack(">HHHB", self.tid, 0, len(pdu) + 1, self.unit) + pdu)
            head = self._recv(7)
            tid, proto, length, _unit = struct.unpack(">HHHB", head)
            body = self._recv(length - 1)
            if tid != self.tid or proto != 0:
                raise ConnectionError("Modbus reply out of step")
            if body[0] & 0x80:
                raise ReadError(f"Modbus exception {body[1]}")
            return body[2:2 + body[1]]

    def _recv(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("Modbus device closed the connection")
            buf += chunk
        return buf

    def read(self, tags):
        out = {}
        for t in tags:
            try:
                table, addr, typ, ws = parse(t)
                fn = TABLES[table]
                if fn in (1, 2):
                    out[t] = bool(self._request(fn, addr, 1)[0] & 1)
                    continue
                raw = self._request(fn, addr, WORDS[typ])
                if WORDS[typ] == 2 and ws:
                    raw = raw[2:4] + raw[0:2]
                fmt = {"uint16": ">H", "int16": ">h", "bool": ">H", "uint32": ">I", "int32": ">i", "float": ">f", "float32": ">f"}[typ]
                out[t] = struct.unpack(fmt, raw)[0]
            except (ValueError, ReadError) as e:
                out[t] = ReadError(str(e))
        return out

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            finally:
                self.sock = None
