"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
const node_http_1 = __importDefault(require("node:http"));
const node_worker_threads_1 = require("node:worker_threads");
const { port, idleGraceMs } = node_worker_threads_1.workerData;
let busyRunbookId = null;
let busyDeadlineEpochMs = 0;
let lastHeartbeatEpochMs = Date.now();
node_worker_threads_1.parentPort?.on('message', (message) => {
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
function assess(now) {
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
const server = node_http_1.default.createServer((req, res) => {
    if (req.url !== '/healthz' && req.url !== '/health') {
        res.writeHead(404).end();
        return;
    }
    const verdict = assess(Date.now());
    res.writeHead(verdict.alive ? 200 : 503, { 'content-type': 'application/json' });
    res.end(JSON.stringify({
        status: verdict.alive ? 'ok' : 'unhealthy',
        service: 'runbook-executor',
        responder: 'liveness-sentinel',
        state: verdict.state,
        detail: verdict.detail,
        timestamp: new Date().toISOString(),
    }));
});
server.listen(port);
//# sourceMappingURL=livenessWorker.js.map