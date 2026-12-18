---
id: equipment
title: Look after the equipment
role: maintenance
order: 10
minutes: 7
summary: Keep a record of every machine, schedule maintenance by date, hours, tons or runs, and turn problem reports into repairs.
practice: equipment
checks: page:equipment page:eq act:addEquipment act:addPlan act:pmNow act:reportProblem act:logMeter act:doneWO
---
Equipment is everything that can break: presses, pumps, chillers, the packaging line, forklifts, lab instruments. Each one has a page with its maintenance plans, open work and repair history.

## Add equipment

If you use Fiix, UpKeep, MaintainX, Limble or eMaint, bring your asset list and PM schedule over with **Import from Fiix or a file** on the Equipment page. Otherwise:

1. Open **Equipment** and tap **Add equipment**.
2. Enter the **Name**, its **Type** and **Location**. Add the **Make**, **Model**, **Serial number** and **Service vendor** from its nameplate.
   A **Press**, **Elevator / bin dumper** or **Mill / grinder** is added to **Setup → Machines** too, so runs can use it. Set its press settings, and which press an elevator runs with, there.
3. Give it a **Code on its QR label**, like PUMP-2, and tap **Add equipment**.
4. Print its label from **Setup → Make labels → Equipment** and stick it on. Anyone can scan it to see its history or report a problem.

![Equipment: what's down, what's due and what's open](shot:equipment)

## Plan the maintenance

1. On the equipment's page, tap **Add maintenance plan**.
2. Say **What gets done**, like "Change hydraulic oil".
3. Set how often: **Every** 3 months, 500 hours, 150 tons or 40 runs. For presses, run hours, tons and runs count themselves from finished press runs; for everything else, hours come from the hour meter readings you log.
4. Enter when it was **Last done** and the meter reading then.
5. Pick who it **Goes to** and add a **Checklist, one step per line**.
6. Tap **Add plan**.

When a plan comes due, a maintenance work order is created and shows on that person's Today screen. To do one early, tap **Do it now** next to the plan.

## Log hours

For anything with an hour meter, tap **Log hours** on its page and enter the **Hour meter reading**. The plans that run on hours update from it.

## Hours and faults from the PLC

If a machine's run-hour meter or fault bit is in a PLC, connect it (see [Connect PLCs and temperature probes](connect-equipment.html)). Plans that run on hours then count from the PLC without anyone logging hours, and a fault shows on Today and on the equipment's page.

## Fix a problem

When someone reports a problem, a repair work order goes to whoever you picked for repairs under Work order routing. If it was reported as down, the equipment shows as down everywhere until the repair is done.

1. Open the repair from **Work orders** or the equipment's page and tap **Complete**.
2. Say **What was wrong and what fixed it**, and list the **Parts used**.
3. Leave **back in service** ticked if it's running again.
4. Tap **Mark fixed**.

The repair, the downtime and the parts go into the equipment's history.
