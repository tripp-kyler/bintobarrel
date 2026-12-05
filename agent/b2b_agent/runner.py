"""The agent's main loop.

  - fetch which devices and points to read from Bin to Bottle (and keep a copy, so it starts after a reboot
    with no internet)
  - one thread per device reads its points on their own schedules and keeps only readings worth sending:
    the first one, any change bigger than the point's deadband, and at least one every max_gap_s
  - readings go into the local buffer first; another thread sends them in batches and removes them only
    once Bin to Bottle has them
  - a heartbeat each minute says how the agent and each device are doing

Nothing here writes to a device. Timestamps come from this computer's clock, corrected to Bin to Bottle's
clock if the two disagree by more than two seconds."""
import json
import logging
import math
import os
import pathlib
import platform
import signal
import socket
import threading
import time

from . import VERSION, state
from .api import Api, ApiError
from .drivers import ReadError, make
from .store import Store

log = logging.getLogger("b2b-agent")
CHANGE_ONLY = {"running", "fault", "count", "press_cycle"}
BOOLEAN = {"running", "fault"}


def convert(point, raw):
    """A raw PLC value -> the number Bin to Bottle stores, or None if it isn't one."""
    if isinstance(raw, ReadError) or raw is None:
        return None
    if point["kind"] in BOOLEAN:
        return 1.0 if raw else 0.0
    if isinstance(raw, bool):
        raw = float(raw)
    if not isinstance(raw, (int, float)):
        try:
            raw = float(raw)
        except (TypeError, ValueError):
            return None
    v = float(raw) * float(point.get("scale", 1) or 1) + float(point.get("add_offset", 0) or 0)
    return v if math.isfinite(v) else None


def worth_sending(point, v, now):
    last, at = point.get("_last"), point.get("_last_at", 0)
    if last is None or now - at >= point.get("max_gap_s", 900):
        return True
    if point["kind"] in CHANGE_ONLY or not point.get("deadband"):
        return v != last
    return abs(v - last) > point["deadband"]


class DevicePoller(threading.Thread):
    def __init__(self, runner, device, points):
        super().__init__(daemon=True, name=f"device-{device['name']}")
        self.r, self.device, self.points = runner, device, points
        self.driver = None
        self.status = {"id": device["id"], "ok": False, "error": "starting", "read": 0}
        self.stop_ev = threading.Event()
        self.tags_sent = False

    def stop(self):
        self.stop_ev.set()

    def _connect(self):
        self.driver = make(self.device["driver"], self.device["address"], self.device.get("options") or {})
        self.driver.connect()
        self.status.update(ok=True, error=None, model=getattr(self.driver, "model", None) or getattr(self.driver, "product", None) or None)
        log.info("connected to %s (%s %s)", self.device["name"], self.device["driver"], self.device["address"])
        if not self.tags_sent:
            try:
                tags = self.driver.discover()
                if tags:
                    self.r.api.call("tags", device_id=self.device["id"], tags=tags[:20000])
                    log.info("sent %d tag names from %s", len(tags), self.device["name"])
            except Exception as e:  # listing tags is a nicety; reading still works without it
                log.warning("couldn't list tags on %s: %s", self.device["name"], e)
            self.tags_sent = True

    def _drop(self, err):
        self.status.update(ok=False, error=str(err)[:300])
        if self.driver:
            try:
                self.driver.close()
            except Exception:
                pass
        self.driver = None

    def run(self):
        backoff = 5
        while not self.stop_ev.is_set():
            if self.driver is None:
                try:
                    self._connect()
                    backoff = 5
                except Exception as e:
                    self._drop(e)
                    log.warning("can't reach %s: %s (trying again in %ds)", self.device["name"], e, backoff)
                    self.stop_ev.wait(backoff)
                    backoff = min(backoff * 2, 60)
                    continue
            now = time.time()
            due = [p for p in self.points if now >= p.get("_due", 0)]
            if due:
                try:
                    values = self.driver.read([p["tag"] for p in due])
                except Exception as e:
                    self._drop(e)
                    log.warning("lost %s: %s", self.device["name"], e)
                    continue
                rows, bad = [], []
                ts = int((now + self.r.clock_offset) * 1000)
                for p in due:
                    p["_due"] = now + p.get("every_s", 60)
                    v = convert(p, values.get(p["tag"]))
                    if v is None:
                        bad.append(f'{p["tag"]}: {values.get(p["tag"])}')
                        continue
                    self.status["read"] += 1
                    if worth_sending(p, v, now):
                        rows.append((p["id"], ts, v))
                        p["_last"], p["_last_at"] = v, now
                self.r.store.add(rows)
                self.status["error"] = ("Can't read " + "; ".join(bad))[:300] if bad else None
            self.stop_ev.wait(1)
        self._drop("stopped")


class Runner:
    def __init__(self):
        self.pairing = state.load_pairing()
        if not self.pairing:
            raise SystemExit("This agent isn't paired yet. Run: sudo b2b-agent pair <Supabase address> <pairing code>")
        self.api = Api(self.pairing["url"], self.pairing["secret"])
        os.makedirs(state.state_dir(), exist_ok=True)
        self.store = Store(os.path.join(state.state_dir(), "buffer.db"))
        self.stop_ev = threading.Event()
        self.pollers = []
        self.config = None
        self.clock_offset = 0.0
        self.flush_s, self.config_s = 10, 60
        self.sent_total, self.last_error, self.started = 0, None, time.time()
        self.revoked = False

    # -- configuration --------------------------------------------------------------------------------
    def fetch_config(self):
        t0 = time.time()
        cfg = self.api.call("config")
        t1 = time.time()
        off = cfg.get("server_time", 0) / 1000 - (t0 + t1) / 2
        self.clock_offset = off if abs(off) > 2 else 0.0
        if self.clock_offset:
            log.warning("this computer's clock is %.1f s off; correcting timestamps", -self.clock_offset)
        self.flush_s = max(2, int(cfg.get("flush_every_s", 10)))
        self.support_request(cfg.get("support_until", 0))
        self.config_s = max(15, int(cfg.get("config_every_s", 60)))
        state.save_json("config.json", cfg)
        return cfg

    def support_request(self, until_ms):
        """Remote support: write when the tunnel may stay open (seconds since 1970, 0 = closed) for the root-owned
        b2b-support service to act on. This is all the agent can do about the tunnel: it can't configure or start it."""
        want = str(int(until_ms // 1000) if until_ms and until_ms > time.time() * 1000 else 0)
        path = os.path.join(state.state_dir(), "support-until")
        try:
            with open(path) as f:
                if f.read().strip() == want:
                    return
        except OSError:
            pass
        pathlib.Path(path + ".tmp").write_text(want + "\n")  # a local file, not equipment
        os.replace(path + ".tmp", path)
        if want != "0":
            log.info("remote support allowed until %s", time.strftime("%Y-%m-%d %H:%M", time.localtime(int(want))))
        else:
            log.info("remote support closed")

    def apply(self, cfg):
        key = lambda c: json.dumps([c.get("devices"), c.get("points")], sort_keys=True)  # noqa: E731
        if self.config is not None and key(cfg) == key(self.config):
            return
        for p in self.pollers:
            p.stop()
        for p in self.pollers:
            p.join(timeout=10)
        self.pollers = []
        for d in cfg.get("devices", []):
            pts = [dict(p) for p in cfg.get("points", []) if p["device_id"] == d["id"]]
            if pts:
                t = DevicePoller(self, d, pts)
                t.start()
                self.pollers.append(t)
        self.config = cfg
        log.info("reading %d points on %d devices", sum(len(p.points) for p in self.pollers), len(self.pollers))

    # -- sending --------------------------------------------------------------------------------------
    def uploader(self):
        backoff = self.flush_s
        while not self.stop_ev.wait(backoff):
            try:
                for _ in range(20):  # catch up after an outage without hogging the line
                    rows = self.store.take(5000)
                    if not rows:
                        break
                    res = self.api.call("ingest", rows=[[r[1], r[2], r[3]] for r in rows])
                    self.store.ack([r[0] for r in rows])
                    self.sent_total += len(rows)
                    if len(rows) < 5000:
                        break
                dropped = self.store.trim()
                if dropped:
                    log.warning("buffer full: dropped the %d oldest readings", dropped)
                backoff = self.flush_s
            except ApiError as e:
                self.last_error = str(e)
                if e.status == 401:
                    self.revoked = True
                log.warning("couldn't send readings (%s); %d waiting", e, self.store.count())
                backoff = min(max(backoff * 2, 10), 300)

    def heartbeat(self):
        info = {"hostname": socket.gethostname(), "os": platform.platform(terse=True), "ip": local_ip(),
                "uptime_s": int(time.time() - self.started), "buffered": self.store.count(),
                "sent_total": self.sent_total, "last_error": self.last_error, **support_info()}
        devices = [dict(p.status) for p in self.pollers]
        state.save_json("status.json", {"at": time.time(), "info": info, "devices": devices, "version": VERSION})
        self.api.call("status", version=VERSION, info=info, devices=devices)

    # -- main loop ------------------------------------------------------------------------------------
    def run(self):
        signal.signal(signal.SIGTERM, lambda *_: self.stop_ev.set())
        signal.signal(signal.SIGINT, lambda *_: self.stop_ev.set())
        log.info("Bin to Bottle agent %s for %s (%s)", VERSION, self.pairing.get("company", "?"), self.pairing.get("agent_name", "?"))
        cfg = None
        while cfg is None and not self.stop_ev.is_set():
            try:
                cfg = self.fetch_config()
            except ApiError as e:
                cfg = state.load_json("config.json")
                if cfg:
                    log.warning("no connection to Bin to Bottle (%s); using the last settings it sent", e)
                else:
                    log.warning("waiting for Bin to Bottle: %s", e)
                    self.stop_ev.wait(30)
        if cfg is None:
            return
        self.apply(cfg)
        threading.Thread(target=self.uploader, daemon=True, name="uploader").start()
        next_cfg = next_beat = time.time()
        while not self.stop_ev.wait(1):
            now = time.time()
            if now >= next_beat:
                next_beat = now + 60
                try:
                    self.heartbeat()
                except ApiError as e:
                    self.last_error = str(e)
            if now >= next_cfg:
                next_cfg = now + (300 if self.revoked else self.config_s)
                try:
                    self.apply(self.fetch_config())
                    self.revoked = False
                except ApiError as e:
                    self.last_error = str(e)
                    if e.status == 401 and not self.revoked:
                        self.revoked = True
                        log.error("Bin to Bottle says this agent was disconnected. Pair it again to resume.")
        log.info("stopping")
        for p in self.pollers:
            p.stop()
        for p in self.pollers:
            p.join(timeout=10)
        try:  # one last try to send what's waiting
            rows = self.store.take(5000)
            if rows:
                self.api.call("ingest", rows=[[r[1], r[2], r[3]] for r in rows])
                self.store.ack([r[0] for r in rows])
        except ApiError:
            pass
        self.store.close()


def support_info():
    """How remote support is set up on this box (b2b-support writes support.json) and whether the tunnel is up."""
    try:
        with open(os.path.join(state.config_dir(), "support.json")) as f:
            mode = json.load(f).get("mode")
    except (OSError, ValueError):
        mode = None
    return {"support_mode": mode, "tunnel_up": os.path.exists("/sys/class/net/b2b-support")}


def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))  # no packet is sent; this just picks the outgoing interface
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return None
