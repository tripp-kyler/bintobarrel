---
id: equipment
title: Look after the equipment
role: maintenance
order: 10
minutes: 7
summary: Keep a record of every press and machine, set up press run settings, schedule maintenance by date, hours, tons or runs, and turn problem reports into repairs.
practice: equipment
checks: page:equipment page:eq act:addEquipment act:addPlan act:pmNow act:reportProblem act:logMeter act:doneWO
---
Equipment is everything that can break: presses, pumps, chillers, the packaging line, forklifts, lab instruments. Each one has a page with its maintenance plans, open work and repair history.

## Add equipment

If you use Fiix, UpKeep, MaintainX, Limble or eMaint, bring your asset list and PM schedule over with **Import from Fiix or a file** on the Equipment page. Otherwise:

1. Open **Equipment** and tap **Add equipment**.
2. Enter the **Name**, its **Type** and **Location**. Add the **Make**, **Model**, **Serial number** and **Service vendor** from its nameplate.
3. Give it a **Code on its QR label**, like PUMP-2, and tap **Add equipment**.
4. Print its label from **Setup → Make labels → Equipment** and stick it on. Anyone can scan it to see its history or report a problem.

![Equipment: what's down, what's due and what's open](shot:equipment)

## Presses, mills and elevators

Pick one of the production types for anything press runs use: **Batch press (bladder, basket)**, **Continuous belt press**, **Mill / grinder** or **Elevator / bin dumper**. The form then shows its run settings:

- **Default glass measure** is how the glass on the press run screen fills: gallons against what you expect, press cycle time, tons loaded, or bins left. Any run can switch.
- **Expected gallons per ton**, and for a batch press its **Program length** and **Capacity (tons)**; for a mill, its **Rated throughput (tons/hr)**. These drive the estimates on the run screen and the schedule.
- A continuous belt press has no program timer, so it fills its glass by **bins left** and uses **Minutes per bin**, roughly how long one bin takes. Time left on a run is bins left × minutes per bin. Once two bins are through, the run uses its own pace instead, and after a few runs the press uses what past runs took.
- **Runs with** links machines that always run together.

Its page shows these under **Run settings**, with an **Edit** button.

Added a press as other equipment, like Conveyor or Other? Tap **Edit**, change its **Type**, and tap **Save**. Its code, history, maintenance plans and work orders stay with it. Once a press run has used it, it stays a production machine.

### The elevator that feeds the press

An elevator or bin dumper doesn't run on its own, so it has no glass settings. Give it the type **Elevator / bin dumper**, and under **Runs with** tick the press it feeds. From then on, every run on that press links the elevator too, and the elevator's run hours, tons and runs count toward its maintenance plans.

You can tick **Runs with** on either machine, and a press can run with more than one, like an elevator and a mill. Each run can still link or unlink one (see [Run the press](press-run.html)).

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
