"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.IDLE_GRACE_MS = exports.BUSY_GRACE_MS = exports.DEFAULT_LIVENESS_PORT = void 0;
exports.livenessWorkerPath = livenessWorkerPath;
exports.startLivenessSentinel = startLivenessSentinel;
const node_fs_1 = __importDefault(require("node:fs"));
const node_path_1 = __importDefault(require("node:path"));
const node_worker_threads_1 = require("node:worker_threads");
exports.DEFAULT_LIVENESS_PORT = 8081;
/** Slack added to a runbook's own timeout before the sentinel calls it wedged. */
exports.BUSY_GRACE_MS = 60_000;
/** Missed heartbeats tolerated while idle, before the sentinel reports unhealthy. */
exports.IDLE_GRACE_MS = 60_000;
const HEARTBEAT_INTERVAL_MS = 10_000;
function livenessWorkerPath() {
    // Compiled runtime: dist/livenessWorker.js sits beside this module.
    const beside = node_path_1.default.join(__dirname, 'livenessWorker.js');
    if (node_fs_1.default.existsSync(beside)) {
        return beside;
    }
    // Under ts-jest __dirname is src/, so fall back to the built output.
    return node_path_1.default.join(__dirname, '..', 'dist', 'livenessWorker.js');
}
function startLivenessSentinel(port = exports.DEFAULT_LIVENESS_PORT, idleGraceMs = exports.IDLE_GRACE_MS) {
    const worker = new node_worker_threads_1.Worker(livenessWorkerPath(), {
        workerData: { port, idleGraceMs },
    });
    worker.unref();
    const post = (message) => {
        try {
            worker.postMessage(message);
        }
        catch {
            // The sentinel is an availability aid; never let it break execution.
        }
    };
    const heartbeat = setInterval(() => post({ type: 'heartbeat' }), HEARTBEAT_INTERVAL_MS);
    heartbeat.unref();
    return {
        markBusy(runbookId, timeoutMs) {
            post({
                type: 'busy',
                runbookId,
                deadlineEpochMs: Date.now() + timeoutMs + exports.BUSY_GRACE_MS,
            });
        },
        markIdle() {
            post({ type: 'idle' });
        },
        async stop() {
            clearInterval(heartbeat);
            await worker.terminate();
        },
    };
}
//# sourceMappingURL=livenessSentinel.js.map