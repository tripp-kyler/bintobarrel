---
id: owner-first-day
title: Set up your company
role: owner
order: 10
minutes: 10
summary: Claim {{company}}'s Bin to Bottle with your claim code, tell it what you make, and get the basics in place before the crew starts.
practice: setup
checks: page:setup page:onboard act:obNext act:obFinish act:obFinishImport act:editFacility act:editParty act:backupJson
---
Your Bin to Bottle is yours alone: its own database, its own sign-ins and its own storage, kept apart from every other company. You are its first user and its owner.

## Claim it

1. Open **{{app_url}}**.
2. Tap **Setting this up for the first time? Use your claim code**.
3. Enter the email address your welcome message was sent to, choose a password of at least 10 characters, and type the claim code from the message.
4. Tap **Set it up**. You're signed in as the owner.

> **Important:** The claim code works once, and only with your email. It expires after a couple of weeks, and ten wrong tries lock it. If that happens, ask for a new one.

## Tell it what you make

The first screens ask what {{company}} makes, so the app shows the right stations, units, reports and tax rules.

1. Tap every kind of product you make: cidery, winery, meadery, brewery, hard seltzer, distillery. Then tap **Continue**.
   ![Pick everything you make](shot:onboard-types)
2. Enter your business name, your permit numbers (bonded winery, brewer's notice, DSP) and your small-producer tax tier. Tap **Continue**.
3. Check the summary of what you'll see and which TTB reports you'll get. If you're moving over from vintrace, Fiix, Redzone or a spreadsheet, tap **Finish and import my data**. Otherwise tap **Open Bin to Bottle**.

You can change all of this later under **Setup → Change what you make**.

## Your first hour

Work through Setup from top to bottom:

- **Bring your data over** from your old system: [Bring your data over](import-data.html).
- **Add your machines, tanks and barrels**, the additives you use, and the rules that write addition work orders for you: [Set up the cellar](setup-cellar.html).
- **Add your crew** and decide what each role can do: [Add your crew](add-crew.html).
- **Print QR labels** for tanks, barrels and equipment: [Print QR labels](labels-qr.html).

![Setup has everything from your company details to backups](shot:setup-page)

## Keep a backup

Everything saves to your database as people work, with snapshots kept for 30 days. Now and then, open **Setup → Account and backups** and tap **Download a backup** to keep a copy of your own.
