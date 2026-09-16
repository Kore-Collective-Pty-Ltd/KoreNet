import express from 'express';
import { mkdirSync, readFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { randomUUID } from 'node:crypto';
import { DefaultAzureCredential } from '@azure/identity';
import { ServiceBusClient } from '@azure/service-bus';
import { Store } from './store.mjs';
import { createApp, createVerifier } from './app.mjs';
import { runtimeVerification } from './verification-cases.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const env = process.env;
const config = {
  issuer: env.KYC_OIDC_ISSUER, jwksUri: env.KYC_OIDC_JWKS_URI,
  audience: env.KYC_API_AUDIENCE, tenantId: env.KYC_TENANT_ID,
  apiScope: env.KYC_API_SCOPE || 'Kyc.Access', clientId: env.KYC_PUBLIC_CLIENT_ID,
  oidcScope: env.KYC_OIDC_SCOPE, webRedirectUri: env.KYC_WEB_REDIRECT_URI,
  origins: (env.KYC_ALLOWED_ORIGINS || 'http://localhost:5186,http://127.0.0.1:5186,https://localhost').split(','),
  noticeVersion: env.KYC_PRIVACY_NOTICE_VERSION,
  privacyNotice: env.KYC_PRIVACY_NOTICE_FILE ? readFileSync(env.KYC_PRIVACY_NOTICE_FILE, 'utf8') : '',
  retentionDays: Number(env.KYC_RETENTION_DAYS), busNamespace: env.KYC_SERVICEBUS_NAMESPACE,
};
const httpsUrl = value => { try { return new URL(value).protocol === 'https:'; } catch { return false; } };
config.ready = Boolean(httpsUrl(config.issuer) && httpsUrl(config.jwksUri) && config.audience && config.tenantId &&
  config.clientId && config.oidcScope && config.webRedirectUri && config.noticeVersion && config.privacyNotice &&
  Number.isInteger(config.retentionDays) && config.retentionDays >= 1 && config.retentionDays <= 3650 && env.KYC_DATA_KEY_FILE);
let store = null;
if (config.ready) {
  const directory = env.KYC_DATA_DIRECTORY || resolve(root, 'data');
  mkdirSync(directory, { recursive: true, mode: 0o700 });
  const key = Buffer.from(readFileSync(env.KYC_DATA_KEY_FILE, 'utf8').trim(), 'base64');
  store = new Store(resolve(directory, 'korekyc.db'), key, config.retentionDays);
}
const log = event => process.stdout.write(`${JSON.stringify(event)}\n`);
const credential = new DefaultAzureCredential();
const verificationProvider = runtimeVerification(env, store, credential);
const app = createApp({ config, store, verifyToken: config.ready ? createVerifier(config) : null, verificationProvider, log });
app.use(express.static(resolve(root, 'dist'), { setHeaders: res => res.set('Cache-Control', 'no-cache') }));
app.get('/{*path}', (_req, res) => res.sendFile(resolve(root, 'dist/index.html')));
const server = app.listen(Number(env.KYC_PORT || 5187), env.KYC_HOST || '127.0.0.1', () => log({
  source: 'korekyc', severity: 'LOW', timestamp: new Date().toISOString(), correlationId: randomUUID(),
  eventType: 'server.started', configured: Boolean(config.ready && store), port: Number(env.KYC_PORT || 5187),
}));
const bus = config.busNamespace && store ? new ServiceBusClient(config.busNamespace, credential,
  { retryOptions: { maxRetries: 3, timeoutInMs: 10000 } }) : null;
const senders = new Map();
let flushing = false;
async function flush() {
  if (!store || flushing) return;
  flushing = true;
  try {
    store.purgeExpired();
    if (bus) {
      for (const event of store.pending()) {
        if (!senders.has(event.topic)) senders.set(event.topic, bus.createSender(event.topic));
        await senders.get(event.topic).sendMessages({ body: event, messageId: event.id,
          correlationId: event.correlationId, subject: event.eventType, contentType: 'application/json' });
        store.acknowledge(event.id);
      }
    }
  } catch {
    const correlationId = randomUUID();
    log({ source: 'korekyc', severity: 'HIGH', timestamp: new Date().toISOString(), correlationId,
      code: 'audit_delivery_or_retention_failed' });
    try { store.audit('kyc.worker.failed', null, correlationId, null, 'audit_delivery_or_retention_failed'); }
    catch { log({ source: 'korekyc', severity: 'CRITICAL', timestamp: new Date().toISOString(), correlationId, code: 'audit_persistence_failed' }); }
  } finally { flushing = false; }
}
const timer = setInterval(() => void flush(), 30000);
timer.unref();
for (const signal of ['SIGINT', 'SIGTERM']) process.once(signal, () => {
  clearInterval(timer);
  server.close(async () => {
    if (bus) await bus.close();
    store?.close();
  });
});