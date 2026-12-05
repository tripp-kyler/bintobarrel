---
id: connect-equipment
title: Connect PLCs and temperature probes
role: maintenance
order: 20
minutes: 10
summary: Pair the site box, add your PLCs, and choose which tags to read, so tank temperatures, line stops, counts, run hours and faults show up live.
practice: plc
checks: page:plc page:vessel act:plcPair act:plcDevice act:plcPoint act:plcRevoke act:plcRename
---
A small computer at your site, the **box**, reads your PLCs and temperature modules over the plant network and sends the readings to Bin to Bottle. It only reads. Nothing in Bin to Bottle can change a setpoint, open a valve, or start or stop anything.

The box connects out to Bin to Bottle. Nothing on the internet can connect in to it or to your PLCs.

## What it can read

- **Allen-Bradley PLCs:** ControlLogix, CompactLogix and Micro800 by tag name; SLC 500, MicroLogix and PLC-5 by address (like `F8:12`).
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
2. Name it, pick **What it is**, and enter its IP address. For a ControlLogix rack, add the processor slot: `10.0.5.20/2`.
3. Tap **Add device**. The box connects and, for Logix PLCs, sends back the PLC's tag list so you can pick from it.

## Choose what to read

1. Next to the PLC, tap **Add a signal**. (Or, on a tank's page, tap **Connect a probe**.)
2. Type the **Tag or address**. Start typing to pick from the tags the box found.
3. Pick **What it is**: tank temperature, glycol temperature, packaging count, running or stopped, fault, run hours, press pressure, and more.
4. Pick where to **Show it on**: the tank, the piece of equipment, or the press.
5. For temperatures, set **Alert below** and **Alert above**. Readings outside the range turn red and show on **Today**.
6. If the PLC sends tenths (585 for 58.5°) or °C, use **Multiply by** and **Then add** to convert.
7. Tap **Add signal**.

![Each PLC lists its signals and their live values](shot:plc-page)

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
