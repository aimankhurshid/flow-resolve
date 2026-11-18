// Which cut to post (retention plan step 12, Aiman 2026-11-18): each made version shows its predicted watch %, the
// best of a clip's versions gets "post this". The engine decides (watch, best); the panel only shows it.
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1180, height: 1300 } });
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.addInitScript(() => { window.flow = { run: async c => c === 'status' ? { type: 'status', resolve: true, project: 'P', timeline: 'T', key: 'k', cached: true, env: true } : { type: 'error', msg: 'x' },
    readJSON: async () => null, writeJSON: async () => true, mkdir: async () => true, exists: async () => true, pick: async () => [],
    pathOf: f => f.name, prefs: async o => o || {}, tools: async () => '/x', onEvent: () => {} } });
  await p.goto('file://' + path.resolve(__dirname, '../plugin/index.html')); await p.waitForTimeout(500);
  await p.evaluate(() => { fd.made = [
    { id: 'C01', variant: 'spoken', timeline: 'GW-02 Spoken', dur: 59, status: 'review', watch: 19.7, best: false },
    { id: 'C01', variant: 'reorder', timeline: 'GW-02 Reordered', dur: 33, status: 'review', watch: 36.0, best: true },
    { id: 'C02', variant: 'spoken', timeline: 'GW-03 Spoken', dur: 25, status: 'review' }]; fdRev() });
  const rows = await p.$$eval('#fdRev .rev', r => r.map(x => x.textContent));
  const fails = [];
  const ok = (n, c) => { if (!c) fails.push(n + ' ' + JSON.stringify(rows)) };
  ok('spoken shows watch', rows[0].includes('watch ~20%') && !rows[0].includes('post this'));
  ok('reordered marked post this', rows[1].includes('watch ~36%') && rows[1].includes('post this'));
  ok('no estimate -> nothing shown', !rows[2].includes('watch') && !rows[2].includes('post this'));
  ok('no page errors', !errs.length);
  await b.close();
  console.log(fails.length ? 'FAIL\n' + fails.join('\n') + errs.join('|') : 'variant pick ok'); process.exit(fails.length ? 1 : 0);
})();
