---
id: packaging-run
title: Run the packaging line
role: packaging
order: 10
minutes: 6
summary: Time a canning, bottling or kegging run, record every stop with its reason, and finish with the count and losses so inventory and TTB are right.
practice: packaging
checks: page:packaging act:startPack act:packDown act:packDownR act:packUp act:packCount act:packFinish act:packCancel act:bottleAny
---
A packaging run keeps the clock on the line. Every stop gets a reason, so at the end of the month you can see where the time went: changeovers, the seamer, waiting on cans.

## Start the run

1. Open **Packaging** and tap **Start a packaging run**.
2. Pick the tank it's coming **From**, the **Format** (24 × 12 oz cans, 12 × 750 ml bottles, kegs and so on) and, if you like, how many cases or kegs are **Planned**.
3. Pick the **Line** if you have more than one.
4. Tap **Start run**. The clock starts now.

## When the line stops

1. Tap **Line down**.
2. Tap the reason: waiting on product, cans or bottles, lids, labels, filler, seamer or capper, CO2, changeover, cleaning, breakdown, break, or other.
3. When it's running again, tap **Line is back up**. The minutes it was down are recorded against that reason.

![The run on the line, with its clock and the Line down button](shot:pack-running)

> **Tip:** Something broke? Report it too, from **Equipment → Report a problem**, so maintenance gets a repair work order.

## Update the count

Every so often, tap **Update count** and enter the cases or kegs packed so far. Today shows the line's progress to everyone.

## If the line is connected to its PLC

When the packaging line's PLC is connected (see [Connect PLCs and temperature probes](connect-equipment.html)):

- The run card shows the **PLC count since the run started**, and **Update count** and **Finish** fill it in for you.
- When the PLC sees the line stop, the card says when and asks **why**. Tap the reason; the stop is timed from the moment the PLC saw it.
- When the line runs again, tap **Line is back up** on the green note. The minutes go against the reason you picked.

## Finish

1. Tap **Finish**.
2. Check the start and finish times, the downtime and the **Units** packed.
3. Enter the **Units rejected or dumped** and the **Gallons lost** in the filler, line and foam. If the tank is empty now, tick it, and whatever is left counts as loss.
4. Check the **SKU** and the **Name on label**, and tap **Finish run**.

The packaged goods go into inventory, the tank goes down by what was packed and lost, and the TTB report shows the cider as bottled.

## Packaging without a timed run

If you didn't time it, tap **Record packaging** instead and enter the same details after the fact.

## See where the time went

The **Downtime** tab shows line efficiency, speed against target, and the minutes lost to each reason over the last 30 days.
