// Story card shows the whole-clip hold (plan step 3, Aiman 2026-11-18): 4 bars (First 3 s, Holds 10 s, Ending, Watch %),
// the predicted curve with red slow spots, opening problems, the best line and a start-at hint. Uses the real engine
// output for the GW-02 fixture.
const { chromium } = require('playwright');
const { execSync } = require('child_process');
const path = require('path');
const R = path.resolve(__dirname, '..');
const story = JSON.parse(execSync(`python3 -c "
import sys,json;sys.path.insert(0,'${R}/engine');import flow_story as S
d=json.load(open('${R}/tests/fixtures/gw02_words.json'));d['cuts']=[]
o=S.run(d,{'key':'k1','type':'auto','scope':'whole','weights':{}});o['type']='story';o['key']='k1';print(json.dumps(o))"`).toString());
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1180, height: 1300 } });
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.addInitScript(st => {
    window.flow = { run: async (c, a) => {
      if (c === 'status') return { type: 'status', resolve: true, project: 'P', timeline: 'GW-02', key: 'k1', cached: true, env: true };
      if (c === 'analyze') return { type: 'analyzed', key: 'k1', timeline: 'GW-02', cached: true, fps: st.fps, start: st.start, end: st.start + 1500, cuts: [], words: [['a', st.start, st.start + 10]], proxy: null };
      if (c === 'story') return st;
      return { type: 'error', msg: 'x' } },
      readJSON: async () => null, writeJSON: async () => true, mkdir: async () => true, exists: async () => true, pick: async () => [],
      pathOf: f => f.name, prefs: async o => o || {}, tools: async () => '/x', onEvent: () => {} };
  }, story);
  await p.goto('file://' + R + '/plugin/index.html'); await p.waitForTimeout(600); await p.click('#tabClip'); await p.waitForTimeout(100);
  await p.click('#storyRun'); await p.waitForTimeout(700);
  const fails = [];
  const ok = (n, c, i) => { if (!c) fails.push(n + ' ' + JSON.stringify(i || '')) };
  const labels = await p.$$eval('#sHold .pb span:first-child', s => s.map(x => x.textContent));
  ok('4 hold bars', JSON.stringify(labels) === JSON.stringify(['First 3 s', 'Holds 10 s', 'Ending', 'Watch %']), labels);
  ok('low bars marked red', (await p.$$eval('#sHold .pb.low', s => s.length)) >= 2);
  ok('curve drawn', await p.$eval('#sHold svg polyline', e => e.getAttribute('points').split(' ').length > 50));
  ok('slow spots red', (await p.$$eval('#sHold svg rect', s => s.length)) === story.win.hold.weak.length && story.win.hold.weak.length >= 2);
  const txt = await p.textContent('#sHold');
  ok('opening problem shown', txt.includes('Opening: no strong word in the first second'), txt);
  ok('best line shown late', txt.includes('Best line at 86%') && txt.includes('use Reordered'), txt);
  ok('start-at shown', txt.includes('Start at 17.3 s'), txt);
  ok('old bars in details', await p.$eval('#sDet #sBars', e => e.children.length >= 6));
  ok('summary has watch %', (await p.textContent('#sSum')).includes('watch ~'));
  // plan step 4: one chip per slow-spot fix + interrupt chips; a click jumps the preview
  const fx = story.win.hold.fixes;
  ok('fix chips', (await p.$$eval('#sHold .hx.cut, #sHold .hx.emph, #sHold .hx.zoom', s => s.length)) === fx.fixes.length && fx.fixes.length >= 2);
  ok('cut chip shown', txt.includes('✂ cut 39.1'), txt);
  ok('interrupt chips', (await p.$$eval('#sHold .hx.int', s => s.length)) === fx.interrupts.length && fx.interrupts.length >= 10);
  ok('pace shown', txt.includes('changes per 10 s, winners ~3'), txt);
  ok('fix chip clickable', await p.$eval('#sHold .hx.cut', e => typeof e.onclick === 'function'));
  ok('no page errors', !errs.length, errs);
  await b.close();
  console.log(fails.length ? 'FAIL\n' + fails.join('\n') : 'hold panel ok'); process.exit(fails.length ? 1 : 0);
})();
