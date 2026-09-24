// Minimal, secure preload. The chat SPA is a pure web app talking to the gateway
// over HTTPS, so no privileged Node bridge is exposed. We only surface a small,
// read-only identity object so the renderer can show it runs in the desktop shell.
const { contextBridge } = require('electron');

contextBridge.exposeInMainWorld('koreNetDesktop', {
  isDesktop: true,
  platform: process.platform,
  version: process.env.npm_package_version || '1.0.0',
});
