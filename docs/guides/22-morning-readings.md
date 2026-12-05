---
id: morning-readings
title: Take morning readings
role: crew
order: 30
minutes: 4
summary: Enter Brix and temperature for every fermenting tank on one screen, and let the app create the additions that are due.
practice: cellar//round
checks: page:cellar act:saveRound act:clearRound act:logReading act:roundFillLive
---
Every fermenting tank needs a Brix and a temperature each day. Morning readings puts them all on one screen so you can walk the cellar and fill it in as you go.

## Walk the cellar

1. Open **Cellar** and tap the **Morning readings** tab. The number on the tab is how many tanks are fermenting.
2. Each row is a tank, with its last reading in gray. At each tank, type the **Brix** and the **temperature**. Add a note if something's off.
   ![Every fermenting tank on one screen](shot:readings)
3. When you've been round, tap **Save readings**.

The app saves every tank that has both numbers. If a tank only has one, it tells you which one still needs the other, and keeps what you typed.

## Tanks with a probe

If a tank's temperature probe is connected (see [Connect PLCs and temperature probes](connect-equipment.html)), its row shows the live temperature next to the last reading. Tap **Fill temperatures from probes** to put every fresh probe temperature in for you, then add the Brix and save. You can still change any number before saving.

## What happens next

- A tank that drops a Brix point from its starting sugar is marked **fermenting**.
- If an addition rule is due, like nutrient at one-third sugar depletion or SO2 at dryness, its work order is created and shows on Today, with the amount already worked out for the gallons in that tank.
- The fermentation board on Today shows each tank's curve.

## One tank at a time

To log a reading for a single tank, scan its label (or open it from the Cellar) and tap **Log reading**. Enter the Brix and **Temperature (°F)**, add a note or photo, and tap **Save reading**.

> **Tip:** Started typing on the wrong row? **Clear** empties everything you haven't saved yet.
