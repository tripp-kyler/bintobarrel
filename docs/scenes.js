// Screenshot scenes for the guides in docs/guides. Each scene sets up one screen of the practice app (the sample
// ciderhouse) and marks the thing the guide talks about. ops/docs/make_docs.js runs them at phone size with the
// clock fixed on a harvest morning, so the pictures only change when the app does.
//
// s.go(page, id, tab)   open a screen            s.act(name, data)  press a button (an action in the app)
// s.hl(selector)        outline it in gold        s.fill(selector, value)
// s.run(fn, arg)        run code in the page      s.page             the Playwright page, for anything else
// A scene fails (and so does the docs build) if what it points at is gone. That is on purpose.
const submit = s => s.page.click('#sheetForm button[type=submit]');

module.exports = {
  // getting started
  today: async s => { await s.go('today'); },
  'nav-menu': async s => { await s.go('today'); await s.hl('#nav', { block: 'start' }); await s.run(() => scrollTo(0, 0)); },
  'scan-button': async s => { await s.go('today'); await s.hl('.scan-btn'); await s.run(() => scrollTo(0, 0)); },

  // help and feedback
  'help-page': async s => { await s.go('help'); },
  'help-feedback': async s => {
    await s.go('help');
    await s.page.selectOption('#fb_kind', 'idea');
    await s.fill('#fb_msg', 'On the press run screen, could the bin count show how many are left on the pad too?');
    await s.hl('#fb_msg');
  },

  // owners
  'onboard-types': async s => { await s.act('editFacility'); await s.hl('.types', { block: 'start' }); },
  'setup-page': async s => { await s.go('setup'); },
  'import-match': async s => {
    await s.go('import');
    await s.page.selectOption('#im_target', 'tanks');
    await s.page.setInputFiles('#im_file', s.fixtures + '/vessels.csv');
    await s.page.waitForSelector('#im_hdr');
    await s.hl('section:has(h2:has-text("Match the columns"))', { block: 'start' });
  },
  'import-check': async s => {
    await s.go('import');
    await s.page.selectOption('#im_target', 'tanks');
    await s.page.setInputFiles('#im_file', s.fixtures + '/vessels.csv');
    await s.page.waitForSelector('[data-act="importRun"]');
    await s.hl('section:has(h2:has-text("Check and import"))', { block: 'start' });
  },
  'users-list': async s => { await s.go('users'); await s.hl('[data-act="addUser"]'); },
  'roles-table': async s => { await s.go('users', null, 'roles'); await s.hl('[data-act="addRole"]'); await s.run(() => scrollTo(0, 0)); },
  'labels-page': async s => { await s.go('labels'); },

  // press pad and cellar
  'receive-open': async s => { await s.go('intake'); await s.hl('[data-act="receive"]'); await s.run(() => scrollTo(0, 0)); },
  'receive-form': async s => {
    await s.go('intake'); await s.act('receive');
    await s.fill('#f_gross', 26840); await s.fill('#f_tare', 15240); await s.fill('#f_brix', 13.2);
    await s.hl('#f_gross');
  },
  'wt-page': async s => { await s.go('wt', 'wt5'); },
  'find-bin': async s => {
    await s.go('intake'); await s.fill('#binSearch', 'B-04185'); await s.page.click('[data-form="binSearch"] button');
    await s.wait(300); await s.hl('section:has(h2:has-text("Find a bin"))', { block: 'start' });
  },
  'run-loading': async s => {
    await s.go('runs'); await s.act('newRun'); await s.page.selectOption('#f_machineId', 'm2'); await submit(s);
    await s.page.waitForSelector('[data-act="pickBins"]'); await s.hl('[data-act="scan"].btn, [data-act="pickBins"]');
  },
  'run-pressing': async s => { await s.go('run', 'pr4'); await s.hl('[data-act="logFraction"]'); await s.run(() => scrollTo(0, 0)); },
  readings: async s => {
    await s.go('cellar', null, 'round');
    await s.fill('#rd_0_b', 3.2); await s.fill('#rd_0_t', 59); await s.fill('#rd_1_b', 4.4);
    await s.hl('#rd_1_t');
  },
  'work-list': async s => { await s.go('work'); },
  'wo-checklist': async s => {
    await s.go('work');
    const id = await s.run(() => db.workOrders.find(w => w.status === 'open' && (w.checklist || []).length).id);
    for (const i of [0, 1, 2]) await s.page.click(`[data-ck="${id}|${i}"]`);
    await s.hl(`.cklist:has([data-ck="${id}|0"])`);
  },
  'vessel-page': async s => { await s.go('vessel', 'T-08'); await s.hl('[data-act="transfer"]'); await s.run(() => scrollTo(0, 0)); },
  barrels: async s => { await s.go('cellar', null, 'barrels'); await s.hl('[data-act="barrelDown"]'); await s.run(() => scrollTo(0, 0)); },
  blend: async s => {
    await s.act('newBlend', { id: 'T-03' });
    await s.run(() => { draft.lines[1] = { vesselId: 'T-11', gal: 120 }; draft.code = '26GV-RASP-BL'; render(); });
    await s.hl('#blendOut', { block: 'start' });
  },
  'stock-check': async s => {
    await s.go('stock');
    await s.run(() => {
      stockDraft = { f: {}, src: {}, read: {}, raw: '', uncertain: [], photo: null };
      stockRead({ gtin: '00812345000159', lot: 'RB26-0914', netWeight: 44, weightUnit: 'lb', bestBy: '2027-09-14' }, 'barcode');
      stockRead({ product: 'Red raspberry purée, seedless', supplier: 'Cascade Fruit Co.', category: 'purée', containerType: 'pail', containerCount: 1, brix: 9.8, productionDate: '2026-09-14', uncertain: ['brix'] }, 'photo');
      stockReview();
    });
    await s.hl('#f_lot');
  },

  // packaging
  'pack-running': async s => {
    await s.go('packaging'); await s.act('startPack'); await s.page.selectOption('#f_v', 'T-03'); await s.fill('#f_planned', 120); await submit(s);
    await s.page.waitForSelector('[data-act="packDown"]');
    await s.page.clock.fastForward('42:00');
    await s.act('packCount', { id: await s.run(() => db.packRuns[0].id) }); await submit(s);  // the count comes from the line's PLC
    await s.hl('[data-act="packDown"]');
  },

  // connected equipment
  'plc-page': async s => { await s.go('plc'); await s.hl('section.agent .card', { block: 'center' }); },
  'plc-pair': async s => {
    await s.go('plc'); await s.act('plcPair');
    await s.fill('#f_n', 'Packaging box'); await s.page.click('#sheetForm button[type=submit]');
    await s.page.waitForSelector('.pair-code'); await s.hl('.pair-code');
  },
  'plc-alerts': async s => { await s.go('plc'); await s.hl('section:has(h2:has-text("Email alerts"))', { block: 'start' }); await s.run(() => scrollBy(0, -120)); },
  'vessel-live': async s => { await s.go('vessel', 'T-12'); await s.wait(400); await s.hl('.panel:has(h3:has-text("Live readings"))', { block: 'start' }); },

  // maintenance and office
  equipment: async s => { await s.go('equipment'); },
  'so-page': async s => { await s.go('so', 'so3'); await s.hl('[data-act="shipSO"]'); await s.run(() => scrollTo(0, 0)); },
  ttb: async s => { await s.go('ttb'); },
};
