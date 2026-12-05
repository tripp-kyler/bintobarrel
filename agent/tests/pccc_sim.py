"""A pretend MicroLogix / SLC 500 for tests: EtherNet/IP with PCCC ("Execute PCCC", CIP service 0x4B), the way a
MicroLogix 1100 or 1400 answers on its Ethernet port.

It answers RegisterSession, Forward Open / Forward Close (unconnected, SendRRData), and PCCC requests sent either
unconnected or over the connection (SendUnitData): protected typed logical reads (CMD 0x0F, FNC 0xA2) of N, F, B,
L, T and C files, and the diagnostic status request. Anything that would change the PLC (any other PCCC
function) is refused and recorded in `writes`, so tests can prove the agent never sends one.

  sim = PCCCSim(("127.0.0.1", 0), {"N7": [585, 612], "F8": [58.5]})
  threading.Thread(target=sim.serve_forever, daemon=True).start()"""
import socketserver
import struct

TYPES = {0x89: "N", 0x85: "B", 0x86: "T", 0x87: "C", 0x84: "S", 0x8A: "F", 0x91: "L"}
SIZE = {"N": 2, "B": 2, "T": 6, "C": 6, "S": 2, "F": 4, "L": 4}
READ_FUNCTIONS = {0xA2}  # protected typed logical read with three address fields (data tables)
OTHER_READS = {0xA1, 0x68}  # two-field typed read (file directory), PLC-5 typed read: answered "no such address"


def pack_element(t, v):
    if t in ("N", "B", "S"):
        return struct.pack("<h", v)
    if t == "L":
        return struct.pack("<i", v)
    if t == "F":
        return struct.pack("<f", v)
    if t in ("T", "C"):  # control word, preset, accumulator
        ctl, pre, acc = v
        return struct.pack("<Hhh", ctl, pre, acc)
    raise ValueError(t)


class PCCCSim(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, addr, files, processor="1766-LEC"):
        self.files = files          # {"N7": [585, ...], "F8": [...], "T4": [(ctl, pre, acc)], ...}
        self.processor = processor
        self.writes = []            # every request that would have changed something
        self.requests = []          # (file, element, bytes) of every read, to check batching
        super().__init__(addr, Handler)


class Handler(socketserver.BaseRequestHandler):
    def recv(self, n):
        buf = b""
        while len(buf) < n:
            c = self.request.recv(n - len(buf))
            if not c:
                raise ConnectionError
            buf += c
        return buf

    def reply(self, cmd, session, context, data):
        self.request.sendall(struct.pack("<HHII8sI", cmd, len(data), session, 0, context, 0) + data)

    def pccc(self, req):
        """req is the Execute PCCC request data: requester id, then CMD STS TNS FNC ..."""
        rid_len = req[0]
        rid, p = req[:rid_len], req[rid_len:]
        cmd, _sts, tns = p[0], p[1], p[2:4]
        fnc = p[4] if len(p) > 4 else None
        srv = self.server
        if cmd == 0x0F and fnc in READ_FUNCTIONS:
            size, file_no, ftype, elem, _sub = p[5], p[6], p[7], p[8], p[9]
            t = TYPES.get(ftype)
            data = srv.files.get(f"{t}{file_no}") if t else None
            srv.requests.append((f"{t}{file_no}", elem, size))
            if data is None or elem >= len(data):
                return rid + bytes([cmd | 0x40, 0x10]) + tns  # illegal address
            out = b"".join(pack_element(t, v) for v in data[elem:])[:size]
            if len(out) < size:
                return rid + bytes([cmd | 0x40, 0x10]) + tns
            return rid + bytes([cmd | 0x40, 0x00]) + tns + out
        if cmd == 0x0F and fnc in OTHER_READS:
            srv.requests.append(("other read", fnc, 0))
            return rid + bytes([cmd | 0x40, 0x10]) + tns
        if cmd == 0x06 and fnc == 0x03:  # diagnostic status: processor type at bytes 5..15
            return rid + bytes([cmd | 0x40, 0x00]) + tns + b"\x00" * 5 + srv.processor.ljust(11).encode()
        srv.writes.append((cmd, fnc))
        return rid + bytes([cmd | 0x40, 0x10]) + tns

    def cip(self, cip):
        service, psize = cip[0], cip[1]
        req = cip[2 + 2 * psize:]
        if service in (0x54, 0x5B):  # (large) forward open
            t_o = req[6:10]
            serial, vendor, orig = req[10:12], req[12:14], req[14:18]
            body = b"\x01\x00\x01\x00" + t_o + serial + vendor + orig + b"\x00\x40\x20\x00" * 2 + b"\x00\x00"
            return bytes([service | 0x80, 0, 0, 0]) + body
        if service == 0x4E:  # forward close
            return bytes([0xCE, 0, 0, 0]) + req[2:10] + b"\x00\x00"
        if service == 0x4B:  # execute PCCC
            return bytes([0xCB, 0, 0, 0]) + self.pccc(req)
        return bytes([service | 0x80, 0, 0x08, 0])  # service not supported

    def handle(self):
        try:
            while True:
                cmd, length, session, _st, context, _opt = struct.unpack("<HHII8sI", self.recv(24))
                data = self.recv(length)
                if cmd == 0x65:  # register session
                    self.reply(0x65, 0x1234, context, data[:4])
                elif cmd == 0x66:  # unregister session
                    return
                elif cmd == 0x6F:  # SendRRData (unconnected)
                    items, off = struct.unpack("<H", data[6:8])[0], 8
                    payload = b""
                    for _ in range(items):
                        typ, ln = struct.unpack("<HH", data[off:off + 4])
                        if typ == 0xB2:
                            payload = data[off + 4:off + 4 + ln]
                        off += 4 + ln
                    r = self.cip(payload)
                    self.reply(0x6F, session, context, b"\x00" * 6 + struct.pack("<HHHHH", 2, 0, 0, 0xB2, len(r)) + r)
                elif cmd == 0x70:  # SendUnitData (connected)
                    off, conn, payload = 8, b"\x00" * 4, b""
                    for _ in range(struct.unpack("<H", data[6:8])[0]):
                        typ, ln = struct.unpack("<HH", data[off:off + 4])
                        if typ == 0xA1:
                            conn = data[off + 4:off + 8]
                        elif typ == 0xB1:
                            payload = data[off + 4:off + 4 + ln]
                        off += 4 + ln
                    seq, r = payload[:2], self.cip(payload[2:])
                    body = b"\x00" * 6 + struct.pack("<HHH", 2, 0xA1, 4) + conn + struct.pack("<HH", 0xB1, len(r) + 2) + seq + r
                    self.reply(0x70, session, context, body)
                else:
                    self.reply(cmd, session, context, b"")
        except (ConnectionError, OSError, struct.error):
            return
