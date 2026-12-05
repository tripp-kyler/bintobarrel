# Bin to Bottle site agent

Reads Allen-Bradley PLCs (ControlLogix, CompactLogix, Micro800, SLC 500, MicroLogix), Modbus TCP modules and OPC
UA servers on a plant network and sends the readings to one company's Bin to Bottle database. **Read only.**

- Install on the box: `sudo ./install.sh --harden` (add `--opcua` for OPC UA).
- Pair: `sudo b2b-agent pair https://<ref>.supabase.co <code from Setup → Connected equipment>`.
- Everything about hardware, networks, PLC settings and probes: `docs/operations/AGENT.md`.

## Tests

```bash
python -m venv .venv && .venv/bin/pip install -e ".[opcua]" cpppo psycopg[binary]
.venv/bin/python -m unittest -v tests.test_agent     # drivers against real protocol servers, read-only checks
.venv/bin/python tests/e2e.py --pg "host=... port=... user=postgres" --deno $(which deno)   # whole path
```

`tests/e2e.py` runs the real agent against a simulated ControlLogix, a Modbus server and the simulator, through
the real `agent` edge function (under Deno) into the real database functions on a local Postgres.
