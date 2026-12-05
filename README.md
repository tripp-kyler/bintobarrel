# bintobarrel

Winery software for the farm: Bin to Bottle tracks every bin from orchard to press to tank, through
fermentation, blending, barrels and packaging, with custom crush, POs, BOLs, sales orders, work orders,
equipment maintenance, ingredient stock and TTB reports. It runs in any browser and installs on iPhone,
Android and iPad home screens.

## What's here

| Path | What it is |
| --- | --- |
| `public/` | The app. DigitalOcean App Platform serves this folder as a static site. |
| `public/index.html` | Generated from `src/bin-to-bottle.html` by `build_index.py`. Don't edit it by hand. |
| `public/config.js` | Supabase project address and publishable key (public by design; no secrets). |
| `public/manifest.webmanifest`, `public/*.png` | Home-screen name and icons for phones and tablets. |
| `public/sw.js` | Service worker: the installed app opens with no signal; database traffic is never cached. |
| `supabase/schema.sql` | Database tables, security rules and the private `photos` bucket. Safe to re-run. |
| `supabase/functions/members` | Edge function: owners and admins add crew, change access, reset passwords. |
| `supabase/functions/read-po` | Edge function: reads a photo or scan of a PO with Claude (needs the `ANTHROPIC_API_KEY` secret). |
| `supabase/functions/read-label` | Edge function: reads the label on a drum, pail or tote with Claude for the crew to check (same secret). |
| `supabase/functions/agent` | Edge function: the only way a site agent sends readings in. Checks the agent's own secret. |
| `agent/` | The site agent: reads Allen-Bradley PLCs, Modbus modules and OPC UA servers, read only. See `docs/operations/AGENT.md`. |
| `src/bin-to-bottle.html` | The source the app is built from. |
| `build_index.py` | Rebuilds `public/index.html` and the practice app (`public/practice/`) from `src/bin-to-bottle.html`. |
| `docs/guides/` | Step-by-step guides for every job, built into `public/docs/` with screenshots from the real app. |
| `ops/` | Per-customer builds, claim codes, IT and welcome templates, and the guide builder. |
| `.claude/skills/` | Runbooks Claude follows to set up, update, support and close down customers. |
| `docs/operations/` | How companies are kept apart, and the one-time setup and costs. |

## Updating the app

Edit `src/bin-to-bottle.html`, run `python3 build_index.py src/bin-to-bottle.html`, and push.
DigitalOcean redeploys automatically when `main` changes.

If the change touches a button, screen or flow, update the guide that teaches it in `docs/guides/` and rebuild
the guides with `node ops/docs/make_docs.js --site public --out public/docs` (needs Node and Playwright). The
build fails if a guide names something that no longer exists, and so does the "Guides match the app" check on
GitHub.

## Customers

Each company gets its own Supabase project, private deploy repo and DigitalOcean site, with its own guides,
handbook and start sheet. Ask Claude to "spin up Bin to Bottle for <company>"; it follows
`.claude/skills/new-customer/SKILL.md`. Releases, feedback and offboarding have runbooks too. Read
`docs/operations/ISOLATION.md` and `docs/operations/PROVISIONING.md` first.

## How data is stored

Each ciderhouse's records live in one JSON document (`app_state`). A save sends only the records that
changed (`apply_patch`); each save is also kept in `app_state_changes` for 14 days, so other phones
download just those changes. A phone that has been away longer, or a save from an older copy of the
app, downloads the whole document once. If two people change the same record at once, the later save
wins for that record; everything else from both is kept.

Only owners, admins, or roles with full access to users and roles can change the user list, the roles
and what the facility makes; the database checks this, not just the app.

Snapshots for recovering from mistakes are kept in `app_state_history`: every hour for 2 days, then
one a day for 30 days. Photos go to the private `photos` bucket, in a folder per ciderhouse.

## Setup that only the owner can do

- **Edge function secret:** `read-po` and `read-label` need `ANTHROPIC_API_KEY` under Supabase →
  Edge Functions → Secrets. If reading a PO photo already works, it is set.
- **Leaked password protection:** turn it on under Supabase → Authentication → Passwords so nobody
  can sign in with a password known from a breach (it may need a paid Supabase plan).

## Bringing data from another system

Setup → Import a file takes CSV, Excel or JSON exports from vintrace, InnoVint, Ekos, Vinsight,
OrchestratedBEER, Fiix, UpKeep, MaintainX, Limble, eMaint, Redzone, Tulip or any spreadsheet. Import
tanks, then barrels, then bulk inventory; import equipment before maintenance plans. Every import can
be undone.
