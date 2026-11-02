import { z } from 'zod';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { id } from 'ethers';

export const GENESIS_MASTER_SEQUENCE_RUNBOOK_ID = 'RB-GENESIS-MASTER-SEQUENCE-001';

const hash = z.string().regex(/^[a-f0-9]{64}$/);
const address = z.string().regex(/^0x[0-9a-fA-F]{40}$/);
const bytes32 = z.string().regex(/^0x[0-9a-fA-F]{64}$/);

const parametersSchema = z.object({
  mode: z.enum(['EVALUATE', 'EXECUTE']),
  correlationId: z.string().uuid(),
  context: z.string().min(1),
  namespace: z.string().min(1),
  evidenceConfigMapName: z.string().min(1).default('estate-deploy-evidence'),
  roleMappingSha256: hash,
  monetaryDefinitionsSha256: hash,
  stageEvidence: z.record(
    z.enum(['1', '2', '3', '4', '6', '7', '8', '9', '11']),
    hash,
  ).default({}),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    requestedAction: z.literal('RUN_GENESIS_MASTER_SEQUENCE'),
    movesMoney: z.literal(true),
  }).strict(),
}).strict();

export type GenesisMasterSequenceParameters = z.infer<typeof parametersSchema>;

export function parseGenesisMasterSequenceParameters(
  correlationId: string, runbookId: string, parameters: Record<string, unknown>,
): GenesisMasterSequenceParameters {
  const parsed = parametersSchema.safeParse(parameters);
  if (runbookId !== GENESIS_MASTER_SEQUENCE_RUNBOOK_ID || !parsed.success
    || parsed.data.correlationId !== correlationId) {
    throw new Error('Invalid genesis master sequence parameters or correlation binding');
  }
  return parsed.data;
}

export type JsonRpc = (method: string, params: unknown[]) => Promise<unknown>;
export type GenesisMasterSequencePorts = {
  command: (program: string, args: string[]) => string;
  rpc: JsonRpc;
  evidence: (digest: string) => Buffer;
  evidencePath: (digest: string) => string;
  writeEvidence: (name: string, buffer: Buffer) => string;
  now: () => number;
};

function run(program: string, args: string[]): string {
  const result = spawnSync(program, args, { encoding: 'utf8', timeout: 660_000, maxBuffer: 8 * 1024 * 1024 });
  if (result.status !== 0) throw new Error(`${program} ${args[0] ?? ''} failed: ${(result.stderr ?? '').slice(0, 500)}`);
  return result.stdout;
}

function evidenceDirectory(): string {
  const directory = process.env['KORENET_EVIDENCE_DIR'];
  if (!directory) throw new Error('KoreNet evidence directory is required');
  return directory;
}

// Evidence files are written as `<label>-<digest16>.json` by stage runbooks;
// accept either that layout or a literal `<digest>.json` (same contract as
// korechainGenesisResetRunbook.resolveEvidencePath).
function resolveEvidencePath(digest: string): string {
  const directory = evidenceDirectory();
  if (!/^[a-f0-9]{64}$/.test(digest)) throw new Error('invalid evidence digest');
  const literal = join(directory, `${digest}.json`);
  try {
    readFileSync(literal);
    return literal;
  } catch {
    const suffix = `-${digest.slice(0, 16)}.json`;
    const match = readdirSync(directory).find(name => name.endsWith(suffix));
    if (!match) throw new Error(`no evidence file found for digest ${digest.slice(0, 16)}`);
    return join(directory, match);
  }
}

function defaults(correlationId: string): GenesisMasterSequencePorts {
  const rpcUrl = process.env['KORECHAIN_RPC_URL'];
  return {
    command: run,
    rpc: async (method, params) => {
      if (!rpcUrl) throw new Error('KORECHAIN_RPC_URL is required');
      if (!['eth_chainId', 'eth_getBlockByNumber', 'eth_getCode', 'eth_call'].includes(method)) {
        throw new Error('Genesis evaluation permits only read-only chain identity, code and state queries');
      }
      const response = await fetch(rpcUrl, {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'x-correlation-id': correlationId },
        body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
        redirect: 'error',
        signal: AbortSignal.timeout(30000),
      });
      if (!response.ok) throw new Error(`Genesis RPC HTTP ${response.status}`);
      const payload = await response.json() as { result?: unknown; error?: unknown };
      if (payload.error || !Object.prototype.hasOwnProperty.call(payload, 'result')) {
        throw new Error(`${method} failed or returned no result`);
      }
      return payload.result;
    },
    evidence: digest => {
      const buffer = readFileSync(resolveEvidencePath(digest));
      if (buffer.length > 512 * 1024 * 1024) throw new Error('evidence exceeds limit');
      return buffer;
    },
    evidencePath: digest => resolveEvidencePath(digest),
    writeEvidence: (name, buffer) => {
      if (!/^[a-z0-9-]{3,64}$/.test(name)) throw new Error('invalid evidence name');
      const path = join(evidenceDirectory(), `${name}.json`);
      writeFileSync(path, buffer);
      return path;
    },
    now: Date.now,
  };
}

function kubectl(ports: GenesisMasterSequencePorts, input: GenesisMasterSequenceParameters, args: string[]): string {
  return ports.command('kubectl', ['--context', input.context, '-n', input.namespace, ...args]);
}

function verifiedEvidence(ports: GenesisMasterSequencePorts, digest: string): unknown {
  const raw = ports.evidence(digest);
  if (createHash('sha256').update(raw).digest('hex') !== digest) throw new Error('evidence hash mismatch');
  return JSON.parse(raw.toString('utf8'));
}

const roleMappingSchema = z.object({
  version: z.string().min(1),
  sequenceId: z.literal(GENESIS_MASTER_SEQUENCE_RUNBOOK_ID),
  chainId: z.literal(7777),
  roleIds: z.record(z.string().min(1), bytes32),
  principals: z.record(z.string().min(1), z.object({ address, description: z.string().optional() }).strict()),
  onChainBindings: z.array(z.object({
    contract: z.string().min(1),
    address,
    role: z.string().min(1),
    holder: z.string().min(1),
  }).strict()).min(1),
}).passthrough();

const monetarySchema = z.object({
  version: z.string().min(1),
  sequenceId: z.literal(GENESIS_MASTER_SEQUENCE_RUNBOOK_ID),
  chainId: z.literal(7777),
  genesisBlockHash: bytes32,
  'x-superseded': z.never().optional(),
  reserveModel: z.object({
    reserveRatioBps: z.number().int().positive(),
    verifySelectors: z.record(z.string().min(4), z.string().regex(/^0x[0-9a-fA-F]{8}$/)),
  }).passthrough(),
  layers: z.array(z.object({
    layer: z.enum(['M0', 'M1', 'M2', 'M3', 'M4']),
    currency: z.object({ status: z.literal('OWNER_INPUT_REQUIRED').optional(), symbol: z.string().optional(), decimals: z.number().int().optional() }).passthrough(),
    carrier: z.union([z.string(), z.object({
      contract: z.string(), address, runtimeCodeSha256: hash.optional(),
    }).passthrough()]).optional(),
    supply: z.object({
      status: z.enum(['VERIFIED_ON_CHAIN', 'OWNER_INPUT_REQUIRED', 'SIGNAL_LAYER', 'PENDING_INSTRUMENT_DEFINITION']),
      expectedBaseUnits: z.string().regex(/^[0-9]+$/).optional(),
      genesisSeedBaseUnits: z.string().regex(/^[0-9]+$/).optional(),
      postAllocationReservesBaseUnits: z.string().regex(/^[0-9]+$/).optional(),
      ceremonialSupplyBaseUnits: z.string().regex(/^[0-9]+$/).optional(),
      expectedCirculatingBaseUnits: z.string().regex(/^[0-9]+$/).optional(),
      counterBypassedHoldings: z.array(z.object({
        amountBaseUnits: z.string().regex(/^[0-9]+$/),
      }).passthrough()).optional(),
      baselineBlockNumber: z.number().int().nonnegative().safe().optional(),
    }).passthrough(),
  }).passthrough()).length(5),
}).passthrough().refine(value => new Set(value.layers.map(layer => layer.layer)).size === 5, {
  message: 'Exactly one definition for each monetary layer M0-M4 is required',
});

const HAS_ROLE = '0x91d14854'; // hasRole(bytes32,address)

async function call(ports: GenesisMasterSequencePorts, to: string, data: string, block: string): Promise<unknown> {
  return ports.rpc('eth_call', [{ to, data }, block]);
}

async function hasRole(
  ports: GenesisMasterSequencePorts, contract: string, role: string, account: string, block: string,
): Promise<boolean> {
  const raw = await call(
    ports, contract,
    HAS_ROLE + role.slice(2).toLowerCase() + account.slice(2).toLowerCase().padStart(64, '0'),
    block,
  );
  if (typeof raw !== 'string' || !/^0x[0-9a-fA-F]{64}$/.test(raw)
      || ![0n, 1n].includes(BigInt(raw))) throw new Error('Invalid hasRole ABI response');
  return BigInt(raw) === 1n;
}

async function codeSha256(ports: GenesisMasterSequencePorts, contract: string, block: string): Promise<string> {
  const code = await ports.rpc('eth_getCode', [contract, block]);
  if (typeof code !== 'string' || !/^0x(?:[0-9a-fA-F]{2})+$/.test(code)) {
    throw new Error(`no contract code at ${contract}`);
  }
  return createHash('sha256').update(Buffer.from(code.slice(2), 'hex')).digest('hex');
}

async function uint256(ports: GenesisMasterSequencePorts, contract: string, selector: string, block: string): Promise<bigint> {
  const raw = await call(ports, contract, selector, block);
  if (typeof raw !== 'string' || !/^0x[0-9a-fA-F]{64}$/.test(raw)) {
    throw new Error(`Invalid uint256 ABI response for ${selector}`);
  }
  return BigInt(raw);
}

const blockSchema = z.object({
  number: z.string().regex(/^0x[0-9a-fA-F]+$/),
  hash: bytes32,
}).passthrough();

async function chainSnapshot(ports: GenesisMasterSequencePorts, monetary: z.infer<typeof monetarySchema>) {
  const chainId = await ports.rpc('eth_chainId', []);
  if (typeof chainId !== 'string' || !/^0x[0-9a-fA-F]+$/.test(chainId)
      || BigInt(chainId) !== BigInt(monetary.chainId)) throw new Error('Canonical chain ID mismatch');
  const genesis = blockSchema.parse(await ports.rpc('eth_getBlockByNumber', ['0x0', false]));
  if (BigInt(genesis.number) !== 0n || genesis.hash.toLowerCase() !== monetary.genesisBlockHash.toLowerCase()) {
    throw new Error('Canonical genesis hash mismatch; refusing stale-chain verification');
  }
  const head = blockSchema.parse(await ports.rpc('eth_getBlockByNumber', ['latest', false]));
  const number = Number(BigInt(head.number));
  if (!Number.isSafeInteger(number)) throw new Error('Chain head exceeds supported safe block range');
  return { block: head.number, number, hash: head.hash, genesisHash: genesis.hash, chainId: monetary.chainId };
}

type LayerVerification = {
  layer: string; status: string; expectedBaseUnits?: string; observedBaseUnits?: string;
  snapshotBaseUnits?: string; baselineBlockNumber?: number;
  tokenSupplyBaseUnits?: string; declaredCeremonialBaseUnits?: string;
};

type MonetaryDefinitions = z.infer<typeof monetarySchema>;
type MonetaryLayer = MonetaryDefinitions['layers'][number];

function tokenCarrier(layer: MonetaryLayer) {
  if (!layer.carrier || typeof layer.carrier === 'string' || !layer.carrier.runtimeCodeSha256) {
    throw new Error(`${layer.layer} requires an explicit carrier address and runtime code hash`);
  }
  return { ...layer.carrier, runtimeCodeSha256: layer.carrier.runtimeCodeSha256 };
}

async function verifyMonetaryLayers(
  ports: GenesisMasterSequencePorts,
  monetary: MonetaryDefinitions,
  controller: string,
  block: string,
  head: number,
): Promise<{ layers: LayerVerification[]; pendingOwnerInputs: string[]; reconciliationIssues: string[] }> {
  const selectors = monetary.reserveModel.verifySelectors;
  const required = ['m0SovereignReserves()', 'genesisSeedComplete()', 'm1Circulating()', 'm1TotalMinted()', 'reserveRatioBps()', 'totalSupply()', 'decimals()'];
  for (const name of required) {
    if (selectors[name]?.toLowerCase() !== id(name).slice(0, 10)) {
      throw new Error(`Monetary definitions contain a missing or invalid selector for ${name}`);
    }
  }
  const ratio = await uint256(ports, controller, selectors['reserveRatioBps()'], block);
  if (ratio !== BigInt(monetary.reserveModel.reserveRatioBps)) {
    throw new Error(`reserveRatioBps ${ratio} != declared ${monetary.reserveModel.reserveRatioBps}`);
  }

  const layers: LayerVerification[] = [];
  const pendingOwnerInputs: string[] = [];
  const reconciliationIssues: string[] = [];
  for (const layer of monetary.layers) {
    if (['M0', 'M1', 'M2'].includes(layer.layer) && layer.supply.status !== 'VERIFIED_ON_CHAIN') {
      throw new Error(`${layer.layer} core monetary verification cannot be replaced with a reporting-only status`);
    }
    const expected = layer.supply.expectedBaseUnits
      ?? (layer.layer === 'M0' ? layer.supply.postAllocationReservesBaseUnits : undefined);
    if (layer.supply.status === 'OWNER_INPUT_REQUIRED' || layer.supply.status === 'PENDING_INSTRUMENT_DEFINITION') {
      if (expected !== undefined) throw new Error(`${layer.layer} declares OWNER_INPUT_REQUIRED but carries a supply figure`);
      layers.push({ layer: layer.layer, status: layer.supply.status });
      pendingOwnerInputs.push(layer.layer);
      if (layer.supply.status === 'PENDING_INSTRUMENT_DEFINITION') {
        reconciliationIssues.push(`${layer.layer} instrument definition and issued-series reporting require review`);
      }
      continue;
    }
    if (layer.supply.status === 'SIGNAL_LAYER') {
      // Owner-defined signal layer (M3 institutional / M4 total liquidity):
      // no minted supply is expected, and any asserted figure still fails closed.
      if (expected !== undefined) throw new Error(`${layer.layer} declares SIGNAL_LAYER but carries a supply figure`);
      layers.push({ layer: layer.layer, status: 'SIGNAL_LAYER' });
      continue;
    }
    let observed: bigint;
    if (layer.layer === 'M0') {
      observed = await uint256(ports, controller, selectors['m0SovereignReserves()'], block);
      const seeded = await uint256(ports, controller, selectors['genesisSeedComplete()'], block);
      if (seeded !== BigInt(1)) throw new Error('M0 genesisSeedComplete is false');
      if (layer.supply.genesisSeedBaseUnits !== undefined) {
        const seed = await uint256(ports, controller, id('genesisM0Amount()').slice(0, 10), block);
        if (seed !== BigInt(layer.supply.genesisSeedBaseUnits)) throw new Error('M0 original genesis seed amount mismatch');
      }
      const m1 = await uint256(ports, controller, selectors['m1Circulating()'], block);
      if (m1 * BigInt(10000) > observed * ratio) throw new Error('reserve-ratio invariant violated on-chain');
    } else if (layer.layer === 'M1') {
      observed = await uint256(ports, controller, selectors['m1Circulating()'], block);
      const minted = await uint256(ports, controller, selectors['m1TotalMinted()'], block);
      const burned = await uint256(ports, controller, id('m1TotalBurned()').slice(0, 10), block);
      if (burned > minted || minted - burned !== observed) throw new Error('M1 minted-minus-burned accounting mismatch');
      const carrier = tokenCarrier(layer);
      const bound = await uint256(ports, controller, id('m1Token()').slice(0, 10), block);
      if (bound !== BigInt(carrier.address)) throw new Error('Controller M1 token binding mismatch');
      const sha = await codeSha256(ports, carrier.address, block);
      if (sha !== carrier.runtimeCodeSha256) throw new Error(`M1 runtime code hash mismatch at ${carrier.address}`);
      const tokenSupply = await uint256(ports, carrier.address, selectors['totalSupply()'], block);
      const ceremony = BigInt(layer.supply.ceremonialSupplyBaseUnits ?? '0');
      const declaredOutsideController = layer.supply.counterBypassedHoldings?.reduce(
        (total, holding) => total + BigInt(holding.amountBaseUnits), 0n) ?? ceremony;
      if (tokenSupply !== observed + declaredOutsideController) {
        reconciliationIssues.push('M1 token supply differs from controller circulating supply plus declared ceremonial amount');
      }
      const reserves = await uint256(ports, controller, selectors['m0SovereignReserves()'], block);
      if (tokenSupply * 10000n > reserves * ratio) throw new Error('M1 token supply exceeds reserve capacity');
      if (await uint256(ports, carrier.address, selectors['decimals()'], block) !== BigInt(layer.currency.decimals ?? 6)) {
        throw new Error('M1 decimals mismatch');
      }
      layers.push({ layer: layer.layer, status: tokenSupply === observed + ceremony
        ? 'VERIFIED_ON_CHAIN' : 'RECONCILIATION_REQUIRED', expectedBaseUnits: expected,
      observedBaseUnits: observed.toString(), tokenSupplyBaseUnits: tokenSupply.toString(),
      declaredCeremonialBaseUnits: ceremony.toString() });
    } else if (layer.layer === 'M2') {
      const carrier = tokenCarrier(layer);
      const sha = await codeSha256(ports, carrier.address, block);
      if (sha !== carrier.runtimeCodeSha256) throw new Error(`M2 runtime code hash mismatch at ${carrier.address}`);
      observed = await uint256(ports, carrier.address, selectors['totalSupply()'], block);
      if (await uint256(ports, carrier.address, selectors['decimals()'], block) !== BigInt(layer.currency.decimals ?? 6)) {
        throw new Error('M2 decimals mismatch');
      }
    } else {
      throw new Error(`${layer.layer} cannot be VERIFIED_ON_CHAIN — reporting aggregates require owner-supplied definitions`);
    }
    const compareTarget = layer.layer === 'M1' ? layer.supply.expectedCirculatingBaseUnits ?? expected : expected;
    if (compareTarget === undefined) throw new Error(`${layer.layer} has no explicit supply baseline`);
    let baseline = observed;
    if (layer.supply.baselineBlockNumber !== undefined) {
      if (layer.layer !== 'M2') throw new Error('Historical supply baseline currently supported only for M2');
      if (layer.supply.baselineBlockNumber > head) throw new Error('Supply baseline is beyond the pinned chain head');
      baseline = await uint256(ports, tokenCarrier(layer).address, selectors['totalSupply()'],
        `0x${layer.supply.baselineBlockNumber.toString(16)}`);
    if (observed !== BigInt(expected!)) {
      throw new Error(`${layer.layer} observed ${observed} != declared ${expected}`);
    }
    if (baseline !== BigInt(compareTarget)) {
      reconciliationIssues.push(`${layer.layer} observed supply differs from the declared baseline; review rather than rewrite balances`);
    }
    const existing = layers.find(entry => entry.layer === layer.layer);
    const status = baseline === BigInt(compareTarget) && existing?.status !== 'RECONCILIATION_REQUIRED'
      ? 'VERIFIED_ON_CHAIN' : 'RECONCILIATION_REQUIRED';
    if (existing) existing.status = status;
    else layers.push({ layer: layer.layer, status, expectedBaseUnits: compareTarget, observedBaseUnits: baseline.toString(),
      ...(layer.supply.baselineBlockNumber !== undefined ? {
        baselineBlockNumber: layer.supply.baselineBlockNumber, snapshotBaseUnits: observed.toString(),
      } : {}) });
  }
  return { layers, pendingOwnerInputs, reconciliationIssues };
}

async function verifyRoleMappings(
  ports: GenesisMasterSequencePorts,
  mapping: z.infer<typeof roleMappingSchema>,
  block: string,
): Promise<{ verified: number }> {
  let verified = 0;
  for (const binding of mapping.onChainBindings) {
    const role = mapping.roleIds[binding.role];
    if (!role) throw new Error(`role ${binding.role} on ${binding.contract} has no declared roleId`);
    const holder = mapping.principals[binding.holder];
    if (!holder) throw new Error(`holder ${binding.holder} on ${binding.contract} has no declared principal`);
    if (!await hasRole(ports, binding.address, role, holder.address, block)) {
      throw new Error(`${binding.contract} ${binding.role} is not held by declared ${binding.holder}`);
    }
    verified += 1;
  }
  return { verified };
}

type DeployedContractMap = Record<string, { address: string; runtimeCodeSha256: string }>;

async function loadDeployEvidence(
  ports: GenesisMasterSequencePorts,
  input: GenesisMasterSequenceParameters,
): Promise<{ contracts: DeployedContractMap; keys: string[] }> {
  const raw = kubectl(ports, input, ['get', 'configmap', input.evidenceConfigMapName, '-o', 'json']);
  const data = z.object({ data: z.record(z.string(), z.string()) }).parse(JSON.parse(raw)).data;
  const contracts = z.record(z.string(), z.object({
    address, deployTxHash: z.string().regex(/^0x[0-9a-fA-F]{64}$/), runtimeCodeSha256: hash,
  }).strict()).parse(JSON.parse(data['deployedContracts'] ?? '{}'));
  return { contracts, keys: Object.keys(data) };
}

export type GenesisStageState = {
  order: number;
  runbookId?: string;
  name: string;
  status: 'EVIDENCED' | 'VERIFIED_ON_CHAIN' | 'PENDING' | 'OWNER_GATED';
  detail: string;
  evidenceDigest?: string;
};

export type GenesisMasterSequenceResult = {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number;
  stdoutTail: string;
  stderrTail: string;
};

const STAGE_DEFS = [
  { order: 1, runbookId: 'RB-KORENET-DATA-PRESERVE-001', name: 'preserve Postgres state into evidence', gated: false },
  { order: 2, runbookId: 'RB-KORENET-OMEGAFINAL-MIGRATION-001', name: 'migrate to OmegaFinal structures', gated: false },
  { order: 3, runbookId: 'RB-KORECHAIN-EVIDENCE-ARCHIVE-001', name: 'archive prior KoreChain state', gated: false },
  { order: 4, runbookId: 'RB-KORECHAIN-GENESIS-RESET-001', name: 'reset KoreChain genesis (chainId 7777)', gated: false },
  { order: 5, runbookId: 'RB-KORECHAIN-MONETARY-REDEPLOY-001', name: 'monetary layer redeploy (blocks 1-5)', gated: false },
  { order: 6, runbookId: 'RB-BLOCK07-SOVEREIGN-CEREMONY-001', name: 'block 07 sovereign ceremony', gated: true },
  { order: 7, runbookId: 'RB-BLOCK07-CANONICAL-VERIFY-001', name: 'block 07 canonical verification', gated: false },
  { order: 8, runbookId: 'RB-KORECHAIN-CONTRACT-REGISTRY-001', name: 'contract registry repoint', gated: false },
  { order: 9, runbookId: undefined, name: 'sovereign attestation and unification', gated: true },
  { order: 10, runbookId: 'RB-KORECHAIN-MONETARY-REDEPLOY-001', name: 'estate phases 1-7 deploy', gated: false },
  { order: 11, runbookId: 'RB-CSRB-DISBURSEMENT-001', name: 'CSRB disbursement + bank-vault seeding', gated: true },
  { order: 12, runbookId: undefined, name: 'cloud cutover and fleet autonomy', gated: false },
] as const;

export async function dispatchGenesisMasterSequenceRunbook(
  correlationId: string, runbookId: string, parameters: Record<string, unknown>,
  ports: GenesisMasterSequencePorts = defaults(correlationId),
): Promise<GenesisMasterSequenceResult> {
  try {
    const input = parseGenesisMasterSequenceParameters(correlationId, runbookId, parameters);

    const roleMapping = roleMappingSchema.parse(verifiedEvidence(ports, input.roleMappingSha256));
    const monetary = monetarySchema.parse(verifiedEvidence(ports, input.monetaryDefinitionsSha256));

    const controller = roleMapping.principals['MONETARY_LAYER_V2']?.address;
    const timelock = roleMapping.principals['KORE_TIMELOCK']?.address;
    if (!controller || !timelock) throw new Error('Reviewed monetary controller and timelock principals are required');
    const m1 = monetary.layers.find(layer => layer.layer === 'M1');
    const m2 = monetary.layers.find(layer => layer.layer === 'M2');
    if (!m1 || !m2) throw new Error('M1 and M2 definitions required');
    const expectedCore: Record<string, string> = {
      KoreStableV2: tokenCarrier(m1).address,
      KoreSovereignV2: tokenCarrier(m2).address,
      MonetaryLayerV2: controller,
      KoreTimelock: timelock,
    };
    for (const binding of roleMapping.onChainBindings) {
      const expected = expectedCore[binding.contract];
      if (expected && binding.address.toLowerCase() !== expected.toLowerCase()) {
        throw new Error(`Role mapping and monetary definition disagree for ${binding.contract}`);
      }
    }
    const snapshot = await chainSnapshot(ports, monetary);
    const head = snapshot.number;
    const roleResult = await verifyRoleMappings(ports, roleMapping, snapshot.block);
    const monetaryResult = await verifyMonetaryLayers(ports, monetary, controller, snapshot.block, head);
    const deployEvidence = await loadDeployEvidence(ports, input);

    const stages: GenesisStageState[] = [];
    const evidenceFor = (order: number): string | undefined =>
      input.stageEvidence[String(order) as keyof typeof input.stageEvidence];
    const hasEvidenceDigest = (order: number): string | undefined => {
      const digest = evidenceFor(order);
      if (!digest) return undefined;
      verifiedEvidence(ports, digest); // fails closed on hash mismatch / missing file
      return digest;
    };

    // Stage 1-4 + owner-gated ceremony stages are evidenced by sealed digests only.
    for (const def of STAGE_DEFS) {
      const order = def.order;
      if ([1, 2, 3, 6, 7, 9, 11].includes(order)) {
        const digest = hasEvidenceDigest(order);
        stages.push({
          order, runbookId: def.runbookId, name: def.name,
          status: digest ? 'EVIDENCED' : (def.gated ? 'OWNER_GATED' : 'PENDING'),
          detail: digest ? `evidence digest ${digest.slice(0, 16)}… verified byte-exact`
            : (def.gated ? 'awaiting sealed ceremony/evidence artifact — fail-closed' : 'no sealed evidence supplied'),
          evidenceDigest: digest,
        });
        continue;
      }
      if (order === 4) {
        if (head < 14) {
          stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'PENDING', detail: `chain head ${head} below anchor window end` });
          continue;
        }
        stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'VERIFIED_ON_CHAIN', detail: `Declared genesis and chainId verified at pinned head ${head}; ceremony evidence is evaluated separately` });
        continue;
      }
      if (order === 5) {
        const core = Object.keys(expectedCore);
        const missing = core.filter(n => !deployEvidence.contracts[n]);
        if (missing.length > 0) {
          stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'PENDING', detail: `evidence CM missing ${missing.join(',')}` });
          continue;
        }
        if (head < 5) {
          stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'PENDING', detail: 'Pinned head has not reached early deployment window end block5' });
          continue;
        }
        for (const n of core) {
          if (deployEvidence.contracts[n].address.toLowerCase() !== expectedCore[n].toLowerCase()) {
            throw new Error(`${n} deployment evidence points to a different monetary contract`);
          }
          const sha = await codeSha256(ports, deployEvidence.contracts[n].address, snapshot.block);
          if (sha !== deployEvidence.contracts[n].runtimeCodeSha256) {
            throw new Error(`${n} runtime code drifted from deploy evidence`);
          }
          const earlySha = await codeSha256(ports, deployEvidence.contracts[n].address, '0x5');
          if (earlySha !== deployEvidence.contracts[n].runtimeCodeSha256) {
            throw new Error(`${n} runtime code was not verified in historical deployment window ending block5`);
          }
        }
        stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'VERIFIED_ON_CHAIN', detail: `4 core contract addresses and code hashes verified at historical block5 and pinned block ${head}; reserve initialization is checked separately` });
        continue;
      }
      if (order === 8) {
        const digest = hasEvidenceDigest(8);
        if (digest) {
          stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'EVIDENCED', detail: 'registry compare-and-swap receipt verified', evidenceDigest: digest });
        } else {
          stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'PENDING', detail: 'no sealed evidence supplied' });
        }
        continue;
      }
      if (order === 10) {
        const count = Object.keys(deployEvidence.contracts).length;
        if (count >= 30) {
          stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'VERIFIED_ON_CHAIN', detail: `${count} estate contracts sealed in deploy evidence` });
        } else {
          stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'PENDING', detail: `only ${count} estate contracts evidenced` });
        }
        continue;
      }
      // order 12
      const rollout = kubectl(ports, input, ['--namespace', 'default', 'rollout', 'status', 'deploy/korenet-koreorchestrator', '--timeout=60s']);
      const ready = rollout.includes('successfully rolled out');
      stages.push({ order, runbookId: def.runbookId, name: def.name, status: ready ? 'VERIFIED_ON_CHAIN' : 'PENDING', detail: rollout.trim().slice(0, 200) });
    }

    // Invariant: evidence chain must be ordered — no stage may be complete while an earlier stage is pending.
    const firstIncomplete = stages.find(s => s.status === 'PENDING' || s.status === 'OWNER_GATED');
    const outOfOrder = firstIncomplete
      ? stages.filter(s => s.order > firstIncomplete!.order && (s.status === 'EVIDENCED' || s.status === 'VERIFIED_ON_CHAIN'))
      : [];
    const blockers: string[] = [...monetaryResult.reconciliationIssues];
    if (outOfOrder.length > 0) {
      blockers.push(`Evidence-chain violation: stages ${outOfOrder.map(s => s.order).join(',')} complete while stage ${firstIncomplete!.order} is ${firstIncomplete!.status}`);
    }
    const completedStages = stages.filter(s => s.status === 'EVIDENCED' || s.status === 'VERIFIED_ON_CHAIN').length;
    const sequenceStatus = completedStages === stages.length && blockers.length === 0
      ? 'SEQUENCE_COMPLETE' : 'BLOCKED';

    const finalBlock = blockSchema.parse(await ports.rpc('eth_getBlockByNumber', [snapshot.block, false]));
    if (BigInt(finalBlock.number) !== BigInt(snapshot.block)
        || finalBlock.hash.toLowerCase() !== snapshot.hash.toLowerCase()) {
      throw new Error('Pinned block changed during Genesis verification');
    }
    const evaluatedAt = new Date(ports.now()).toISOString();
    const verdict = {
      eventType: 'genesis.masterSequence.evaluated',
      correlationId, causationId: correlationId, timestampUtc: evaluatedAt,
      runbookId, sequenceStatus,
      childExecutionPerformed: false,
      roleMappingsVerified: roleResult.verified,
      monetaryLayers: monetaryResult.layers,
      pendingOwnerInputs: monetaryResult.pendingOwnerInputs,
      chainSnapshot: snapshot,
      stages, completedStages, totalStages: stages.length,
      blockers, headBlock: head, evaluatedAt,
      mode: input.execute ? 'EXECUTE' : input.mode,
    };

    if (input.execute && input.mode === 'EXECUTE') {
      const buffer = Buffer.from(JSON.stringify(verdict, null, 2));
      const digest = createHash('sha256').update(buffer).digest('hex');
      ports.writeEvidence(`genesis-master-sequence-${digest.slice(0, 16)}`, buffer);
      (verdict as Record<string, unknown>)['sealedEvidenceDigest'] = digest;
    }

    return {
      status: 'COMPLETED', exitCode: 0,
      stdoutTail: JSON.stringify(verdict),
      stderrTail: '',
    };
  } catch (error: unknown) {
    return {
      status: 'FAILED', exitCode: 1,
      stdoutTail: JSON.stringify({
        eventType: 'genesis.masterSequence.failed', correlationId,
        causationId: correlationId, timestampUtc: new Date(ports.now()).toISOString(), severity: 'CRITICAL',
      }),
      stderrTail: error instanceof Error ? error.message : 'Genesis master sequence evaluation failed',
    };
  }
}
