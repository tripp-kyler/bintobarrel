"""A tiny stand-in for Supabase's REST and auth APIs, for the end-to-end test only.

It answers just the requests the "agent" and "alerts" edge functions make (select with eq/in/is/lt filters,
order, limit, counts, update, rpc; the signed-in user behind a token) against a local Postgres, as the service
role would (no row level security), and passes /functions/v1/<name> calls on to the functions. Tests only.

  python tests/pgrest_shim.py <port> <postgres conninfo> [functions json: {"alerts": 8001}] [tokens json: {"tok": "uid"}]"""
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg
from psycopg.types.json import Jsonb

IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")
TABLES = {"agents", "orgs", "plc_devices", "plc_points", "plc_latest", "plc_readings", "plc_alerts", "alert_settings", "org_members"}
FUNCS = {"plc_ingest", "plc_sweep", "can_edit_setup"}
CONN = DSN = None
FUNCTIONS, TOKENS, USERS = {}, {}, {}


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
        elif op == "is" and val == "null":
            sql.append(f"{ident(k)} is null")
        elif op in ("lt", "gt", "gte", "lte"):
            sql.append(f"{ident(k)} {dict(lt='<', gt='>', gte='>=', lte='<=')[op]} %s")
            args.append(val)
        else:
            raise ValueError(f"unsupported filter {k}={v}")
    return (" where " + " and ".join(sql)) if sql else "", args


def tail(params):
    out = ""
    if "order" in params:
        c, _, d = params["order"][0].partition(".")
        out += f" order by {ident(c)} {'desc' if d.startswith('desc') else 'asc'}"
    if "limit" in params:
        out += f" limit {int(params['limit'][0])}"
    return out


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
        tok = (self.headers.get("Authorization") or "").replace("Bearer ", "")
        if u.path == "/auth/v1/user":
            uid = TOKENS.get(tok)
            return self.reply(200, {"id": uid, "email": USERS.get(uid, ""), "aud": "authenticated"}) if uid else self.reply(401, {"message": "bad token"})
        fm = re.match(r"^/functions/v1/([a-z-]+)$", u.path)
        if fm and fm.group(1) in FUNCTIONS:
            data = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            req = urllib.request.Request(f"http://127.0.0.1:{FUNCTIONS[fm.group(1)]}/", data=data, method="POST",
                                         headers={k: v for k, v in self.headers.items() if k.lower() in ("content-type", "authorization", "x-b2b-cron")})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return self.reply(r.status, json.loads(r.read() or b"null"))
            except urllib.error.HTTPError as e:
                return self.reply(e.code, json.loads(e.read() or b"null"))
        params = urllib.parse.parse_qs(u.query, keep_blank_values=True)
        single = (self.headers.get("Accept") or "").startswith("application/vnd.pgrst.object+json")
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
        m = re.match(r"^/rest/v1/(rpc/)?([a-z_]+)$", u.path)
        if not m:
            return self.reply(404, {"message": "not found"})
        is_rpc, name = bool(m.group(1)), m.group(2)
        with psycopg.connect(DSN, autocommit=True) as conn, conn.transaction(), conn.cursor(row_factory=psycopg.rows.dict_row) as cur:  # one per request: requests run in parallel
            cur.execute("select set_config('request.uid', %s, true)", (TOKENS.get(tok, ""),))  # who the token belongs to
            if is_rpc and method == "POST" and name in FUNCS:
                names = list((body or {}).keys())
                cur.execute(f"select public.{ident(name)}(" + ", ".join(f"{ident(k)} => %s" for k in names) + ") as r",
                            [Jsonb(body[k]) if isinstance(body[k], (list, dict)) else body[k] for k in names])
                return self.reply(200, cur.fetchone()["r"])
            if name not in TABLES:
                return self.reply(404, {"message": f"no table {name}"})
            w, args = where(params)
            if method == "HEAD":
                cur.execute(f"select count(*) as n from public.{ident(name)}{w}", args)
                n = cur.fetchone()["n"]
                self.send_response(200)
                self.send_header("Content-Range", f"*/{n}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if method == "GET":
                cur.execute(f"select {cols(params)} from public.{ident(name)}{w}{tail(params)}", args)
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

    def do_HEAD(self):
        self.handle_method("HEAD")

    def do_PATCH(self):
        self.handle_method("PATCH")

    def do_POST(self):
        self.handle_method("POST")


if __name__ == "__main__":
    DSN = sys.argv[2]
    CONN = psycopg.connect(DSN, autocommit=True)
    FUNCTIONS.update(json.loads(sys.argv[3]) if len(sys.argv) > 3 else {})
    TOKENS.update(json.loads(sys.argv[4]) if len(sys.argv) > 4 else {})
    USERS.update({r[0]: r[1] for r in CONN.execute("select id::text, email from auth.users").fetchall()})
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
