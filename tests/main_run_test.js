// main.js: a job must always come back with an answer (missing SSD, missing Python, engine crash, no trailing newline).
// Runs main.js with a fake 'electron', no Resolve or Electron needed.
const Module = require('module'), fs = require('fs'), os = require('os'), path = require('path');
const handlers = {}, sent = [];
const fakeElectron = {
  app: { whenReady: () => ({ then: () => {} }), on: () => {}, focus: () => {}, quit: () => {} },
  BrowserWindow: function () {}, dialog: {}, screen: {}, Notification: function () { this.show = () => {}; },
  ipcMain: { handle: (name, fn) => { handlers[name] = fn; } }
};
const origLoad = Module._load;
Module._load = function (req, ...rest) { return req === 'electron' ? fakeElectron : origLoad.call(this, req, ...rest); };
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'flowmain-'));
const run = (cmd, arg) => Promise.race([handlers['flow:run']({}, cmd, arg), new Promise(r => setTimeout(() => r('HUNG'), 4000))]);
const load = (env) => { Object.assign(process.env, env); delete require.cache[require.resolve('../plugin/main.js')]; require('../plugin/main.js'); };
const ok = (c, m) => { if (!c) { console.log('FAIL: ' + m); process.exit(1); } };

(async () => {
  // 1. SSD not connected
  load({ FLOW_TOOLS: path.join(tmp, 'nope'), FLOW_ENV: path.join(tmp, 'env'), FLOW_PY: '/no/such/python' });
  let r = await run('status', {});
  ok(r && r.type === 'error' && /SSD/.test(r.msg), 'missing SSD must give a clear error, got ' + JSON.stringify(r));

  // 2. engine there, Python missing: used to hang forever and block every later job
  const tools = path.join(tmp, 'tools'); fs.mkdirSync(path.join(tools, 'app'), { recursive: true });
  fs.writeFileSync(path.join(tools, 'app', 'flow_engine.py'), 'import sys,json\ncmd=sys.argv[1]\nif cmd=="boom": raise SystemExit(3)\nif cmd=="tb": raise ValueError("kaput")\nif cmd=="segv":\n import os,signal; os.kill(os.getpid(),signal.SIGTERM)\nif cmd=="froze" or (cmd=="status" and "hang" in open(sys.argv[2]).read()):\n import time,signal; signal.signal(signal.SIGTERM,signal.SIG_IGN)\n if cmd=="froze": print(json.dumps({"type":"busy","froze":True,"cmd":"status","msg":"Resolve did not answer"}),flush=True)\n time.sleep(60)\nsys.stdout.write(json.dumps({"type":"log","msg":"caf\\u00e9 \\u2026"})+"\\n"+json.dumps({"type":"done","cmd":cmd}))\n');
  load({ FLOW_TOOLS: tools, FLOW_PY: '/no/such/python' });
  r = await run('status', {});
  ok(r !== 'HUNG', 'missing Python left the job hanging');
  ok(r && r.type === 'error' && /Python/.test(r.msg), 'missing Python must give a clear error, got ' + JSON.stringify(r));
  r = await run('status', {});
  ok(r && r.type === 'error' && !r.error, 'a failed start must not leave "A job is already running"');

  // 3. real run: last line has no newline, still parsed
  const py = require('child_process').execSync('command -v python3').toString().trim();
  load({ FLOW_TOOLS: tools, FLOW_PY: py });
  r = await run('hello', { a: 1 });
  ok(r && r.type === 'done' && r.cmd === 'hello', 'last event without a newline was lost: ' + JSON.stringify(r));
  ok(JSON.parse(fs.readFileSync(path.join(tools, 'app', 'last_hello.json'))).a === 1, 'args file');

  // 4. engine exits non-zero / with a traceback: an error result, and the next job can start
  r = await run('boom', {});
  ok(r && r.type === 'error', 'non-zero exit must be an error');
  r = await run('tb', {});
  ok(r && r.type === 'error' && /kaput/.test(r.msg), 'traceback text must reach the panel: ' + JSON.stringify(r));
  r = await run('hello', {});
  ok(r && r.type === 'done', 'next job after a failure');
  // 4b. engine killed by a signal (segfault inside Resolve's library): clear error + a line in bugs.jsonl
  r = await run('segv', {});
  ok(r && r.type === 'error' && /crashed \(SIGTERM\)/.test(r.msg) && r.crash === 'SIGTERM', 'segfault must be named: ' + JSON.stringify(r));
  ok(/engine_signal/.test(fs.readFileSync(path.join(tools, 'bugs.jsonl'), 'utf8')), 'segfault logged in bugs.jsonl');
  r = await run('hello', {});
  ok(r && r.type === 'done', 'next job after a crash');

  // 4c. Aiman 2026-11-18 05:17: a status check hung in Resolve's connect; the freeze catcher said so but the engine never
  // closed, so the panel sat on "Checking…" and every job after it was refused. A froze event or a status past its
  // deadline now ends the job (SIGKILL) and the next one can start.
  load({ FLOW_TOOLS: tools, FLOW_PY: py, FLOW_FROZE_GRACE_MS: '300', FLOW_STATUS_LIMIT_MS: '800' });
  r = await run('froze', {});
  ok(r !== 'HUNG' && r && r.froze, 'a froze event must end the job even if the engine never exits: ' + JSON.stringify(r));
  r = await run('status', { hang: 1 });
  ok(r !== 'HUNG' && r && r.type === 'busy', 'a status check past its deadline must end: ' + JSON.stringify(r));
  r = await run('hello', {});
  ok(r && r.type === 'done', 'next job after a hung one');

  // 5. settings writes can't throw into the panel
  ok(await handlers['flow:writeJSON']({}, 'campaigns/x.json', { a: 1 }) === true, 'writeJSON');
  ok((await handlers['flow:prefs']({}, { p: 2 })).p === 2 && (await handlers['flow:prefs']({})).p === 2, 'prefs round trip');
  console.log('main.js run handler ok');
  process.exit(0);
})();
