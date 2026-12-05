"""Tests for the remote support tunnel scripts: the hub (ops/support-hub/hub.sh) and the box (agent/support/b2b-support).
WireGuard and systemd aren't run; small stand-ins record what the scripts ask them to do.

  python -m unittest -v tests.test_support"""
import base64
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import time
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
HUB = REPO / "ops" / "support-hub" / "hub.sh"
BOX = REPO / "agent" / "support" / "b2b-support"

FAKE_WG = r'''#!/usr/bin/env python3
import base64, hashlib, os, sys
a = sys.argv[1:]
if a[:1] == ["genkey"]: print(base64.b64encode(os.urandom(32)).decode())
elif a[:1] == ["pubkey"]: print(base64.b64encode(hashlib.sha256(sys.stdin.read().strip().encode()).digest()).decode())
'''
FAKE_SYSTEMCTL = '#!/bin/sh\necho "$@" >> "$SYSTEMCTL_LOG"\n'


def key():
    return base64.b64encode(os.urandom(32)).decode()


class Base(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp())
        b = self.d / "bin"
        b.mkdir()
        (b / "wg").write_text(FAKE_WG)
        (b / "systemctl").write_text(FAKE_SYSTEMCTL)
        for f in b.iterdir():
            f.chmod(0o755)
        self.log = self.d / "systemctl.log"
        self.env = dict(os.environ, PATH=f"{b}:{os.environ['PATH']}", SYSTEMCTL_LOG=str(self.log),
                        HUB_DIR=str(self.d / "hub"), HUB_NFT_CONF=str(self.d / "nftables.conf"),
                        B2B_WG_DIR=str(self.d / "wg"), B2B_CFG_DIR=str(self.d / "cfg"), B2B_STATE_DIR=str(self.d / "state"))
        (self.d / "state").mkdir()

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_(self, script, *args, ok=True):
        r = subprocess.run(["bash", str(script), *args], env=self.env, capture_output=True, text=True)
        if ok:
            self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []


class Hub(Base):
    def test_setup_and_peers(self):
        out = self.run_(HUB, "setup", "hub.example.com", "51820").stdout
        self.assertIn("Hub ready at hub.example.com:51820", out)
        nft = (self.d / "nftables.conf").read_text()
        self.assertIn("policy drop", nft)
        self.assertIn('ip saddr 10.77.255.0/24 ip daddr 10.77.0.0/17 tcp dport 22 accept', nft)
        if shutil.which("nft"):
            r = subprocess.run(["nft", "-c", "-f", str(self.d / "nftables.conf")], capture_output=True, text=True)
            if "Operation not permitted" not in r.stderr:
                self.assertEqual(r.returncode, 0, "the hub's firewall rules don't parse: " + r.stderr)
        alice = self.run_(HUB, "add-support", "alice", key()).stdout
        self.assertIn("Address = 10.77.255.2/32", alice)
        self.assertIn("AllowedIPs = 10.77.0.0/17", alice)
        self.assertNotIn("0.0.0.0/0", alice)
        k1 = key()
        box = self.run_(HUB, "add-box", "two-towns", "cellar-box", k1).stdout
        self.assertIn("--address 10.77.0.2/32", box)
        self.assertIn("--endpoint hub.example.com:51820", box)
        self.assertIn("10.77.0.3/32", self.run_(HUB, "add-box", "other-cider", "box", key()).stdout)
        self.assertNotEqual(self.run_(HUB, "add-box", "two-towns", "cellar-box", key(), ok=False).returncode, 0, "duplicate name")
        self.assertNotEqual(self.run_(HUB, "add-box", "x", "y", k1, ok=False).returncode, 0, "duplicate key")
        self.assertNotEqual(self.run_(HUB, "add-box", "x", "y", "not-a-key", ok=False).returncode, 0, "bad key")
        self.assertNotEqual(self.run_(HUB, "add-box", "Two Towns", "y", key(), ok=False).returncode, 0, "bad name")
        conf = (self.d / "hub" / "wg0.conf").read_text()
        self.assertEqual(conf.count("[Peer]"), 3)
        self.assertIn("AllowedIPs = 10.77.0.2/32", conf)
        self.assertEqual(oct((self.d / "hub" / "wg0.conf").stat().st_mode & 0o777), "0o600")
        self.run_(HUB, "remove", "two-towns/cellar-box")
        conf = (self.d / "hub" / "wg0.conf").read_text()
        self.assertEqual(conf.count("[Peer]"), 2)
        self.assertNotIn(k1, conf)
        # the freed address is reused
        self.assertIn("10.77.0.2/32", self.run_(HUB, "add-box", "new-co", "box", key()).stdout)


class Box(Base):
    def enroll(self, *extra):
        pub = self.run_(BOX, "keygen").stdout.strip()
        self.assertRegex(pub, r"^[A-Za-z0-9+/]{43}=$")
        return self.run_(BOX, "enroll", "--address", "10.77.0.5/32", "--hub-key", key(), "--endpoint", "hub.example.com:51820", *extra)

    def until(self, seconds):
        (self.d / "state" / "support-until").write_text(f"{int(time.time()) + seconds}\n" if seconds else "0\n")

    def last(self):
        c = [x for x in self.calls() if "wg-quick@b2b-support" in x and x.split()[0] in ("start", "stop")]
        return c[-1].split()[0] if c else None

    def test_enroll_writes_a_narrow_tunnel(self):
        self.enroll()
        conf = (self.d / "wg" / "b2b-support.conf").read_text()
        self.assertIn("Address = 10.77.0.5/32", conf)
        self.assertIn("AllowedIPs = 10.77.255.0/24", conf)   # only support people, never other boxes or the internet
        self.assertNotIn("0.0.0.0", conf)
        self.assertNotIn("DNS", conf.replace("no DNS", ""))
        self.assertEqual(oct((self.d / "wg" / "b2b-support.conf").stat().st_mode & 0o777), "0o600")
        self.assertEqual(json.loads((self.d / "cfg" / "support.json").read_text())["mode"], "on-request")
        self.assertIn("enable --now b2b-support.path b2b-support-apply.timer", self.calls())
        self.assertEqual(self.last(), "stop", "on request starts closed")

    def test_enroll_refuses_bad_settings(self):
        self.run_(BOX, "keygen")
        for addr in ("10.77.255.5/32", "192.168.1.5/32", "10.77.0.5/24"):
            r = self.run_(BOX, "enroll", "--address", addr, "--hub-key", key(), "--endpoint", "h:51820", ok=False)
            self.assertNotEqual(r.returncode, 0, addr)
        self.assertNotEqual(self.run_(BOX, "enroll", "--address", "10.77.0.5/32", "--hub-key", "x", "--endpoint", "h:1", ok=False).returncode, 0)

    def test_open_and_close_on_the_apps_schedule(self):
        self.enroll()
        self.until(3600); self.run_(BOX, "apply"); self.assertEqual(self.last(), "start", "allowed from the app: open")
        self.until(-60); self.run_(BOX, "apply"); self.assertEqual(self.last(), "stop", "time is up: closed")
        self.until(80 * 3600); self.run_(BOX, "apply"); self.assertEqual(self.last(), "stop", "more than 72 hours ahead: not trusted")
        (self.d / "state" / "support-until").write_text("rm -rf /\n"); self.run_(BOX, "apply"); self.assertEqual(self.last(), "stop", "garbage: closed")
        # someone on site closes it while the app's window is still open: it stays closed until the app opens a new one
        self.until(3600); self.run_(BOX, "apply"); self.assertEqual(self.last(), "start")
        self.run_(BOX, "off"); self.assertEqual(self.last(), "stop")
        self.run_(BOX, "apply"); self.assertEqual(self.last(), "stop", "off holds against the old window")
        self.until(7200); self.run_(BOX, "apply"); self.assertEqual(self.last(), "start", "a new window from the app opens it")
        # someone on site opens it for an hour
        self.until(0); self.run_(BOX, "apply"); self.assertEqual(self.last(), "stop")
        self.run_(BOX, "on", "1"); self.assertEqual(self.last(), "start")
        self.assertNotEqual(self.run_(BOX, "on", "100", ok=False).returncode, 0, "no more than 72 hours")
        self.run_(BOX, "disable"); self.run_(BOX, "apply"); self.assertEqual(self.last(), "stop", "turned off: stays closed")

    def test_always_on(self):
        self.enroll("--mode", "always")
        self.assertIn("enable --now wg-quick@b2b-support", self.calls())
        self.until(0); self.run_(BOX, "apply"); self.assertEqual(self.last(), "start")


if __name__ == "__main__":
    unittest.main()
