#!/usr/bin/env python3
"""Turns docs/guides/*.md into the help site: one page per guide, an index, a printable handbook and a
one-page start sheet for crews. Screenshots come from ops/docs/make_docs.js (img/<scene>.jpg).

  python3 ops/docs/build_docs.py --out public/docs [--company "2 Towns Ciderhouse"] [--app-url https://...]

Placeholders in guides: {{company}}, {{app_url}}, {{practice_url}}, {{docs_url}}, {{support}}."""
import argparse, html, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from build_index import front_matter, guides as guide_index, release_info, GUIDE_ROLES  # noqa: E402

ROLE_NAMES = {'start': 'Getting started', 'owner': 'Owners and admins', 'crew': 'Press pad and cellar crew',
              'packaging': 'Packaging', 'office': 'Office and TTB', 'maintenance': 'Equipment and maintenance'}


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'(?<![*\w])\*([^*]+)\*(?!\w)', r'<i>\1</i>', t)
    t = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', t)
    return t


def image(alt, src):
    if src.startswith('shot:'):
        src = f'img/{src[5:]}.jpg'
    return (f'<figure><img src="{html.escape(src)}" alt="{html.escape(alt)}" loading="lazy">'
            f'<figcaption>{inline(alt)}</figcaption></figure>')


def md(text):
    """The small Markdown subset the guides use: headings, paragraphs, lists (with indented screenshots or
    text under an item), tip and caution boxes, bold, italic, code, links and images."""
    out, lines, i = [], text.split('\n'), 0
    para = []

    def flush():
        if para:
            out.append('<p>' + inline(' '.join(para)) + '</p>')
            para.clear()

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s:
            flush(); i += 1; continue
        m = re.match(r'^(#{2,4})\s+(.*)', s)
        if m:
            flush(); lvl = len(m.group(1)); out.append(f'<h{lvl}>{inline(m.group(2))}</h{lvl}>'); i += 1; continue
        m = re.match(r'^!\[([^\]]*)\]\(([^)]+)\)$', s)
        if m:
            flush(); out.append(image(m.group(1), m.group(2))); i += 1; continue
        if s.startswith('>'):
            flush(); box = []
            while i < len(lines) and lines[i].strip().startswith('>'):
                box.append(lines[i].strip()[1:].strip()); i += 1
            body = ' '.join(box)
            kind = 'warn' if re.match(r'\*\*(Watch out|Careful|Important)', body) else 'tip'
            out.append(f'<div class="box {kind}">{inline(body)}</div>'); continue
        m = re.match(r'^(\d+)\.\s+(.*)', s) or re.match(r'^[-*]\s+(.*)', s)
        if m and (re.match(r'^\d+\.', s) or re.match(r'^[-*]\s', s)):
            flush(); ordered = bool(re.match(r'^\d+\.', s)); items = []
            while i < len(lines):
                cur = lines[i]
                mm = re.match(r'^\s{0,1}(\d+)\.\s+(.*)', cur) if ordered else re.match(r'^\s{0,1}[-*]\s+(.*)', cur)
                if mm:
                    items.append([mm.group(mm.lastindex)]); i += 1; continue
                if cur.startswith('   ') and cur.strip() and items:
                    items[-1].append(cur.strip()); i += 1; continue
                if not cur.strip() and i + 1 < len(lines) and (lines[i + 1].startswith('   ') or re.match(r'^\s{0,1}(\d+\.|[-*])\s', lines[i + 1])):
                    i += 1; continue
                break
            tag = 'ol' if ordered else 'ul'
            parts = []
            for it in items:
                body, extra = [it[0]], []
                for x in it[1:]:
                    mi = re.match(r'^!\[([^\]]*)\]\(([^)]+)\)$', x)
                    if mi: extra.append(image(mi.group(1), mi.group(2)))
                    elif x.startswith('>'): extra.append(f'<div class="box tip">{inline(x[1:].strip())}</div>')
                    elif extra: extra.append('<p>' + inline(x) + '</p>')
                    else: body.append(x)
                parts.append('<li><p>' + inline(' '.join(body)) + '</p>' + ''.join(extra) + '</li>')
            out.append(f'<{tag} class="{"steps" if ordered else ""}">' + ''.join(parts) + f'</{tag}>'); continue
        para.append(s); i += 1
    flush()
    return '\n'.join(out)


CSS = """
:root{--bg:#F5F7F4;--surface:#fff;--ink:#17201E;--muted:#56625F;--line:#DCE3DF;--accent:#0B7A75;--accent-soft:#DDF1EF;--gold:#F2B634;--warn:#9A5A00;--warn-soft:#FBEBCD;
 --f-display:"Archivo","Arial Narrow",system-ui,sans-serif;--f-body:"Figtree",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
@media (prefers-color-scheme:dark){:root{--bg:#0F1514;--surface:#172020;--ink:#E9F0EE;--muted:#98A6A3;--line:#2A3735;--accent:#3FC7BC;--accent-soft:#103A37;--warn:#F0AE4A;--warn-soft:#382A10}}
*{box-sizing:border-box}html,body{margin:0}body{background:var(--bg);color:var(--ink);font:17px/1.6 var(--f-body)}
a{color:var(--accent)}header.top{background:var(--surface);border-bottom:1px solid var(--line);padding:14px 20px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;position:sticky;top:0;z-index:2}
header.top b{font:900 1.2rem/1 var(--f-display);text-transform:uppercase;letter-spacing:.02em}header.top small{display:block;color:var(--muted);font-size:.8rem}
header.top nav{display:flex;gap:14px;font-size:.95rem}main{max-width:820px;margin:0 auto;padding:24px 18px 80px}
h1{font:900 2.1rem/1.05 var(--f-display);text-transform:uppercase;margin:10px 0 8px}h2{font:800 1.35rem/1.2 var(--f-display);margin:34px 0 8px}h3{font-size:1.08rem;margin:22px 0 6px}
p{margin:8px 0}.meta{color:var(--muted);font-size:.92rem}.crumb{font-size:.9rem;color:var(--muted)}
ol.steps{counter-reset:s;list-style:none;padding:0;margin:14px 0}ol.steps>li{counter-increment:s;position:relative;padding:0 0 18px 46px;border-left:2px solid var(--line);margin-left:15px}
ol.steps>li:last-child{border-left-color:transparent}ol.steps>li::before{content:counter(s);position:absolute;left:-16px;top:0;width:30px;height:30px;border-radius:50%;background:var(--accent);color:#fff;font-weight:700;display:grid;place-items:center;font-size:.9rem}
ol.steps>li>p:first-child{margin-top:2px}ul{padding-left:22px}li{margin:4px 0}
figure{margin:12px 0}figure img{display:block;max-width:min(100%,360px);border-radius:14px;border:1px solid var(--line);box-shadow:0 8px 24px -16px rgba(0,0,0,.35)}figcaption{font-size:.84rem;color:var(--muted);margin-top:6px}
.box{padding:12px 14px;border-radius:12px;margin:14px 0;background:var(--accent-soft)}.box.warn{background:var(--warn-soft);color:var(--warn)}
code{font-size:.9em;background:var(--accent-soft);padding:1px 6px;border-radius:5px}
.btn{display:inline-block;text-decoration:none;font-weight:700;padding:10px 16px;border-radius:999px;background:var(--accent);color:#fff;margin:6px 8px 6px 0}.btn.ghost{background:transparent;color:var(--accent);border:1px solid var(--line)}
.try{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin:18px 0;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px 16px;text-decoration:none;color:inherit;display:grid;gap:4px}
.card b{color:var(--ink)}.card span{color:var(--muted);font-size:.9rem}.pn{display:flex;justify-content:space-between;gap:12px;margin-top:40px;flex-wrap:wrap}
footer{max-width:820px;margin:0 auto;padding:0 18px 40px;color:var(--muted);font-size:.85rem}
@media print{header.top,.try,.pn,.noprint{display:none!important}body{background:#fff;color:#000;font-size:12pt}main{max-width:none;padding:0}
 .guide-print{break-before:page}figure img{max-width:2.6in;box-shadow:none}ol.steps>li::before{background:#0B7A75;-webkit-print-color-adjust:exact;print-color-adjust:exact}a{color:#000;text-decoration:none}}
"""


def page(title, body, ctx, crumb=''):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{html.escape(title)} · Bin to Bottle help</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..100,700..900&family=Figtree:wght@400;600;700&display=swap">
<style>{CSS}</style></head><body>
<header class="top"><div><b>Bin to Bottle help</b><small>{html.escape(ctx['company'])}</small></div>
<nav><a href="index.html">All guides</a><a href="{html.escape(ctx['app_url'])}">Open the app</a><a href="{html.escape(ctx['practice_url'])}">Practice app</a></nav></header>
<main>{crumb}{body}</main><footer>Version {html.escape(ctx['version'])}. These guides are rebuilt from the app every time it changes, so the screens match what you see.</footer></body></html>"""


def fill(text, ctx):
    for k, v in ctx.items():
        text = text.replace('{{' + k + '}}', str(v))
    return text


def build(out, ctx):
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    idx = guide_index()
    bodies, by_role = {}, {}
    for f in sorted((ROOT / 'docs' / 'guides').glob('*.md')):
        meta, body = front_matter(f.read_text(encoding='utf-8'))
        if meta.get('id'):
            bodies[meta['id']] = (meta, md(fill(body, ctx)))
    for g in idx:
        by_role.setdefault(g['role'], []).append(g)
    for role, list_ in by_role.items():
        for n, g in enumerate(list_):
            meta, body = bodies[g['id']]
            prev_, next_ = (list_[n - 1] if n else None), (list_[n + 1] if n + 1 < len(list_) else None)
            try_ = (f'<div class="try"><span>Try it on a sample ciderhouse. Nothing you do there reaches {html.escape(ctx["company"])}.</span>'
                    f'<a class="btn" href="{html.escape(ctx["practice_url"])}#go={html.escape(g["practice"])}">Try it in the practice app</a></div>') if g['practice'] else ''
            pn = ('<div class="pn">' + (f'<a href="{prev_["id"]}.html">← {html.escape(prev_["title"])}</a>' if prev_ else '<span></span>') +
                  (f'<a href="{next_["id"]}.html">{html.escape(next_["title"])} →</a>' if next_ else '') + '</div>')
            content = (f'<h1>{html.escape(g["title"])}</h1><p class="meta">{ROLE_NAMES.get(role, role)} · about {g["minutes"]} minutes</p>'
                       f'<p><b>{inline(fill(g["summary"], ctx))}</b></p>{try_}{body}{pn}')
            crumb = f'<div class="crumb"><a href="index.html">All guides</a> › {ROLE_NAMES.get(role, role)}</div>'
            (out / f'{g["id"]}.html').write_text(page(g['title'], content, ctx, crumb), encoding='utf-8')
    # index
    groups = ''.join(f'<h2>{ROLE_NAMES.get(r, r)}</h2><div class="cards">' + ''.join(
        f'<a class="card" href="{g["id"]}.html"><b>{html.escape(g["title"])}</b><span>{html.escape(fill(g["summary"], ctx))}</span><span>About {g["minutes"]} min</span></a>'
        for g in by_role[r]) + '</div>' for r in GUIDE_ROLES if r in by_role)
    intro = (f'<h1>Learn Bin to Bottle</h1><p>Step-by-step guides for {html.escape(ctx["company"])}. Each one walks through a real job on the '
             f'screens you will see, and most have a practice version you can try first on a sample ciderhouse.</p>'
             f'<p><a class="btn" href="start.pdf">One-page start sheet for crews</a><a class="btn ghost" href="handbook.pdf">Whole handbook (PDF)</a>'
             f'<a class="btn ghost" href="handbook.html">Handbook to print</a></p>')
    (out / 'index.html').write_text(page('All guides', intro + groups, ctx), encoding='utf-8')
    # handbook: everything in one printable page
    toc = '<ol>' + ''.join(f'<li>{html.escape(g["title"])} <span class="meta">· {ROLE_NAMES.get(g["role"], g["role"])}</span></li>' for g in idx) + '</ol>'
    hb = (f'<h1>Bin to Bottle handbook</h1><p class="meta">{html.escape(ctx["company"])} · version {html.escape(ctx["version"])}</p>'
          f'<p>Open the app at <b>{html.escape(ctx["app_url"])}</b>. Practice at <b>{html.escape(ctx["practice_url"])}</b>.'
          + (f' Questions go to <b>{html.escape(ctx["support"])}</b>.' if ctx.get('support') else '') + f'</p><h2>Contents</h2>{toc}' +
          ''.join(f'<section class="guide-print"><h1>{html.escape(g["title"])}</h1><p class="meta">{ROLE_NAMES.get(g["role"], g["role"])} · about {g["minutes"]} minutes</p>'
                  f'<p><b>{inline(fill(g["summary"], ctx))}</b></p>{bodies[g["id"]][1]}</section>' for g in idx))
    (out / 'handbook.html').write_text(page('Handbook', hb, ctx), encoding='utf-8')
    # start sheet: one page to print and hand out. QR codes only for real addresses (a customer build passes them).
    qr = lambda u: f'<div data-qr="{html.escape(u)}" style="width:150px;height:150px"></div><span>{html.escape(u)}</span>' if u.startswith('https://') else ''
    docs_at = f', or go to <b>{html.escape(ctx["docs_url"])}</b>' if ctx['docs_url'].startswith('https://') else ''
    co = ctx['company'][:1].upper() + ctx['company'][1:]
    start = f"""<h1 style="margin-top:0">Welcome to Bin to Bottle</h1><p>{html.escape(co)} keeps every bin, tank, barrel, work order and TTB record in Bin to Bottle. Here's how to get going.</p>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:18px 0">
<div class="card"><b>1 · Open the app</b>{qr(ctx['app_url'])}<span>Sign in with the email and temporary password your manager gives you, then tap your initials in the top corner and <b>Change my password</b>.</span></div>
<div class="card"><b>2 · Practice first</b>{qr(ctx['practice_url'])}<span>A sample ciderhouse to try everything on. It's also under <b>Help → Open the practice app</b>. Nothing you do there is saved to real records.</span></div></div>
<h2>3 · Put it on your phone</h2><ul><li><b>iPhone or iPad:</b> open the app in Safari, tap the Share button, then <b>Add to Home Screen</b>.</li><li><b>Android:</b> open it in Chrome, tap the ⋮ menu, then <b>Install app</b> (or <b>Add to Home screen</b>).</li><li>Allow the camera when it asks. The <b>Scan</b> button reads bin tags, tank labels and drum barcodes.</li></ul>
<h2>4 · Learn a job in five minutes</h2><p>Open <b>Help</b> in the app menu{docs_at}. Each guide walks through one job step by step: receiving fruit, running the press, morning readings, work orders, packaging and more.</p>
<h2>5 · Something wrong or confusing?</h2><p>Tap <b>Help → Send feedback</b> in the app. It goes straight to the people who look after Bin to Bottle{' for ' + html.escape(ctx['company']) if ctx['company'] else ''}, and their reply shows up in the same place.{(' Or email <b>' + html.escape(ctx['support']) + '</b>.') if ctx.get('support') else ''}</p>
<script src="https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.js"></script>
<script>document.querySelectorAll('[data-qr]').forEach(function(el){{try{{var q=qrcode(0,'M');q.addData(el.dataset.qr);q.make();el.innerHTML=q.createSvgTag({{cellSize:4,margin:0,scalable:true}})}}catch(e){{}}}})</script>"""
    (out / 'start.html').write_text(page('Start here', start, ctx), encoding='utf-8')
    (out / 'guides.json').write_text(json.dumps(idx, indent=1), encoding='utf-8')
    return idx


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--out', default=str(ROOT / 'public' / 'docs'))
    a.add_argument('--company', default='your ciderhouse')
    a.add_argument('--app-url', default='../')
    a.add_argument('--practice-url', default='../practice/')
    a.add_argument('--docs-url', default='')
    a.add_argument('--support', default='')
    a.add_argument('--version', default='')
    o = a.parse_args()
    ctx = {'company': o.company, 'app_url': o.app_url, 'practice_url': o.practice_url, 'docs_url': o.docs_url,
           'support': o.support, 'version': o.version or release_info()['version']}
    idx = build(o.out, ctx)
    print(f'wrote {len(idx)} guides to {o.out}')
