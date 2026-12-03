---
id: add-crew
title: Add your crew
role: owner
order: 30
minutes: 8
summary: Give each person a sign-in, pick what their role can see and change, and send each kind of work order to the right person automatically.
practice: users
checks: page:users act:addUser act:editUser act:addRole act:routing act:memberPw
---
Everyone signs in with their own email, so the app knows who logged each reading, finished each work order and moved each gallon.

## Add a person

1. Open **Users & roles** in the menu.
2. Tap **Add user**.
3. Enter their name and the email they'll sign in with. Add a phone number if you like.
4. Pick their **Role** (see below) and, if you run more than one crew, their **Crew**.
5. Type a **Temporary password** of at least 8 characters. Give it to them in person or by text; they can sign in right away and change it under their initials.
6. Tap **Add user**.

![Users & roles lists everyone, their role and their open work orders](shot:users-list)

> **Tip:** Someone leaving? Tap **Edit** next to them and untick **Active**. Their history stays; they can no longer sign in or be assigned work.

## Pick what each role can do

Bin to Bottle starts with five roles:

- **Owner / admin:** everything, including users and roles.
- **Cider maker:** runs production and assigns work.
- **Cellar lead:** runs the press pad and the cellar crew.
- **Cellar crew:** scans bins, logs readings, completes their own work orders.
- **Office / sales:** orders, bills of lading, contacts and TTB.

Each role has a level for every area of the app: **No access**, **View**, **Their own** (only work assigned to them) or **Full**. Open the **Roles and permissions** tab and change a level right in the table. It takes effect for everyone in that role.

![Each role gets a level for every area](shot:roles-table)

To make a new role, tap **Add role**, name it, say what it's for, pick an existing role to **Start from**, and tap **Add role**. Then adjust its levels in the table.

> **Important:** Only owners, admins and roles with **Full** access to Users and roles can add people or change roles. The database checks this too, not just the app.

## Send work to the right person

Open the **Work order routing** tab, tap **Edit routing** and pick who gets each kind of work order: additions, cleaning, racking, barrel down, topping, maintenance, repairs and tasks. New work orders go to that person automatically and show on their Today screen.

## Someone forgot their password

Open **Setup → Account and backups**, tap **Reset someone's password**, pick their account and type a new temporary password. Tell them what it is; they can change it after they sign in.
