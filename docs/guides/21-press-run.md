---
id: press-run
title: Run the press
role: crew
order: 20
minutes: 8
summary: Start a press run, load bins by scanning their tags, log the gallons that go to tank, and finish the run so the lot is ready for the cellar.
practice: runs
checks: page:runs page:run act:newRun act:startRun act:pickBins act:scan act:logFraction act:finishRun act:runMeasure act:runLinks
---
A press run follows bins into the press and juice into tanks. The glass on the run screen fills as the run goes, so anyone walking past can see how far along it is.

## Start the run

1. Open **Press runs** and tap **Start a press run**.
2. Pick the **Machine**. If a machine is marked down for repair, the app warns you first.
3. Under **Running with**, the machines that usually run with this press, like the elevator, are already ticked. Untick one that isn't running today, or tick another. The app warns you if one of them is down or already on another run.
4. Leave **What goes in** on **Bins from the pad (scan as you load)**.
5. Leave **Lot code** blank to name the lot from the first bin, or type the code you want.
6. Check the **Operator** is you, and tap **Start run**.

![A run waiting for bins](shot:run-loading)

## Load the bins

As each bin goes into the press:

- Tap **Scan with camera** and point at the bin's tag. Each bin loads the moment it's read, and the camera stays open for the next one. Tap **Done** when the last bin is in.
- Or tap **Pick bins from the pad**, tick the bins, and tap **Load selected bins**.

The app stops you if a bin was already pressed in another run, or if it belongs to a different owner than the bins already loaded, so client fruit never gets mixed with yours. A tag it doesn't know offers **Add to** a recent weigh tag.

## Press

Tap **Start pressing** (on a belt press, **Start belt**). The clock starts and the glass begins to fill.

On a belt press the screen shows bins left and about how long they'll take: bins left × minutes per bin, using the press's set rate at first and this run's own pace once two bins are through. Bins planned come from the weigh tag of the first bin you load; tap **Change measure** to change them if more show up.

![The glass fills as the run goes](shot:run-pressing)

## Link or unlink a machine during the run

If the elevator goes down, or you bring in a second one partway through, tap **Change linked machines** on the run screen (**Link a machine** if none is linked). Tick or untick it and tap **Save**. A machine linked mid-run counts from that moment, and one you unlink stops counting then, so its maintenance hours stay right. Both go in the run's history.

## Log the gallons

Each time juice goes to a tank:

1. Tap **Log gallons**.
2. Pick the **Fraction**: free run, press or hard press (on a belt press, juice or press).
3. Enter the **Gallons** and pick the tank it went **Into**. The app won't let you overfill a tank or put juice into a tank that holds a different lot.
4. Tap **Log gallons**. Any addition rules for "when juice lands in a tank" create their work orders now, sized for the gallons in that tank.

Press and hard-press fractions get their own lot codes (ending -PF and -HP) so you can keep them apart or blend them back later.

## Finish

When the last bin is pressed and the juice is in tank, tap **Finish run**. The run's gallons per ton is worked out, and the lot is in the Cellar ready for morning readings.

> **Tip:** Logged the wrong number? Tap **Edit** next to that line under Log gallons. A finished run can be reopened with **Reopen**.
