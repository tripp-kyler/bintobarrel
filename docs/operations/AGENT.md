# The site agent: reading PLCs and temperature probes

A small computer at each site (the **box**) runs the Bin to Bottle agent. It reads PLCs, temperature modules
and OPC UA servers on the plant network and sends the readings to that company's own database. It is **read
only**: the agent has no code that writes to equipment, the PLC libraries' write commands are switched off on
every connection, and a test fails the build if a write call ever appears.

```
 Plant network (PLCs, I/O)                    Office network / internet
 ┌─────────────┐   EtherNet/IP 44818   ┌───────────┐   HTTPS 443, outgoing only   ┌──────────────────────┐
 │ CompactLogix├──────────────────────►│           ├─────────────────────────────►│ <company>.supabase.co│
 │ Micro850    │   Modbus TCP 502      │  the box  │                              │  "agent" function    │
 │ RTD module  ├──────────────────────►│ (agent)   │   nothing connects in        │  company's database  │
 │ Kepware     │   OPC UA 4840/49320   │           │◄──── ✕                        └──────────────────────┘
 └─────────────┘                       └───────────┘
```

## What we ship

- **Hardware:** a fanless mini PC (Intel N100 class, 8 GB RAM, 128 GB SSD, two network ports), about
  $200–400. Two ports let the box sit on the plant network and the office network with no routing between
  them (Linux doesn't forward between interfaces unless told to).
- **Software:** Debian 12 or Ubuntu 24.04 LTS, then from a checkout of this repo:

  ```bash
  cd agent && sudo ./install.sh --harden          # add --opcua for sites that read through Kepware
  ```

  `--harden` turns on automatic security updates, a firewall that refuses every incoming connection except
  SSH, and clock sync. The agent runs as its own user with no privileges, can't write outside its own folder,
  and can only open network connections (see `agent/b2b-agent.service`).
- **Pairing:** in the company's app, Setup → Connected equipment → **Pair a new box** gives a one-time code
  (valid one hour). On the box:

  ```bash
  sudo b2b-agent pair https://<ref>.supabase.co ABCDE-23456
  sudo systemctl start b2b-agent
  ```

  Pair before shipping, or have the site do it. The box keeps a secret that only it knows; the database keeps
  only its hash. **Disconnect** in the app kills the secret at once; **Replace box** pairs a new one and the old
  one stops working.

## Network and firewall (for the site's IT or controls person)

| From | To | Port | Why |
| --- | --- | --- | --- |
| box | each PLC | TCP 44818 | EtherNet/IP (Allen-Bradley Logix, Micro800, SLC/MicroLogix) |
| box | Modbus modules | TCP 502 | Modbus TCP temperature modules and meters |
| box | OPC UA server | TCP 4840, or Kepware's 49320 | only if reading through OPC UA |
| box | `<ref>.supabase.co` | TCP 443 | sending readings (HTTPS) |
| box | Debian/Ubuntu mirrors | TCP 443/80 | security updates |
| anything | box | none | nothing needs to connect to the box |

Remote support, if wanted, should come through the site's own VPN or remote-access tool, not an open port.

## On the PLC

- **Make the tags the agent reads read-only from outside.** In Studio 5000 (v18 and later), set each tag's
  **External Access** to **Read Only**. Even a misconfigured client then can't change them. Micro800 and
  SLC/MicroLogix don't have this setting; the agent's own read-only design and the plant firewall cover them.
- **Tag names:** controller-scoped tags are easiest (`Tank12_Temp`). Program tags work as
  `Program:Cellar.Tank12_Temp`, structure members as `Tank12.Temp`, array elements as `Temps[11]`.
- **Scaling:** if the PLC holds raw counts or tenths, set **Multiply by** / **Then add** on the signal in the app
  instead of changing the PLC program.

## Getting tank temperatures off Ranco controllers

Most Ranco tank controllers (the ETC series) are standalone thermostats with no data port, so the
temperature can't be read from them. Leave each Ranco controlling its glycol solenoid, and add a **second
probe** per tank for monitoring:

1. **Into the PLC (recommended if you have one nearby).** A Pt100 RTD in a thermowell on each tank, wired to an
   RTD input module, for example:
   - Micro800: 2080-RTD2 plug-in (2 channels) or 2085-IRT4 expansion module (4 channels).
   - CompactLogix 5370: 1769-IR6 (6 channels). CompactLogix 5380: 5069-IY4 (4 universal channels).
   - POINT I/O: 1734-IR2 (2 channels).
   The PLC program just copies each channel to a tag like `Tank12_Temp`; the agent reads the tag.
2. **No PLC needed:** a Modbus TCP RTD module (for example Advantech ADAM-6015, Moxa ioLogik E1260 or an
   Acromag unit). The agent reads it directly with addresses like `ir:0` and a 0.1 scale.
3. **4–20 mA transmitters** on probes far from the panel, into an analog input module, scaled in the app.

Later, if the Ranco controllers are replaced with PLC control, the same tags keep working and nothing changes
in Bin to Bottle.

## What gets sent, and how much

- Each signal is read on its own schedule (every 2 s for on/off signals, every 60 s for tank temperatures by
  default). A reading is sent only if it changed by more than the signal's deadband, and at least once every
  15 minutes, so 200 tank probes add up to a few thousand readings an hour, not hundreds of thousands.
- Every reading is kept for 30 days; 15-minute minimum, average and maximum are kept for good.
- If the internet drops, readings wait on the box (about two million fit) and are sent when it's back.
- Clock: the box corrects its timestamps to the database's clock if they drift more than two seconds.

## Checking on a box

```bash
b2b-agent status                      # paired company, last heartbeat, readings waiting, each device
sudo journalctl -u b2b-agent -n 100   # the log
b2b-agent test --driver logix 10.0.5.20 Tank12_Temp    # read a tag once, nothing is sent
b2b-agent discover --driver logix 10.0.5.20            # list the PLC's tags
```

To update the agent, pull the new version of this repo and run `sudo ./install.sh` again; it keeps the
pairing and restarts the service.
