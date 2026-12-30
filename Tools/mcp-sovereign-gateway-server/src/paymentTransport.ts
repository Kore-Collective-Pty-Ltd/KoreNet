import { request } from 'node:https';
import { readFileSync } from 'node:fs';
import { z } from 'zod';

// Dedicated operator mTLS identity. Never inherit a plugin or shared API token,
// follow redirects, change namespaces, or repeat a write on session loss.
export async function invokePaymentOnce(args: Record<string, unknown>, correlationId: string) {
  const url = new URL(process.env.PAYMENT_EXECUTOR_URL!);
  if (url.protocol !== 'https:' || url.pathname !== '/mcp' || url.username || url.password || url.search || url.hash)
    throw Error('INVALID_EXECUTOR_URL');
  const tls = {
    ca: readFileSync(process.env.PAYMENT_EXECUTOR_CA_FILE!),
    key: readFileSync(process.env.PAYMENT_EXECUTOR_KEY_FILE!),
    cert: readFileSync(process.env.PAYMENT_EXECUTOR_CERT_FILE!),
    minVersion: 'TLSv1.3' as const, rejectUnauthorized: true, agent: false as const,
  };
  let session: string | undefined;
  const send = (body: unknown) => new Promise<unknown>((resolve, reject) => {
    const req = request(url, { ...tls, method: 'POST', signal: AbortSignal.timeout(30000),
      headers: { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream',
        'X-Correlation-Id': correlationId, ...(session ? { 'mcp-session-id': session } : {}) } }, res => {
      let raw = '';
      res.on('error', reject).setEncoding('utf8');
      res.on('data', chunk => { raw += chunk; if (raw.length > 65536) res.destroy(Error('OVERSIZE')); });
      res.on('end', () => {
        try {
          if (!res.statusCode || res.statusCode < 200 || res.statusCode >= 300) throw Error('EXECUTOR_HTTP');
          if (!session) session = z.string().min(1).max(256).parse(res.headers['mcp-session-id']);
          const data = raw.split(/\r?\n/).filter(line => line.startsWith('data:')).pop();
          resolve(raw.trim() ? JSON.parse(data ? data.slice(5) : raw) : null);
        } catch (e) { reject(e); }
      });
    });
    req.on('error', reject).end(JSON.stringify(body));
  });
  const init = await send({ jsonrpc: '2.0', id: 1, method: 'initialize', params: {
    protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'payment-operator', version: '1' },
  } });
  z.object({ id: z.literal(1), result: z.object({ capabilities: z.object({ tools: z.object({}) }) }) }).parse(init);
  await send({ jsonrpc: '2.0', method: 'notifications/initialized' });
  return send({ jsonrpc: '2.0', id: correlationId, method: 'tools/call',
    params: { name: 'runbooks_execute', arguments: args } });
}
