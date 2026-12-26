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
export type LivenessMessage = {
    type: 'busy';
    runbookId: string;
    deadlineEpochMs: number;
} | {
    type: 'idle';
} | {
    type: 'heartbeat';
};
//# sourceMappingURL=livenessWorker.d.ts.map