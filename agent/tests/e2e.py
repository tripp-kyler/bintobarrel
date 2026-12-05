"""End to end: the real agent, the real "agent" edge function (under Deno) and the real database functions
(local Postgres), with a simulated ControlLogix, a Modbus server and the built-in simulator.

  python tests/e2e.py --pg "host=... port=... user=postgres" --deno /path/to/deno

Needs: a Postgres you can create databases on (trust auth), Deno, and this venv with pylogix, pycomm3,
psycopg and cpppo. The Supabase REST layer is stood in for by tests/pgrest_shim.py."""
import argparse
import http.server
import json
import secrets
import os
import pathlib
import socket
import socketserver
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

import psycopg

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
from test_agent import ModbusHandler, ModbusServer, free_port  # noqa: E402
from pccc_sim import PCCCSim  # noqa: E402

fails = 0


def check(ok, msg):
    global fails
    print(("PASS " if ok else "FAIL ") + msg, flush=True)
    if not ok:
        fails += 1


def wait_port(port, t=20):
    end = time.time() + t
    while time.time() < end:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.3).close()
            return True
        except OSError:
            time.sleep(0.2)
    return False


def post(url, body, token=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pg", required=True)
    ap.add_argument("--deno", required=True)
    a = ap.parse_args()
    py = sys.executable
    procs = []
    tmp = tempfile.mkdtemp(prefix="b2b-e2e-")
    env_agent = dict(os.environ, B2B_AGENT_CONFIG_DIR=tmp + "/etc", B2B_AGENT_STATE_DIR=tmp + "/var", PYTHONPATH=str(REPO / "agent"))

    # database: Supabase-like stubs, the real schema (twice: it must be safe to re-run), a company and an owner
    with psycopg.connect(a.pg + " dbname=postgres", autocommit=True) as c:
        c.execute("drop database if exists b2b_e2e")
        c.execute("create database b2b_e2e")
    dsn = a.pg + " dbname=b2b_e2e"
    db = psycopg.connect(dsn, autocommit=True)
    stubs = (REPO / "supabase" / "tests" / "stubs.sql").read_text()
    db.execute("do $$ begin create role anon nologin; create role authenticated nologin; create role service_role nologin; exception when duplicate_object then null; end $$")
    db.execute(stubs)
    schema = (REPO / "supabase" / "schema.sql").read_text()
    db.execute(schema)
    db.execute(schema)
    db.execute("insert into auth.users values ('00000000-0000-0000-0000-00000000000a','owner@x.test'), ('00000000-0000-0000-0000-00000000000c','other@x.test'), ('00000000-0000-0000-0000-00000000000b','crew@x.test')")
    db.execute("set request.uid = '00000000-0000-0000-0000-00000000000a'")
    org = db.execute("select public.create_org('E2E Cider')").fetchone()[0]
    code = db.execute("select public.agent_pairing_code(%s, 'Cellar box')", (org,)).fetchone()[0]
    db.execute("insert into org_members values (%s, '00000000-0000-0000-0000-00000000000b', 'member')", (org,))
    db.execute("insert into alert_settings (org_id, recipients, app_url, time_zone) values (%s, '{owner@x.test,night@x.test}', 'https://bintobottle.example.com/', 'America/Los_Angeles')", (org,))
    db.execute("set request.uid = '00000000-0000-0000-0000-00000000000c'")
    org2 = db.execute("select public.create_org('Other Cider')").fetchone()[0]
    db.execute("reset request.uid")

    # devices to read: a simulated ControlLogix, a Modbus temperature module, the built-in simulator
    logix_port = 44818
    sim = subprocess.Popen([py, "-m", "cpppo.server.enip", "--address", f"127.0.0.1:{logix_port}", "Tank12_Temp=REAL", "Line_Running=BOOL"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    procs.append(sim)
    mb_port = free_port()
    mb = ModbusServer(("127.0.0.1", mb_port), ModbusHandler)
    threading.Thread(target=mb.serve_forever, daemon=True).start()
    ml = PCCCSim(("127.0.0.1", 0), {"N7": [585, 612], "B3": [1]})  # a MicroLogix 1400: N7 holds tenths of a degree
    threading.Thread(target=ml.serve_forever, daemon=True).start()

    # a stand-in for Resend that keeps every email it's asked to send
    emails = []
    class Mail(http.server.BaseHTTPRequestHandler):
        def log_message(self, *x):
            pass
        def do_POST(self):
            emails.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b'{"id":"e1"}')
    mail = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Mail)
    threading.Thread(target=mail.serve_forever, daemon=True).start()

    # the REST stand-in and the edge functions
    shim_port, alerts_port, cron_key = free_port(), free_port(), secrets.token_urlsafe(32)
    tokens = {"tok-owner": "00000000-0000-0000-0000-00000000000a", "tok-crew": "00000000-0000-0000-0000-00000000000b"}
    procs.append(subprocess.Popen([py, str(HERE / "pgrest_shim.py"), str(shim_port), dsn, json.dumps({"alerts": alerts_port}), json.dumps(tokens)]))
    fenv = dict(os.environ, SUPABASE_URL=f"http://127.0.0.1:{shim_port}", SUPABASE_SERVICE_ROLE_KEY="test", SUPABASE_ANON_KEY="anon",
                ALERTS_CRON_KEY=cron_key, RESEND_API_KEY="re_test", RESEND_API_URL=f"http://127.0.0.1:{mail.server_address[1]}/emails",
                ALERTS_FROM="Bin to Bottle alerts <alerts@example.com>")
    wrap = pathlib.Path(tmp, "alerts_on_port.ts")
    wrap.write_text(f"const s = Deno.serve; (Deno as any).serve = (h: any) => s({{ port: {alerts_port}, onListen() {{}} }}, h);\n"
                    f"await import({json.dumps((REPO / 'supabase/functions/alerts/index.ts').as_uri())});\n")
    procs.append(subprocess.Popen([a.deno, "run", "--allow-net", "--allow-env", "--allow-read", str(wrap)], env=fenv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    def start_edge():
        p = subprocess.Popen([a.deno, "run", "--allow-net", "--allow-env", "--allow-read", str(REPO / "supabase/functions/agent/index.ts")],
                             env=fenv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        procs.append(p)
        return p
    edge = start_edge()
    check(wait_port(shim_port) and wait_port(8000, 60) and wait_port(alerts_port, 60) and wait_port(logix_port), "REST stand-in, edge functions and simulated PLC are up")
    url, fn = "http://127.0.0.1:8000", "http://127.0.0.1:8000/functions/v1/agent"

    try:
        # pairing
        r = subprocess.run([py, "-m", "b2b_agent", "pair", url, "WRONG-CODE1"], env=env_agent, capture_output=True, text=True)
        check(r.returncode != 0 and "isn't valid" in (r.stderr + r.stdout), "a wrong pairing code is refused")
        r = subprocess.run([py, "-m", "b2b_agent", "pair", url, code.lower()], env=env_agent, capture_output=True, text=True)
        check(r.returncode == 0 and "E2E Cider" in r.stdout, f"pairs with the code from the app ({r.stdout.strip() or r.stderr.strip()})")
        pairing = json.loads(pathlib.Path(tmp, "etc", "agent.json").read_text())
        mode = oct(os.stat(pathlib.Path(tmp, "etc", "agent.json")).st_mode & 0o777)
        check(mode == "0o600", f"the secret is readable only by the agent's user ({mode})")
        stored = db.execute("select token_hash, pair_hash, paired_at from agents where name = 'Cellar box'").fetchone()
        check(stored[0] and len(stored[0]) == 64 and pairing["secret"] not in stored[0] and stored[1] is None and stored[2],
              "the database keeps only the secret's hash, and the code is used up")
        r = subprocess.run([py, "-m", "b2b_agent", "pair", url, code], env=dict(env_agent, B2B_AGENT_CONFIG_DIR=tmp + "/etc2"), capture_output=True, text=True)
        check(r.returncode != 0, "the same pairing code can't be used twice")
        agent = pairing["agent_id"]

        # what to read
        dev = {}
        for name, driver, addr in (("Sim", "simulate", "sim"), ("Cellar PLC", "logix", "127.0.0.1"), ("Temp module", "modbus", f"127.0.0.1:{mb_port}"),
                                   ("Cellar MicroLogix", "slc", f"127.0.0.1:{ml.server_address[1]}")):
            dev[name] = str(db.execute("insert into plc_devices (org_id, agent_id, name, driver, address) values (%s,%s,%s,%s,%s) returning id",
                                       (org, agent, name, driver, addr)).fetchone()[0])
        pts = {}
        for d, tag, kind, every, extra in (("Sim", "Tank01_Temp", "temperature", 1, {}), ("Sim", "Line1_Running", "running", 1, {}),
                                           ("Sim", "Line1_Case_Count", "count", 1, {}), ("Cellar PLC", "Tank12_Temp", "temperature", 2, {}),
                                           ("Cellar PLC", "No_Such_Tag", "temperature", 2, {}),
                                           ("Temp module", "hr:5", "temperature", 2, {"scale": 0.1}),
                                           ("Cellar MicroLogix", "N7:0", "temperature", 2, {"scale": 0.1}),
                                           ("Cellar MicroLogix", "N7:1", "temperature", 2, {"scale": 0.1}),
                                           ("Cellar MicroLogix", "B3:0/0", "running", 1, {})):
            pts[tag] = str(db.execute("insert into plc_points (org_id, device_id, tag, kind, every_s, scale) values (%s,%s,%s,%s,%s,%s) returning id",
                                      (org, dev[d], tag, kind, every, extra.get("scale", 1))).fetchone()[0])

        # remote support was opened from the app for an hour: the box is told, and writes it for b2b-support
        db.execute("update agents set support_until = now() + interval '1 hour' where id = %s", (agent,))
        # run
        log = open(tmp + "/agent.log", "w")
        agent_p = subprocess.Popen([py, "-m", "b2b_agent", "run"], env=env_agent, stdout=log, stderr=subprocess.STDOUT)
        procs.append(agent_p)
        time.sleep(25)
        n = dict(db.execute("select point_id::text, count(*) from plc_readings group by 1").fetchall())
        check(all(n.get(pts[t], 0) > 0 for t in ("Tank01_Temp", "Line1_Running", "Line1_Case_Count", "Tank12_Temp", "hr:5", "N7:0", "N7:1", "B3:0/0")),
              f"readings arrive from all four devices ({sum(n.values())} so far)")
        lat_ml = dict(db.execute("select point_id::text, value from plc_latest").fetchall()).get(pts["N7:1"], 0)
        check(abs(lat_ml - 61.2) < 1e-9, f"the MicroLogix integer is scaled (612 × 0.1 = {lat_ml:.1f} °F)")
        ml_status = db.execute("select status from plc_devices where name = 'Cellar MicroLogix'").fetchone()[0]
        check(ml_status.get("ok") and ml_status.get("model") == "MicroLogix 1400 (1766-LEC)", f"the MicroLogix model is reported ({ml_status.get('model')})")
        check(ml.writes == [], f"nothing that would change the MicroLogix was ever sent {ml.writes or ''}")
        lat = dict(db.execute("select point_id::text, value from plc_latest").fetchall())
        check(abs(lat.get(pts["hr:5"], 0) - 58.5) < 1e-9, "the Modbus register is scaled (585 × 0.1 = 58.5 °F)")
        check(lat.get(pts["Tank12_Temp"]) == 0.0, "the ControlLogix tag value arrives")
        check(n.get(pts["Line1_Running"], 0) <= 3, f"an on/off signal is sent only when it changes ({n.get(pts['Line1_Running'], 0)} readings)")
        su = int(pathlib.Path(tmp, "var", "support-until").read_text().strip() or 0)
        check(abs(su - (time.time() + 3600)) < 120, "the box learns remote support is open, for the tunnel service to act on")
        a_row = db.execute("select version, info, last_seen from agents where id = %s", (agent,)).fetchone()
        check(a_row[0] == "1.0.0" and a_row[1].get("hostname") and a_row[2], "the heartbeat records version, host and last seen")
        st = {r[0]: r[1] for r in db.execute("select name, status from plc_devices").fetchall()}
        check(st["Cellar PLC"].get("ok") and "No_Such_Tag" in (st["Cellar PLC"].get("error") or ""),
              "a tag that doesn't exist is reported on its device, and the device stays connected")
        check(st["Temp module"].get("ok") and st["Sim"].get("ok"), "device status is reported")
        tags = db.execute("select tags from plc_devices where name = 'Sim'").fetchone()[0]
        check(tags and any(t["name"] == "Tank01_Temp" for t in tags), "the tag list is sent for picking in the app")

        # outage: the edge function goes away, readings wait on the box, then catch up
        edge.terminate()
        edge.wait(10)
        before = db.execute("select count(*) from plc_readings").fetchone()[0]
        time.sleep(15)
        buf = sqlite3.connect(tmp + "/var/buffer.db").execute("select count(*) from q").fetchone()[0]
        check(buf > 0, f"with no connection, readings wait on the box ({buf} waiting)")
        edge = start_edge()
        wait_port(8000, 60)
        time.sleep(25)
        after = db.execute("select count(*) from plc_readings").fetchone()[0]
        buf2 = sqlite3.connect(tmp + "/var/buffer.db").execute("select count(*) from q").fetchone()[0]
        check(after >= before + buf and buf2 < buf, f"after the outage the waiting readings are delivered ({before} → {after}, {buf2} left)")
        gap = db.execute("select max(d) from (select ts - lag(ts) over (order by ts) as d from plc_readings where point_id = %s) x", (pts["Line1_Case_Count"],)).fetchone()[0]
        check(gap is not None and gap.total_seconds() < 5, f"no gap in the data across the outage (largest {gap})")

        # email alerts: a reading crosses its alert line, then comes back
        def wait_email(n, t=20):
            end = time.time() + t
            while time.time() < end and len(emails) < n:
                time.sleep(0.3)
            return len(emails) >= n
        db.execute("update plc_points set high = 40, target_name = 'T-01' where id = %s", (pts["Tank01_Temp"],))
        got = wait_email(1)
        e = emails[0] if got else {}
        check(got and e.get("to") == ["owner@x.test", "night@x.test"] and "T-01 temperature" in e.get("subject", "") and "above the 40" in e.get("subject", ""),
              f"going out of range emails the alert list within seconds ({e.get('subject')})")
        check("https://bintobottle.example.com/#go=plc" in e.get("text", "") and ("PM" in e.get("text", "") or "AM" in e.get("text", "")),
              "the email says when, in the company's time zone, with a link to the app")
        n_after_one = len(emails); time.sleep(6)
        check(len(emails) == n_after_one, "staying out of range doesn't send more emails")
        db.execute("update plc_points set high = 90 where id = %s", (pts["Tank01_Temp"],))
        got = wait_email(n_after_one + 1)
        check(got and "back to normal" in emails[-1].get("subject", ""), f"back in range sends one more ({emails[-1].get('subject') if got else ''})")
        # a box that stops checking in is caught by the five-minute sweep
        db.execute("insert into agents (org_id, name, token_hash, paired_at, last_seen) values (%s, 'Packaging box', 'h-spare', now() - interval '1 day', now() - interval '20 minutes')", (org,))
        s, b = post(f"http://127.0.0.1:{shim_port}/functions/v1/alerts", {"action": "sweep"})
        check(s == 401, "the sweep refuses a caller without the key")
        req = urllib.request.Request(f"http://127.0.0.1:{shim_port}/functions/v1/alerts", data=b'{"action":"sweep"}', method="POST",
                                     headers={"Content-Type": "application/json", "x-b2b-cron": cron_key})
        with urllib.request.urlopen(req, timeout=30) as r:
            sw = json.loads(r.read())
        check(sw.get("found", 0) >= 1 and "Packaging box stopped reporting" in emails[-1].get("text", ""), f"a box that stops reporting is emailed ({sw})")
        # the Test button, and who may use it
        s, b = post(f"http://127.0.0.1:{shim_port}/functions/v1/alerts", {"action": "test"}, "tok-owner")
        check(s == 200 and b.get("to") == 2 and emails[-1].get("subject", "").startswith("Test alert"), "an owner can send a test email to the list")
        s, b = post(f"http://127.0.0.1:{shim_port}/functions/v1/alerts", {"action": "test"}, "tok-crew")
        check(s == 403, "crew can't send test emails")
        s, b = post(f"http://127.0.0.1:{shim_port}/functions/v1/alerts", {"action": "status"}, "tok-crew")
        check(s == 200 and b.get("email") is True and b.get("provider") == "Resend", "the app can see email is set up")
        pend = db.execute("select count(*) from plc_alerts where emailed_at is null and attempts < 5").fetchone()[0]
        check(pend == 0, f"every alert was emailed once ({pend} waiting)")

        # the endpoint's own checks
        tok = pairing["secret"]
        p2 = str(db.execute("insert into agents (org_id, name, token_hash) values (%s, 'theirs', 'x') returning id", (org2,)).fetchone()[0])
        d2 = str(db.execute("insert into plc_devices (org_id, agent_id, name, driver, address) values (%s,%s,'their plc','logix','1.1.1.1') returning id", (org2, p2)).fetchone()[0])
        p_their = str(db.execute("insert into plc_points (org_id, device_id, tag, kind) values (%s,%s,'T','temperature') returning id", (org2, d2)).fetchone()[0])
        s, b = post(fn, {"action": "ingest", "rows": [[p_their, int(time.time() * 1000), 99]]}, tok)
        check(s == 200 and b.get("stored") == 0, "readings for another company's point are ignored")
        s, b = post(fn, {"action": "tags", "device_id": d2, "tags": [{"name": "x"}]}, tok)
        check(s == 404, "an agent can't touch another company's device")
        s, b = post(fn, {"action": "config"}, "b2ba_" + "x" * 43)
        check(s == 401, "a made-up secret is refused")
        s, b = post(fn, {"action": "config"})
        check(s == 401, "no secret, no access")
        s, b = post(fn, {"action": "ingest", "rows": [[pts["Tank01_Temp"], 1, 1]] * 5001}, tok)
        check(s == 413, "oversized batches are refused")
        s, b = post(fn, {"action": "config"}, tok)
        check(s == 200 and all(d["id"] != d2 for d in b["devices"]) and len(b["points"]) == 9,
              "config holds only this agent's devices and points")

        # disconnecting from the app stops it at once
        db.execute("set request.uid = '00000000-0000-0000-0000-00000000000a'")
        db.execute("select public.revoke_agent(%s)", (agent,))
        db.execute("reset request.uid")
        s, b = post(fn, {"action": "config"}, tok)
        check(s == 401, "a disconnected agent's secret stops working")
        c1 = db.execute("select count(*) from plc_readings").fetchone()[0]
        time.sleep(15)
        c2 = db.execute("select count(*) from plc_readings").fetchone()[0]
        check(c2 == c1 and agent_p.poll() is None, "nothing more arrives from it, and the agent keeps running without crashing")
        agent_p.terminate()
        agent_p.wait(20)
        check(agent_p.returncode in (0, -15), f"the agent stops cleanly (exit {agent_p.returncode})")
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        mb.shutdown()
        ml.shutdown()
        mail.shutdown()
        print(open(tmp + "/agent.log").read()[-1500:] if os.path.exists(tmp + "/agent.log") else "", file=sys.stderr)
    print("ALL PASSED" if not fails else f"{fails} FAILED")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
