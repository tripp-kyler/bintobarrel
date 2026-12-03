---
id: blend-lots
title: Blend lots
role: crew
order: 60
minutes: 5
summary: Combine tanks and barrels into a new lot that remembers exactly where every gallon came from.
practice: cellar
checks: page:blend page:cellar act:newBlend act:saveBlend act:blendAddLine act:cancelBlend
---
A blend makes a new lot from two or more tanks or barrels. The new lot keeps where every gallon came from, so the orchard blocks, additions and tax class follow it.

## Make a blend

1. Open **Cellar** and tap **Blend lots**. (Or tap **Blend** on a tank's page to start with that tank.)
2. Under **Going in**, pick each tank or barrel in **From** and how many **Gallons** come from it. Leave Gallons blank to take all of it.
   - **Add a tank or barrel** adds another line.
   - **Add every vessel of a lot…** adds all the barrels of a lot in one go.
3. Pick where the **Blend goes into**: an empty tank, or one of the tanks going in.
4. Type a **New lot code**, or leave it blank for the next blend number.
5. Enter the **Gallons lost** in hoses and lees.
6. Check the preview under the form: the gallons going in and lost, the alcohol, the label check, the tax class of the blend, and each lot's share.
   ![The blend screen works out the totals and the tax class](shot:blend)
7. Tap **Save blend**.

Tanks and barrels that were emptied get cleaning work orders. The new lot shows in **Cellar → Lots** with its sources.

> **Tip:** Trying out a blend on the bench? Use the practice app. Nothing there touches your real lots.
