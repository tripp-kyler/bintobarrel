---
name: release-to-customers
description: Ship the current Bin to Bottle to every customer, or named ones. Applies the database schema and edge functions to each company's own Supabase project, rebuilds each company's site and guides, pushes to their deploy repo and checks DigitalOcean deployed it. Use when asked to release, roll out, update customers or push a fix to customers.
---

# Release to customers

A release goes to one company at a time. A failure for one company stops that company only; report it and
carry on with the rest unless the failure would repeat (then stop and tell the user).

## 0. Before the first company

1. The change is merged to `main` of the product repo, and `main` is checked out.
2. `python3 build_index.py src/bin-to-bottle.html`, then the docs build
   (`node ops/docs/make_docs.js --site public --out public/docs`). It must pass.
3. Run the test suite if one exists for the change. Note the version from `build_index.py`'s output.
4. Pull the private registry (`b2b-ops`). The companies are `customers/*.json` with `status: active`
   (or the ones the user named). Tell the user which companies, the version, and whether the database or
   edge functions change, and wait for a yes.

## 1. For each company

1. **Right project?** `execute_sql` on `supabase_project_ref`: `select name from public.instance_settings`
   must equal the registry `name`. If not, stop for this company.
2. **Database:** if `supabase/schema.sql` changed since the company's `version`, `apply_migration` with the
   whole file, named `bin_to_bottle_<version>`. Then `get_advisors` (security).
3. **Edge functions:** redeploy any of `members`, `read-po`, `read-label`, `claim`, `agent`, `alerts` that changed, with
   `verify_jwt: false`. If `agent/` changed, list the companies with paired boxes
   (`select name, version, last_seen from agents where revoked_at is null`) and tell the user which boxes need
   `sudo ./install.sh` run again.
4. **Site:** pull the deploy repo clone, `python3 ops/build_site.py --customer <file> --out <clone>`,
   commit `Release <version>`, push. DigitalOcean redeploys on push.
5. **Check:** `apps/apps-get-deployment-status` for `do_app_id` until ACTIVE.
6. Registry: set `version`; append the company to today's line in `releases.md`.

Never reuse a build folder for two companies, and never run SQL from one company's session output against
another company's project.

## 2. Finish

Commit and push `b2b-ops`. Tell the user which companies are on the new version, which failed and why. The
app's Help → What's new shows the release notes to each crew automatically.
