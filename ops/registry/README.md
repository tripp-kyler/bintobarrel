# Bin to Bottle operations registry (template)

The real registry is a **private** repo, `b2b-ops`, created from this folder the first time a customer is set
up. It never lives in the product repo, which is public.

```
b2b-ops/
  README.md                 this file
  customers/<slug>.json     one file per company (see customer.example.json)
  releases.md               one line per release: date, version, which companies got it
```

What a customer file holds: the company's name, owner contact, addresses, Supabase project ref and
publishable key, deploy repo, DigitalOcean app id, status and deployed version.

What it never holds: database passwords, secret or service role keys, the Anthropic API key, claim codes, or
any of the company's records or feedback. Those stay in the company's own Supabase project or with the person
they belong to.
