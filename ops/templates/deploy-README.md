# Bin to Bottle for {{company}}

This private repo is what DigitalOcean serves at **{{app_url}}**. It holds only {{company}}'s built site and
the settings to host it. There is no customer data in it: their records live in their own Supabase project.

| Path | What it is |
| --- | --- |
| `site/` | The app, the practice app (`site/practice/`) and the guides (`site/docs/`). Served as-is. |
| `site/config.js` | {{company}}'s Supabase address and publishable key (public by design, never a secret key). |
| `.do/app.yaml` | The DigitalOcean App Platform spec. |
| `IT-SETUP.md` | DNS instructions for {{company}}'s IT team. |
| `VERSION` | The Bin to Bottle version this site was built from. |

Version {{version}}.

## How it is updated

Nothing here is edited by hand. Each release is built from the Bin to Bottle product repo with
`ops/build_site.py` and pushed to `main`; DigitalOcean redeploys within a minute or two.

Each page carries a Content-Security-Policy that lets it talk only to {{company}}'s own Supabase project, and
the build stops if anything in `site/` names a different project.
