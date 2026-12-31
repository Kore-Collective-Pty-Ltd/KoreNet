/**
 * HTTP wrapper for the stdio Node Desk MCP server.
 * POST /mcp  -> JSON-RPC request forwarded to child stdio; first response line returned.
 * GET  /health -> liveness.
 */
import { createServer } from 'node:http';
import { spawn } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const PORT = parseInt(process.env.NODE_DESK_HTTP_PORT ?? '8080', 10);
const INDEX = join(dirname(fileURLToPath(import.meta.url)), 'index.mjs');

function handleRpc(rpc) {
  return new Promise((resolve, reject) => {
    const child = spawn('node', [INDEX], { env: process.env, stdio: ['pipe', 'pipe', 'inherit'] });
    let out = '';
    const timer = setTimeout(() => { child.kill('SIGKILL'); reject(new Error('rpc timeout')); }, 30000);
    child.stdout.on('data', (d) => {
      out += d.toString();
      const line = out.split('\n').find((l) => l.trim().startsWith('{'));
      if (line) { clearTimeout(timer); child.kill('SIGTERM'); resolve(JSON.parse(line)); }
    });
    child.on('exit', () => { clearTimeout(timer); if (!out.trim()) reject(new Error('no response')); });
    child.on('error', (e) => { clearTimeout(timer); reject(e); });
    child.stdin.write(JSON.stringify(rpc) + '\n');
    child.stdin.end();
  });
}

createServer(async (req, res) => {
  if (req.method === 'GET' && (req.url === '/health' || req.url === '/healthz')) {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    return res.end(JSON.stringify({ status: 'ok', module: 'node-desk' }));
  }
  if (req.method === 'POST' && req.url === '/mcp') {
    let body = '';
    req.on('data', (c) => { body += c; });
    req.on('end', async () => {
      try {
        const rpc = JSON.parse(body || '{}');
        const result = await handleRpc(rpc);
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify(result));
      } catch (e) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: String(e.message || e) }));
      }
    });
    return;
  }
  res.writeHead(404, { 'Content-Type': 'application/json' });
  res.end(JSON.stringify({ error: 'not found' }));
}).listen(PORT, () => console.log(`node-desk http wrapper on :${PORT}`));
