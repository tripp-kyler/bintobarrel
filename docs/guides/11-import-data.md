---
id: import-data
title: Bring your data over
role: owner
order: 20
minutes: 10
summary: Move tanks, barrels, bulk inventory, equipment, maintenance plans, contacts and stock from vintrace, Fiix, Redzone or a spreadsheet, checking every row before it is saved.
practice: import
checks: page:import act:importRun act:importUndo act:importReset
---
You don't have to type everything in again. Export a list from your old system as a CSV or Excel file and bring it in. Nothing is saved until you have seen every row, and any import can be undone.

## Export from your old system

- **vintrace, InnoVint, Ekos, Vinsight, OrchestratedBEER:** export your vessel list, barrel list, bulk inventory, dry goods and contacts.
- **Fiix, UpKeep, MaintainX, Limble, eMaint:** export your asset list and your scheduled maintenance (PMs).
- **Redzone, Tulip:** export your downtime reasons and your team list.
- **A spreadsheet:** any CSV or Excel file with a header row works.

> **Important:** Import in this order: tanks, then barrels, then bulk inventory. Bulk inventory puts lots into tanks and barrels, so they have to be there first. The same goes for equipment before maintenance plans.

## Import a file

1. Open **Setup** and tap **Import a file**.
2. Under **From**, pick the system the file came from. Under **What's in the file**, pick what the rows are.
3. Pick the file. The first sheet of an Excel workbook is used, and you can switch sheets.
4. Check the column matches. Bin to Bottle matches columns by name, including the names other systems use, like *Batch* for a lot code or *strName* for an asset name. Fix any match that's wrong, and leave a field as "not in the file" to skip it.
   ![Each Bin to Bottle field matched to a column in your file](shot:import-match)
5. If volumes are in liters, hectoliters or barrels, say so. A unit written in the cell, like *225 L*, always wins.
6. Look at the rows. Each one says **New**, **Update** or **Left out** with the reason: a tank that isn't there yet, a duplicate, a barrel in a tank list.
   ![Every row checked before anything is saved](shot:import-check)
7. Tap **Import** (the button shows how many rows, like **Import 42 rows**).

## What comes in

- **Bulk inventory:** each lot goes into its tank or barrel. Finished lots are added as opening inventory on the date you choose, so your first TTB report starts from the right numbers.
- **Equipment:** presses and mills become machines you can run; everything else becomes equipment you can look after.
- **Maintenance plans:** "Monthly", "Every 3 months", "500 hours" and "150 tons" are all understood.
- **Crew:** people come in turned off and as cellar crew. Turn each one on under Users & roles to give them a sign-in. Nobody is made an owner by an import.

## Made a mistake?

At the bottom of the import page, **Earlier imports** lists every import. Tap **Undo this import**, then tap again to confirm. Everything that import added is removed and everything it changed is put back.
