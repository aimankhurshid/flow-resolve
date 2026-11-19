// Clean clip open, captions on a build (Aiman 2026-11-19: "everytime I have to find the captioned timeline, and I'm
// unsure which one to press in the pool"): the panel names the build and one click opens it.
const { chromium } = require('playwright');
const path = require('path');
const R = path.resolve(__dirname, '..');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1180, height: 900 } });
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.addInitScript(() => {
    window.__open = 'GW-02 Spoken 56s ORDB v1'; window.__calls = [];
    window.flow = { run: async (c, a) => {
      window.__calls.push(c);
      if (c === 'status') return window.__open.endsWith(' v1 v1')
        ? { type: 'status', resolve: true, project: 'P', timeline: window.__open, key: 'k1', cached: true, env: true, open_kind: 'build', open_key: 'k1', base: 'GW-02 Spoken 56s ORDB v1' }
        : { type: 'status', resolve: true, project: 'P', timeline: window.__open, key: 'k1', cached: true, env: true, open_kind: 'clip', open_key: 'k1', open_build: 'GW-02 Spoken 56s ORDB v1 v1' };
      if (c === 'clip_open') { window.__open = a.timeline; return { type: 'clip_opened', timeline: a.timeline } }
      return { type: 'error', msg: 'x' } },
      readJSON: async () => null, writeJSON: async () => true, mkdir: async () => true, exists: async () => true, pick: async () => [],
      pathOf: f => f.name, prefs: async o => o || {}, tools: async () => '/x', onEvent: () => {} };
  });
  await p.goto('file://' + R + '/plugin/index.html'); await p.waitForTimeout(700);
  const fails = [], ok = (n, c, i) => { if (!c) fails.push(n + ' ' + JSON.stringify(i || '')) };
  ok('banner shown on the clean clip', await p.isVisible('#capOn'));
  const txt = await p.textContent('#capOnTxt');
  ok('banner names the build', txt.includes('GW-02 Spoken 56s ORDB v1 v1') && txt.includes('clean clip'), txt);
  await p.click('#capOnGo'); await p.waitForTimeout(500);
  ok('clip_open called', (await p.evaluate(() => window.__calls)).includes('clip_open'));
  ok('banner gone on the build', !(await p.isVisible('#capOn')));
  // live 2026-11-19: right after the open Resolve is 'settling', status answers busy and the bar stayed ~15 s
  await p.evaluate(() => { window.__open = 'GW-02 Spoken 56s ORDB v1'; const r = window.flow.run;
    window.flow.run = async (c, a) => (c === 'status' && window.__busy) ? { type: 'busy', cmd: 'status', holder: 'Resolve settling: it is saving or backing up (10 s)' } : r(c, a) });
  await p.evaluate(() => document.getElementById('refreshBtn') ? document.getElementById('refreshBtn').click() : 0);
  await p.evaluate(() => { window.__busy = false }); await p.click('button:has-text("Refresh")'); await p.waitForTimeout(400);
  ok('banner back on the clean clip', await p.isVisible('#capOn'));
  await p.evaluate(() => { window.__busy = true }); await p.click('#capOnGo'); await p.waitForTimeout(500);
  ok('banner hidden at once even while status is busy', !(await p.isVisible('#capOn')));
  await p.evaluate(() => { window.__busy = false });
  // Find clips > Open Captions lands on the captioned timeline too
  await p.evaluate(() => { window.__open = 'GW-02 Spoken 56s ORDB v1'; window.__calls = []; window.__args = [];
    const r = window.flow.run; window.flow.run = async (c, a) => { window.__args.push([c, a]); return r(c, a) } });
  await p.evaluate(() => document.getElementById('fdCapGo').click()); await p.waitForTimeout(500);
  const args = await p.evaluate(() => window.__args);
  ok('Open Captions opens the build', args.some(([c, a]) => c === 'clip_open' && a.timeline === 'GW-02 Spoken 56s ORDB v1 v1'), args);
  ok('on the build after Open Captions', !(await p.isVisible('#capOn')));
  ok('no page errors', !errs.length, errs);
  await b.close();
  console.log(fails.length ? 'FAIL\n' + fails.join('\n') : 'cap on banner ok'); process.exit(fails.length ? 1 : 0);
})();
