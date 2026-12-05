"""Allen-Bradley SLC 500, MicroLogix and PLC-5 over EtherNet/IP (PCCC), by file address.

address: "10.0.5.30". Tags are data-table addresses: "N7:0", "F8:3", "B3:0/5", "T4:2.ACC", "C5:0.ACC"."""
from . import Driver, ReadError, refuse_writes


class SLCDriver(Driver):
    def __init__(self, address, options=None):
        super().__init__(address, options)
        self.plc = None

    def connect(self):
        from pycomm3 import SLCDriver as PySLC
        plc = PySLC(self.address.strip())
        plc.socket_timeout = float(self.options.get("timeout", 5))
        refuse_writes(plc, ("write", "generic_message"))
        plc.open()
        self.plc = plc

    def read(self, tags):
        out = {}
        for t in tags:  # PCCC reads one address per request
            r = self.plc.read(t)
            out[t] = r.value if not r.error else ReadError(str(r.error))
        return out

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
