const { contextBridge, ipcRenderer } = require('electron/renderer');
let webUtils = null; try { webUtils = require('electron').webUtils; } catch (e) {}

contextBridge.exposeInMainWorld('flow', {
  run: (cmd, arg) => ipcRenderer.invoke('flow:run', cmd, arg),
  readJSON: (rel) => ipcRenderer.invoke('flow:readJSON', rel),
  prefs: (obj) => ipcRenderer.invoke('flow:prefs', obj),
  tools: () => ipcRenderer.invoke('flow:tools'),
  writeJSON: (rel, obj) => ipcRenderer.invoke('flow:writeJSON', rel, obj),
  mkdir: (rel) => ipcRenderer.invoke('flow:mkdir', rel),
  exists: (abs) => ipcRenderer.invoke('flow:exists', abs),
  pick: (kind) => ipcRenderer.invoke('flow:pick', kind),
  pathOf: (file) => { try { return webUtils && webUtils.getPathForFile ? webUtils.getPathForFile(file) : (file.path || ''); } catch (e) { return file.path || ''; } },
  onEvent: (cb) => ipcRenderer.on('flow:event', (_e, ev) => cb(ev))
});
