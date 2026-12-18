import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parseDocument } from 'yaml';
import { z } from 'zod';

const source = readFileSync(
  resolve(__dirname, '../../../config/runbooks/RB-DEX-LIQUIDITY-SEED-001.yaml'),
  'utf8',
);
const document = parseDocument(source, { uniqueKeys: true });
const address = z.string().regex(/^0x[0-9a-fA-F]{40}$/);
const specification = z.object({
  runbookId: z.literal('RB-DEX-LIQUIDITY-SEED-001'),
  status: z.enum(['DRAFT', 'EXECUTED', 'EXECUTABLE']),
  confirmationPhrase: z.literal('CONFIRM RUNBOOK EXECUTION: RB-DEX-LIQUIDITY-SEED-001'),
  contract: z.object({
    movesMoney: z.literal(true),
    pnrPreflightRequired: z.literal(true),
    approvalEnvelopeRequired: z.literal(true),
    executionIntentRequired: z.literal(true),
    dryRunByDefault: z.literal(false),
    amendedBy: z.literal('owner-directive-2026-11-22'),
    executablePosture: z.literal('live-production'),
  }),
  topology: z.object({
    korechain_private_amm: z.object({
      pools: z.object({
        'KUSDv2-WETH': address,
        'KUSDv2-wKBTC': address,
        'KUSDv2-KSOVv2': address,
      }).strict(),
    }),
  }),
  phases: z.array(z.object({
    id: z.string().min(1),
    steps: z.array(z.string().min(1)).min(1),
  })).min(1),
  postConditions: z.array(z.string().min(1)).min(1),
});

test('DEX seed specification parses without YAML errors or duplicate keys', () => {
  expect(document.errors).toEqual([]);
});

test('DEX seed specification preserves textual steps, three pool addresses and existing gates', () => {
  const parsed = specification.parse(document.toJS());
  expect(parsed.topology.korechain_private_amm.pools['KUSDv2-KSOVv2'])
    .toBe('0x034855030BaB3694d53f828edb5D384990b0E0FC');
  expect(parsed.phases.map(phase => phase.id))
    .toEqual(['PREFLIGHT', 'ML_PROVISION', 'SEED', 'EVIDENCE']);
  expect(parsed.phases[0].steps).toContain(
    'Confirm opening price: kusdAmount : quoteAmount IS the price.',
  );
  expect(parsed.phases[3].steps).toContain('Record tx hashes, reserves, opening price, LP holder.');
});

test.each([
  ['missing pool separator', source.replace('KUSDv2-KSOVv2: "', 'KUSDv2-KSOVv2:"')],
  ['unquoted opening-price step', source.replace(
    '"Confirm opening price: kusdAmount : quoteAmount IS the price."',
    'Confirm opening price: kusdAmount : quoteAmount IS the price.',
  )],
])('rejects the previous malformed YAML: %s', (_name, malformed) => {
  expect(malformed).not.toBe(source);
  expect(parseDocument(malformed).errors.length).toBeGreaterThan(0);
});

test('rejects a mapping accidentally parsed instead of an instruction string', () => {
  const parsed = parseDocument(source);
  parsed.setIn(['phases', 0, 'steps', 0], { 'Verify quote-asset backing': 'independent evidence required' });
  expect(parsed.errors).toEqual([]);
  expect(specification.safeParse(parsed.toJS()).success).toBe(false);
});

test('executed lifecycle metadata never relaxes execution controls', () => {
  const parsed = parseDocument(source);
  parsed.setIn(['contract', 'approvalEnvelopeRequired'], false);
  expect(specification.safeParse(parsed.toJS()).success).toBe(false);
});
