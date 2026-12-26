import fs from 'node:fs';
import path from 'node:path';
import { Worker } from 'node:worker_threads';

import type { LivenessMessage } from './livenessWorker';

export const DEFAULT_LIVENESS_PORT = 8081;

/** Slack added to a runbook's own timeout before the sentinel calls it wedged. */
export const BUSY_GRACE_MS = 60_000;

/** Missed heartbeats tolerated while idle, before the sentinel reports unhealthy. */
export const IDLE_GRACE_MS = 60_000;

const HEARTBEAT_INTERVAL_MS = 10_000;

export type LivenessSentinel = {
  markBusy(runbookId: string, timeoutMs: number): void;
  markIdle(): void;
  stop(): Promise<void>;
};

export function livenessWorkerPath(): string {
  // Compiled runtime: dist/livenessWorker.js sits beside this module.
  const beside = path.join(__dirname, 'livenessWorker.js');
  if (fs.existsSync(beside)) {
    return beside;
  }
  // Under ts-jest __dirname is src/, so fall back to the built output.
  return path.join(__dirname, '..', 'dist', 'livenessWorker.js');
}

export function startLivenessSentinel(
  port: number = DEFAULT_LIVENESS_PORT,
  idleGraceMs: number = IDLE_GRACE_MS,
): LivenessSentinel {
  const worker = new Worker(livenessWorkerPath(), {
    workerData: { port, idleGraceMs },
  });
  worker.unref();

  const post = (message: LivenessMessage): void => {
    try {
      worker.postMessage(message);
    } catch {
      // The sentinel is an availability aid; never let it break execution.
    }
  };

  const heartbeat = setInterval(() => post({ type: 'heartbeat' }), HEARTBEAT_INTERVAL_MS);
  heartbeat.unref();

  return {
    markBusy(runbookId: string, timeoutMs: number): void {
      post({
        type: 'busy',
        runbookId,
        deadlineEpochMs: Date.now() + timeoutMs + BUSY_GRACE_MS,
      });
    },
    markIdle(): void {
      post({ type: 'idle' });
    },
    async stop(): Promise<void> {
      clearInterval(heartbeat);
      await worker.terminate();
    },
  };
}
