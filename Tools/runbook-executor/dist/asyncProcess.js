"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.runAsyncProcess = runAsyncProcess;
const node_child_process_1 = require("node:child_process");
function appendTail(current, chunk, maximumLength) {
    return (current + chunk.toString('utf8')).slice(-maximumLength);
}
function runAsyncProcess(command, args, options) {
    return new Promise((resolve) => {
        const child = (0, node_child_process_1.spawn)(command, args, {
            cwd: options.cwd,
            env: options.env,
            windowsHide: true,
            stdio: ['ignore', 'pipe', 'pipe'],
        });
        let stdoutTail = '';
        let stderrTail = '';
        let timedOut = false;
        let settled = false;
        const stdoutMaximumLength = options.stdoutMaximumLength ?? 8000;
        const stderrMaximumLength = options.stderrMaximumLength ?? 3000;
        child.stdout.on('data', (chunk) => {
            stdoutTail = appendTail(stdoutTail, chunk, stdoutMaximumLength);
        });
        child.stderr.on('data', (chunk) => {
            stderrTail = appendTail(stderrTail, chunk, stderrMaximumLength);
        });
        const timeout = setTimeout(() => {
            timedOut = true;
            stderrTail = `${stderrTail}\nProcess timed out after ${options.timeoutMs}ms`.slice(-stderrMaximumLength);
            child.kill('SIGKILL');
        }, options.timeoutMs);
        const finish = (exitCode) => {
            if (settled)
                return;
            settled = true;
            clearTimeout(timeout);
            resolve({
                status: !timedOut && exitCode === 0 ? 'COMPLETED' : 'FAILED',
                exitCode,
                stdoutTail,
                stderrTail,
            });
        };
        child.on('error', (error) => {
            stderrTail = appendTail(stderrTail, Buffer.from(error.message), stderrMaximumLength);
            finish(null);
        });
        child.on('close', (exitCode) => finish(exitCode));
    });
}
//# sourceMappingURL=asyncProcess.js.map