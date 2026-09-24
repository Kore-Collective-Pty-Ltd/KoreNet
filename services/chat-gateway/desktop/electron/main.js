// KoreNet Chat — Electron main process.
//
// Hosts the same SPA served at chat.korenet.cloud. By default it loads the live
// gateway (so the desktop always tracks the deployed console); set
// CHAT_GATEWAY_URL to point at a local/staging gateway, or the packaged build
// falls back to the bundled offline SPA (web/index.html) when the network is
// unavailable. Secure defaults: contextIsolation on, nodeIntegration off,
// external links open in the OS browser, navigation is locked to allowed hosts.

const { app, BrowserWindow, Menu, shell, dialog } = require('electron');
const path = require('node:path');
const fs = require('node:fs');

const DEFAULT_URL = process.env.CHAT_GATEWAY_URL || 'https://chat.korenet.cloud';
const BUNDLED_INDEX = path.join(__dirname, '..', 'web', 'index.html');

const ALLOWED_HOSTS = new Set(
  [
    'chat.korenet.cloud',
    'benjii-prime.korenet.cloud',
    (() => {
      try {
        return new URL(DEFAULT_URL).host;
      } catch {
        return '';
      }
    })(),
  ].filter(Boolean),
);

/** @type {BrowserWindow | null} */
let win = null;

function createWindow() {
  win = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1024,
    minHeight: 640,
    backgroundColor: '#0b1220',
    title: 'KoreNet Chat',
    autoHideMenuBar: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      // getUserMedia (microphone for STT) requires a secure context; the live
      // https origin and packaged file:// both qualify.
    },
  });

  loadTarget();

  // Open external links (docs, download) in the OS browser, never in-app.
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//i.test(url)) shell.openExternal(url);
    return { action: 'deny' };
  });

  // Lock navigation to the allowed hosts (defense in depth).
  win.webContents.on('will-navigate', (event, url) => {
    try {
      const host = new URL(url).host;
      if (!ALLOWED_HOSTS.has(host) && !url.startsWith('file://')) {
        event.preventDefault();
        shell.openExternal(url);
      }
    } catch {
      event.preventDefault();
    }
  });

  win.on('closed', () => {
    win = null;
  });
}

function loadTarget() {
  if (!win) return;
  win.loadURL(DEFAULT_URL).catch(() => {
    if (fs.existsSync(BUNDLED_INDEX)) {
      win?.loadFile(BUNDLED_INDEX);
    } else {
      dialog.showErrorBox(
        'KoreNet Chat',
        `Could not reach ${DEFAULT_URL} and no offline build is bundled.\n` +
          'Set CHAT_GATEWAY_URL to a reachable gateway and relaunch.',
      );
    }
  });
}

function buildMenu() {
  const template = [
    {
      label: 'File',
      submenu: [{ role: 'quit' }],
    },
    {
      label: 'Connection',
      submenu: [
        {
          label: 'Live (chat.korenet.cloud)',
          click: () => win?.loadURL('https://chat.korenet.cloud'),
        },
        {
          label: 'Local gateway (http://localhost:8080)',
          click: () => win?.loadURL('http://localhost:8080'),
        },
        { type: 'separator' },
        { role: 'reload' },
        { role: 'forceReload' },
      ],
    },
    {
      label: 'View',
      submenu: [
        { role: 'resetZoom' },
        { role: 'zoomIn' },
        { role: 'zoomOut' },
        { type: 'separator' },
        { role: 'togglefullscreen' },
        { role: 'toggleDevTools' },
      ],
    },
  ];
  // localhost must be reachable for the "Local gateway" option.
  ALLOWED_HOSTS.add('localhost:8080');
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
}

app.whenReady().then(() => {
  buildMenu();
  createWindow();
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});
