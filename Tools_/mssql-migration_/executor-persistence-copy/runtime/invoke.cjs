const { readFile, stat } = require('node:fs/promises');
const path = require('node:path');

function parseArguments(args) {
  if (args.length === 1 && args[0] === '--catalog') return { catalog: true };
  if (args.length === 2 && args[0] === '--request' && path.isAbsolute(args[1])) return { file: args[1] };
  throw new Error('EXPECTED_CATALOG_OR_ABSOLUTE_REVIEWED_REQUEST_PATH');
}

async function readInvocation(file) {
  const metadata = await stat(file);
  if (!metadata.isFile() || metadata.size > 65536) throw new Error('INVALID_REVIEWED_REQUEST_FILE');
  const invocation = JSON.parse(await readFile(file, 'utf8'));
  if (!invocation || typeof invocation !== 'object' || Array.isArray(invocation)
    || invocation.runbookId !== 'RB-EXECUTOR-HISTORY-SQL-COPY-001'
    || !invocation.request || typeof invocation.request !== 'object' || Array.isArray(invocation.request))
    throw new Error('INVALID_REVIEWED_REQUEST');
  if (invocation.execute === true && (invocation.confirmationPhrase !==
    'CONFIRM RUNBOOK EXECUTION: RB-EXECUTOR-HISTORY-SQL-COPY-001'
    || !invocation.approvalEnvelope || !invocation.review)) throw new Error('REVIEWED_EXECUTION_APPROVAL_REQUIRED');
  return invocation;
}

async function main(args) {
  const mode = parseArguments(args);
  const invocation = mode.file ? await readInvocation(mode.file) : undefined;
  const { Client } = require('@modelcontextprotocol/sdk/client/index.js');
  const { StdioClientTransport } = require('@modelcontextprotocol/sdk/client/stdio.js');
  const client = new Client({ name: 'reviewed-executor-copy-client', version: '1.0.0' });
  const transport = new StdioClientTransport({ command: process.execPath,
    args: [path.resolve(__dirname, '../dist/server.cjs')], stderr: 'inherit',
    env: Object.fromEntries(Object.entries(process.env).filter(([, value]) => typeof value === 'string')) });
  try {
    await client.connect(transport);
    const result = await client.callTool({ name: mode.catalog ? 'runbooks_listRegistered' : 'runbooks_execute',
      arguments: invocation ?? {} }, undefined, { timeout: 360000 });
    for (const content of result.content ?? []) if (content.type === 'text') process.stdout.write(`${content.text}\n`);
    if (result.isError) process.exitCode = 1;
  } finally { await client.close(); }
}

module.exports = { parseArguments, readInvocation };
if (require.main === module) void main(process.argv.slice(2)).catch(() => {
  process.stderr.write(`${JSON.stringify({ eventType: 'MIGRATION_CLIENT_FAILED', severity: 'HIGH',
    timestampUtc: new Date().toISOString(), code: 'REQUEST_NOT_SUBMITTED_OR_OUTCOME_UNKNOWN', retryAllowed: false })}\n`);
  process.exitCode = 1;
});