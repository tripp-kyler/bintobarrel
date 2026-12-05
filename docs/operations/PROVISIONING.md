# Setting up for customers (once) and what it costs

Do this once before the first customer. After that, "spin up Bin to Bottle for <company>" runs the
`new-customer` runbook in `.claude/skills/new-customer/SKILL.md`.

## One-time setup

1. **Supabase: an organization just for customers**, on the Pro plan (the free plan allows two projects and
   pauses idle ones). Keep it separate from your own projects. Turn on two-factor authentication for every
   member. Connect it to Claude (the Supabase connector) so the runbooks can create projects.
2. **DigitalOcean: a team just for customers** (Settings → Teams), separate from your other businesses. Add a
   project in it called "Bin to Bottle customers". Connect the DigitalOcean connector to that team.
3. **GitHub:** let DigitalOcean's GitHub app see the `b2b-*` repos (GitHub → Settings → Applications →
   DigitalOcean → Repository access; "All repositories" is simplest, or add each new repo).
4. **Anthropic:** in the Claude Console, one workspace per company with a monthly spend limit, so each
   company's label and PO reading has its own key. (Optional; one shared key works, but isn't separated.)
5. **Email:** connect an email account to Claude if you'd like the welcome email drafted for you. Otherwise
   you get the text and attachments to send yourself.
6. **Alert emails:** a Resend (or Postmark) account with your sending domain verified (a few DNS records on your
   own domain). Each company gets its own API key from it, saved in that company's project.
7. **Remote support hub** (only if you'll support site boxes remotely): a small Debian server set up with
   `ops/support-hub/hub.sh setup`, and each support person's laptop added with `hub.sh add-support`.

## Per customer, roughly

Prices change; check the providers' pricing pages before quoting a customer.

| Item | About |
| --- | --- |
| Supabase project on the Pro plan (smallest compute) | about $10 a month per project, on top of the organization's plan fee (the plan includes some compute credit) |
| DigitalOcean static site | a few free per team, then a few dollars a month each |
| Domain | the customer's own; nothing to buy |
| Anthropic API (label and PO reading) | pennies per scan, under the company's own spend limit |
| Alert emails (Resend or Postmark) | free tiers cover thousands of emails a month; a few dollars beyond |
| Support hub (shared) | one small server, about $4–6 a month, for every company |
| Site box (per site, one-time) | fanless mini PC, about $200–400 |

## The pieces

| Path | What it does |
| --- | --- |
| `ops/build_site.py` | Builds one company's site, guides, handbook, start sheet, DigitalOcean spec and IT instructions into their deploy repo. |
| `ops/claim.py` | Makes the one-time claim code, the welcome email, and the SQL (with only the code's hash). |
| `ops/templates/` | The DigitalOcean spec, deploy repo README, IT DNS instructions and welcome email. |
| `ops/registry/` | Template for the private registry repo (`b2b-ops`). |
| `ops/docs/` | The guide builder (screenshots from the real app, drift checks, PDFs). |
| `.claude/skills/` | Runbooks: `new-customer`, `release-to-customers`, `customer-feedback`, `offboard-customer`. |
