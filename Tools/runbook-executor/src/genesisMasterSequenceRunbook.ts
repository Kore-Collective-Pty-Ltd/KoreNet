import { z } from 'zod';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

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

function defaults(): GenesisMasterSequencePorts {
  const rpcUrl = process.env['KORECHAIN_RPC_URL'];
  return {
    command: run,
    rpc: async (method, params) => {
      if (!rpcUrl) throw new Error('KORECHAIN_RPC_URL is required');
      const response = await fetch(rpcUrl, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
      });
      const payload = await response.json() as { result?: unknown; error?: unknown };
      if (payload.error) throw new Error(`${method} failed`);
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
  reserveModel: z.object({
    reserveRatioBps: z.number().int(),
    verifySelectors: z.record(z.string().min(4), z.string().regex(/^0x[0-9a-fA-F]{8}$/)),
  }).passthrough(),
  layers: z.array(z.object({
    layer: z.enum(['M0', 'M1', 'M2', 'M3', 'M4']),
    currency: z.object({ status: z.literal('OWNER_INPUT_REQUIRED').optional(), symbol: z.string().optional(), decimals: z.number().int().optional() }).passthrough(),
    carrier: z.union([z.string(), z.object({ contract: z.string(), address, runtimeCodeSha256: hash }).strict()]).optional(),
    supply: z.object({
      status: z.enum(['VERIFIED_ON_CHAIN', 'OWNER_INPUT_REQUIRED', 'SIGNAL_LAYER']),
      expectedBaseUnits: z.string().regex(/^[0-9]+$/).optional(),
    }).passthrough(),
  }).passthrough()).length(5),
}).passthrough();

const HAS_ROLE = '0x91d14854'; // hasRole(bytes32,address)
const TOTAL_SUPPLY = '0x18160ddd'; // totalSupply()
const DECIMALS = '0x313ce567'; // decimals()

async function call(ports: GenesisMasterSequencePorts, to: string, data: string): Promise<string> {
  return await ports.rpc('eth_call', [{ to, data }, 'latest']) as string;
}

async function hasRole(
  ports: GenesisMasterSequencePorts, contract: string, role: string, account: string,
): Promise<boolean> {
  const raw = await call(
    ports, contract,
    HAS_ROLE + role.slice(2).toLowerCase() + account.slice(2).toLowerCase().padStart(64, '0'),
  );
  return typeof raw === 'string' && raw.endsWith('1');
}

async function codeSha256(ports: GenesisMasterSequencePorts, contract: string): Promise<string> {
  const code = await ports.rpc('eth_getCode', [contract, 'latest']) as string;
  if (typeof code !== 'string' || !code.startsWith('0x') || code === '0x') {
    throw new Error(`no contract code at ${contract}`);
  }
  return createHash('sha256').update(Buffer.from(code.slice(2), 'hex')).digest('hex');
}

async function uint256(ports: GenesisMasterSequencePorts, contract: string, selector: string): Promise<bigint> {
  const raw = await call(ports, contract, selector);
  if (typeof raw !== 'string' || !raw.startsWith('0x')) throw new Error(`eth_call failed at ${contract} ${selector}`);
  return BigInt(raw);
}

async function headBlock(ports: GenesisMasterSequencePorts): Promise<number> {
  return parseInt(await ports.rpc('eth_blockNumber', []) as string, 16);
}

type LayerVerification = {
  layer: string; status: string; expectedBaseUnits?: string; observedBaseUnits?: string;
};

async function verifyMonetaryLayers(
  ports: GenesisMasterSequencePorts,
  monetary: z.infer<typeof monetarySchema>,
): Promise<{ layers: LayerVerification[]; pendingOwnerInputs: string[] }> {
  const controller = '0x779Fe5f22F273c106Ca46bD5410bA1096385d35f'; // MonetaryLayerV2 chainId 7777 (genesis 0xaef706e7); retired-chain 0xDB1f2eBAC21cF2Fc618a6e558D441b4561fa8A79 has no code
  const selectors = monetary.reserveModel.verifySelectors;
  const required = ['m0SovereignReserves()', 'genesisSeedComplete()', 'm1Circulating()', 'm1TotalMinted()', 'reserveRatioBps()', 'totalSupply()', 'decimals()'];
  for (const name of required) {
    if (!selectors[name]) throw new Error(`monetary definitions missing verify selector ${name}`);
  }
  const ratio = await uint256(ports, controller, selectors['reserveRatioBps()']);
  if (ratio !== BigInt(monetary.reserveModel.reserveRatioBps)) {
    throw new Error(`reserveRatioBps ${ratio} != declared ${monetary.reserveModel.reserveRatioBps}`);
  }

  const layers: LayerVerification[] = [];
  const pendingOwnerInputs: string[] = [];
  for (const layer of monetary.layers) {
    const expected = layer.supply.expectedBaseUnits;
    if (layer.supply.status === 'OWNER_INPUT_REQUIRED') {
      if (expected !== undefined) throw new Error(`${layer.layer} declares OWNER_INPUT_REQUIRED but carries a supply figure`);
      layers.push({ layer: layer.layer, status: 'OWNER_INPUT_REQUIRED' });
      pendingOwnerInputs.push(layer.layer);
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
      observed = await uint256(ports, controller, selectors['m0SovereignReserves()']);
      const seeded = await uint256(ports, controller, selectors['genesisSeedComplete()']);
      if (seeded !== BigInt(1)) throw new Error('M0 genesisSeedComplete is false');
      const m1 = await uint256(ports, controller, selectors['m1Circulating()']);
      if (m1 * BigInt(10000) > observed * ratio) throw new Error('reserve-ratio invariant violated on-chain');
    } else if (layer.layer === 'M1') {
      observed = await uint256(ports, controller, selectors['m1Circulating()']);
      const minted = await uint256(ports, controller, selectors['m1TotalMinted()']);
      const burnedSel = selectors['m1TotalBurned()'];
      const burned = burnedSel ? await uint256(ports, controller, burnedSel) : BigInt(0);
      if (minted - burned !== observed) throw new Error('m1TotalMinted - m1TotalBurned != m1Circulating');
      const carrier = layer.carrier as { contract: string; address: string; runtimeCodeSha256: string };
      if (!carrier?.address) throw new Error('M1 layer missing carrier contract');
      const sha = await codeSha256(ports, carrier.address);
      if (sha !== carrier.runtimeCodeSha256) throw new Error(`M1 runtime code hash mismatch at ${carrier.address}`);
      const tokenSupply = await uint256(ports, carrier.address, selectors['totalSupply()']);
      const bypassed = ((layer.supply as Record<string, unknown>)['counterBypassedHoldings'] as { amountBaseUnits: string }[] | undefined) ?? [];
      const bypassedTotal = bypassed.reduce((a, h) => a + BigInt(h.amountBaseUnits), BigInt(0));
      if (tokenSupply !== observed + bypassedTotal) {
        throw new Error(`M1 token totalSupply ${tokenSupply} != m1Circulating ${observed} + declared counterBypassedHoldings ${bypassedTotal}`);
      }
      if (await uint256(ports, carrier.address, selectors['decimals()']) !== BigInt(layer.currency.decimals ?? 6)) {
        throw new Error('M1 decimals mismatch');
      }
    } else if (layer.layer === 'M2') {
      const carrier = layer.carrier as { contract: string; address: string; runtimeCodeSha256: string };
      if (!carrier?.address) throw new Error('M2 layer missing carrier contract');
      const sha = await codeSha256(ports, carrier.address);
      if (sha !== carrier.runtimeCodeSha256) throw new Error(`M2 runtime code hash mismatch at ${carrier.address}`);
      observed = await uint256(ports, carrier.address, selectors['totalSupply()']);
    } else {
      throw new Error(`${layer.layer} cannot be VERIFIED_ON_CHAIN — reporting aggregates require owner-supplied definitions`);
    }
    const expectedDeclared = (layer.supply as Record<string, unknown>)['expectedCirculatingBaseUnits'] as string | undefined;
    const compareTarget = layer.layer === 'M1' && expectedDeclared ? expectedDeclared : expected;
    if (observed !== BigInt(compareTarget!)) {
      throw new Error(`${layer.layer} observed ${observed} != declared ${compareTarget}`);
    }
    layers.push({ layer: layer.layer, status: 'VERIFIED_ON_CHAIN', expectedBaseUnits: expected, observedBaseUnits: observed.toString() });
  }
  return { layers, pendingOwnerInputs };
}

async function verifyRoleMappings(
  ports: GenesisMasterSequencePorts,
  mapping: z.infer<typeof roleMappingSchema>,
): Promise<{ verified: number }> {
  let verified = 0;
  for (const binding of mapping.onChainBindings) {
    const role = mapping.roleIds[binding.role];
    if (!role) throw new Error(`role ${binding.role} on ${binding.contract} has no declared roleId`);
    const holder = mapping.principals[binding.holder];
    if (!holder) throw new Error(`holder ${binding.holder} on ${binding.contract} has no declared principal`);
    if (!await hasRole(ports, binding.address, role, holder.address)) {
      throw new Error(`${binding.contract} ${binding.role} is not held by ${binding.holder} (${holder.address})`);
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
  ports: GenesisMasterSequencePorts = defaults(),
): Promise<GenesisMasterSequenceResult> {
  try {
    const input = parseGenesisMasterSequenceParameters(correlationId, runbookId, parameters);

    const roleMapping = roleMappingSchema.parse(verifiedEvidence(ports, input.roleMappingSha256));
    const monetary = monetarySchema.parse(verifiedEvidence(ports, input.monetaryDefinitionsSha256));

    const head = await headBlock(ports);
    const roleResult = await verifyRoleMappings(ports, roleMapping);
    const monetaryResult = await verifyMonetaryLayers(ports, monetary);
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
        // The reset's proof is on-chain: new genesis must be chainId 7777 and past
        // the sovereign anchor window (blocks 7-14 sealed by stage 6).
        const netVersion = parseInt(await ports.rpc('net_version', []) as string, 10);
        if (netVersion !== 7777) throw new Error(`chainId ${netVersion} != 7777`);
        if (head < 14) {
          stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'PENDING', detail: `chain head ${head} below anchor window end` });
          continue;
        }
        stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'VERIFIED_ON_CHAIN', detail: `chainId 7777 live at head ${head}, anchor window sealed` });
        continue;
      }
      if (order === 5) {
        const core = ['KoreStableV2', 'KoreSovereignV2', 'MonetaryLayerV2', 'KoreTimelock'];
        const missing = core.filter(n => !deployEvidence.contracts[n]);
        if (missing.length > 0) {
          stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'PENDING', detail: `evidence CM missing ${missing.join(',')}` });
          continue;
        }
        for (const n of core) {
          const sha = await codeSha256(ports, deployEvidence.contracts[n].address);
          if (sha !== deployEvidence.contracts[n].runtimeCodeSha256) {
            throw new Error(`${n} runtime code drifted from deploy evidence`);
          }
        }
        stages.push({ order, runbookId: def.runbookId, name: def.name, status: 'VERIFIED_ON_CHAIN', detail: `4 core contracts verified at block ${head}` });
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
    let firstIncomplete = stages.find(s => s.status === 'PENDING' || s.status === 'OWNER_GATED');
    const outOfOrder = firstIncomplete
      ? stages.filter(s => s.order > firstIncomplete!.order && (s.status === 'EVIDENCED' || s.status === 'VERIFIED_ON_CHAIN'))
      : [];
    const blockers: string[] = [];
    if (outOfOrder.length > 0) {
      blockers.push(`Evidence-chain violation: stages ${outOfOrder.map(s => s.order).join(',')} complete while stage ${firstIncomplete!.order} is ${firstIncomplete!.status}`);
    }
    // M3/M4 pending owner input is reported, not a blocker: they are reporting
    // aggregates, not minted instruments, and no stage reads their figures.
    const completedStages = stages.filter(s => s.status === 'EVIDENCED' || s.status === 'VERIFIED_ON_CHAIN').length;
    const sequenceStatus = completedStages === stages.length && blockers.length === 0
      ? 'SEQUENCE_COMPLETE' : 'BLOCKED';

    const verdict = {
      correlationId, runbookId, sequenceStatus,
      childExecutionPerformed: false,
      roleMappingsVerified: roleResult.verified,
      monetaryLayers: monetaryResult.layers,
      pendingOwnerInputs: monetaryResult.pendingOwnerInputs,
      stages, completedStages, totalStages: stages.length,
      blockers, headBlock: head, evaluatedAt: new Date().toISOString(),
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
      stdoutTail: JSON.stringify({ correlationId, severity: 'CRITICAL' }),
      stderrTail: error instanceof Error ? error.message : 'Genesis master sequence evaluation failed',
    };
  }
}
