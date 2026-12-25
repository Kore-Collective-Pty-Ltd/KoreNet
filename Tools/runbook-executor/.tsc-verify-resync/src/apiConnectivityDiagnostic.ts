import { request } from 'node:http';
import { z } from 'zod';

const HOST = 'korenet-api.default.svc.cluster.local';
const TIMEOUT_MS = 5000;
export const API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID = 'RB-EXECUTOR-API-CONNECTIVITY-DIAGNOSTIC-001';
const SAFE_CODES = new Set(['ENOTFOUND', 'EAI_AGAIN', 'ECONNREFUSED', 'ECONNRESET',
  'ETIMEDOUT', 'EHOSTUNREACH', 'ENETUNREACH', 'HPE_HEADER_OVERFLOW', 'HPE_INVALID_CONSTANT']);

export type ApiConnectivityDiagnostic = {
  eventType: 'executor.api.connectivity.diagnosed';
  source: 'runbook-executor';
  correlationId: string;
  causationId: string;
  timestampUtc: string;
  target: string;
  status: 'PASS' | 'FAIL';
  dns: 'NOT_OBSERVED' | 'RESOLVED' | 'FAILED';
  tcpConnected: boolean;
  httpStatus: number | null;
  errorCode: string | null;
  redirectsFollowed: false;
  responseBodyRead: false;
};

export function diagnoseApiConnectivity(correlationId: string): Promise<ApiConnectivityDiagnostic> {
  z.string().uuid().parse(correlationId);
  return new Promise((resolve) => {
    const result: ApiConnectivityDiagnostic = {
      eventType: 'executor.api.connectivity.diagnosed', source: 'runbook-executor',
      correlationId, causationId: correlationId, timestampUtc: new Date().toISOString(),
      target: `http://${HOST}:8080/health`, status: 'FAIL', dns: 'NOT_OBSERVED',
      tcpConnected: false, httpStatus: null, errorCode: null,
      redirectsFollowed: false, responseBodyRead: false,
    };
    let completed = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const finish = () => {
      if (completed) return;
      completed = true;
      clearTimeout(timer);
      resolve({ ...result });
    };
    const probe = request({
      hostname: HOST, port: 8080, path: '/health', method: 'GET', agent: false,
      maxHeaderSize: 8192, headers: { 'X-Correlation-ID': correlationId, Accept: 'application/json' },
    });
    probe.once('socket', (socket) => {
      socket.once('lookup', (error) => {
        if (!completed) result.dns = error ? 'FAILED' : 'RESOLVED';
      });
      socket.once('connect', () => {
        if (!completed) result.tcpConnected = true;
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
    probe.once('error', (error: NodeJS.ErrnoException) => {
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

export async function dispatchApiConnectivityDiagnostic(
  correlationId: string,
  parameters: Record<string, unknown>,
  configuredTenant: string | undefined,
) {
  const input = z.object({
    tenantId: z.string().uuid(),
    executionIntentObject: z.object({
      runbookId: z.literal(API_CONNECTIVITY_DIAGNOSTIC_RUNBOOK_ID),
      requestedAction: z.literal('DIAGNOSE_INTERNAL_API_CONNECTIVITY'),
      verificationOnly: z.literal(true),
    }).strict(),
  }).strict().safeParse(parameters);
  const tenant = z.string().uuid().safeParse(configuredTenant);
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
