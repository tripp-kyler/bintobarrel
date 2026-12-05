"""OPC UA: read from a server that is already there, such as Kepware, Ignition or a PLC with OPC UA built in.
Handy for other PLC brands. Reads only.

address: "opc.tcp://10.0.5.50:49320". Tags are node ids: "ns=2;s=Channel1.Cellar.Tank12_Temp".
A user name and password, if the server needs one, live only on the agent box, in
/etc/b2b-agent/opcua.json: {"opc.tcp://10.0.5.50:49320": {"username": "...", "password": "..."}}."""
import json
import os

from . import Driver, ReadError, refuse_writes


def credentials(address):
    path = os.path.join(os.environ.get("B2B_AGENT_CONFIG_DIR") or os.environ.get("CONFIGURATION_DIRECTORY") or "/etc/b2b-agent", "opcua.json")
    try:
        with open(path) as f:
            return json.load(f).get(address) or {}
    except (OSError, ValueError):
        return {}


class OPCUADriver(Driver):
    def __init__(self, address, options=None):
        super().__init__(address, options)
        self.client = None

    def connect(self):
        try:
            from asyncua.sync import Client
        except ImportError:
            raise ConnectionError("OPC UA support isn't installed on this agent (pip install 'b2b-agent[opcua]').")
        c = Client(self.address.strip(), timeout=float(self.options.get("timeout", 5)))
        cred = credentials(self.address.strip())
        if cred.get("username"):
            c.set_user(cred["username"])
            c.set_password(cred.get("password", ""))
        c.connect()
        self.client = c

    def read(self, tags):
        out = {}
        for t in tags:
            try:
                node = refuse_writes(self.client.get_node(t), ("write_value", "set_value", "write_attribute", "set_attribute", "write_params"))
                out[t] = node.read_value()
            except Exception as e:  # unknown node, bad type, access denied
                out[t] = ReadError(str(e)[:200])
        return out

    def discover(self, limit=5000):
        from asyncua import ua
        out, todo, seen = [], [self.client.nodes.objects], set()
        while todo and len(out) < limit and len(seen) < limit * 4:
            node = todo.pop(0)
            try:
                kids = node.get_children()
            except Exception:
                continue
            for k in kids:
                nid = k.nodeid.to_string()
                if nid in seen or nid.startswith("i="):  # skip the standard server address space
                    continue
                seen.add(nid)
                try:
                    cls = k.read_node_class()
                except Exception:
                    continue
                if cls == ua.NodeClass.Variable:
                    out.append({"name": nid, "type": "", "dims": None})
                elif cls == ua.NodeClass.Object:
                    todo.append(k)
        return out

    def close(self):
        if self.client:
            try:
                self.client.disconnect()
            finally:
                self.client = None
