'use strict';
const runbookId = 'RB-FNB-THORIUM-EFT-001';
const form = document.getElementById('payment-form');
const download = document.getElementById('download');
const approvalInput = document.getElementById('approval');
const confirmation = document.getElementById('confirmation');
const validate = document.getElementById('validate');
const status = document.getElementById('status');
const result = document.getElementById('result');
const review = document.getElementById('payment-review');
let parameters;
let envelope;
let busy = false;
function report(message, error = false, detail = '') {
  document.body.dataset.state = error ? 'error' : 'normal';
  status.textContent = message;
  result.textContent = detail;
}
function reset() {
  parameters = undefined;
  envelope = undefined;
  approvalInput.value = '';
  confirmation.value = '';
  review.textContent = '';
  const live = form.elements.executionMode.value === 'live';
  document.getElementById('mode-label').textContent = live ? 'Live production' : 'Validation only';
  validate.textContent = live ? 'Submit live payment' : 'Validate with executor';
  download.disabled = approvalInput.disabled = confirmation.disabled = validate.disabled = true;
  report('Not prepared');
}
function canonical(value) {
  if (value === null || typeof value !== 'object') return JSON.stringify(value);
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  return '{' + Object.keys(value).sort().map(key => JSON.stringify(key) + ':' + canonical(value[key])).join(',') + '}';
}
async function digest(value) {
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(canonical(value)))))
    .map(byte => byte.toString(16).padStart(2, '0')).join('');
}
form.addEventListener('input', reset);
form.addEventListener('submit', event => {
  event.preventDefault();
  if (busy || !form.reportValidity()) return;
  reset();
  const fields = Object.fromEntries(new FormData(form));
  if (BigInt(fields.amount.replace('.', '')) <= 0n) { report('Amount must be greater than zero', true); return; }
  parameters = { tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    destination: { bank: fields.bank.trim(), name: fields.name.trim(), accountNumber: fields.accountNumber, branchCode: fields.branchCode },
    amount: fields.amount, currency: 'ZAR', sourceAccountSha256: fields.sourceAccountSha256,
    executionDate: fields.executionDate, creationDateTime: new Date().toISOString(), reference: fields.reference,
    idempotencyId: crypto.randomUUID(), causationId: crypto.randomUUID(), execute: fields.executionMode === 'live',
    executionIntentObject: { runbookId, requestedAction: 'FNB_THORIUM_EFT' } };
  download.disabled = approvalInput.disabled = confirmation.disabled = false;
  review.textContent = [parameters.execute ? 'LIVE PRODUCTION - real funds' : 'VALIDATION - no submission',
    'From: THORIUM QA / account ending 9385', 'To: ' + parameters.destination.name,
    'Bank: ' + parameters.destination.bank, 'Account: ' + parameters.destination.accountNumber,
    'Branch: ' + parameters.destination.branchCode, 'Amount: ZAR ' + parameters.amount,
    'Execution date: ' + parameters.executionDate, 'Reference: ' + parameters.reference].join('\n');
  report('Prepared - not submitted', false, 'Created: ' + parameters.creationDateTime + '\nReference: ' + parameters.reference);
});
download.addEventListener('click', () => {
  if (!parameters) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(parameters, null, 2)], { type: 'application/json' }));
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = parameters.execute ? 'thorium-live.parameters.json' : 'thorium-validation.parameters.json';
  anchor.click();
  URL.revokeObjectURL(url);
});
approvalInput.addEventListener('change', async () => {
  envelope = undefined;
  validate.disabled = true;
  const prepared = parameters;
  try {
    const file = approvalInput.files[0];
    if (!file || file.size > 32768 || !prepared) throw new Error();
    const candidate = JSON.parse(await file.text());
    if (candidate.runbookId !== runbookId || candidate.version !== 1 || candidate.algorithm !== 'RS256'
      || typeof candidate.signature !== 'string' || !candidate.signature
      || !Number.isFinite(Date.parse(candidate.expiresAt)) || Date.parse(candidate.expiresAt) <= Date.now()
      || candidate.parametersSha256 !== await digest(prepared)) throw new Error();
    if (parameters !== prepared) return;
    envelope = candidate;
    validate.disabled = false;
    report('Approval loaded - signature verification pending');
  } catch {
    report('Approval file is invalid, expired, or does not match the prepared request', true);
  }
});
async function rpc(message, sessionId) {
  const headers = { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' };
  if (sessionId) headers['Mcp-Session-Id'] = sessionId;
  const response = await fetch('/mcp', { method: 'POST', credentials: 'same-origin', headers,
    body: JSON.stringify(message), signal: AbortSignal.timeout(60000) });
  if (!response.ok) throw new Error('HTTP ' + response.status);
  if (response.status === 202 || response.status === 204) return { sessionId };
  const text = await response.text();
  const payload = response.headers.get('content-type')?.includes('text/event-stream')
    ? text.split(/\r?\n\r?\n/).map(block => block.split(/\r?\n/).filter(line => line.startsWith('data:')).map(line => line.slice(5).trim()).join('\n'))
      .filter(Boolean).map(data => JSON.parse(data)).find(data => data.id === message.id)
    : JSON.parse(text);
  if (!payload || payload.error) throw new Error('Executor rejected the request');
  return { payload, sessionId: response.headers.get('mcp-session-id') || sessionId };
}
validate.addEventListener('click', async () => {
  if (busy || !parameters || !envelope) return;
  if (confirmation.value !== 'CONFIRM RUNBOOK EXECUTION: ' + runbookId) {
    report('Confirmation phrase does not match the runbook', true); return;
  }
  if (Math.abs(Date.now() - Date.parse(parameters.creationDateTime)) > 300000 || Date.parse(envelope.expiresAt) <= Date.now()) {
    report('Request or approval expired. Prepare a new request.', true); return;
  }
  busy = true;
  for (const element of document.querySelectorAll('input,button')) element.disabled = true;
  report(parameters.execute ? 'Submitting live payment' : 'Validating');
  const correlationId = envelope.correlationId;
  try {
    const initialized = await rpc({ jsonrpc: '2.0', id: 1, method: 'initialize', params: {
      protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'thorium-payment-form', version: '1.0.0' } } });
    await rpc({ jsonrpc: '2.0', method: 'notifications/initialized' }, initialized.sessionId);
    const reply = await rpc({ jsonrpc: '2.0', id: 2, method: 'tools/call', params: { name: 'runbooks_execute', arguments: {
      runbookId, parameters, confirmationPhrase: confirmation.value,
      correlationId, severity: 'CRITICAL', approvalEnvelope: envelope } } }, initialized.sessionId);
    const content = reply.payload.result;
    if (content?.isError) throw new Error('Executor request failed');
    const parsed = content?.structuredContent || JSON.parse(content?.content?.find(item => item.type === 'text')?.text || '{}');
    const outcome = parsed.result || parsed;
    const validated = !parameters.execute && outcome.executionStatus === 'VALIDATED_NOT_SUBMITTED' && outcome.submissionAttempted === false;
    const attempted = parameters.execute && outcome.submissionAttempted === true;
    report(validated ? 'Validated - no payment submitted' : attempted
      ? 'Submission attempted - bank confirmation pending; do not resubmit'
      : 'Outcome unconfirmed - check the executor record before retrying', !validated,
      'Correlation ID: ' + correlationId);
  } catch {
    report('Outcome unconfirmed. Check the correlated executor record before retrying.', true, 'Correlation ID: ' + correlationId);
  } finally {
    busy = false;
    envelope = undefined;
    for (const element of form.querySelectorAll('input,button')) element.disabled = false;
    approvalInput.disabled = false;
    approvalInput.value = '';
    confirmation.disabled = false;
    validate.disabled = true;
  }
});