"""Allen-Bradley ControlLogix, CompactLogix and Micro800 over EtherNet/IP, by tag name.

address: "10.0.5.20", or "10.0.5.20/2" for a ControlLogix processor in slot 2.
Tags: controller tags ("Tank12_Temp"), program tags ("Program:Cellar.Tank12_Temp"), structure members
("Tank12.Temp") and array elements ("Temps[11]")."""
from . import Driver, ReadError, refuse_writes

CHUNK = 20  # tags per request; keeps every request well inside the PLC's packet size


class LogixDriver(Driver):
    def __init__(self, address, options=None):
        super().__init__(address, options)
        ip, _, slot = address.strip().partition("/")
        self.ip = ip
        self.slot = int(slot or self.options.get("slot", 0) or 0)
        self.micro800 = bool(self.options.get("micro800"))
        self.plc = None

    def connect(self):
        from pylogix import PLC
        plc = PLC()
        plc.IPAddress = self.ip
        plc.ProcessorSlot = self.slot
        plc.Micro800 = self.micro800
        plc.SocketTimeout = float(self.options.get("timeout", 5))
        refuse_writes(plc, ("Write", "SetPLCTime", "Message"))
        r = plc.GetDeviceProperties()
        if r.Status != "Success":
            plc.Close()
            raise ConnectionError(f"No answer from the PLC at {self.ip}: {r.Status}")
        self.plc = plc
        self.product = getattr(r.Value, "ProductName", "") or ""

    def read(self, tags):
        out = {}
        tags = list(tags)
        for i in range(0, len(tags), CHUNK):
            part = tags[i:i + CHUNK]
            res = self.plc.Read(part)
            if not isinstance(res, list):
                res = [res]
            for t, r in zip(part, res):
                out[t] = r.Value if r.Status == "Success" else ReadError(r.Status)
        return out

    def discover(self):
        r = self.plc.GetTagList(allTags=True)
        if r.Status != "Success" or not r.Value:
            return []
        out = []
        for t in r.Value:
            name = getattr(t, "TagName", "")
            if not name or name.startswith("__") or ":" in name and not name.startswith("Program:"):
                continue  # system and module-defined tags (Local:1:I...) aren't useful here
            dims = getattr(t, "Size", None)
            out.append({"name": name, "type": getattr(t, "DataType", "") or "",
                        "dims": [dims] if isinstance(dims, int) and dims > 0 else None})
        return out

    def close(self):
        if self.plc:
            try:
                self.plc.Close()
            finally:
                self.plc = None
