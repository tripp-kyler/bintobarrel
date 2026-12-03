---
id: receive-stock
title: Receive drums, pails and totes
role: crew
order: 70
minutes: 6
summary: Scan the barcode or photograph the label on purée, juice, honey and additive containers, check what was read, and approve it into stock.
practice: stock
checks: page:stock page:stockitem act:receiveStock act:stockByHand act:useStock act:stockFromTank act:stockHold act:stockTag
---
Fruit purées, juice concentrates, honey, yeast and additives arrive in drums, pails, buckets and totes. Bin to Bottle reads the label for you; you check it and approve it.

## Scan it in

1. Open **Stock** and tap **Receive by scanning**.
2. Point the camera at the barcode on the container. Many suppliers' barcodes carry the lot number, weight and best-by date, and those fill in straight away.
3. No barcode, or it only has a product code? Tap **Use a photo**, take a photo of the whole label (square on, close enough to read, no glare) and tap **Read it**.
4. **Check what was read.** Every field the app filled in is marked with where it came from. Anything the label was hard to read is highlighted. Compare each one with the label:
   - **Product**, **Supplier** and **Supplier lot number**
   - **Amount in each container** and its **Unit**
   - **Container** and **How many like this came in**
   - **Best by**, **Made on** and **Brix**
   ![Check every field against the label before approving](shot:stock-check)
5. Pick the **Purchase order** it came on and where it's **Stored at**.
6. Tick **Print a tag for each container** if you want Bin to Bottle's own tags on them.
7. Tick **I checked these against the label** and tap **Approve and receive**.

> **Important:** You are the check. The app reads labels well, but a scratched lot number or a smudged weight can be misread. Nothing goes into stock until someone ticks the box.

No label at all? Tap **Add by hand** instead and type it in.

## Use it in a tank

1. Scan the tank and tap **Add from stock**, then scan the container going in. (Or open the container in Stock and tap **Use in a tank**.)
2. Enter the **Amount used** and the **Gallons it adds to the tank**.
3. Tap **Log it**.

The container's amount left goes down, and the tank's lot records which supplier lot went in. A recall on a supplier lot can be traced to every tank it touched.

## Something's wrong with a container

Open it in **Stock** and tap **Put on hold**. Nobody can use it until someone taps **Release hold**.
