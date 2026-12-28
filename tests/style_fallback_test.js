// No previews/ index (Aiman 2026-11-20: "Pick a style (0)", role tiles black): the picker lists the packs' styles from
// style_catalog.json and hooks from hooks_catalog.json as plain name tiles, with no "Preview failed to load" spam.
const { chromium } = require('playwright');
const path = require('path');
const R = path.resolve(__dirname, '..');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1180, height: 900 } });
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.addInitScript(() => {
    const J = { 'style_catalog.json': { 'Caption Creator Pack': ['Border Fade', 'Glow Slide Down'], 'Animated Text Pack 2.0': ['Inverted Pop Slide', 'Border Fade'] },
      'hooks_catalog.json': [{ id: 1, family: 'Shine', start: 0, end: 42, layers: [[0, 42, 3, 'Minimal Word Slide Up', "Let's be", 0.2], [6, 42, 4, 'Shine Letter Slide Right', 'Honest', 0.2]] }] };
    window.flow = { run: async () => ({ type: 'error', msg: 'x' }),
      readJSON: async r => J[r] || null, writeJSON: async () => true, mkdir: async () => true, exists: async () => true, pick: async () => [],
      pathOf: f => f.name, prefs: async o => o || { look: 'pack', rulebook: { Hook: 'Glow Slide Down', Normal: 'Border Fade', Punch: 'Inverted Pop Slide', Question: 'Border Fade' } },
      tools: async () => '/x', onEvent: () => {} };
  });
  await p.goto('file://' + R + '/plugin/index.html'); await p.waitForTimeout(700);
  const fails = [], ok = (n, c, i) => { if (!c) fails.push(n + ' ' + JSON.stringify(i || '')) };
  const roles = await p.evaluate(() => { renderRoles(); return [...document.querySelectorAll('#roles .thumb')].map(t => [t.textContent, !!t.querySelector('video')]) });
  ok('role tiles show names, no video', roles.length === 4 && roles[0][0] === 'Glow Slide Down' && roles.every(r => !r[1]), roles);
  await p.evaluate(() => openPicker('styles', () => {}));
  ok('style count', (await p.textContent('#mTitle')) === 'Pick a style (3)', await p.textContent('#mTitle'));
  const tiles = await p.evaluate(() => [...document.querySelectorAll('#mg .tile')].map(t => [t.querySelector('.ptxt') && t.querySelector('.ptxt').textContent, !!t.querySelector('video')]));
  ok('style tiles are names', tiles.length === 3 && tiles.every(t => t[0] && !t[1]), tiles);
  await p.fill('#mq', 'glow'); await p.waitForTimeout(100);
  ok('search filters', (await p.$$('#mg .tile')).length === 1);
  await p.evaluate(() => openPicker('hooks', () => {}));
  ok('hook count', (await p.textContent('#mTitle')) === 'Pick a hook (1)', await p.textContent('#mTitle'));
  ok('hook tile text', (await p.textContent('#mg .tile .ptxt')) === "Let's be Honest");
  ok('no preview errors logged', !(await p.evaluate(() => document.body.innerText.includes('Preview failed'))));
  ok('no page errors', !errs.length, errs);
  await b.close();
  console.log(fails.length ? 'FAIL\n' + fails.join('\n') : 'style fallback ok'); process.exit(fails.length ? 1 : 0);
})();
