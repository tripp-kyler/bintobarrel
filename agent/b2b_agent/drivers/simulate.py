"""Made-up readings for demos and testing, shaped like the real thing: tank temperatures that drift, a glycol
loop, a packaging count that climbs while the line runs, hour meters, press pressure cycles."""
import math
import time

from . import Driver


class SimulatedDriver(Driver):
    def connect(self):
        self.t0 = time.time()

    def read(self, tags):
        t = time.time()
        out = {}
        for i, tag in enumerate(tags):
            k, phase = tag.lower(), (hash(tag) % 1000) / 1000 * 2 * math.pi
            if "glycol" in k:
                out[tag] = 28 + 1.5 * math.sin(t / 600 + phase)
            elif "temp" in k:
                out[tag] = 58 + 4 * math.sin(t / 3600 + phase) + 0.2 * math.sin(t / 37 + i)
            elif "count" in k:
                out[tag] = int((t - self.t0) / 2)
            elif "fault" in k:
                out[tag] = int(t / 60) % 47 == 0
            elif "run" in k:
                out[tag] = int(t / 60) % 13 != 0
            elif "hour" in k:
                out[tag] = round(1200 + (t - self.t0) / 3600, 2)
            elif "press" in k:
                out[tag] = max(0.0, 2.0 * math.sin(t / 90 + phase))
            elif "level" in k:
                out[tag] = 50 + 30 * math.sin(t / 7200 + phase)
            else:
                out[tag] = 0.0
        return out

    def discover(self):
        return [{"name": n, "type": "REAL", "dims": None} for n in
                ("Tank01_Temp", "Tank02_Temp", "Glycol_Supply_Temp", "Line1_Running", "Line1_Case_Count", "Press1_Pressure")]
