"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.requiresTeamsAlert = requiresTeamsAlert;
exports.postTeamsAlert = postTeamsAlert;
const DEFAULT_ATTEMPTS = 3;
const DEFAULT_TIMEOUT_MS = 15_000;
const DEFAULT_RETRY_DELAY_MS = 1_000;
function requiresTeamsAlert(severity, event) {
    return severity === 'HIGH' || severity === 'CRITICAL' || /(FAILED|REJECTED|ERROR)/i.test(event);
}
function delay(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
}
async function postTeamsAlertOnce(webhookUrl, destinationHost, context, fetchImpl, timeoutMs) {
    const lines = [
        `KoreNet ${context.severity} runbook alert`,
        `Event: ${context.event}`,
        `CorrelationId: ${context.correlationId}`,
        `Topic: ${context.topic}`,
    ];
    if (context.runbookId)
        lines.push(`Runbook: ${context.runbookId}`);
    if (context.status)
        lines.push(`Status: ${context.status}`);
    let response;
    const controller = new AbortController();
    let deadline;
    try {
        const timeout = new Promise((_resolve, reject) => {
            deadline = setTimeout(() => {
                controller.abort();
                reject(new Error('Teams delivery deadline exceeded'));
            }, timeoutMs);
        });
        response = await Promise.race([
            fetchImpl(webhookUrl, {
                method: 'POST',
                headers: { 'content-type': 'application/json' },
                body: JSON.stringify({ text: lines.join('\n') }),
                signal: controller.signal,
            }),
            timeout,
        ]);
    }
    catch {
        throw new Error(`Teams webhook transport failed; destinationHost=${destinationHost}; correlationId=${context.correlationId}; delivery outcome unknown`);
    }
    finally {
        if (deadline !== undefined)
            clearTimeout(deadline);
    }
    if (!response.ok) {
        throw new Error(`Teams webhook returned HTTP ${response.status}; destinationHost=${destinationHost}; correlationId=${context.correlationId}`);
    }
}
async function postTeamsAlert(webhookUrl, context, fetchImpl = fetch, options = {}) {
    if (!webhookUrl.trim()) {
        throw new Error('TEAMS_WEBHOOK_URL is required for HIGH/CRITICAL audit events');
    }
    let destinationHost;
    try {
        destinationHost = new URL(webhookUrl).hostname;
    }
    catch {
        throw new Error('TEAMS_WEBHOOK_URL is malformed; URL redacted');
    }
    const attempts = Math.max(1, options.attempts ?? DEFAULT_ATTEMPTS);
    const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
    const retryDelayMs = options.retryDelayMs ?? DEFAULT_RETRY_DELAY_MS;
    let lastError;
    for (let attempt = 1; attempt <= attempts; attempt += 1) {
        try {
            await postTeamsAlertOnce(webhookUrl, destinationHost, context, fetchImpl, timeoutMs);
            return;
        }
        catch (error) {
            lastError = error;
            const retryable = !(error instanceof Error && /HTTP 4(?!29|08|09)/.test(error.message));
            if (!retryable || attempt === attempts)
                break;
            await delay(retryDelayMs * attempt);
        }
    }
    throw lastError;
}
//# sourceMappingURL=teamsAlert.js.map