---
id: connect-equipment
title: Connect PLCs and temperature probes
role: maintenance
order: 20
minutes: 10
summary: Pair the site box, add your PLCs, choose which tags to read and who gets alert emails, so tank temperatures, line stops, counts, run hours and faults show up live.
practice: plc
checks: page:plc page:vessel act:plcPair act:plcDevice act:plcPoint act:plcRevoke act:plcRename act:plcAlertSet act:plcTestEmail act:plcSupport
---
A small computer at your site, the **box**, reads your PLCs and temperature modules over the plant network and sends the readings to Bin to Bottle. It only reads. Nothing in Bin to Bottle can change a setpoint, open a valve, or start or stop anything.

The box connects out to Bin to Bottle. Nothing on the internet can connect in to it or to your PLCs.

## What it can read

- **Allen-Bradley MicroLogix:** 1100 and 1400 directly; 1000, 1200 and 1500 through a 1761-NET-ENI. Also SLC 500 and PLC-5. By address, like `N7:10` or `F8:3`.
- **Allen-Bradley ControlLogix, CompactLogix and Micro800:** by tag name.
- **Modbus TCP:** temperature modules and meters, by register (like `hr:100:float`).
- **Other brands:** through an OPC UA server you already have, such as Kepware or Ignition.

## Pair the box

1. Open **Setup**. Under **Connected equipment**, tap **Connect PLCs and probes** (it says **Manage** once a box is paired), then **Pair a new box**.
2. Name it after where it is, like "Cellar box", and tap **Get a pairing code**.
3. On the box, run the two commands shown. The code works once and expires in an hour.
   ![The pairing code and the commands to run on the box](shot:plc-pair)
4. Within a minute the box shows as **Online**.

## Add a PLC

1. Under the box, tap **Add a PLC or device**.
2. Name it, pick **What it is**, and enter its IP address. For a MicroLogix 1000, 1200 or 1500, that's the address of its 1761-NET-ENI. For a ControlLogix rack, add the processor slot: `10.0.5.20/2`.
3. Tap **Add device**. The box connects and shows the model it found, like "MicroLogix 1400". Logix PLCs also send their tag list so you can pick from it.

## Choose what to read

1. Next to the PLC, tap **Add a signal**. (Or, on a tank's page, tap **Connect a probe**.)
2. Type the **Tag or address**. On a MicroLogix that's an address: `N7:10` (integer), `F8:3` (float), `B3:0/5` (bit), `T4:2.ACC` (timer). On a Logix PLC, start typing to pick from the tags the box found.
3. Pick **What it is**: tank temperature, glycol temperature, packaging count, running or stopped, fault, run hours, press pressure, and more.
4. Pick where to **Show it on**: the tank, the piece of equipment, or the press.
5. For temperatures, set **Alert below** and **Alert above**. Readings outside the range turn red and show on **Today**.
6. If the PLC keeps tenths (585 for 58.5°, common in MicroLogix integer files) or °C, use **Multiply by** and **Then add** to convert.
7. Tap **Add signal**.

![Each PLC lists its signals and their live values](shot:plc-page)

## Choose who gets alert emails

When a reading goes outside its alert range, a fault comes on, or a box or PLC stops reporting, Bin to Bottle emails the people on the alert list right away. It sends one email when something goes wrong, and one when it's back to normal if you want that.

1. On **Connected equipment**, under **Email alerts**, tap **Choose who gets them**.
2. Tick the people who should hear about it, day or night. Add other addresses if you like, such as an on-call phone's email-to-text address.
3. Choose what to email about: readings out of range, faults, a box or PLC that stops reporting, and back to normal.
4. Tap **Save**, then **Send a test email** and check it arrives (look in spam the first time).

![Who gets alert emails, and the alerts that went out](shot:plc-alerts)

The list of recent alerts underneath shows each one and who it was emailed to.

## Let support in, only when you want

If the box needs looking at remotely, the person who set it up can reach it over a secure tunnel, but only while you allow it.

- Under the box, **Remote support** says **Closed** unless you open it.
- Tap **Allow for 4 hours** (or **Allow for 24 hours**). The box opens the tunnel within a minute.
- It closes on its own when the time is up, or tap **Close now**.

Support people can only reach the box itself, never your PLCs or the rest of your network.

## Where the numbers show up

- **Tanks:** live temperature on the Cellar board, a 24-hour chart on the tank's page, and a **Fill temperatures from probes** button in morning readings.
  ![A tank's live temperature and the last 24 hours](shot:vessel-live)
- **Packaging:** the PLC count on the running packaging run, and when the line stops, a prompt to pick why. See [Run the packaging line](packaging-run.html).
- **Equipment:** run hours count toward maintenance plans; faults and out-of-range values show on Today.
- **Press runs:** live pressure and cycle count while the press is running.

## When something's wrong

- **Offline:** the box hasn't checked in for 5 minutes. Readings wait on the box and catch up when it's back, so nothing is lost.
- **Can't connect:** the box can't reach that PLC. Check the IP address and that the box is on the same network.
- **Not updating:** a signal shows crossed out when no reading has arrived for a while. Check the tag name.

Replacing a box? Tap **Replace box** to get a new code; the old box stops working once the new one pairs. To shut one off for good, tap **Disconnect**. Its secret stops working at once.
