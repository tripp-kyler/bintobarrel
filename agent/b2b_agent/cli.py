"""b2b-agent: the Bin to Bottle site agent.

  b2b-agent pair <Supabase address> <pairing code>   connect this box to a company (code from Setup →
                                                      Connected equipment in the app)
  b2b-agent run                                       read devices and send readings (systemd runs this)
  b2b-agent status                                    what the agent is doing right now
  b2b-agent test --driver logix 10.0.5.20 Tank12_Temp [more tags]   read once and print, nothing is sent
  b2b-agent discover --driver logix 10.0.5.20         list the tags on a device
  b2b-agent version

Drivers: logix (ControlLogix, CompactLogix), micro800, slc (SLC 500, MicroLogix, PLC-5), modbus, opcua, simulate.
The agent only reads. It never writes to a PLC, controller or any other device."""
import argparse
import json
import logging
import os
import platform
import socket
import sys
import time

from . import VERSION, state
from .api import Api, ApiError, check_url
from .drivers import ReadError, make


def cmd_pair(a):
    try:
        url = check_url(a.url)
    except ValueError as e:
        sys.exit(str(e))
    try:
        res = Api(url).call("pair", code=a.code, version=VERSION,
                            info={"hostname": socket.gethostname(), "os": platform.platform(terse=True)})
    except ApiError as e:
        sys.exit(f"Pairing didn't work: {e}")
    path = state.save_pairing({"url": url, "secret": res["secret"], "agent_id": res["agent"]["id"],
                               "agent_name": res["agent"]["name"], "company": res.get("company", ""),
                               "paired_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    print(f"Paired with {res.get('company') or 'Bin to Bottle'} as \"{res['agent']['name']}\". Saved to {path}.")
    print("Start it with: sudo systemctl restart b2b-agent")


def cmd_run(_a):
    from .runner import Runner
    Runner().run()


def cmd_status(_a):
    p = state.load_pairing()
    if not p:
        print("Not paired yet. Run: sudo b2b-agent pair <Supabase address> <pairing code>")
        return
    print(f"Paired with {p.get('company')} as \"{p.get('agent_name')}\" ({p.get('url')})")
    s = state.load_json("status.json")
    if not s:
        print("Not running yet, or hasn't reported. Check: sudo systemctl status b2b-agent")
        return
    age = time.time() - s.get("at", 0)
    i = s.get("info", {})
    print(f"Last heartbeat {int(age)} s ago. {i.get('buffered', 0)} readings waiting to send, {i.get('sent_total', 0)} sent since start.")
    if i.get("last_error"):
        print(f"Last problem: {i['last_error']}")
    for d in s.get("devices", []):
        print(f"  {'OK  ' if d.get('ok') else 'DOWN'} {d.get('id')}  {d.get('read', 0)} reads  {d.get('error') or ''}")


def _driver(a):
    d = make(a.driver, a.address, json.loads(a.options) if a.options else {})
    d.connect()
    return d


def cmd_test(a):
    d = _driver(a)
    try:
        for tag, v in d.read(a.tags).items():
            print(f"{tag:40} {'ERROR ' + str(v) if isinstance(v, ReadError) else v}")
    finally:
        d.close()


def cmd_discover(a):
    d = _driver(a)
    try:
        tags = d.discover()
        for t in tags:
            print(f"{t['name']:50} {t.get('type') or ''}")
        print(f"{len(tags)} tags")
    finally:
        d.close()


def main(argv=None):
    logging.basicConfig(level=os.environ.get("B2B_AGENT_LOG", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(prog="b2b-agent", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pair", help="connect this box to a company")
    p.add_argument("url")
    p.add_argument("code")
    p.set_defaults(fn=cmd_pair)
    sub.add_parser("run", help="read devices and send readings").set_defaults(fn=cmd_run)
    sub.add_parser("status", help="what the agent is doing").set_defaults(fn=cmd_status)
    for name, fn in (("test", cmd_test), ("discover", cmd_discover)):
        p = sub.add_parser(name)
        p.add_argument("--driver", required=True, choices=["logix", "micro800", "slc", "modbus", "opcua", "simulate"])
        p.add_argument("--options", help='driver options as JSON, e.g. \'{"unit": 2}\'')
        p.add_argument("address")
        if name == "test":
            p.add_argument("tags", nargs="+")
        p.set_defaults(fn=fn)
    sub.add_parser("version").set_defaults(fn=lambda _a: print(VERSION))
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
