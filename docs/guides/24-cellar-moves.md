---
id: cellar-moves
title: Move cider in the cellar
role: crew
order: 50
minutes: 7
summary: Transfer between tanks, fill barrels, rack out of barrels and top them, so every gallon's location and losses stay right for TTB.
practice: cellar
checks: page:cellar page:vessel act:transfer act:barrelDown act:barrelUp act:topLot act:complete act:addAddition
---
Every move you record keeps the cellar map right and feeds the TTB report: what moved, where to, and what was lost along the way.

## Transfer between tanks

1. Scan the tank you're pumping **from**, or open it from **Cellar**.
   ![A tank's page: what's in it, its readings and what you can do](shot:vessel-page)
2. Tap **Transfer**.
3. Pick the tank it's going **To**, enter the **Gallons moved** and the **Gallons lost** in lees and hoses.
4. Tap **Transfer**.

If the transfer was a work order, it's marked done too. An empty tank gets a cleaning work order.

## Fill barrels

1. Open **Cellar → Barrels** and tap **Barrel down**.
2. Pick the tank it's coming **From**.
3. Tick the barrels to **Fill**, or scan them. Clean empty barrels are listed first.
4. Check the **Gallons per barrel** and tap **Fill barrels**.

![The barrel list shows each lot, its barrels and when they're due for topping](shot:barrels)

## Top barrels

Barrels lose cider to the wood and the air. When a lot is due, it shows on Today and in the barrel list.

1. In **Cellar → Barrels**, tap **Top now** next to the lot.
2. Enter the **Topping cider used**, pick where it came from, and tap **Mark topped**.

## Rack out of barrels

1. In **Cellar → Barrels**, tap **Rack out of barrels**.
2. Pick the **Lot**, tap **Next**, tick the **Barrels to empty**, and pick the tank it goes **Into**.
3. Enter the **Gallons lost** to lees and tap **Rack to tank**.

The empty barrels get a cleaning work order.

## Additions and finishing

On a tank's page:

- **Log an addition** records anything that went in that wasn't a work order: pick the additive, the **Rate** and **Rate unit**, and tap **Log addition**.
- **Fermentation complete** records the final **Alcohol (% by volume)**, pH, TA and CO2. The app works out the tax class from them. Tap **Mark as finished cider**.

> **Important:** Record a move when it happens, not at the end of the week. If two people move the same tank from different phones, the later save wins for that tank.
