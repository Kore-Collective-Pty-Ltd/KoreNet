import http from 'node:http';
import { parentPort, workerData } from 'node:worker_threads';

/**
 * Liveness responder on its own event loop.
 *
 * Runbooks dispatch with spawnSync, which blocks the main thread for the whole
 * child process. Serving liveness from the main thread therefore let a runbook
 * longer than the probe window get its own pod SIGKILLed mid-execution, losing
 * the adapter's rollback. This thread keeps answering while that happens.
 *
 * It is deliberately NOT an unconditional "200 OK": a thread that always passes
 * would mask a genuinely wedged executor. The main thread declares when it is
 * busy and for how long, and heartbeats while idle, so a hang is still failed.
 */

export type LivenessMessage =
  | { type: 'busy'; runbookId: string; deadlineEpochMs: number }
  | { type: 'idle' }
  | { type: 'heartbeat' };

type WorkerConfig = { port: number; idleGraceMs: number };

const { port, idleGraceMs } = workerData as WorkerConfig;

let busyRunbookId: string | null = null;
let busyDeadlineEpochMs = 0;
let lastHeartbeatEpochMs = Date.now();

parentPort?.on('message', (message: LivenessMessage) => {
  if (message.type === 'busy') {
    busyRunbookId = message.runbookId;
    busyDeadlineEpochMs = message.deadlineEpochMs;
    return;
  }
  if (message.type === 'idle') {
    busyRunbookId = null;
    busyDeadlineEpochMs = 0;
  }
  lastHeartbeatEpochMs = Date.now();
});

function assess(now: number): { alive: boolean; state: string; detail: string } {
  if (busyRunbookId !== null) {
    if (now <= busyDeadlineEpochMs) {
      return {
        alive: true,
        state: 'busy',
        detail: `executing ${busyRunbookId}; ${Math.max(0, busyDeadlineEpochMs - now)}ms of its declared budget remains`,
      };
    }
    return {
      alive: false,
      state: 'busy-overrun',
      detail: `${busyRunbookId} exceeded its declared budget by ${now - busyDeadlineEpochMs}ms`,
    };
  }

  const sinceHeartbeat = now - lastHeartbeatEpochMs;
  if (sinceHeartbeat <= idleGraceMs) {
    return { alive: true, state: 'idle', detail: `last heartbeat ${sinceHeartbeat}ms ago` };
  }
  return {
    alive: false,
    state: 'stalled',
    detail: `no heartbeat for ${sinceHeartbeat}ms while idle`,
  };
}

const server = http.createServer((req, res) => {
  if (req.url !== '/healthz' && req.url !== '/health') {
    res.writeHead(404).end();
    return;
  }
  const verdict = assess(Date.now());
  res.writeHead(verdict.alive ? 200 : 503, { 'content-type': 'application/json' });
  res.end(
    JSON.stringify({
      status: verdict.alive ? 'ok' : 'unhealthy',
      service: 'runbook-executor',
      responder: 'liveness-sentinel',
      state: verdict.state,
      detail: verdict.detail,
      timestamp: new Date().toISOString(),
    }),
  );
});

server.listen(port);
