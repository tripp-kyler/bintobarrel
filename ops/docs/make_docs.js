#!/usr/bin/env node
// Builds the help site from the real app, so the guides always match the screens.
//  1. Serves the built site and opens the practice app (sample ciderhouse) at phone size, clock fixed on a
//     harvest morning, and runs each screenshot scene from docs/scenes.js.
//  2. Fails if a guide names a button (act:...) or screen (page:...) that no longer exists, if a screenshot a
//     guide uses has no scene, or if a scene can't find what it points at. That is what keeps the docs honest.
//  3. Writes the HTML with ops/docs/build_docs.py, then prints the handbook and the crew start sheet to PDF.
//
//   node ops/docs/make_docs.js --site public --out public/docs [--company "..."] [--app-url https://...]
//        [--practice-url https://.../practice/] [--docs-url https://.../docs/] [--support help@...]
//        [--libs DIR]  local copies of the CDN libraries (zxing, qrcode-generator, jsbarcode, jspdf, xlsx)
//        [--offline]   block every other outside request (fonts fall back to system fonts)
const { chromium } = require('playwright');
const http = require('http'), fs = require('fs'), path = require('path'), { spawnSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..', '..');
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? (process.argv[i + 1] && !process.argv[i + 1].startsWith('--') ? process.argv[i + 1] : true) : d; };
const SITE = path.resolve(arg('site', path.join(ROOT, 'public'))), OUT = path.resolve(arg('out', path.join(SITE, 'docs')));
const LIBS = arg('libs', ''), OFFLINE = !!arg('offline', false), ONLY = arg('only', '');
const LIBFILES = { zxing: 'zx/package/umd/index.min.js', 'qrcode-generator': 'qrcode-generator/package/qrcode.js', jsbarcode: 'jsbarcode/package/dist/JsBarcode.all.min.js', jspdf: 'jspdf/package/dist/jspdf.umd.min.js', sheetjs: 'xlsx/package/dist/xlsx.full.min.js' };
const CLOCK = new Date('2026-10-28T16:30:00Z'); // 9:30 am Pacific, mid-harvest
const TYPES = { '.html': 'text/html', '.js': 'application/javascript', '.json': 'application/json', '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg', '.webmanifest': 'application/manifest+json', '.pdf': 'application/pdf', '.csv': 'text/csv' };

function serve(dir) {
  return new Promise(res => { const s = http.createServer((q, r) => { let p = decodeURIComponent(q.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html';
    const f = path.join(dir, p); if (!f.startsWith(dir) || !fs.existsSync(f)) { r.writeHead(404); r.end(); return; }
    r.writeHead(200, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); }).listen(0, '127.0.0.1', () => res(s)); });
}
function guidesMeta() {
  return fs.readdirSync(path.join(ROOT, 'docs', 'guides')).filter(f => f.endsWith('.md')).sort().map(f => {
    const t = fs.readFileSync(path.join(ROOT, 'docs', 'guides', f), 'utf8'), m = t.match(/^---\n([\s\S]*?)\n---\n/), meta = {};
    if (m) m[1].split('\n').forEach(l => { const i = l.indexOf(':'); if (i > 0) meta[l.slice(0, i).trim()] = l.slice(i + 1).trim(); });
    return { file: f, meta, shots: [...t.matchAll(/\(shot:([a-z0-9-]+)\)/g)].map(x => x[1]), checks: (meta.checks || '').split(/\s+/).filter(Boolean) };
  });
}
async function route(ctx) {
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1)/, r => { const u = r.request().url();
    if (LIBS) { const k = Object.keys(LIBFILES).find(k => u.includes(k)); if (k && fs.existsSync(path.join(LIBS, LIBFILES[k]))) return r.fulfill({ path: path.join(LIBS, LIBFILES[k]), contentType: 'application/javascript' }); }
    return OFFLINE ? r.abort() : r.continue(); });
}

(async () => {
  const scenes = require(path.join(ROOT, 'docs', 'scenes.js')), guides = guidesMeta(), problems = [];
  const server = await serve(SITE), base = `http://127.0.0.1:${server.address().port}`;
  fs.mkdirSync(path.join(OUT, 'img'), { recursive: true });
  const browser = await chromium.launch();
  const phone = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'light', timezoneId: 'America/Los_Angeles', locale: 'en-US' };
  // every button and screen the guides name has to exist in the app
  { const ctx = await browser.newContext(phone); await route(ctx); const p = await ctx.newPage(); await p.goto(base + '/practice/'); await p.waitForFunction(() => typeof db !== 'undefined' && db);
    for (const g of guides) {
      const bad = await p.evaluate(cs => cs.filter(c => { const [k, v] = c.split(':'); return k === 'act' ? typeof A[v] !== 'function' : k === 'page' ? !PAGES[v] : true; }), [...g.checks, ...(g.meta.practice ? ['page:' + g.meta.practice.split('/')[0]] : [])]);
      bad.forEach(c => problems.push(`${g.file}: the app has no ${c.replace('act:', 'button action ').replace('page:', 'screen ')}`));
      g.shots.filter(s => !scenes[s]).forEach(s => problems.push(`${g.file}: no scene in docs/scenes.js for screenshot "${s}"`));
    }
    await ctx.close(); }
  const wanted = [...new Set(guides.flatMap(g => g.shots))].filter(s => scenes[s] && (!ONLY || ONLY.split(',').includes(s)));
  Object.keys(scenes).filter(s => !guides.some(g => g.shots.includes(s))).forEach(s => console.log(`note: scene "${s}" is not used by any guide`));
  for (const id of wanted) {
    const ctx = await browser.newContext(phone); await route(ctx); await ctx.clock.install({ time: CLOCK });
    await ctx.addInitScript(() => { window.B2B_DOCS = true; }); // screens read as the real app, not the practice copy
    const page = await ctx.newPage(); const errs = []; page.on('pageerror', e => errs.push(e.message));
    await page.goto(base + '/practice/'); await page.waitForFunction(() => typeof db !== 'undefined' && db && document.querySelector('#main').innerText.length > 50);
    // the pictures should look like the real app, not the practice copy
    await page.addStyleTag({ content: 'body.practice main::before{display:none!important}#demoTag{display:none!important}' });
    const s = {
      page, base, fixtures: path.join(ROOT, 'docs', 'fixtures'),
      run: (fn, a) => page.evaluate(fn, a),
      go: (pg, id, tab) => page.evaluate(([pg, id, tab]) => { nav(pg, id || null, tab || null); }, [pg, id, tab]),
      act: (name, data) => page.evaluate(([n, d]) => A[n](d || {}), [name, data]),
      hl: async (sel, opt = {}) => { const loc = page.locator(sel).filter({ visible: true }).first();
        try { await loc.waitFor({ state: 'visible', timeout: 4000 }); } catch (e) { throw new Error(`can't find ${sel}`); }
        await loc.evaluate((el, o) => { if (o.scroll !== false) el.scrollIntoView({ block: o.block || 'center' }); el.style.outline = '3px solid #F2B634'; el.style.outlineOffset = '3px'; el.style.boxShadow = '0 0 0 9px rgba(242,182,52,.28)'; }, opt); },
      fill: (sel, v) => page.fill(sel, String(v)), wait: ms => page.waitForTimeout(ms || 250),
    };
    try { await scenes[id](s); await page.waitForTimeout(350); await page.screenshot({ path: path.join(OUT, 'img', id + '.jpg'), type: 'jpeg', quality: 80 }); process.stdout.write('.'); }
    catch (e) { problems.push(`scene "${id}": ${e.message.split('\n')[0]}`); }
    if (errs.length) problems.push(`scene "${id}": script error in the app: ${errs[0]}`);
    await ctx.close();
  }
  console.log(`\n${wanted.length} screenshots`);
  if (problems.length) { console.error('The guides and the app no longer match:\n - ' + problems.join('\n - ')); await browser.close(); server.close(); process.exit(1); }
  // the HTML, then the PDFs
  const pass = ['company', 'app-url', 'practice-url', 'docs-url', 'support', 'version'].flatMap(k => arg(k) ? ['--' + k, arg(k)] : []);
  const b = spawnSync('python3', [path.join(ROOT, 'ops', 'docs', 'build_docs.py'), '--out', OUT, ...pass], { stdio: 'inherit' });
  if (b.status) { await browser.close(); server.close(); process.exit(b.status); }
  const ctx = await browser.newContext(); await route(ctx);
  for (const [html, pdf] of [['handbook.html', 'handbook.pdf'], ['start.html', 'start.pdf']]) {
    const p = await ctx.newPage(); await p.goto('file://' + path.join(OUT, html), { waitUntil: 'load' }); await p.waitForTimeout(400);
    await p.pdf({ path: path.join(OUT, pdf), format: 'Letter', printBackground: true, margin: { top: '0.55in', bottom: '0.55in', left: '0.6in', right: '0.6in' } }); await p.close();
  }
  console.log('printed handbook.pdf and start.pdf');
  await browser.close(); server.close();
})().catch(e => { console.error(e); process.exit(1); });
