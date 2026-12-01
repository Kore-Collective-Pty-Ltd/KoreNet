// KoreNet MCP mTLS forward proxy.
//
// The mcp-*.korenet.cloud ingresses require a client certificate
// (nginx auth-tls-verify-client: on). MCP clients such as Devin cannot
// present client certs, so this proxy terminates plain HTTP on loopback
// and forwards to https://<host>.korenet.cloud with the devin-agent
// client certificate attached.
//
// Routing: http://127.0.0.1:8787/<host-prefix>/<path>
//   -> https://<host-prefix>.korenet.cloud/<path>
// e.g. http://127.0.0.1:8787/mcp-settlement/mcp
//   -> https://mcp-settlement.korenet.cloud/mcp
//
// Env:
//   KORENET_MTLS_PORT      listen port          (default 8787)
//   KORENET_MTLS_BIND      bind address         (default 127.0.0.1)
//   KORENET_MTLS_CERT      client cert PEM      (default %USERPROFILE%\.korenet-mtls\devin-agent-mtls-chain.pem)
//   KORENET_MTLS_KEY       client key PEM       (default %USERPROFILE%\.korenet-mtls\devin-agent-mtls.key)
//   KORENET_MTLS_UPSTREAM  upstream suffix      (default .korenet.cloud)

const http = require('http');
const https = require('https');
const fs = require('fs');
const path = require('path');
const os = require('os');

const PORT = parseInt(process.env.KORENET_MTLS_PORT || '8787', 10);
const BIND = process.env.KORENET_MTLS_BIND || '127.0.0.1';
const CERT_DIR = path.join(os.homedir(), '.korenet-mtls');
const CERT = process.env.KORENET_MTLS_CERT || path.join(CERT_DIR, 'devin-agent-mtls-chain.pem');
const KEY = process.env.KORENET_MTLS_KEY || path.join(CERT_DIR, 'devin-agent-mtls.key');
const UPSTREAM_SUFFIX = process.env.KORENET_MTLS_UPSTREAM || '.korenet.cloud';
const PUBLIC_BASE = `http://127.0.0.1:${PORT}`;

const HOST_RE = /^[a-z0-9][a-z0-9-]*$/i;
const HOP_BY_HOP = new Set([
  'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization',
  'te', 'trailer', 'transfer-encoding', 'upgrade', 'host', 'content-length',
]);

const agent = new https.Agent({
  keepAlive: true,
  cert: fs.readFileSync(CERT),
  key: fs.readFileSync(KEY),
});

// Affinity jar: the ingress replicas hand out Set-Cookie affinity tokens, but
// MCP clients that don't persist cookies lose pod affinity and get 404s on
// session-bound calls. The proxy pins each upstream host to the last affinity
// cookie it observed and re-sends it when the client doesn't supply one.
const affinityCookies = new Map(); // upstreamHost -> "name=value"
const AFFINITY_COOKIE_RE = /affinity|ingr/i;

const server = http.createServer((clientReq, clientRes) => {
  const url = new URL(clientReq.url, PUBLIC_BASE);
  const segments = url.pathname.split('/').filter(Boolean);
  const prefix = segments.shift();

  if (prefix === 'healthz') {
    clientRes.writeHead(200, { 'content-type': 'application/json' });
    clientRes.end(JSON.stringify({ ok: true, upstream: UPSTREAM_SUFFIX }));
    return;
  }

  if (!prefix || !HOST_RE.test(prefix)) {
    clientRes.writeHead(400, { 'content-type': 'application/json' });
    clientRes.end(JSON.stringify({
      error: 'bad_route',
      usage: `${PUBLIC_BASE}/<host-prefix>/<path> proxies to https://<host-prefix>${UPSTREAM_SUFFIX}/<path>`,
    }));
    return;
  }

  const upstreamHost = prefix + UPSTREAM_SUFFIX;
  const upstreamPath = '/' + segments.join('/') + (url.search || '');

  const headers = {};
  for (const [k, v] of Object.entries(clientReq.headers)) {
    if (!HOP_BY_HOP.has(k)) headers[k] = v;
  }
  headers.host = upstreamHost;

  const affinity = affinityCookies.get(upstreamHost);
  if (affinity) {
    const affinityName = affinity.slice(0, affinity.indexOf('='));
    const clientCookie = headers.cookie;
    const alreadySent = clientCookie
      && clientCookie.split(';').some((c) => c.trim().startsWith(affinityName + '='));
    if (!alreadySent) {
      headers.cookie = clientCookie ? `${clientCookie}; ${affinity}` : affinity;
    }
  }

  const upstreamReq = https.request(
    {
      host: upstreamHost,
      path: upstreamPath,
      method: clientReq.method,
      headers,
      agent,
      servername: upstreamHost,
    },
    (upstreamRes) => {
      const setCookies = upstreamRes.headers['set-cookie'];
      if (Array.isArray(setCookies)) {
        for (const sc of setCookies) {
          const pair = sc.split(';', 1)[0].trim();
          const eq = pair.indexOf('=');
          if (eq > 0 && AFFINITY_COOKIE_RE.test(pair.slice(0, eq))) {
            affinityCookies.set(upstreamHost, pair);
          }
        }
      }
      const resHeaders = {};
      for (const [k, v] of Object.entries(upstreamRes.headers)) {
        resHeaders[k] = typeof v === 'string'
          ? v.split(`https://${upstreamHost}`).join(`${PUBLIC_BASE}/${prefix}`)
          : v;
      }
      clientRes.writeHead(upstreamRes.statusCode, resHeaders);
      upstreamRes.pipe(clientRes);
    }
  );

  upstreamReq.setTimeout(0);
  upstreamReq.on('error', (err) => {
    if (!clientRes.headersSent) clientRes.writeHead(502, { 'content-type': 'application/json' });
    clientRes.end(JSON.stringify({ error: 'upstream_error', message: err.message, host: upstreamHost }));
  });
  clientReq.on('error', () => upstreamReq.destroy());
  clientRes.on('close', () => upstreamReq.destroy());

  clientReq.pipe(upstreamReq);
});

server.listen(PORT, BIND, () => {
  console.log(`korenet mcp mtls proxy listening on http://${BIND}:${PORT}`);
  console.log(`route: ${PUBLIC_BASE}/<host-prefix>/<path> -> https://<host-prefix>${UPSTREAM_SUFFIX}/<path>`);
  console.log(`client cert: ${CERT}`);
});
