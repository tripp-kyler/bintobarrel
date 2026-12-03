#!/usr/bin/env python3
"""Builds the app from src/bin-to-bottle.html.

  python3 build_index.py src/bin-to-bottle.html        writes public/index.html and public/practice/

Each page gets a Content-Security-Policy that lets it talk only to its own Supabase project (read from
config.js) and the two CDNs the app loads libraries from, plus the version, what's new and the guide list.
The practice app is the same page on sample data, with no database at all.
ops/build_site.py uses build_page() to build each customer's site the same way."""
import datetime, json, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent
ICON = ('<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 32 32%22%3E'
        '%3Cpath d=%22M9 4h14l-2 13a5 5 0 0 1-10 0z%22 fill=%22%23E8B42C%22/%3E%3Cpath d=%22M16 22v6M11 28h10%22 stroke=%22%23333%22 stroke-width=%222%22/%3E%3C/svg%3E">\n')
CDNS = 'https://cdn.jsdelivr.net https://cdn.sheetjs.com'
GUIDE_ROLES = ['start', 'owner', 'crew', 'packaging', 'office', 'maintenance']


def csp(supabase_url=None):
    """Only this company's own Supabase project, the app's own files and the library CDNs."""
    sb = img = ''
    if supabase_url:
        host = re.sub(r'^https?://', '', supabase_url).strip().rstrip('/')
        if not re.fullmatch(r'[a-z0-9-]+\.supabase\.(co|in)', host):
            raise SystemExit(f'Unexpected Supabase address: {supabase_url}')
        sb, img = f' https://{host} wss://{host}', f' https://{host}'
    return '; '.join([
        "default-src 'self'",
        f"script-src 'self' 'unsafe-inline' {CDNS}",
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src 'self' data: https://fonts.gstatic.com",
        f"img-src 'self' data: blob:{img}",
        f"connect-src 'self'{sb} {CDNS}",
        "worker-src 'self' blob: https://cdn.jsdelivr.net",
        "media-src 'self' blob: mediastream:",
        "frame-src 'none'", "object-src 'none'", "base-uri 'self'", "form-action 'self'", "manifest-src 'self'",
    ])


def supabase_url_of(config_js):
    m = re.search(r'supabaseUrl\s*:\s*["\']([^"\']+)["\']', config_js or '')
    return m.group(1) if m else None


def git(*args):
    try:
        return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return ''


def release_info():
    sha = git('rev-parse', '--short', 'HEAD') or 'local'
    day = datetime.datetime.now(datetime.timezone.utc).strftime('%Y.%m.%d')
    notes = [s for s in git('log', '-15', '--no-merges', '--format=%s').splitlines() if s and not s.lower().startswith(('merge', 'wip'))]
    return {'version': f'{day}-{sha}', 'date': day, 'notes': notes[:12]}


def front_matter(text):
    m = re.match(r'^---\n(.*?)\n---\n', text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ':' in line:
            k, v = line.split(':', 1)
            meta[k.strip()] = v.strip()
    return meta, text[m.end():]


def guides():
    out = []
    for f in sorted((ROOT / 'docs' / 'guides').glob('*.md')):
        meta, _ = front_matter(f.read_text(encoding='utf-8'))
        if meta.get('id'):
            out.append({'id': meta['id'], 'title': meta.get('title', meta['id']), 'role': meta.get('role', 'start'),
                        'minutes': int(meta.get('minutes', '5') or 5), 'summary': meta.get('summary', ''),
                        'practice': meta.get('practice', ''), 'order': int(meta.get('order', '50') or 50)})
    out.sort(key=lambda g: (GUIDE_ROLES.index(g['role']) if g['role'] in GUIDE_ROLES else 99, g['order'], g['title']))
    return out


def build_page(src, config_js, base='', release=None, guide_list=None):
    """The full index.html for one site. base is '../' for pages one folder down (the practice app)."""
    release = release or release_info()
    guide_list = guide_list if guide_list is not None else guides()
    head = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f'<meta http-equiv="Content-Security-Policy" content="{csp(supabase_url_of(config_js))}">\n'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
            '<meta name="robots" content="noindex">\n' + ICON +
            f'<link rel="manifest" href="{base}manifest.webmanifest">\n'
            '<meta name="theme-color" content="#0B7A75">\n'
            f'<link rel="apple-touch-icon" href="{base}apple-touch-icon.png">\n'
            '<meta name="apple-mobile-web-app-capable" content="yes">\n'
            '<meta name="mobile-web-app-capable" content="yes">\n'
            '<meta name="apple-mobile-web-app-status-bar-style" content="default">\n'
            '<meta name="apple-mobile-web-app-title" content="Bin to Bottle">\n'
            f'<script>window.B2B_BASE={json.dumps(base)};window.B2B_VERSION={json.dumps(release["version"])};'
            f'window.B2B_RELEASE={json.dumps(release)};window.B2B_GUIDES={json.dumps(guide_list)};</script>\n'
            '<script src="config.js"></script>\n'
            '<style>*,*::before,*::after{box-sizing:border-box}html,body{margin:0}</style>\n')
    out = head + src
    # put the app's own <title>/<meta>/<link>/<style> inside <head>; everything else in <body>
    if out.find('<body') == -1:
        cut = out.find('<div class="app"')
        if cut == -1:
            cut = out.find('<div')
        out = out[:cut] + '</head>\n<body>\n' + out[cut:] + '\n</body>\n</html>\n'
    return out


def practice_config(instance=None):
    inst = {k: v for k, v in (instance or {}).items() if k in ('name', 'slug', 'types', 'support')}
    return ('// The practice app: a sample ciderhouse saved only on the device. It never connects to a database.\n'
            f'window.B2B_CONFIG = {{ practice: true, instance: {json.dumps(inst)} }};\n')


def instance_of(config_js):
    m = re.search(r'instance\s*:\s*(\{.*?\})\s*[,}]', config_js or '', re.S)
    try:
        return json.loads(m.group(1)) if m else {}
    except Exception:
        return {}


def build_site(src, out_dir, config_js):
    """Writes index.html and practice/ into out_dir (config.js, icons, manifest and sw.js are expected there)."""
    out_dir = pathlib.Path(out_dir)
    rel, gl = release_info(), guides()
    (out_dir / 'index.html').write_text(build_page(src, config_js, '', rel, gl), encoding='utf-8')
    pr = out_dir / 'practice'
    pr.mkdir(parents=True, exist_ok=True)
    pc = practice_config(instance_of(config_js))
    (pr / 'config.js').write_text(pc, encoding='utf-8')
    (pr / 'index.html').write_text(build_page(src, pc, '../', rel, gl), encoding='utf-8')
    return rel


if __name__ == '__main__':
    src_path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'src/bin-to-bottle.html')
    public = ROOT / 'public'
    public.mkdir(exist_ok=True)
    config = (public / 'config.js').read_text(encoding='utf-8') if (public / 'config.js').exists() else ''
    rel = build_site(src_path.read_text(encoding='utf-8'), public, config)
    print('wrote public/index.html and public/practice/', (public / 'index.html').stat().st_size, 'bytes ·', rel['version'])
