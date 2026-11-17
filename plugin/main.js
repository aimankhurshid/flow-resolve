// FLOW panel: UI in index.html, heavy work in the Python engine (flow_engine.py).
// effect_suggest is a normal one-line JSON result; forward it unchanged like hook_suggest.
const { app, BrowserWindow, ipcMain, dialog, screen, Notification } = require('electron');
const path = require('path');
const fs = require('fs');
const { spawn } = require('child_process');

const ENVDIR = process.env.FLOW_ENV || '/Volumes/FlowEnv';
const TOOLS = process.env.FLOW_TOOLS || '/Volumes/AimanTB/Resolve_Work/FlowTools';
const PY = process.env.FLOW_PY || (ENVDIR + '/venv/bin/python');
const ENGINE = TOOLS + '/app/flow_engine.py';
const PREFS = TOOLS + '/app/prefs.json';

let win = null;
let running = null;

function createWindow() {
  // fit the screen: a window taller than the display hides the Export card and the log
  const wa = screen.getPrimaryDisplay().workAreaSize;
  win = new BrowserWindow({
    width: Math.min(1180, wa.width - 40), height: Math.min(820, wa.height - 40), minWidth: 900, minHeight: 560,
    backgroundColor: '#151515', title: 'FLOW',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, webSecurity: false, backgroundThrottling: false }
  });
  win.loadFile('index.html');
  win.on('closed', () => { win = null; });
}

function ensureEnv() {
  if (fs.existsSync(PY)) return;
  const cp = require('child_process');
  const img = TOOLS + '/FlowEnv.sparseimage';
  try { cp.execFileSync('hdiutil', ['attach', img, '-nobrowse'], { stdio: 'ignore' }); } catch (e) {}
  if (fs.existsSync(PY)) return;
  // image attached but its volume did not mount: detach it and attach again
  try {
    const info = cp.execFileSync('hdiutil', ['info']).toString();
    const blocks = info.split('================================================');
    for (const b of blocks) {
      if (b.includes('FlowEnv.sparseimage')) {
        const m = b.match(/\/dev\/disk\d+(?=\s)/);
        if (m) { try { cp.execFileSync('hdiutil', ['detach', m[0], '-force']); } catch (e) {} }
      }
    }
    cp.execFileSync('hdiutil', ['attach', img, '-nobrowse'], { stdio: 'ignore' });
  } catch (e) {}
}

// A job must always end with an answer for the panel. A missing SSD or Python used to leave the panel stuck forever.
function problem(msg) {
  const ev = { type: 'error', msg };
  if (win) win.webContents.send('flow:event', ev);
  return ev;
}

ipcMain.handle('flow:run', async (_e, cmd, arg) => {
  if (running) return { error: 'A job is already running.' };
  if (!fs.existsSync(TOOLS)) return problem('The FLOW folder is not there (' + TOOLS + '). Connect the SSD, then try again.');
  if (!fs.existsSync(ENGINE)) return problem('The FLOW engine is missing (' + ENGINE + '). Run scripts/install.sh.');
  ensureEnv();
  if (!fs.existsSync(PY)) return problem('FLOW\'s Python was not found (' + PY + '). The FlowEnv disk image did not mount: open ' + TOOLS + '/FlowEnv.sparseimage in Finder, then try again.');
  const argFile = path.join(TOOLS, 'app', 'last_' + cmd + '.json');
  try { fs.writeFileSync(argFile, JSON.stringify(arg || {})); }
  catch (e) { return problem('Could not write to the SSD (' + e.message + ').'); }
  return new Promise((resolve) => {
    let p, done = false;
    let hardT = null;
    const finish = (ev) => { if (done) return; done = true; clearTimeout(hardT); running = null; resolve(ev); if (reloadWanted) reloadSoon(); };
    // Aiman 2026-11-18 05:17: a status check hung in Resolve's connect; the freeze catcher reported it but the engine
    // never closed, so the panel sat on "Checking…" and every later job was refused. After a froze event, or a status
    // check past its deadline, kill the engine and answer anyway.
    const giveUp = (ev) => { try { p.kill('SIGKILL'); } catch (e) {} finish(ev); };
    try { p = spawn(PY, [ENGINE, cmd, argFile]); }
    catch (e) { finish(problem('Could not start the engine: ' + e.message)); return; }
    running = p;
    const began = Date.now();
    if (cmd === 'status') hardT = setTimeout(() => giveUp({ type: 'busy', cmd, froze: true, holder: 'Resolve settling: it didn\'t answer the background check',
      msg: 'Resolve didn\'t answer FLOW\'s background check. FLOW tries again shortly.' }), Number(process.env.FLOW_STATUS_LIMIT_MS || 60000));
    let buf = '', last = null, err = '';
    const take = (line) => {
      if (!line.trim()) return;
      try { const ev = JSON.parse(line); last = ev; if (win) win.webContents.send('flow:event', ev);
        if (ev.froze) { clearTimeout(hardT); hardT = setTimeout(() => giveUp(ev), Number(process.env.FLOW_FROZE_GRACE_MS || 5000)); } }
      catch (x) { if (win) win.webContents.send('flow:event', { type: 'log', msg: line }); }
    };
    p.stdout.setEncoding('utf8');   // a multi-byte character split across two chunks must not turn into junk
    p.stderr.setEncoding('utf8');
    p.stdout.on('data', (d) => {
      buf += d;
      let i;
      while ((i = buf.indexOf('\n')) >= 0) { const line = buf.slice(0, i); buf = buf.slice(i + 1); take(line); }
    });
    p.stderr.on('data', (d) => { err += d; if (err.length > 20000) err = err.slice(-8000); });
    p.on('error', (e) => { finish(problem('Could not start the engine: ' + e.message)); });
    p.on('close', (code, sig) => {
      if (done) return;
      if (buf.trim()) take(buf);
      if (sig && (!last || last.type !== 'error')) {
        // killed with no answer (a segfault inside Resolve's scripting library): faulthandler left the Python stack
        const fault = path.join(TOOLS, 'freezes', 'fault_' + p.pid + '.log');
        let stack = '';
        try { stack = fs.readFileSync(fault, 'utf8').slice(-600); } catch (e) {}
        last = problem('The engine crashed (' + sig + ') during ' + cmd + '. Resolve may have crashed too: check it, then try again.' + (stack ? ' (Details saved: ' + fault + ')' : ''));
        last.crash = sig;
        try { fs.appendFileSync(path.join(TOOLS, 'bugs.jsonl'), JSON.stringify({ at: new Date().toISOString(), cmd, kind: 'engine_signal', msg: sig, stack }) + '\n'); } catch (e) {}
      }
      if (code !== 0 && (!last || last.type !== 'error')) last = problem(err.slice(-800) || ('The engine stopped (exit ' + code + ').'));
      if (!last) last = problem('The engine gave no answer.');
      // a long job ends: Resolve has taken focus meanwhile, so bring the panel back and say so
      if (win && cmd !== 'status' && Date.now() - began > 8000) {
        try { win.show(); win.moveTop(); app.focus({ steal: true }); } catch (e) {}
        try {
          const bad = last && last.type === 'error';
          new Notification({ title: 'FLOW', body: bad ? ('Failed: ' + String(last.msg || '').slice(0, 120)) : ('Done: ' + (last && last.timeline ? last.timeline : cmd)) }).show();
        } catch (e) {}
      }
      finish(last);
    });
  });
});

ipcMain.handle('flow:readJSON', async (_e, rel) => {
  try { return JSON.parse(fs.readFileSync(path.join(TOOLS, rel), 'utf8')); } catch (e) { return null; }
});
ipcMain.handle('flow:prefs', async (_e, obj) => {
  if (obj) {
    try { fs.writeFileSync(PREFS + '.tmp', JSON.stringify(obj, null, 1)); fs.renameSync(PREFS + '.tmp', PREFS); } catch (e) {}   // a crash mid-write can't wipe the settings
    return obj;
  }
  try { return JSON.parse(fs.readFileSync(PREFS, 'utf8')); } catch (e) { return {}; }
});
ipcMain.handle('flow:tools', async () => TOOLS);
ipcMain.handle('flow:writeJSON', async (_e, rel, obj) => {
  try {
    const f = path.join(TOOLS, rel);
    fs.mkdirSync(path.dirname(f), { recursive: true });
    fs.writeFileSync(f + '.tmp', JSON.stringify(obj, null, 1));
    fs.renameSync(f + '.tmp', f);
    return true;
  } catch (e) { problem('Could not save ' + rel + ' (' + e.message + '). Is the SSD connected?'); return false; }
});
ipcMain.handle('flow:mkdir', async (_e, rel) => { try { fs.mkdirSync(path.join(TOOLS, rel), { recursive: true }); return true; } catch (e) { return false; } });
ipcMain.handle('flow:exists', async (_e, abs) => { try { return fs.existsSync(abs); } catch (e) { return false; } });
ipcMain.handle('flow:pick', async (_e, kind) => {
  const filters = kind === 'image' ? [{ name: 'Watermark', extensions: ['png', 'mov', 'mp4', 'jpg', 'jpeg', 'webp', 'psd', 'tif', 'tiff'] }]
                                   : [{ name: 'Video', extensions: ['mp4', 'mov', 'mkv', 'm4v', 'webm', 'avi'] }];
  const r = await dialog.showOpenDialog(win, { properties: ['openFile', 'multiSelections'], filters });
  return r.canceled ? [] : r.filePaths;
});

// install.sh copies new panel files over these. Reload by itself so an open panel never keeps running old code
// (a stale panel made live-follow look broken in a live test). Never mid-job: wait for the job to end.
let reloadT = null, reloadWanted = false, mainChanged = false;
function tellPanel(msg) { if (win) win.webContents.send('flow:event', { type: 'log', msg }); }
function reloadSoon() {
  clearTimeout(reloadT);
  reloadT = setTimeout(() => {
    if (!win) return;
    // main.js itself changed: a reload can't load it (only a reopen does) and would wipe this message, so just ask
    if (mainChanged) { mainChanged = false; reloadWanted = false; tellPanel('FLOW was updated: close and reopen the FLOW panel to finish (Workspace > Workflow Integrations > FLOW).'); return; }
    if (running) { reloadWanted = true; return; }
    reloadWanted = false;
    // said a moment after load: the panel's own startup lines (e.g. 'Transcript ready.') would cover it otherwise
    win.webContents.once('did-finish-load', () => setTimeout(() => tellPanel('FLOW updated: the panel reloaded the new version.'), Number(process.env.FLOW_RELOAD_SAY_MS || 4000)));
    win.webContents.reloadIgnoringCache();
  }, 1500);
}
try {
  fs.watch(process.env.FLOW_WATCH_DIR || __dirname, (_ev, f) => {
    if (!f) return;
    if (f === 'main.js') { mainChanged = true; reloadSoon(); }
    else if (/\.(html|js|css)$/.test(f)) reloadSoon();
  }).unref();  // never keeps the process alive on its own
} catch (e) {}

app.whenReady().then(createWindow);
app.on('window-all-closed', () => { app.quit(); });
