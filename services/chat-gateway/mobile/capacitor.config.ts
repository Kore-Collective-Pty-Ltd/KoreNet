import type { CapacitorConfig } from '@capacitor/cli';

// KoreNet Chat — Android (Capacitor) native shell.
//
// This is a thin native wrapper around the live web chat served at
// chat.korenet.cloud. Using `server.url` (rather than bundling the SPA) keeps
// API calls same-origin against the gateway and always serves the latest web
// build without re-releasing the APK for content changes.
const config: CapacitorConfig = {
  appId: 'cloud.korenet.chat',
  appName: 'KoreNet Chat',
  webDir: 'www',
  server: {
    url: 'https://chat.korenet.cloud',
    cleartext: false,
    allowNavigation: ['chat.korenet.cloud'],
    androidScheme: 'https',
  },
  android: {
    allowMixedContent: false,
  },
};

export default config;
