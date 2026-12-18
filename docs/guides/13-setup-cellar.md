---
id: setup-cellar
title: Set up the cellar
role: owner
order: 40
minutes: 12
summary: Add your presses, tanks, barrels and additives, write the checklists your crew follows, and set the rules that create addition work orders for you.
practice: setup
checks: page:setup page:work act:addMachine act:addVessel act:addBarrels act:quickAdd act:editChecklist act:editRule act:editPlanning
---
If you imported your tanks, barrels and equipment, most of this is done. Check what came in and fill the gaps.

## Presses and other machines

1. Open **Setup** and find **Machines**. Tap **Add machine**.
2. Give it a name and pick its **Type**: **Batch press (bladder, basket)**, **Continuous belt press**, **Mill / grinder** or **Elevator / bin dumper**.
3. Pick its **Default glass measure**, which is how the glass on the press run screen fills: gallons against what you expect, press cycle time, tons loaded, or bins left. Any run can switch.
4. Enter the **Expected gallons per ton** and, for a batch press, its **Program length** and **Capacity (tons)**; for a belt press, its **Rated throughput (tons/hr)**. These drive the estimates on the press run screen and the schedule.
5. Tap **Add machine**.

### The elevator that feeds the press

An elevator or bin dumper doesn't run on its own, so it has no glass settings. Add it with the type **Elevator / bin dumper**, and under **Runs with** tick the press it feeds. From then on, every run on that press links the elevator too. The elevator's run hours, tons and runs count toward its maintenance plans.

You can tick **Runs with** on either machine, and a press can run with more than one machine, like an elevator and a mill. Each run can still link or unlink one (see [Run the press](press-run.html)).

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
