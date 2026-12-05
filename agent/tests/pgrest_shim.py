"""A tiny stand-in for Supabase's REST API (PostgREST), for the end-to-end test only.

It answers just the requests the "agent" edge function makes (select with eq/in filters, update, rpc) against
a local Postgres, as the service role would (no row level security). Not for anything but tests.

  python tests/pgrest_shim.py <port> <postgres conninfo>"""
import json
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg
from psycopg.types.json import Jsonb

IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")
TABLES = {"agents", "orgs", "plc_devices", "plc_points", "plc_latest", "plc_readings"}
FUNCS = {"plc_ingest"}
CONN = None


def ident(s):
    if not IDENT.match(s):
        raise ValueError(f"bad identifier {s!r}")
    return f'"{s}"'


def where(params):
    sql, args = [], []
    for k, vals in params.items():
        if k in ("select", "order", "limit"):
            continue
        v = vals[0]
        op, _, val = v.partition(".")
        if op == "eq":
            sql.append(f"{ident(k)}::text = %s")
            args.append(val)
        elif op == "in":
            items = [x.strip().strip('"') for x in val.strip("()").split(",") if x.strip()]
            sql.append(f"{ident(k)}::text = any(%s)")
            args.append(items)
        else:
            raise ValueError(f"unsupported filter {k}={v}")
    return (" where " + " and ".join(sql)) if sql else "", args


def cols(params):
    s = params.get("select", ["*"])[0]
    if s == "*":
        return "*"
    return ", ".join(ident(c.strip()) for c in s.split(",") if c.strip())


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, status, body=None):
        data = b"" if body is None else json.dumps(body, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def run(self, method):
        u = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(u.query, keep_blank_values=True)
        single = (self.headers.get("Accept") or "").startswith("application/vnd.pgrst.object+json")
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
        m = re.match(r"^/rest/v1/(rpc/)?([a-z_]+)$", u.path)
        if not m:
            return self.reply(404, {"message": "not found"})
        is_rpc, name = bool(m.group(1)), m.group(2)
        with CONN.cursor(row_factory=psycopg.rows.dict_row) as cur:
            if is_rpc and method == "POST" and name in FUNCS:
                names = list(body.keys())
                cur.execute(f"select public.{ident(name)}(" + ", ".join(f"{ident(k)} => %s" for k in names) + ") as r",
                            [Jsonb(body[k]) if isinstance(body[k], (list, dict)) else body[k] for k in names])
                return self.reply(200, cur.fetchone()["r"])
            if name not in TABLES:
                return self.reply(404, {"message": f"no table {name}"})
            w, args = where(params)
            if method == "GET":
                cur.execute(f"select {cols(params)} from public.{ident(name)}{w}", args)
                rows = cur.fetchall()
            elif method == "PATCH":
                keys = list(body.keys())
                sets = ", ".join(f"{ident(k)} = %s" for k in keys)
                vals = [Jsonb(body[k]) if isinstance(body[k], (list, dict)) else body[k] for k in keys]
                cur.execute(f"update public.{ident(name)} set {sets}{w} returning {cols(params)}", vals + args)
                rows = cur.fetchall()
                if "return=representation" not in (self.headers.get("Prefer") or ""):
                    return self.reply(204)
            else:
                return self.reply(405, {"message": "method"})
            if single:
                return self.reply(200, rows[0]) if len(rows) == 1 else self.reply(406, {"message": "not one row"})
            return self.reply(200, rows)

    def handle_method(self, method):
        try:
            self.run(method)
        except Exception as e:
            self.reply(400, {"message": str(e)})

    def do_GET(self):
        self.handle_method("GET")

    def do_PATCH(self):
        self.handle_method("PATCH")

    def do_POST(self):
        self.handle_method("POST")


if __name__ == "__main__":
    CONN = psycopg.connect(sys.argv[2], autocommit=True)
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
