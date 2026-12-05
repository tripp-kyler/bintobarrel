"""Talks to the company's "agent" edge function. Outgoing HTTPS only; nothing ever connects in to the agent."""
import json
import re
import ssl
import urllib.error
import urllib.request

from . import VERSION


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def check_url(url):
    """The company's Supabase address. Plain http is allowed only to this machine, for testing."""
    url = url.strip().rstrip("/")
    if re.fullmatch(r"https://[a-z0-9]{20}\.supabase\.co", url) or re.fullmatch(r"http://(127\.0\.0\.1|localhost)(:\d+)?", url):
        return url
    raise ValueError("That should be the company's Supabase address, like https://abcdefghijklmnopqrst.supabase.co")


class Api:
    def __init__(self, url, secret=None, timeout=20):
        self.endpoint = check_url(url) + "/functions/v1/agent"
        self.secret = secret
        self.timeout = timeout
        self.ctx = ssl.create_default_context()

    def call(self, action, **body):
        data = json.dumps(dict(body, action=action), separators=(",", ":")).encode()
        req = urllib.request.Request(self.endpoint, data=data, method="POST", headers={
            "Content-Type": "application/json", "User-Agent": f"b2b-agent/{VERSION}",
            **({"Authorization": "Bearer " + self.secret} if self.secret else {}),
        })
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx if self.endpoint.startswith("https") else None) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("error") or str(e)
            except Exception:
                msg = str(e)
            raise ApiError(e.code, msg)
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            raise ApiError(0, f"Can't reach Bin to Bottle: {getattr(e, 'reason', e)}")
