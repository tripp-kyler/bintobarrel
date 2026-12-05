"""Allen-Bradley MicroLogix, SLC 500 and PLC-5 over EtherNet/IP (PCCC), by data-table address.

address: the PLC's IP address, e.g. "10.0.5.30". MicroLogix 1100 and 1400 and SLC 5/05 have Ethernet built in;
a MicroLogix 1000, 1200 or 1500 needs a 1761-NET-ENI on its serial port, and the address is the ENI's.
Tags are data-table addresses: "N7:0", "F8:3", "L9:1", "B3:0/5", "T4:2.ACC", "C5:0.ACC".

Neighbouring whole elements in the same file (N7:0, N7:1, N7:2 ...) are read in one request, which matters
on MicroLogix processors that answer one request at a time."""
import re

from . import Driver, ReadError, refuse_writes

WORD = re.compile(r"^(?P<t>[NFLBS])(?P<f>\d{1,3}):(?P<e>\d{1,3})$", re.I)
SIZE = {"N": 2, "B": 2, "S": 2, "F": 4, "L": 4}
MAX_BYTES = 200   # comfortably inside one PCCC reply
MAX_GAP = 4       # read a few unwanted elements rather than send another request
MODELS = {"1761": "MicroLogix 1000", "1762": "MicroLogix 1200", "1763": "MicroLogix 1100", "1764": "MicroLogix 1500",
          "1766": "MicroLogix 1400", "1747": "SLC 500", "1785": "PLC-5"}


class SLCDriver(Driver):
    def __init__(self, address, options=None):
        super().__init__(address, options)
        self.plc = None
        self.model = None

    def connect(self):
        from pycomm3 import SLCDriver as PySLC
        plc = PySLC(self.address.strip())
        plc.socket_timeout = float(self.options.get("timeout", 5))
        refuse_writes(plc, ("write",))  # not generic_message: pycomm3 opens its connection with it (the agent never calls it)
        plc.open()
        self.plc = plc
        try:
            plc._forward_open()  # the processor type is asked over the connection reads use
            typ = (plc.get_processor_type() or "").strip()
            self.model = f"{MODELS.get(typ[:4], 'Allen-Bradley')} ({typ})" if typ else None
        except Exception:
            self.model = None

    def _one(self, tag):
        r = self.plc.read(tag)
        return r.value if not r.error else ReadError(str(r.error))

    def read(self, tags):
        out, groups, single = {}, {}, []
        for t in dict.fromkeys(tags):
            m = WORD.match(t.strip())
            if m:
                groups.setdefault((m["t"].upper(), int(m["f"])), []).append((int(m["e"]), t))
            else:
                single.append(t)
        for (typ, f), items in groups.items():
            items.sort()
            most = MAX_BYTES // SIZE[typ]
            run = [items[0]]
            for it in items[1:]:
                if it[0] - run[0][0] < most and it[0] - run[-1][0] <= MAX_GAP:
                    run.append(it)
                else:
                    self._read_run(typ, f, run, out)
                    run = [it]
            self._read_run(typ, f, run, out)
        for t in single:
            out[t] = self._one(t)
        return out

    def _read_run(self, typ, f, run, out):
        first, last = run[0][0], run[-1][0]
        if first == last:
            for _e, t in run:
                out[t] = self._one(t)
            return
        r = self.plc.read(f"{typ}{f}:{first}{{{last - first + 1}}}")
        if r.error or not isinstance(r.value, list):
            for _e, t in run:  # one bad address spoils a range: read them one at a time to find it
                out[t] = self._one(t)
            return
        for e, t in run:
            out[t] = r.value[e - first]

    def discover(self):
        try:
            files = self.plc.get_file_directory() or {}
        except Exception:
            return []
        out = []
        for name, info in files.items():
            n = info.get("elements") if isinstance(info, dict) else None
            out.append({"name": f"{name}:0", "type": name[:1], "dims": [n] if isinstance(n, int) else None})
        return out

    def close(self):
        if self.plc:
            try:
                self.plc.close()
            finally:
                self.plc = None
