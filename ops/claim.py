#!/usr/bin/env python3
"""Makes a one-time claim code for a new company and the welcome email that carries it.

  python3 ops/claim.py --customer customer.json --out DIR --sender "Kyler" [--days 14]

Writes DIR/WELCOME.md (the email to the owner, with the code) and prints JSON with the SQL to run on that
company's own Supabase project. The SQL holds only the code's SHA-256 hash, so the code itself never reaches a
database, a log or a repo. DIR must be outside every git repo: the code is a password until it is used.

The claim edge function compares the hash, checks the owner's email and the expiry, allows ten tries, then
creates the owner's account and the company, and clears the hash so the code can't be used again."""
import argparse, datetime, hashlib, json, pathlib, re, secrets, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'ops'))
from build_site import load_customer, render, fail  # noqa: E402

ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'  # no 0/O or 1/I, so it reads cleanly over the phone


def inside_git(path):
    r = subprocess.run(['git', '-C', str(path), 'rev-parse', '--is-inside-work-tree'], capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip() == 'true'


def sql_str(s):
    return "'" + str(s).replace("'", "''") + "'"


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--customer', required=True)
    a.add_argument('--out', required=True, help='a private folder outside any git repo, e.g. the session scratchpad')
    a.add_argument('--sender', required=True, help='name to sign the email with')
    a.add_argument('--days', type=int, default=14)
    args = a.parse_args()
    c = load_customer(args.customer)
    for k in ('owner_email', 'owner_name'):
        if not str(c.get(k) or '').strip():
            fail(f'{args.customer} is missing "{k}"')
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', c['owner_email']):
        fail(f'owner_email "{c["owner_email"]}" is not an email address')
    out = pathlib.Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if inside_git(out):
        fail(f'{out} is inside a git repo; write the claim code somewhere private instead')

    raw = ''.join(secrets.choice(ALPHABET) for _ in range(12))
    code = '-'.join(raw[i:i + 4] for i in range(0, 12, 4))
    digest = hashlib.sha256(raw.encode()).hexdigest()  # the edge function hashes the code upper-cased, letters and digits only
    expires = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=args.days)
    welcome = render('WELCOME.md', c, {
        'owner_first': c['owner_name'].split()[0], 'owner_email': c['owner_email'], 'claim_code': code,
        'claim_expires': expires.strftime('%B %-d, %Y'), 'sender': args.sender,
        'default_url': ('https://' + c['do_default_host'] + '/') if c.get('do_default_host') else c['app_url'],
    })
    (out / 'WELCOME.md').write_text(welcome, encoding='utf-8')
    sql = ('insert into public.instance_settings (id, name, owner_email, support_email, claim_hash, claim_expires, claim_attempts, claimed_at)\n'
           f"values (true, {sql_str(c['name'])}, {sql_str(c['owner_email'].lower())}, {sql_str(c.get('support') or '')}, "
           f"{sql_str(digest)}, {sql_str(expires.isoformat())}, 0, null)\n"
           'on conflict (id) do update set name = excluded.name, owner_email = excluded.owner_email,\n'
           '  support_email = excluded.support_email, claim_hash = excluded.claim_hash, claim_expires = excluded.claim_expires,\n'
           '  claim_attempts = 0, claimed_at = null;')
    print(json.dumps({'welcome': str(out / 'WELCOME.md'), 'expires': expires.isoformat(), 'sql': sql}, indent=1))


if __name__ == '__main__':
    main()
