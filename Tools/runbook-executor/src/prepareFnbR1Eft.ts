import { readFile, writeFile } from 'node:fs/promises';
import { createHash, randomUUID } from 'node:crypto';
import { parseArgs } from 'node:util';
import { parse } from 'yaml';
import { prepareFnbR1BindingFromSpec, prepareFnbR1Parameters } from './fnbR1EftRunbook';

const correlationId = randomUUID();

async function main() {
  const { values } = parseArgs({
    options: {
      binding: { type: 'string' },
      spec: { type: 'string' },
      'beneficiary-record': { type: 'string' },
      'binding-out': { type: 'string' },
      'valid-until': { type: 'string' },
      environment: { type: 'string' },
      reference: { type: 'string' },
      'idempotency-id': { type: 'string' },
      'causation-id': { type: 'string' },
      execute: { type: 'string', default: 'false' },
      help: { type: 'boolean', default: false },
    },
    strict: true,
    allowPositionals: false,
  });
  if (values.help) {
    process.stdout.write('Usage: node dist/prepareFnbR1Eft.js --binding <protected-file> --environment QA|LIVE --reference <reviewed-reference> --idempotency-id <uuid> --causation-id <uuid> [--execute true|false]\nOutputs validated approval parameters only. Does not sign, authorize, or submit a payment.\n');
    process.stdout.write('Binding creation: --spec <reviewed-yaml> --beneficiary-record <reviewed-yaml> --binding-out <new-protected-file> --valid-until <UTC-timestamp>\nReads the source account only from FNB_QA_ACCOUNT_ID. Refuses overwrite; prints only the binding digest.\n');
    return;
  }
  if (values.spec || values['beneficiary-record'] || values['binding-out'] || values['valid-until']) {
    if (!values.spec || !values['beneficiary-record'] || !values['binding-out'] || !values['valid-until']
      || values.binding || values.environment || values.reference || values['idempotency-id']
      || values['causation-id'] || values.execute !== 'false') {
      throw new Error('Binding creation requires an explicit specification, beneficiary record, new output file and expiry only');
    }
    const binding = prepareFnbR1BindingFromSpec(
      parse(await readFile(values.spec, 'utf8')),
      parse(await readFile(values['beneficiary-record'], 'utf8')),
      process.env['FNB_QA_ACCOUNT_ID'], values['valid-until']);
    await writeFile(values['binding-out'], binding, { encoding: 'utf8', flag: 'wx', mode: 0o600 });
    process.stdout.write(`${JSON.stringify({
      correlationId, causationId: correlationId, source: 'fnb-r1-preparation', severity: 'LOW',
      timestamp: new Date().toISOString(), event: 'FNB_R1_BINDING_PREPARED',
      bindingSha256: createHash('sha256').update(binding).digest('hex'),
      environment: 'QA', financialEffect: 'REAL_MONEY', paymentSubmitted: false,
    })}\n`);
    return;
  }
  if (!values.binding || !values.reference || !values['idempotency-id'] || !values['causation-id']
    || !['QA', 'LIVE'].includes(values.environment ?? '') || !['true', 'false'].includes(values.execute)) {
    throw new Error('Required preparation inputs are missing or invalid');
  }
  const parameters = prepareFnbR1Parameters({
    environment: values.environment as 'QA' | 'LIVE',
    reference: values.reference,
    idempotencyId: values['idempotency-id'],
    causationId: values['causation-id'],
    execute: values.execute === 'true',
  }, await readFile(values.binding, 'utf8'));
  process.stdout.write(`${JSON.stringify(parameters, null, 2)}\n`);
}

main().catch(() => {
  process.stderr.write(`${JSON.stringify({
    correlationId, causationId: correlationId,
    source: 'fnb-r1-preparation', severity: 'HIGH', timestamp: new Date().toISOString(),
    event: 'FNB_R1_PREPARATION_FAILED', paymentSubmitted: false,
    message: 'Check required arguments, protected binding access, routing, expiry, and environment. No request was prepared.',
  })}\n`);
  process.exitCode = 1;
});