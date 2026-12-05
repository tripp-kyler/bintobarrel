"""Tests for the site agent. Run from agent/:  python -m unittest -v tests.test_agent

Driver tests talk to real protocol servers started here: a Modbus TCP server, an OPC UA server (if asyncua is
installed) and a simulated ControlLogix (if cpppo is installed: pip install cpppo)."""
import os
import pathlib
import re
import shutil
import socket
import socketserver
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from b2b_agent.drivers import ReadError, make, refuse_writes  # noqa: E402
from b2b_agent.drivers.modbus import parse  # noqa: E402
from b2b_agent.runner import convert, worth_sending  # noqa: E402
from b2b_agent.store import Store  # noqa: E402


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class ReadOnly(unittest.TestCase):
    def test_no_write_calls_anywhere_in_the_agent(self):
        """The agent's own code never calls a write, set or message command on any device library."""
        bad = re.compile(r"\.(write|Write|write_value|set_value|write_attribute|set_attribute|generic_message|SetPLCTime|Message)\s*\(")
        hits = []
        for f in (HERE.parent / "b2b_agent").rglob("*.py"):
            for n, line in enumerate(f.read_text().splitlines(), 1):
                if bad.search(line):
                    hits.append(f"{f.name}:{n}: {line.strip()}")
        self.assertEqual(hits, [], "write calls found")

    def test_library_write_commands_are_switched_off(self):
        class Fake:
            def Write(self, *a):
                return "wrote"

            def Read(self, *a):
                return "read"
        f = refuse_writes(Fake(), ("Write",))
        self.assertEqual(f.Read("x"), "read")
        with self.assertRaises(PermissionError):
            f.Write("x", 1)

    def test_pylogix_connection_refuses_writes(self):
        try:
            from pylogix import PLC
        except ImportError:
            self.skipTest("pylogix not installed")
        plc = refuse_writes(PLC(), ("Write", "SetPLCTime", "Message"))
        for name in ("Write", "SetPLCTime", "Message"):
            with self.assertRaises(PermissionError):
                getattr(plc, name)("Tank12_Temp", 1)

    def test_modbus_client_only_sends_read_commands(self):
        d = make("modbus", "127.0.0.1:1")
        for fn in (5, 6, 15, 16, 22, 23):
            with self.assertRaises(PermissionError):
                d._request(fn, 0, 1)


class Rules(unittest.TestCase):
    def test_convert(self):
        p = {"kind": "temperature", "scale": 0.1, "add_offset": 0}
        self.assertAlmostEqual(convert(p, 585), 58.5)
        self.assertIsNone(convert(p, ReadError("bad")))
        self.assertIsNone(convert(p, "abc"))
        self.assertIsNone(convert(p, float("nan")))
        self.assertEqual(convert({"kind": "running"}, 7), 1.0)
        self.assertEqual(convert({"kind": "fault"}, False), 0.0)
        self.assertEqual(convert({"kind": "count", "scale": 1, "add_offset": 0}, True), 1.0)
        f = {"kind": "temperature", "scale": 1.8, "add_offset": 32}  # °C probe shown in °F
        self.assertAlmostEqual(convert(f, 10), 50)

    def test_worth_sending(self):
        p = {"kind": "temperature", "deadband": 0.2, "max_gap_s": 900}
        self.assertTrue(worth_sending(p, 58.0, 1000))
        p.update(_last=58.0, _last_at=1000)
        self.assertFalse(worth_sending(p, 58.1, 1010))
        self.assertTrue(worth_sending(p, 58.3, 1010))
        self.assertTrue(worth_sending(p, 58.0, 1901))  # nothing sent for 15 minutes
        r = {"kind": "running", "deadband": 5, "max_gap_s": 900, "_last": 1.0, "_last_at": 1000}
        self.assertFalse(worth_sending(r, 1.0, 1010))
        self.assertTrue(worth_sending(r, 0.0, 1010))  # deadband never hides an on/off change

    def test_modbus_addresses(self):
        self.assertEqual(parse("hr:100"), ("hr", 100, "uint16", False))
        self.assertEqual(parse("40101"), ("hr", 100, "uint16", False))
        self.assertEqual(parse("30006:float:ws"), ("ir", 5, "float", True))
        self.assertEqual(parse("co:3"), ("co", 3, "bool", False))
        self.assertEqual(parse("10008"), ("di", 7, "bool", False))
        for bad in ("zz:1", "hr", "hr:-1", "hr:70000"):
            with self.assertRaises(ValueError):
                parse(bad)


class Buffer(unittest.TestCase):
    def test_store_and_forward(self):
        d = tempfile.mkdtemp()
        s = Store(os.path.join(d, "b.db"))
        s.add([("p1", 3000, 1.0), ("p1", 1000, 2.0), ("p2", 2000, None), ("p1", 1000, 2.5)])  # repeat replaces
        self.assertEqual(s.count(), 3)
        rows = s.take(2)
        self.assertEqual([r[2] for r in rows], [1000, 2000])  # oldest first
        s.ack([r[0] for r in rows])
        self.assertEqual(s.count(), 1)
        s.close()
        s = Store(os.path.join(d, "b.db"))  # survives a restart
        self.assertEqual(s.take(5)[0][1:], ("p1", 3000, 1.0))
        s.close()
        shutil.rmtree(d)


class ModbusServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    regs = {100: 0x4268, 101: 0x0000, 5: 585, 200: 0xFFFE}  # 58.0 as float, 585, -2 as int16
    coils = {3: True}
    writes = []


class ModbusHandler(socketserver.BaseRequestHandler):
    def handle(self):
        while True:
            head = self.request.recv(7)
            if len(head) < 7:
                return
            tid, _p, length, unit = struct.unpack(">HHHB", head)
            pdu = self.request.recv(length - 1)
            fn = pdu[0]
            if fn not in (1, 2, 3, 4):
                ModbusServer.writes.append(fn)
                body = bytes([fn | 0x80, 1])
            else:
                addr, count = struct.unpack(">HH", pdu[1:5])
                if fn in (1, 2):
                    body = bytes([fn, 1, 1 if ModbusServer.coils.get(addr) else 0])
                elif addr == 999:
                    body = bytes([fn | 0x80, 2])  # illegal address
                else:
                    data = b"".join(struct.pack(">H", ModbusServer.regs.get(addr + i, 0)) for i in range(count))
                    body = bytes([fn, len(data)]) + data
            self.request.sendall(struct.pack(">HHHB", tid, 0, len(body) + 1, unit) + body)


class Drivers(unittest.TestCase):
    def test_modbus(self):
        port = free_port()
        srv = ModbusServer(("127.0.0.1", port), ModbusHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        d = make("modbus", f"127.0.0.1:{port}", {"unit": 1})
        d.connect()
        v = d.read(["hr:100:float", "hr:5", "40006", "hr:200:int16", "co:3", "hr:999", "bogus"])
        d.close()
        srv.shutdown()
        self.assertAlmostEqual(v["hr:100:float"], 58.0)
        self.assertEqual(v["hr:5"], 585)
        self.assertEqual(v["40006"], 585)
        self.assertEqual(v["hr:200:int16"], -2)
        self.assertIs(v["co:3"], True)
        self.assertIsInstance(v["hr:999"], ReadError)
        self.assertIsInstance(v["bogus"], ReadError)
        self.assertEqual(ModbusServer.writes, [], "the agent sent a write command")

    def test_logix_against_simulated_plc(self):
        try:
            import cpppo  # noqa: F401
            import pylogix  # noqa: F401
        except ImportError:
            self.skipTest("cpppo or pylogix not installed")
        port = 44818
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
            self.skipTest("something is already listening on 44818")
        except OSError:
            pass
        sim = subprocess.Popen([sys.executable, "-m", "cpppo.server.enip", "--address", f"127.0.0.1:{port}",
                                "Tank12_Temp=REAL", "Line_Running=BOOL", "Case_Count=DINT"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                    break
                except OSError:
                    time.sleep(0.1)
            d = make("logix", "127.0.0.1")
            d.connect()
            v = d.read(["Tank12_Temp", "Line_Running", "Case_Count", "No_Such_Tag"])
            with self.assertRaises(PermissionError):
                d.plc.Write("Tank12_Temp", 99.0)
            d.close()
        finally:
            sim.terminate()
            sim.wait(5)
        self.assertEqual(v["Tank12_Temp"], 0.0)
        self.assertIs(v["Line_Running"], False)
        self.assertEqual(v["Case_Count"], 0)
        self.assertIsInstance(v["No_Such_Tag"], ReadError)

    def test_opcua_against_local_server(self):
        try:
            from asyncua.sync import Server
        except ImportError:
            self.skipTest("asyncua not installed")
        port = free_port()
        srv = Server()
        srv.set_endpoint(f"opc.tcp://127.0.0.1:{port}/b2b/")
        idx = srv.register_namespace("urn:b2b:test")
        obj = srv.nodes.objects.add_object(idx, "Cellar")
        temp = obj.add_variable(f"ns={idx};s=Cellar.Tank12_Temp", "Tank12_Temp", 58.5)
        srv.start()
        try:
            d = make("opcua", f"opc.tcp://127.0.0.1:{port}/b2b/")
            d.connect()
            v = d.read([f"ns={idx};s=Cellar.Tank12_Temp", "ns=9;s=Nope"])
            names = [t["name"] for t in d.discover()]
            node = d.client.get_node(f"ns={idx};s=Cellar.Tank12_Temp")
            refuse_writes(node, ("write_value",))
            with self.assertRaises(PermissionError):
                node.write_value(99.0)
            d.close()
            still = temp.read_value()
        finally:
            srv.stop()
        self.assertAlmostEqual(v[f"ns={idx};s=Cellar.Tank12_Temp"], 58.5)
        self.assertIsInstance(v["ns=9;s=Nope"], ReadError)
        self.assertIn(f"ns={idx};s=Cellar.Tank12_Temp", names)
        self.assertEqual(still, 58.5)  # the value on the server never changed

    def test_micrologix(self):
        from pccc_sim import PCCCSim
        sim = PCCCSim(("127.0.0.1", 0), {"N7": [585, 612, -20, 590, 601], "F8": [58.5, 61.25], "B3": [0b100000],
                                         "T4": [(0xA000, 100, 42)], "C5": [(0, 500, 317)]})
        threading.Thread(target=sim.serve_forever, daemon=True).start()
        d = make("slc", f"127.0.0.1:{sim.server_address[1]}")
        d.connect()
        self.assertEqual(d.model, "MicroLogix 1400 (1766-LEC)")
        sim.requests.clear()
        v = d.read(["N7:0", "N7:1", "N7:2", "F8:0", "F8:1", "B3:0/5", "T4:0.ACC", "C5:0.ACC", "N99:0"])
        self.assertEqual((v["N7:0"], v["N7:1"], v["N7:2"]), (585, 612, -20))
        self.assertAlmostEqual(v["F8:1"], 61.25)
        self.assertIs(v["B3:0/5"], True)
        self.assertEqual((v["T4:0.ACC"], v["C5:0.ACC"]), (42, 317))
        self.assertIsInstance(v["N99:0"], ReadError)
        n7 = [r for r in sim.requests if r[0] == "N7"]
        f8 = [r for r in sim.requests if r[0] == "F8"]
        self.assertEqual((len(n7), len(f8)), (1, 1), "neighbouring elements should come in one request")
        # a missing element inside a group: the rest still read, the bad one is reported
        v = d.read(["N7:3", "N7:4", "N7:6"])
        self.assertEqual((v["N7:3"], v["N7:4"]), (590, 601))
        self.assertIsInstance(v["N7:6"], ReadError)
        with self.assertRaises(PermissionError):
            d.plc.write(("N7:0", 1))
        d.close()
        sim.shutdown()
        self.assertEqual(sim.writes, [], "the agent sent something that would change the PLC")

    def test_simulator(self):
        d = make("simulate", "sim")
        d.connect()
        v = d.read(["Tank01_Temp", "Glycol_Supply_Temp", "Line1_Running", "Line1_Case_Count"])
        self.assertTrue(40 < v["Tank01_Temp"] < 75)
        self.assertTrue(20 < v["Glycol_Supply_Temp"] < 35)
        self.assertIn(v["Line1_Running"], (True, False))
        self.assertGreaterEqual(len(d.discover()), 5)


if __name__ == "__main__":
    unittest.main()
