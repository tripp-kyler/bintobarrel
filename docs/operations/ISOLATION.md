# How companies are kept apart

The goal: no company can ever see, change or receive another company's data, and a mistake while operating
one company can't reach another.

## What each company gets on its own

| Piece | Per company | Why it matters |
| --- | --- | --- |
| Supabase project | Its own Postgres database, sign-ins, file storage, keys and edge functions | There is no shared table to leak from. A bug in a security rule can only expose a company to its own staff. |
| Deploy repo | Private `b2b-<slug>`, holding only that company's built site | Nothing in it is shared; it holds no records. |
| DigitalOcean app | Its own static site and address | One company's site can't serve another's config. |
| Address | The company's own domain (one CNAME on their side) | Crews never type a shared URL. |
| Anthropic API key (recommended) | A separate workspace and key with its own spend limit | Label and PO reading for one company can't use another's quota, and usage is billed per company. |

Shared: only the product code (public repo), the operator's accounts (Supabase organization, DigitalOcean
team, GitHub account) and the person operating them, with Claude.

## What stops data crossing over

1. **The site is pinned to one project.** `ops/build_site.py` writes `config.js` from the company's registry
   file, and every page's Content-Security-Policy allows network connections only to that company's Supabase
   host. Even if code tried, the browser refuses to talk to any other project. The build stops if any file
   names another project, or if a key is a secret or service role key.
2. **The database admits one company.** `instance_settings` names the owner. Only that person can create the
   company, only once, and only with the one-time claim code (hashed in the database; the code itself is
   only ever in the welcome email). After that, people join only when an owner or admin adds them.
3. **Row level security** limits every table to members of the company, and the database (not just the app)
   checks who may change users, roles and settings.
4. **Public signups are off** in each project, so a stranger can't even create an empty account.
5. **The practice app has no database at all.** Its policy has no Supabase host, and its data stays on the
   device.
6. **Feedback stays home.** Crews' feedback is stored in their own project; replies are written back to the
   same project.
7. **Remote support is closed by default and narrow when open.** The support hub is shared, but its firewall
   lets support people reach a box's SSH port and nothing else; boxes can't reach each other, and each box only
   accepts traffic from support addresses. A box's tunnel is open only while that company has allowed it from the
   app. For a company that wants no shared piece at all, give it its own hub.
8. **Site boxes belong to one company.** A box is paired with a one-time code from that company's own app and
   talks only to that company's project. Its secret (only the hash is stored) lets it read its own settings
   and send readings for its own signals, nothing else; readings for anything else are dropped. It only reads
   from equipment, and nothing on the internet can connect to it.

## Operating safely (rules the runbooks follow)

- One company at a time. Every database step names the project ref from that company's registry file, and
  first checks `instance_settings.name` matches the company. A mismatch stops the step.
- No records, feedback text, names or company details go into the product repo, its issues or commits. It is
  public.
- The registry (`b2b-ops`) is private and holds no secrets: no database passwords, secret keys, API keys or
  claim codes.
- Claim codes and exports are written only to the session scratchpad and deleted after use.
- Nothing is created, paid for or deleted without the user's explicit yes in the conversation.

## What isn't separated, and how to tighten it

- **One operator, one set of accounts.** Whoever holds the Supabase organization, DigitalOcean team and
  GitHub account can reach every company. Use two-factor authentication everywhere, keep customers in their
  own Supabase organization and DigitalOcean team (separate from anything else you run), and review who has
  access each quarter.
- **Strongest option:** a separate Supabase organization per company (each billed on its own). Worth it for a
  company with stricter requirements; the runbooks work the same, pointed at that organization.
- **The product repo is public**, so anyone can read the code. That's normal for an app whose security rests
  on the database rules, but making it private is cheap and removes the question.
- **Library CDNs** (`cdn.jsdelivr.net`, `cdn.sheetjs.com`) serve the scanner, PDF and spreadsheet libraries to
  every company. They see a request, not data. Pinning versions and adding integrity hashes, or serving the
  libraries from each site, would remove even that.
