"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID = void 0;
exports.diagnoseApiConnectivity = diagnoseApiConnectivity;
exports.dispatchApiConnectivityDiagnostic = dispatchApiConnectivityDiagnostic;
const node_http_1 = require("node:http");
const zod_1 = require("zod");
const HOST = 'korenet-api.default.svc.cluster.local';
const TIMEOUT_MS = 5000;
exports.API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID = 'RB-EXECUTOR-API-CONNECTIVITY-DIAGNOSTIC-001';
const SAFE_CODES = new Set(['ENOTFOUND', 'EAI_AGAIN', 'ECONNREFUSED', 'ECONNRESET',
    'ETIMEDOUT', 'EHOSTUNREACH', 'ENETUNREACH', 'HPE_HEADER_OVERFLOW', 'HPE_INVALID_CONSTANT']);
function diagnoseApiConnectivity(correlationId) {
    zod_1.z.string().uuid().parse(correlationId);
    return new Promise((resolve) => {
        const result = {
            eventType: 'executor.api.connectivity.diagnosed', source: 'runbook-executor',
            correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(),
            target: `http://${HOST}:8080/health`, status: 'FAIL', dns: 'NOT_OBSERVED',
            tcpConnected: false, httpStatus: null, errorCode: null,
            redirectsFollowed: false, responseBodyRead: false,
        };
        let completed = false;
        let timer;
        const finish = () => {
            if (completed)
                return;
            completed = true;
            clearTimeout(timer);
            resolve({ ...result });
        };
        const probe = (0, node_http_1.request)({
            hostname: HOST, port: 8080, path: '/health', method: 'GET', agent: false,
            maxHeaderSize: 8192, headers: { 'X-Correlation-ID': correlationId, Accept: 'application/json' },
        });
        probe.once('socket', (socket) => {
            socket.once('lookup', (error) => {
                if (!completed)
                    result.dns = error ? 'FAILED' : 'RESOLVED';
            });
            socket.once('connect', () => {
                if (!completed)
                    result.tcpConnected = true;
            });
        });
        probe.once('response', (response) => {
            if (!completed) {
                result.httpStatus = response.statusCode ?? null;
                result.status = result.httpStatus !== null && result.httpStatus >= 200 && result.httpStatus < 300 ? 'PASS' : 'FAIL';
                result.errorCode = result.status === 'PASS' ? null : 'HTTP_STATUS_REJECTED';
                finish();
            }
            response.destroy();
            probe.destroy();
        });
        probe.once('error', (error) => {
            if (!completed) {
                result.errorCode = error.code && SAFE_CODES.has(error.code) ? error.code : 'REQUEST_FAILED';
                finish();
            }
            probe.destroy();
        });
        timer = setTimeout(() => {
            result.errorCode = 'DEADLINE_EXCEEDED';
            finish();
            probe.destroy();
        }, TIMEOUT_MS);
        probe.end();
    });
}
async function dispatchApiConnectivityDiagnostic(correlationId, parameters, configuredTenant) {
    const input = zod_1.z.object({
        tenantId: zod_1.z.string().uuid(),
        executionIntentObject: zod_1.z.object({
            runbookId: zod_1.z.literal(exports.API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID),
            requestedAction: zod_1.z.literal('DIAGNOSE_INTERNAL_API_CONNECTIVITY'),
            verificationOnly: zod_1.z.literal(true),
        }).strict(),
    }).strict().safeParse(parameters);
    const tenant = zod_1.z.string().uuid().safeParse(configuredTenant);
    if (!input.success || !tenant.success || input.data.tenantId.toLowerCase() !== tenant.data.toLowerCase()) {
        return { status: 'FAILED', exitCode: 2, stdoutTail: '', stderrTail: 'DIAGNOSTIC_SCOPE_REJECTED' };
    }
    const diagnostic = await diagnoseApiConnectivity(correlationId);
    return {
        status: diagnostic.status === 'PASS' ? 'COMPLETED' : 'FAILED',
        exitCode: diagnostic.status === 'PASS' ? 0 : 1,
        stdoutTail: JSON.stringify({ ...diagnostic, tenantId: tenant.data.toLowerCase() }),
        stderrTail: diagnostic.status === 'PASS' ? '' : `DIAGNOSTIC_FAILED code=${diagnostic.errorCode}`,
    };
}
//# sourceMappingURL=apiConnectivityDiagnostic.js.map