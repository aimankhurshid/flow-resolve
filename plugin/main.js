// FLOW panel: UI in index.html, heavy work in the Python engine (flow_engine.py).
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
  try { cp.execFileSync('hdiutil', ['attach', img, '-nobrowse']); } catch (e) {}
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
    cp.execFileSync('hdiutil', ['attach', img, '-nobrowse']);
  } catch (e) {}
}

ipcMain.handle('flow:run', async (_e, cmd, arg) => {
  ensureEnv();
  if (running) return { error: 'A job is already running.' };
  return new Promise((resolve) => {
    const argFile = path.join(TOOLS, 'app', 'last_' + cmd + '.json');
    fs.writeFileSync(argFile, JSON.stringify(arg || {}));
    const p = spawn(PY, [ENGINE, cmd, argFile]);
    running = p;
    const began = Date.now();
    let buf = '', last = null, err = '';
    p.stdout.on('data', (d) => {
      buf += d.toString();
      let i;
      while ((i = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, i); buf = buf.slice(i + 1);
        if (!line.trim()) continue;
        try { const ev = JSON.parse(line); last = ev; if (win) win.webContents.send('flow:event', ev); }
        catch (x) { if (win) win.webContents.send('flow:event', { type: 'log', msg: line }); }
      }
    });
    p.stderr.on('data', (d) => { err += d.toString(); });
    p.on('close', (code) => {
      running = null;
      if (code !== 0 && (!last || last.type !== 'error')) last = { type: 'error', msg: err.slice(-800) || ('exit ' + code) };
      // a long job ends: Resolve has taken focus meanwhile, so bring the panel back and say so
      if (win && cmd !== 'status' && Date.now() - began > 8000) {
        try { win.show(); win.moveTop(); app.focus({ steal: true }); } catch (e) {}
        try {
          const bad = last && last.type === 'error';
          new Notification({ title: 'FLOW', body: bad ? ('Failed: ' + String(last.msg || '').slice(0, 120)) : ('Done: ' + (last && last.timeline ? last.timeline : cmd)) }).show();
        } catch (e) {}
      }
      resolve(last);
    });
  });
});

ipcMain.handle('flow:readJSON', async (_e, rel) => {
  try { return JSON.parse(fs.readFileSync(path.join(TOOLS, rel), 'utf8')); } catch (e) { return null; }
});
ipcMain.handle('flow:prefs', async (_e, obj) => {
  if (obj) { fs.writeFileSync(PREFS, JSON.stringify(obj, null, 1)); return obj; }
  try { return JSON.parse(fs.readFileSync(PREFS, 'utf8')); } catch (e) { return {}; }
});
ipcMain.handle('flow:tools', async () => TOOLS);
ipcMain.handle('flow:writeJSON', async (_e, rel, obj) => {
  const f = path.join(TOOLS, rel);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f + '.tmp', JSON.stringify(obj, null, 1));
  fs.renameSync(f + '.tmp', f);
  return true;
});
ipcMain.handle('flow:mkdir', async (_e, rel) => { fs.mkdirSync(path.join(TOOLS, rel), { recursive: true }); return true; });
ipcMain.handle('flow:exists', async (_e, abs) => { try { return fs.existsSync(abs); } catch (e) { return false; } });
ipcMain.handle('flow:pick', async (_e, kind) => {
  const filters = kind === 'image' ? [{ name: 'Watermark', extensions: ['png', 'mov', 'mp4', 'jpg', 'jpeg', 'webp', 'psd', 'tif', 'tiff'] }]
                                   : [{ name: 'Video', extensions: ['mp4', 'mov', 'mkv', 'm4v', 'webm', 'avi'] }];
  const r = await dialog.showOpenDialog(win, { properties: ['openFile', 'multiSelections'], filters });
  return r.canceled ? [] : r.filePaths;
});

app.whenReady().then(createWindow);
app.on('window-all-closed', () => { app.quit(); });
