const { spawn } = require('node:child_process');
const { generateKeyPairSync, randomUUID } = require('node:crypto');

async function main() {
  const correlationId = randomUUID();
  const { publicKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
  const child = spawn(process.execPath, ['/app/dist/index.js'], {
    env: {
      PATH: process.env.PATH,
      REPO_ROOT: '/app',
      HEALTH_PORT: '18080',
      MCP_HTTP_ENABLED: 'true',
      EXECUTOR_TENANT_ID: randomUUID(),
      SERVICE_BUS_NAMESPACE_FQDN: 'offline-test.servicebus.windows.net',
      TEAMS_WEBHOOK_URL: 'https://example.invalid/teams',
      KORENET_APPROVAL_NONCE_TABLE_ENDPOINT: 'https://offline.table.core.windows.net',
      KORENET_APPROVAL_NONCE_TABLE_NAME: 'OfflineNonces',
      KORENET_APPROVAL_RECEIPT_KEY_ID: 'https://offline.vault.azure.net/keys/receipt/0123456789abcdef',
      KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON: JSON.stringify([{
        authorityId: 'offline-test',
        enabled: true,
        roles: ['offline-test'],
        sourceChannels: ['offline-test'],
        algorithms: ['RS256'],
        publicKeyPem: publicKey.export({ type: 'spki', format: 'pem' }),
      }]),
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  let output = '';
  let timeout;
  const closed = new Promise(resolve => child.once('close', resolve));
  try {
    await new Promise((resolve, reject) => {
      timeout = setTimeout(() => reject(new Error(`Executor startup timed out: ${output}`)), 15000);
      child.once('error', reject);
      child.once('exit', code => reject(new Error(`Executor exited during startup: ${code}; ${output}`)));
      const capture = data => {
        output += data.toString();
        if (output.includes('Health server listening on')) resolve();
      };
      child.stderr.on('data', capture);
      child.stdout.on('data', capture);
    });
    const response = await fetch('http://127.0.0.1:18080/health', {
      signal: AbortSignal.timeout(5000),
    });
    const health = await response.json();
    if (response.status !== 200 || health.service !== 'runbook-executor' || health.status !== 'ok') {
      throw new Error('Executor health endpoint failed');
    }
    for (const [asset, marker] of [['', 'Submit live payment'], ['form.js', "execute: fields.executionMode === 'live'"], ['style.css', '.grid']]) {
      const formResponse = await fetch(`http://127.0.0.1:18080/thorium/${asset}`, { signal: AbortSignal.timeout(5000) });
      if (formResponse.status !== 200 || !(await formResponse.text()).includes(marker)
        || formResponse.headers.get('cache-control') !== 'no-store'
        || !formResponse.headers.get('content-security-policy')?.includes("frame-ancestors 'none'")) {
        throw new Error(`Thorium form asset or security headers failed: ${asset}`);
      }
    }
    process.stdout.write(`${JSON.stringify({
      correlationId, source: 'executor-startup-smoke', severity: 'LOW',
      timestamp: new Date().toISOString(), startup: 'PASS', httpHealth: 'PASS',
      thoriumForm: 'PASS',
      productionReadinessTested: false, paymentSubmitted: false,
    })}\n`);
  } finally {
    clearTimeout(timeout);
    child.kill('SIGKILL');
    await closed;
  }
}

main().catch(error => {
  process.stderr.write(`${JSON.stringify({
    correlationId: randomUUID(), source: 'executor-startup-smoke', severity: 'HIGH',
    timestamp: new Date().toISOString(), error: error.message,
  })}\n`);
  process.exitCode = 1;
});