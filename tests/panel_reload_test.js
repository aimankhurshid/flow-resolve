// main.js reloads the panel by itself when install.sh copies new panel files (a stale panel once made a working
// feature look broken), and asks for a reopen when main.js itself changed. Fake 'electron', temp folder as the plugin dir.
const Module = require('module'), fs = require('fs'), os = require('os'), path = require('path');
const sent = [];
let start = null, reloads = 0, onLoad = null;
function FakeWin() {
  this.loadFile = () => {}; this.on = () => {};
  this.webContents = { send: (_c, ev) => sent.push(ev), once: (_e, fn) => { onLoad = fn; },
    reloadIgnoringCache: () => { reloads++; if (onLoad) onLoad(); } };
}
const fakeElectron = {
  app: { whenReady: () => ({ then: (fn) => { start = fn; } }), on: () => {}, focus: () => {}, quit: () => {} },
  BrowserWindow: FakeWin, dialog: {}, Notification: function () { this.show = () => {}; },
  screen: { getPrimaryDisplay: () => ({ workAreaSize: { width: 1400, height: 900 } }) },
  ipcMain: { handle: () => {} }
};
const origLoad = Module._load;
Module._load = function (req, ...rest) { return req === 'electron' ? fakeElectron : origLoad.call(this, req, ...rest); };
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'flowreload-'));
process.env.FLOW_WATCH_DIR = dir;
process.env.FLOW_RELOAD_SAY_MS = '100';
require('../plugin/main.js');
start();  // createWindow
const ok = (c, m) => { if (!c) { console.log('FAIL: ' + m); process.exit(1); } };
const wait = (ms) => new Promise(r => setTimeout(r, ms));
(async () => {
  await wait(200);
  fs.writeFileSync(path.join(dir, 'index.html'), 'a'); fs.writeFileSync(path.join(dir, 'preload.js'), 'b');
  await wait(2500);
  ok(reloads === 1, 'two panel files copied must give exactly one reload, got ' + reloads);
  ok(sent.some(e => /reloaded the new version/.test(e.msg)), 'panel must say it reloaded');
  // a batch that includes main.js: ask for a reopen, no reload (a reload would wipe the message and can't load main.js)
  fs.writeFileSync(path.join(dir, 'index.html'), 'a2'); fs.writeFileSync(path.join(dir, 'main.js'), 'c');
  await wait(2500);
  ok(sent.some(e => /close and reopen/.test(e.msg)), 'a main.js change must ask for a reopen');
  ok(reloads === 1, 'a batch with main.js must not reload, got ' + reloads);
  fs.writeFileSync(path.join(dir, 'notes.txt'), 'd');
  await wait(2000);
  ok(reloads === 1, 'other files must not reload the panel');
  console.log('panel auto-reload ok');
  process.exit(0);
})();
