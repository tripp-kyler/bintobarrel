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

## MicroLogix (most sites)

- **MicroLogix 1100 and 1400, SLC 5/05:** Ethernet is built in. Use the PLC's IP address and pick
  **MicroLogix, SLC 500 or PLC-5** in the app.
- **MicroLogix 1000, 1200 and 1500:** serial only. Add a **1761-NET-ENI** on the processor's serial port and use
  the ENI's IP address. (Reading over serial straight from the box isn't supported.)
- **Addresses:** `N7:10` (integer), `F8:3` (float), `L9:0` (long), `B3:0/5` (bit), `T4:2.ACC` (timer), `C5:0.ACC`
  (counter). Temperatures are often kept in integer files as tenths of a degree: set **Multiply by** to 0.1.
- The box reads neighbouring elements of a file (`N7:0` to `N7:20`) in one request, which keeps a MicroLogix's
  single communication channel free for everything else talking to it.
- MicroLogix processors don't send a list of their data files the way Logix PLCs send tags, so addresses are typed
  in. The box shows the processor model it found (for example "MicroLogix 1400 (1766-LEC)") on the device.
- Tested against a MicroLogix 1400 simulator that speaks EtherNet/IP and PCCC the way the processor does. Not yet
  against a real processor; check the first site's readings against the PLC's own display.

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

## Email alerts

Alerts go out when a reading leaves its alert range, a fault comes on, a box stops reporting for 10 minutes, or a
box can't reach a PLC; optionally again when things are back to normal. The people who can change Setup choose who
gets them in **Setup → Connected equipment → Email alerts** (anyone on the team, plus other addresses such as an
on-call phone's email-to-text address).

- Alarms are checked in the database the moment a reading arrives, and emailed within seconds by the `alerts`
  edge function. A reading hovering on the line doesn't send a stream: it has to come back inside the range by
  0.3° before it counts as normal again.
- A box that goes quiet is caught by a check every five minutes (pg_cron calls the `alerts` function).
- Email is sent through **Resend** or **Postmark**. Once per company project (the new-customer runbook does it):
  1. Edge function secrets: `RESEND_API_KEY` (or `POSTMARK_SERVER_TOKEN`) and `ALERTS_FROM`, for example
     `Bin to Bottle alerts <alerts@yourdomain.com>`. The sending domain must be verified with the provider (a few
     DNS records on your own domain, not the customer's).
  2. In the SQL editor: `select public.schedule_alert_sweep('https://<ref>.supabase.co');` This makes a random key
     that stays in the database's vault and has the database check for quiet boxes every five minutes.
- Until email is set up, alerts still show on Today and in the alert history, and the app says email isn't on.

## Remote support (WireGuard)

Support people reach a box over a WireGuard tunnel through a small hub you run. The customer decides when:
the tunnel is closed until someone who can change Setup taps **Allow for 4 hours** (or 24) on the box in
Connected equipment, and the box closes it again when the time is up. Someone on site with `sudo` can also run
`b2b-support on 2` or `b2b-support off`.

```
 support laptop ──WireGuard──►  hub (10.77.0.1)  ◄──WireGuard── box (only while the customer allows it)
 10.77.255.x                    firewall: support → box SSH only                10.77.0.x
```

- **What the tunnel can reach:** support people can reach a box's SSH port (and ping it). Boxes can't reach each
  other or support people, and nothing reaches the plant network behind a box. That's enforced twice: by the hub's
  firewall, and by each box, which only accepts traffic from the support addresses.
- **Keys:** each box makes its own WireGuard key; only its public key goes to the hub. Support people do the same.
  SSH on the box takes keys only (no passwords, no root login), for a `b2b` user with the support team's keys.
- **The hub:** a $4–6 a month Debian server.
  ```bash
  sudo ./ops/support-hub/hub.sh setup support.yourdomain.com          # once
  sudo ./ops/support-hub/hub.sh add-support kyler <laptop public key>  # each support person
  sudo ./ops/support-hub/hub.sh add-box two-towns cellar-box <box key> # each box; prints its enroll command
  ```
  Then on the box: `sudo ./install.sh --support --ssh-keys support_keys.pub`, and the enroll command the hub
  printed. Limit SSH to the hub itself to your own address with a cloud firewall.
- **Sites that block outgoing UDP:** WireGuard needs outgoing UDP to the hub's port. If a site blocks it, run the
  hub on UDP 443 (`hub.sh setup support.yourdomain.com 443`), which is open almost everywhere.

### If you'd rather not run a hub

- **Tailscale** (WireGuard underneath, works through any firewall): tag boxes `tag:b2b-box`, keep Tailscale SSH or
  plain SSH, and set an access policy so only `group:support` reaches `tag:b2b-box:22` and boxes reach nothing.
  Turn on **Tailnet Lock** so Tailscale's coordination servers can't add a device to your network. The
  open-on-request behaviour would then come from `tailscale up` / `tailscale down` in `b2b-support`.
- **Headscale** (self-hosted Tailscale control server) or **NetBird** (self-hostable, WireGuard, with access
  policies) give the same without a third-party control plane.
- The built-in hub is the simplest to reason about: one small server you own, one firewall file, no outside
  service. Tailscale is the easiest choice if a site's firewall is strict.

## Checking on a box

```bash
b2b-agent status                      # paired company, last heartbeat, readings waiting, each device
sudo journalctl -u b2b-agent -n 100   # the log
b2b-agent test --driver logix 10.0.5.20 Tank12_Temp    # read a tag once, nothing is sent
b2b-agent discover --driver logix 10.0.5.20            # list the PLC's tags
b2b-agent test --driver slc 10.0.5.31 N7:10 F8:3        # a MicroLogix
sudo b2b-support status                                 # remote support: set up? open? last contact with the hub
```

To update the agent, pull the new version of this repo and run `sudo ./install.sh` again; it keeps the
pairing and restarts the service.
