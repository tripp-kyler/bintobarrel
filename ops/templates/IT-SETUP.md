# Bin to Bottle: DNS setup for {{company}}

Bin to Bottle will run at **{{app_url}}** (`{{app_host}}`). It needs **one DNS record** on your side. You keep
full control of your domain; nobody needs a login to your registrar or DNS provider.

The site is hosted on DigitalOcean App Platform and served over HTTPS with a certificate that renews itself.
Data lives in {{company}}'s own database, separate from every other Bin to Bottle customer.

## Option 1 (recommended): add one CNAME record

| Type | Name (host) | Value (points to) | TTL |
| --- | --- | --- | --- |
| CNAME | `{{app_host}}` | `{{default_host}}` | 3600, or your provider's default |

Some providers want only the part before your domain in the Name box (for `bintobottle.example.com`, just
`bintobottle`). Don't add a trailing dot unless your provider asks for one.

That's all. Once the record is live, the certificate is issued automatically, usually within an hour. Reply to
let us know it's in, and we'll confirm the site loads on the new address.

**Things that can get in the way**

- **An existing record with the same name.** A CNAME can't share its name with any other record. Remove or
  rename the old one first.
- **CAA records.** Most domains don't have them. If yours does, the certificate can only be issued by an
  authority they allow; add `0 issue "letsencrypt.org"` and `0 issue "pki.goog"` for this name, or tell us
  and we'll confirm what's needed.
- **Cloudflare.** Set the record to **DNS only** (grey cloud), not proxied. Proxying it breaks the certificate.
- **The bare domain** (`example.com` with nothing in front) can't be a CNAME at most providers. Use a
  subdomain like `bintobottle.example.com` or `cider.example.com`.

## Option 2: let us manage just this subdomain

If you'd rather we handle the record (and any future changes) without touching the rest of your domain,
delegate only the subdomain to DigitalOcean's name servers:

| Type | Name (host) | Value |
| --- | --- | --- |
| NS | `{{app_host}}` | `ns1.digitalocean.com` |
| NS | `{{app_host}}` | `ns2.digitalocean.com` |
| NS | `{{app_host}}` | `ns3.digitalocean.com` |

This hands over `{{app_host}}` and anything under it, and nothing else. You can undo it at any time by
deleting the three NS records.

## Option 3: a limited key for your DNS provider

Only if you'd like us to add the record ourselves through your provider. Give access to the one zone, with
DNS editing only, and nothing else on the account.

- **Cloudflare:** My Profile → API Tokens → Create Token → "Edit zone DNS" template. Under Zone Resources,
  choose **Include → Specific zone →** your domain. Set an expiry date a week out. Send the token through a
  password manager share or another private channel, never in plain email.
- **AWS Route 53:** create an IAM user or role with only `route53:ChangeResourceRecordSets` and
  `route53:ListResourceRecordSets` on your hosted zone's ARN, and `route53:GetChange`. You can restrict it to
  the one record name with the `route53:ChangeResourceRecordSetsNormalizedRecordNames` condition key.
- **Google Cloud DNS:** grant the **DNS Administrator** role on the one managed zone only (not the project).
- **Azure DNS:** assign **DNS Zone Contributor** on the one zone only.
- **GoDaddy, Namecheap, Squarespace, Wix and most registrars** can't limit a key to one zone or one record.
  Please use Option 1 instead; it takes about two minutes.

Please don't send registrar passwords or account-wide keys. We don't want them.

## What the site sends and receives

For your firewall or web filter, if you run one. Phones and computers using Bin to Bottle reach:

- `{{app_host}}`: the app itself
- {{company}}'s own Supabase project (`*.supabase.co`): sign-in, data and photos
- `cdn.jsdelivr.net` and `cdn.sheetjs.com`: the barcode scanner, PDF and spreadsheet libraries
- `fonts.googleapis.com` and `fonts.gstatic.com`: fonts (optional; the app works without them)

The app works on the crew's own iPhones and Android phones over cellular data too. It doesn't need anything
installed on your network, and it keeps working without signal and catches up when the signal is back.

Questions: {{support}}.
