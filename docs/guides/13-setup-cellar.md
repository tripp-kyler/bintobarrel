---
id: setup-cellar
title: Set up the cellar
role: owner
order: 40
minutes: 12
summary: Add your tanks, barrels and additives, write the checklists your crew follows, and set the rules that create addition work orders for you.
practice: setup
checks: page:setup page:work act:addVessel act:addBarrels act:quickAdd act:editChecklist act:editRule act:editPlanning
---
If you imported your tanks, barrels and equipment, most of this is done. Check what came in and fill the gaps.

## Presses and other machines

Presses, mills and elevators are on the **Equipment** page with everything else you look after. See [Look after the equipment](equipment.html) for adding a press, its run settings, and pairing the elevator with it.

## Tanks

1. In **Setup**, under **Vessels**, tap **Add vessel**. (You can also tap **Add tank** on the Cellar screen.)
2. Enter the **Code** painted on the tank, like T-12, its **Capacity (gal)**, its **Kind** (stainless tank, open-top fermenter, juice tote or bin fermenter) and its **Location**.
3. Tap **Add vessel**.

## Barrels

1. Open **Cellar → Barrels** and tap **Add barrels**.
2. Enter **How many**, the **Oak**, **Cooperage**, **Toast**, **Year made** and **Size (gal)**. Barrels number themselves.
3. Tap **Add barrels**.

## Additives and locations

In **Setup**, tap **Add additive** for each yeast, nutrient, enzyme, acid or SO2 product you use, and **Add location** for each room or pad. These show up in every form that needs them.

## Checklists

Every work order of a given kind gets the same checklist: cleaning, racking, barrel down and so on. The crew ticks each step on their phone.

1. In **Setup**, under **Checklists**, tap **Edit** next to the kind of work.
2. Type one step per line, in the order they happen. Keep each step short: "Rinse hot until clear", "Caustic 2% at 140°F, 20 minutes".
3. Tap **Save**. New work orders get the new checklist.

## Addition rules

Rules write addition work orders for you, so nobody has to remember the SO2 after pressing or the nutrient at one-third sugar break.

1. Open **Work orders → Addition rules** and tap **Add a rule**.
2. Name it and pick **When** it fires: **When juice lands in a tank**, **At 1/3 sugar depletion** or **At dryness (0 Brix)**. For press rules, set how many **Hours after** pressing. Pick what it **Applies to**: all lots, golden and rosé, or amber.
3. Enter up to two rates with their units, like 30 ppm SO2 and 25 g/hL nutrient. SO2 in ppm is dosed as potassium metabisulfite, which is 57.6% SO2.
4. Use **Try the math** to see how much it would call for in a tank of a given size.
5. Tap **Save rule**.

## Planning numbers

In **Setup**, under **Planning**, tap **Edit** and enter how many totes you own, when the crew starts, how long a tank takes to clean, how often barrels get topped, your pump rate and your packaging line speed. The schedule and the barrel topping reminders use them.
