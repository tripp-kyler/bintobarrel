---
name: new-customer
description: Spin up Bin to Bottle for a new company, e.g. "spin up a Bin to Bottle instance for 2 Towns Ciderhouse". Creates the company's own Supabase project, private deploy repo and DigitalOcean static site, makes the claim code and welcome email, personalized guides, handbook, start sheet and IT DNS instructions. Use for any new customer, trial or demo instance.
---

# New customer

Every company gets its own Supabase project, its own private deploy repo and its own DigitalOcean app.
Nothing is shared between companies except the product code. Read `docs/operations/ISOLATION.md` once
before your first run. Work on **one company at a time**, from start to finish.

## 0. Ask for what you need, in one message

- Company name, and a short slug (`two-towns`).
- Owner's name and email: the person who will claim it.
- What they make: cidery, winery, meadery, brewery, seltzer, distillery.
- The address they want (`bintobottle.2townsciderhouse.com`), or none yet.
- Support email their crew can write to (default: the user's own support address).
- Region: where they are (Supabase region and DigitalOcean region, e.g. `us-west-1` and `sfo`).

## 1. Confirm before spending money

Creating a Supabase project and a DigitalOcean app costs money every month. Before step 2:

1. `mcp__Supabase__list_organizations` / `get_organization`: find the organization meant for customers
   (see `docs/operations/PROVISIONING.md`). It must be on a paid plan; the free plan allows only two
   projects and pauses idle ones.
2. Tell the user what you are about to create and the rough monthly cost, and wait for an explicit yes in
   this conversation. A yes for one company doesn't cover the next.

## 2. Supabase project

1. `create_project` in the customers organization, named `b2b-<slug>`, in the chosen region. Wait until
   `get_project` reports it ACTIVE. Never put the database password anywhere (repo, registry, chat).
2. **Check you have the right project** before every write, here and in every other skill. On the brand new
   project, `select to_regclass('public.orgs')` returns null (nothing there yet). From step 7 on,
   `select name from public.instance_settings` must return this company's name.
3. `apply_migration` with the whole of `supabase/schema.sql`, named `bin_to_bottle_<version>` (the file is
   safe to re-run). Then `get_advisors` (security) and fix anything new.
4. `deploy_edge_function` for `members`, `read-po`, `read-label`, `claim`, `agent` and `alerts`, each from
   `supabase/functions/<name>/index.ts`, with `verify_jwt: false` (each checks the caller in its own code).
5. `get_project_url` and `get_publishable_keys` (use the publishable key, never a secret or service role key).
6. Equipment alert emails: `execute_sql` with `select public.schedule_alert_sweep('<project url>')`. It makes the key
   the scheduler and the edge functions share and keeps it in the database's vault; nothing to copy anywhere.

## 3. Registry entry

Copy `ops/registry/customer.example.json` to the private registry repo as `customers/<slug>.json` and fill it
in. If `b2b-ops` doesn't exist yet, create it private
(`gh api user/repos -f name=b2b-ops -F private=true`), attach it with `mcp__claude-code-remote__add_repo`
(access `push`), clone it outside the product repo, and copy `ops/registry/README.md` in.
Set `deploy_repo` to `<owner>/b2b-<slug>` and `status` to `provisioning`.

## 4. Deploy repo and site

1. Create the private repo: `gh api user/repos -f name=b2b-<slug> -F private=true`, attach it with
   `add_repo` (access `push`), clone it outside the product repo.
2. `python3 ops/build_site.py --customer <registry>/customers/<slug>.json --out <clone>`. It builds the app,
   the practice app and the personalized guides, and stops if a guide no longer matches the app or if
   anything names another company's project. Don't work around a failure; fix the cause.
3. Commit (`Bin to Bottle <version> for <company>`) and push to `main`.

## 5. DigitalOcean app

1. The DigitalOcean GitHub app must be able to see the new repo. If creation fails on repo access, ask the
   user to grant it (GitHub → Settings → Applications → DigitalOcean → Repository access), then retry.
2. `apps/apps-create-app-from-spec` with the spec from `<clone>/.do/app.yaml`. Leave the domain out of the
   spec if the company has no address yet.
3. `apps/apps-get-info`: record `id` as `do_app_id` and the default `*.ondigitalocean.app` host as
   `do_default_host`. Rebuild with `--no-docs` so `IT-SETUP.md` names the real host, commit, push.
4. `apps/apps-get-deployment-status` until the deployment is ACTIVE.

## 6. Settings only the user can change (ask once, all together)

In the new Supabase project's dashboard:

- Authentication → Sign In / Providers: turn **off** "Allow new users to sign up". People join only through
  the claim code and the owner's Users & roles page (both use admin calls, which still work).
- Authentication → URL Configuration: Site URL = the app address; add it to Redirect URLs.
- Authentication → Passwords: turn on leaked password protection (paid plans).
- Edge Functions → Secrets: `RESEND_API_KEY` (or `POSTMARK_SERVER_TOKEN`) and `ALERTS_FROM`, so equipment alerts
  are emailed. One provider account can serve every company; give each company its own API key.
- Edge Functions → Secrets: `ANTHROPIC_API_KEY`, ideally a key from a separate Anthropic workspace for this
  company with its own spend limit. Never paste the key into chat; until it's set, label and PO reading show a
  clear message and everything else works.

## 7. Claim code and welcome pack

1. `python3 ops/claim.py --customer <registry file> --out <scratchpad>/handoff-<slug> --sender "<user's name>"`
2. Run its `sql` with `execute_sql` on **this company's project** (check the project first).
3. The handoff folder now has `WELCOME.md` (with the code). Add `start.pdf` and `handbook.pdf` from
   `<clone>/site/docs/` and `IT-SETUP.md` from the clone.
4. If an email connector is available, create a **draft** to the owner with those attachments for the user to
   review and send. Otherwise send the user the files (SendUserFile) and the email text. Never commit the
   claim code anywhere, and delete the handoff folder once it's sent.

## 8. Finish

- Registry: `status: active`, `version`, `do_app_id`, `do_default_host`. Commit and push `b2b-ops`.
- Tell the user, in plain words: the app address (default and custom), what they must still click (step 6),
  what to send, and that the company's IT team has `IT-SETUP.md`.
- When the company's DNS record is in, check the domain in `apps/apps-get-info` and tell the user.
- If they're connecting PLCs or probes, the site box is set up with `docs/operations/AGENT.md` and paired from
  their own Setup → Connected equipment. Each box belongs to one company and can only send that company's readings.
  For remote support, add the box to the support hub (`ops/support-hub/hub.sh add-box <slug> <box> <key>`).
