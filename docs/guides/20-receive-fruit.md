---
id: receive-fruit
title: Receive fruit
role: crew
order: 10
minutes: 6
summary: Turn a scale ticket into a weigh tag with a tag on every bin, so each bin can be traced from the orchard to the tank it ends up in.
practice: intake
checks: page:intake page:wt act:receive act:addBin act:binTrace act:printQueue act:scan
---
Every load that comes across the scale gets a **weigh tag**: the date, the orchard block, who owns the fruit, the gross and tare weights, and one tag per bin.

## Make the weigh tag

1. Open **Receiving** and tap **Receive fruit**. (If the load is on today's schedule, tap **Receive** next to it on Today and most of the form is filled in for you.)
   ![Receiving: bins on the pad, weigh tags, and the Receive fruit button](shot:receive-open)
2. Pick the **Orchard block** the fruit came from and who the **Fruit belongs to**: you, or a custom crush client.
3. If you're buying the fruit, pick its **Purchase order** so the PO shows what has arrived.
4. Enter the **Gross weight** and **Tare weight** from the scale ticket, in pounds.
5. Enter the **Number of bins**. The **First bin tag** is filled in with the next number; change it if you use pre-printed tags.
6. If someone took a sample, enter the **Brix**, **pH** and **TA**.
7. Tap **Create weigh tag**.
   ![The Receive fruit form](shot:receive-form)

The weigh tag opens with every bin listed, and the bin tags print (or go to the print queue, depending on how your owner set it up).

![A weigh tag lists every bin with its own tag](shot:wt-page)

## Tag the bins

Stick a tag on each bin as it comes off the truck. The tag's QR code is how the press crew loads that bin into a run later.

> **Tip:** Mold or damage in one bin? Take a photo right on that bin's row on the weigh tag. The photo follows the bin into the press run and the lot.

## A bin missed its tag

On the weigh tag, tap **Add bin by hand**, enter the **Bin tag** and its **Net weight**, and tap **Add bin**. It joins the same weigh tag.

## Find a bin

On **Receiving**, under **Find a bin**, scan or type the bin tag and tap **Trace**. You see where it came from, which press run took it, and which lot and tank it went into.

The **Bins** tab lists every bin, with filters for harvest, variety, orchard, owner and status.

![Find any bin and trace where it went](shot:find-bin)
