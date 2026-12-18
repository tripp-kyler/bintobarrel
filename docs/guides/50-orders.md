---
id: orders
title: Purchase orders, sales and shipping
role: office
order: 10
minutes: 7
summary: Enter purchase orders from a photo, take sales orders, say what goes into each order's juice, and ship with a bill of lading.
practice: orders
checks: page:orders page:so page:soedit page:po page:poedit act:newPO act:importPO act:savePO act:newSO act:saveSO act:shipSO act:copySO
---
Orders keeps purchase orders, sales orders and bills of lading together, tied to the fruit, tanks and packaged goods they move.

## Purchase orders from a photo

1. Open **Orders → Purchase orders** and tap **Import from photo or scan**.
2. Take a photo of the PO or pick the PDF, and tap **Read it**.
3. Check the vendor, date, lines and prices it read, fix anything that's off, if you like, pick what goes in **When the juice lands** (below), and tap **Save PO**. The original stays on the PO as a photo.

To type one in, tap **New purchase order** instead. For fruit, pick the **Orchard block** on each line; when that fruit is received, the PO shows what has arrived and what's still to come.

## Take a sales order

1. Open **Orders → Sales orders** and tap **New sales order**.
2. Pick the **Customer** and the **Order date**.
3. For each line, tap **Add line** and pick a packaged **SKU**, or bulk cider **From vessel**, or a **Service**. Enter the **Qty** and **Price / unit**.
4. If you like, pick what goes in **When the juice lands** (below).
5. Tap **Save order**.

![A sales order shows what's going out and from where](shot:so-page)

**Copy email text** puts a plain summary on your clipboard to paste into an email to the customer.

## When the juice lands

A purchase order or sales order can say what goes into its juice, so the crew knows without asking. It's optional: leave it on **Addition rules** and the rules in Setup decide, as before.

1. Under **Add when the juice lands**, pick **Sulfur**, **Yeast and nutrients** or **Nothing** (for example, a client who handles their own). The additives and rates fill in from your additives list. Change any rate for this order.
2. Under **After fermentation**, leave **Nothing extra** to use your addition rules at dryness, or pick **Sulfur at dryness**.
3. Type anything else the crew should know in **Special instructions**.

When gallons from that fruit are logged into a tank on a press run, the crew gets a work order for those additions, sized for that tank, with the special instructions on it. Fruit you bought is matched by the PO on each bin's weigh tag; a custom crush client's fruit is matched to their latest sales order. An order's choice replaces the press-time addition rules for that juice, and an after-fermentation choice replaces the dryness rules.

### Blended press loads

One press load can mix fruit from several orders, like 3 bins of Roxbury Russet and 2 of Ashmead's Kernel into one tank. Then:

- If the orders that made a choice agree, or only one did, that choice is used.
- If they disagree, the crew gets a task listing each order's choice, and nothing is added for them until someone decides.
- Special instructions from every order in the load go on the work order.

## Ship it

1. Open the order and tap **Ship order**.
2. Enter the **Ship date**, **Carrier**, **Truck / trailer** and **Seal number**.
3. Tap **Ship and create BOL**.

Bin to Bottle makes the bill of lading, takes bulk gallons out of the tank or cases out of packaged goods, and records the removal for TTB.
