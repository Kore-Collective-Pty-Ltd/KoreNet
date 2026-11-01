import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { id } from 'ethers';
import {
  dispatchGenesisMasterSequenceRunbook,
  GENESIS_MASTER_SEQUENCE_RUNBOOK_ID,
  type GenesisMasterSequencePorts,
} from './genesisMasterSequenceRunbook';

const sha256 = (bytes: Buffer | string) =>
  createHash('sha256').update(bytes).digest('hex');

const CORR = '8ce72503-94af-4816-adcd-566a444ede13';
const ADMIN = '0xEd157eFd7Bba38dB1e615409aD0125124D6ee49E';
const ML = '0x779Fe5f22F273c106Ca46bD5410bA1096385d35f';
const M1 = '0x7AC4eD71F628501C596eeC7fC7Cc367bbe2a6df9';
const M2 = '0x3f32D6a4142AEB910e7c2B915080d0CA5A3b4fa6';
const TL = '0x82a290da4a0bbd886230cb5989cef68ec0a4c5ad';
const BOND = '0xceF0e24DB18Cdf4C2B46a24bdA9AfDA41041bB25';
const GENESIS_HASH = '0xaef706e7d48c4f1ac8909abb35fbdcb3545a19384a3947819e194cea9aa4d07b';
const SNAPSHOT_HASH = '0x' + '12'.repeat(32);
const FIVE_Q = '5000000000000000000000';

const ROLE_IDS: Record<string, string> = {
  DEFAULT_ADMIN_ROLE: '0x' + '0'.repeat(64),
  POLICY_ADMIN_ROLE: '0xace7350211ab645c1937904136ede4855ac3aa1eabb4970e1a51a335d2e19920',
  OPERATOR_ROLE: '0x97667070c54ef182b0f5858b034beac1b6f3089aa2d3188bb1e8929f4fa9b929',
  CONTROLLER_ROLE: '0x7b765e0e932d348852a6f810bfa1ab891e259123f02db8cdcde614c570223357',
  ISSUER_ROLE: '0x114e74f6ea3bd819998f78687bfcb11b140da08e9b7d222fa9c1f1ba1f2aa122',
  PROPOSER_ROLE: '0xb09aa5aeb3702cfd50b6b62bc4532604938f21248a27a1d5ca736082b6819cc1',
  EXECUTOR_ROLE: '0xd8aa0f3194971a2a116679f7c2090f6939c8d4e01a2a8d7e41d55e5351469e63',
};

const roleMappingDoc = {
  version: '1.0.0', sequenceId: GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, chainId: 7777,
  roleIds: ROLE_IDS,
  principals: {
    MONETARY_ADMIN: { address: ADMIN },
    MONETARY_LAYER_V2: { address: ML },
    KORE_TIMELOCK: { address: TL },
  },
  onChainBindings: [
    { contract: 'MonetaryLayerV2', address: ML, role: 'DEFAULT_ADMIN_ROLE', holder: 'MONETARY_ADMIN' },
    { contract: 'KoreStableV2', address: M1, role: 'CONTROLLER_ROLE', holder: 'MONETARY_LAYER_V2' },
    { contract: 'KoreSovereignV2', address: M2, role: 'CONTROLLER_ROLE', holder: 'MONETARY_LAYER_V2' },
    { contract: 'KoreBond', address: BOND, role: 'ISSUER_ROLE', holder: 'MONETARY_ADMIN' },
  ],
};

const monetaryDoc = {
  version: '2.0.0', sequenceId: GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, chainId: 7777,
  genesisBlockHash: GENESIS_HASH,
  reserveModel: {
    reserveRatioBps: 10000,
    verifySelectors: {
      'm0SovereignReserves()': '0x08e87c4b', 'genesisSeedComplete()': '0x3d4440cc',
      'm1Circulating()': '0x88f4ba46', 'm1TotalMinted()': '0xae90aeb1',
      'reserveRatioBps()': '0xc383d344', 'totalMintOperations()': '0x99f223a3',
      'totalSupply()': '0x18160ddd', 'decimals()': '0x313ce567',
    },
  },
  layers: [
    { layer: 'M0', currency: { symbol: 'KRES-M0', decimals: 6 }, supply: { status: 'VERIFIED_ON_CHAIN', expectedBaseUnits: FIVE_Q } },
    { layer: 'M1', currency: { symbol: 'KUSDv2', decimals: 6 }, carrier: { contract: 'KoreStableV2', address: M1, runtimeCodeSha256: 'aa'.repeat(32) }, supply: { status: 'VERIFIED_ON_CHAIN', expectedBaseUnits: FIVE_Q } },
    { layer: 'M2', currency: { symbol: 'KSOVv2', decimals: 6 }, carrier: { contract: 'KoreSovereignV2', address: M2, runtimeCodeSha256: 'bb'.repeat(32) }, supply: { status: 'VERIFIED_ON_CHAIN', expectedBaseUnits: '0' } },
    { layer: 'M3', currency: {}, supply: { status: 'SIGNAL_LAYER' } },
    { layer: 'M4', currency: {}, supply: { status: 'SIGNAL_LAYER' } },
  ],
};

const roleDocBytes = JSON.stringify(roleMappingDoc);
const monetaryDocBytes = JSON.stringify(monetaryDoc);
const ROLE_DIGEST = sha256(roleDocBytes);
const MONETARY_DIGEST = sha256(monetaryDocBytes);

const uintHex = (n: bigint) => '0x' + n.toString(16).padStart(64, '0');
const FALSE_ROLE = '0x' + '0'.repeat(63) + '0';
const TRUE_ROLE = '0x' + '0'.repeat(63) + '1';

const CONTRACT_CODES: Record<string, string> = {
  [M1]: 'aa'.repeat(32).slice(0, 100),
  [M2]: 'bb'.repeat(32).slice(0, 100),
};
const CODE_SHAS: Record<string, string> = Object.fromEntries(
  Object.entries(CONTRACT_CODES).map(([a, c]) => [a, sha256(Buffer.from(c, 'hex'))]),
);

// Re-bind carrier hashes to the mocked code hashes.
for (const layer of monetaryDoc.layers) {
  const carrier = (layer as Record<string, unknown>)['carrier'] as { address: string; runtimeCodeSha256: string } | undefined;
  if (carrier && CODE_SHAS[carrier.address]) carrier.runtimeCodeSha256 = CODE_SHAS[carrier.address];
}
const monetaryDocBytesFinal = JSON.stringify(monetaryDoc);
const MONETARY_DIGEST_FINAL = sha256(monetaryDocBytesFinal);

type SetupOptions = {
  stageEvidence?: Record<string, string>;
  roleHeld?: boolean;
  m0?: bigint;
  m1?: bigint;
  m2?: bigint;
  execute?: boolean;
  burned?: bigint;
  minted?: bigint;
  tokenSupply?: bigint;
  historicalM2?: bigint;
  genesisM0?: bigint;
};

function makePorts(opts: SetupOptions, evidenceFiles: Map<string, Buffer>): GenesisMasterSequencePorts {
  const written: string[] = [];
  void written;
  const deployedContracts: Record<string, { address: string; deployTxHash: string; runtimeCodeSha256: string }> = {};
  const DEFAULT_CODE = 'cc'.repeat(32).slice(0, 100);
  const DEFAULT_CODE_SHA = sha256(Buffer.from(DEFAULT_CODE, 'hex'));
  for (const [name, addr] of Object.entries({ KoreStableV2: M1, KoreSovereignV2: M2, MonetaryLayerV2: ML, KoreTimelock: TL }) as [string, string][]) {
    deployedContracts[name] = { address: addr, deployTxHash: '0x' + 'ab'.repeat(32), runtimeCodeSha256: CODE_SHAS[addr] ?? DEFAULT_CODE_SHA };
  }
  for (let i = 0; i < 35; i += 1) {
    deployedContracts[`Estate${i}`] = { address: '0x' + String(i).padStart(40, '0'), deployTxHash: '0x' + 'cd'.repeat(32), runtimeCodeSha256: DEFAULT_CODE_SHA };
  }

  return {
    now: Date.now,
    command: (program: string, args: string[]) => {
      expect(program).toBe('kubectl');
      if (args.includes('get') && args.includes('configmap')) {
        return JSON.stringify({ data: { deployedContracts: JSON.stringify(deployedContracts) } });
      }
      if (args.includes('rollout')) return 'deployment "korenet-koreorchestrator" successfully rolled out';
      return '{}';
    },
    rpc: async (method: string, params: unknown[]) => {
      if (method === 'eth_chainId') return '0x1e61';
      if (method === 'eth_getBlockByNumber') {
        return params[0] === '0x0'
          ? { number: '0x0', hash: GENESIS_HASH }
          : { number: '0x3f9', hash: SNAPSHOT_HASH };
      }
      if (method === 'eth_getCode') {
        const addr = params[0] as string;
        return '0x' + (CONTRACT_CODES[addr] ?? DEFAULT_CODE);
      }
      if (method === 'eth_call') {
        const req = params[0] as { to: string; data: string };
        if (req.data.startsWith('0x91d14854')) return opts.roleHeld === false ? FALSE_ROLE : TRUE_ROLE;
        const sel = req.data.slice(0, 10);
        if (sel === '0x08e87c4b') return uintHex(opts.m0 ?? BigInt(FIVE_Q));
        if (sel === '0x3d4440cc') return uintHex(BigInt(1));
        if (sel === '0x88f4ba46') return uintHex(opts.m1 ?? BigInt(FIVE_Q));
        if (sel === '0xae90aeb1') return uintHex(opts.minted ?? opts.m1 ?? BigInt(FIVE_Q));
        if (sel === id('m1TotalBurned()').slice(0, 10)) return uintHex(opts.burned ?? 0n);
        if (sel === id('m1Token()').slice(0, 10)) return uintHex(BigInt(M1));
        if (sel === id('genesisM0Amount()').slice(0, 10)) return uintHex(opts.genesisM0 ?? opts.m0 ?? BigInt(FIVE_Q));
        if (sel === '0xc383d344') return uintHex(BigInt(10000));
        if (sel === '0x99f223a3') return uintHex(BigInt(4));
        if (sel === '0x18160ddd') {
          if (req.to === M2) return uintHex(params[1] === '0x5'
            ? opts.historicalM2 ?? 0n : opts.m2 ?? 0n);
          return uintHex(opts.tokenSupply ?? opts.m1 ?? BigInt(FIVE_Q));
        }
        if (sel === '0x313ce567') return uintHex(BigInt(6));
      }
      throw new Error(`unexpected rpc ${method}`);
    },
    evidence: (digest: string) => {
      const b = evidenceFiles.get(digest);
      if (!b) throw new Error(`evidence ${digest.slice(0, 8)} missing`);
      return b;
    },
    evidencePath: (digest: string) => `/ev/${digest}.json`,
    writeEvidence: (name: string, buffer: Buffer) => { written.push(name); void buffer; return `/ev/${name}.json`; },
  };
}

function baseParameters(opts: SetupOptions): Record<string, unknown> {
  return {
    mode: 'EVALUATE',
    correlationId: CORR,
    context: 'akskoreneet',
    namespace: 'korechain-mainnet',
    evidenceConfigMapName: 'estate-deploy-evidence',
    roleMappingSha256: ROLE_DIGEST_FOR_MONETARY_FINAL.role,
    monetaryDefinitionsSha256: ROLE_DIGEST_FOR_MONETARY_FINAL.monetary,
    stageEvidence: opts.stageEvidence ?? {},
    execute: opts.execute ?? false,
    executionIntentObject: { requestedAction: 'RUN_GENESIS_MASTER_SEQUENCE', movesMoney: true },
  };
}

// Digest constants computed after carrier re-binding.
const ROLE_DIGEST_FOR_MONETARY_FINAL = { role: sha256(roleDocBytes), monetary: MONETARY_DIGEST_FINAL };

function evidenceFilesFor(opts: SetupOptions): Map<string, Buffer> {
  const files = new Map<string, Buffer>();
  files.set(ROLE_DIGEST_FOR_MONETARY_FINAL.role, Buffer.from(roleDocBytes));
  files.set(ROLE_DIGEST_FOR_MONETARY_FINAL.monetary, Buffer.from(monetaryDocBytesFinal));
  for (const digest of Object.values(opts.stageEvidence ?? {})) {
    files.set(digest, Buffer.from(JSON.stringify({ sealed: true, digest })));
  }
  // Recreate digests with correct content: stage evidence digests in opts are
  // sha256 of content `{sealed:true,stage:<n>}` produced by makeStageEvidence.
  return files;
}

export function makeStageEvidence(orders: number[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const o of orders) {
    const content = JSON.stringify({ sealed: true, stage: o });
    out[String(o)] = sha256(content);
    // caller must place matching bytes in evidence files
    STAGE_CONTENT.set(out[String(o)], content);
  }
  return out;
}
const STAGE_CONTENT = new Map<string, string>();

function evidenceFiles(opts: SetupOptions): Map<string, Buffer> {
  const files = evidenceFilesFor(opts);
  for (const [digest, content] of STAGE_CONTENT) {
    if (Object.values(opts.stageEvidence ?? {}).includes(digest)) {
      files.set(digest, Buffer.from(content));
    }
  }
  return files;
}

const ALL_STAGES = [1, 2, 3, 4, 6, 7, 8, 9, 11];

function setupMonetary(document: unknown, options: SetupOptions = {}) {
  const opts = { stageEvidence: makeStageEvidence(ALL_STAGES), ...options };
  const bytes = Buffer.from(JSON.stringify(document));
  const files = evidenceFiles(opts);
  files.set(sha256(bytes), bytes);
  return {
    ports: makePorts(opts, files),
    params: { ...baseParameters(opts), monetaryDefinitionsSha256: sha256(bytes) },
  };
}

describe('dispatchGenesisMasterSequenceRunbook', () => {
  test('SEQUENCE_COMPLETE when all stages evidenced and layers verified', async () => {
    const opts: SetupOptions = { stageEvidence: makeStageEvidence(ALL_STAGES), execute: true };
    const res = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, { ...baseParameters(opts), mode: 'EXECUTE' }, makePorts(opts, evidenceFiles(opts)));
    expect(res.status).toBe('COMPLETED');
    const verdict = JSON.parse(res.stdoutTail);
    expect(verdict.sequenceStatus).toBe('SEQUENCE_COMPLETE');
    expect(verdict.completedStages).toBe(12);
    expect(verdict.roleMappingsVerified).toBe(4);
    expect(verdict.blockers).toEqual([]);
    expect(verdict.sealedEvidenceDigest).toMatch(/^[a-f0-9]{64}$/);
    expect(verdict.pendingOwnerInputs).toEqual([]);
  });

  test('BLOCKED when ceremony stages lack evidence', async () => {
    const opts: SetupOptions = { stageEvidence: makeStageEvidence([1, 2, 3, 4, 8]) };
    const res = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, baseParameters(opts), makePorts(opts, evidenceFiles(opts)));
    expect(res.status).toBe('COMPLETED');
    const verdict = JSON.parse(res.stdoutTail);
    expect(verdict.sequenceStatus).toBe('BLOCKED');
    expect(verdict.stages.find((s: { order: number }) => s.order === 6).status).toBe('OWNER_GATED');
    expect(verdict.stages.find((s: { order: number }) => s.order === 11).status).toBe('OWNER_GATED');
  });

  test('flags evidence-chain violation when a later stage has evidence but an earlier does not', async () => {
    const opts: SetupOptions = { stageEvidence: makeStageEvidence([1, 2, 3, 4, 6, 8]) }; // 7 missing, 8 present
    const res = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, baseParameters(opts), makePorts(opts, evidenceFiles(opts)));
    const verdict = JSON.parse(res.stdoutTail);
    expect(verdict.sequenceStatus).toBe('BLOCKED');
    expect(verdict.blockers.join(' ')).toContain('Evidence-chain violation');
  });

  test('fails closed on role mismatch', async () => {
    const opts: SetupOptions = { stageEvidence: makeStageEvidence(ALL_STAGES), roleHeld: false };
    const res = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, baseParameters(opts), makePorts(opts, evidenceFiles(opts)));
    expect(res.status).toBe('FAILED');
    expect(res.stderrTail).toContain('is not held by');
  });

  test('fails closed on correlation mismatch', async () => {
    const opts: SetupOptions = { stageEvidence: {} };
    const res = await dispatchGenesisMasterSequenceRunbook(
      '00000000-0000-0000-0000-000000000000', GENESIS_MASTER_SEQUENCE_RUNBOOK_ID,
      baseParameters(opts), makePorts(opts, evidenceFiles(opts)));
    expect(res.status).toBe('FAILED');
  });

  test('fails closed when M3 is declared VERIFIED_ON_CHAIN', async () => {
    const bad = JSON.parse(monetaryDocBytesFinal) as typeof monetaryDoc;
    bad.layers[3].supply = { status: 'VERIFIED_ON_CHAIN', expectedBaseUnits: '1000' };
    const badBytes = Buffer.from(JSON.stringify(bad));
    const files = new Map<string, Buffer>();
    files.set(ROLE_DIGEST_FOR_MONETARY_FINAL.role, Buffer.from(roleDocBytes));
    files.set(sha256(badBytes), badBytes);
    const opts: SetupOptions = { stageEvidence: makeStageEvidence(ALL_STAGES) };
    const params = { ...baseParameters(opts), monetaryDefinitionsSha256: sha256(badBytes) };
    const res = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, params, makePorts(opts, files));
    expect(res.status).toBe('FAILED');
    expect(res.stderrTail).toContain('reporting aggregates');
  });

  test('fails closed on tampered evidence digest', async () => {
    const opts: SetupOptions = { stageEvidence: { 1: 'f'.repeat(64) } };
    const files = new Map<string, Buffer>([
      [ROLE_DIGEST_FOR_MONETARY_FINAL.role, Buffer.from(roleDocBytes)],
      [ROLE_DIGEST_FOR_MONETARY_FINAL.monetary, Buffer.from(monetaryDocBytesFinal)],
      ['f'.repeat(64), Buffer.from('{"tampered":true}')],
    ]);
    const res = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, baseParameters(opts), makePorts(opts, files));
    expect(res.status).toBe('FAILED');
  });

  test('rejects a stale genesis even when the RPC chain ID is still 7777', async () => {
    const setup = setupMonetary(monetaryDoc);
    const rpc = setup.ports.rpc;
    const requests: string[] = [];
    setup.ports.rpc = async (method, params) => {
      requests.push(method);
      if (method === 'eth_getBlockByNumber' && params[0] === '0x0') {
        return { number: '0x0', hash: '0x' + 'ff'.repeat(32) };
      }
      return rpc(method, params);
    };
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('Canonical genesis hash mismatch');
    expect(requests).not.toContain('eth_call');
  });

  test('rejects missing genesis identity and explicitly retired definitions before RPC', async () => {
    const { genesisBlockHash: omitted, ...missing } = monetaryDoc;
    void omitted;
    for (const document of [missing, { ...monetaryDoc, 'x-superseded': 'retired chain' }]) {
      const setup = setupMonetary(document);
      setup.ports.rpc = jest.fn();
      const result = await dispatchGenesisMasterSequenceRunbook(
        CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
      expect(result.status).toBe('FAILED');
      expect(setup.ports.rpc).not.toHaveBeenCalled();
    }
  });

  test('pins state reads and resolves the controller only from reviewed principals', async () => {
    const setup = setupMonetary(monetaryDoc);
    const rpc = setup.ports.rpc;
    const reads: Array<{ method: string; params: unknown[] }> = [];
    setup.ports.rpc = async (method, params) => {
      reads.push({ method, params });
      return rpc(method, params);
    };
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('COMPLETED');
    expect(JSON.parse(result.stdoutTail).chainSnapshot).toMatchObject({
      chainId: 7777, genesisHash: GENESIS_HASH, block: '0x3f9', hash: SNAPSHOT_HASH,
    });
    const stateReads = reads.filter(read => ['eth_call', 'eth_getCode'].includes(read.method));
    expect(stateReads.length).toBeGreaterThan(0);
    expect(stateReads.every(read => ['0x3f9', '0x5'].includes(String(read.params[1])))).toBe(true);
    expect(JSON.stringify(reads)).not.toContain('0xDB1f2eBAC21cF2Fc618a6e558D441b4561fa8A79');
    expect(reads.some(read => read.method === 'eth_getCode' && read.params[0] === TL && read.params[1] === '0x5')).toBe(true);
  });

  test('refuses a completed sequence when a core contract was absent at block5', async () => {
    const setup = setupMonetary(monetaryDoc);
    const rpc = setup.ports.rpc;
    setup.ports.rpc = async (method, params) =>
      method === 'eth_getCode' && params[0] === TL && params[1] === '0x5' ? '0x' : rpc(method, params);
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('no contract code');
  });

  test('accepts valid mint-minus-burn accounting rather than requiring zero burns', async () => {
    const setup = setupMonetary(monetaryDoc, { minted: BigInt(FIVE_Q) + 123n, burned: 123n });
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('COMPLETED');
    expect(JSON.parse(result.stdoutTail).sequenceStatus).toBe('SEQUENCE_COMPLETE');
  });

  test('rejects inconsistent burned accounting', async () => {
    const setup = setupMonetary(monetaryDoc, { burned: 123n });
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('minted-minus-burned');
  });

  test('rejects a controller pointing at another M1 token', async () => {
    const setup = setupMonetary(monetaryDoc);
    const rpc = setup.ports.rpc;
    setup.ports.rpc = async (method, params) => {
      const request = params[0] as { data?: string };
      return method === 'eth_call' && request.data === id('m1Token()').slice(0, 10)
        ? uintHex(BigInt(M2)) : rpc(method, params);
    };
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('M1 token binding mismatch');
  });

  test('reports baseline drift as reconciliation without changing balances', async () => {
    const setup = setupMonetary(monetaryDoc, { m1: BigInt(FIVE_Q) - 1n });
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('COMPLETED');
    const verdict = JSON.parse(result.stdoutTail);
    expect(verdict.sequenceStatus).toBe('BLOCKED');
    expect(verdict.monetaryLayers.find((layer: { layer: string }) => layer.layer === 'M1').status)
      .toBe('RECONCILIATION_REQUIRED');
    expect(verdict.blockers.join(' ')).toContain('declared baseline');
    expect(verdict.childExecutionPerformed).toBe(false);
  });

  test('allows declared ceremony only and blocks additional token-controller difference', async () => {
    const document = {
      ...monetaryDoc,
      layers: monetaryDoc.layers.map(layer => layer.layer === 'M0'
        ? { ...layer, supply: { ...layer.supply, expectedBaseUnits: (BigInt(FIVE_Q) * 2n).toString() } }
        : layer.layer === 'M1'
          ? { ...layer, supply: { ...layer.supply, ceremonialSupplyBaseUnits: '7000000' } } : layer),
    };
    for (const extra of [0n, 1n]) {
      const setup = setupMonetary(document, {
        m0: BigInt(FIVE_Q) * 2n, tokenSupply: BigInt(FIVE_Q) + 7000000n + extra,
      });
      const result = await dispatchGenesisMasterSequenceRunbook(
        CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
      expect(result.status).toBe('COMPLETED');
      expect(JSON.parse(result.stdoutTail).sequenceStatus).toBe(extra === 0n ? 'SEQUENCE_COMPLETE' : 'BLOCKED');
    }
  });

  test('checks full token supply against reserves, not just controller circulation', async () => {
    const setup = setupMonetary(monetaryDoc, { tokenSupply: BigInt(FIVE_Q) + 1n });
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('token supply exceeds reserve capacity');
  });

  test('preserves reviewed outside-controller holdings and circulating baseline declarations', async () => {
    const circulation = BigInt(FIVE_Q) - 1n;
    const document = {
      ...monetaryDoc,
      layers: monetaryDoc.layers.map(layer => layer.layer === 'M0'
        ? { ...layer, supply: { ...layer.supply, expectedBaseUnits: (BigInt(FIVE_Q) * 2n).toString() } }
        : layer.layer === 'M1' ? { ...layer, supply: {
          ...layer.supply, expectedCirculatingBaseUnits: circulation.toString(),
          counterBypassedHoldings: [{ amountBaseUnits: '10' }, { amountBaseUnits: '20' }],
        } } : layer),
    };
    for (const extra of [0n, 1n]) {
      const setup = setupMonetary(document, {
        m0: BigInt(FIVE_Q) * 2n, m1: circulation, tokenSupply: circulation + 30n + extra,
      });
      const result = await dispatchGenesisMasterSequenceRunbook(
        CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
      expect(result.status).toBe('COMPLETED');
      expect(JSON.parse(result.stdoutTail).sequenceStatus).toBe(extra === 0n ? 'SEQUENCE_COMPLETE' : 'BLOCKED');
    }
  });

  test('rejects malformed outside-controller amount declarations', async () => {
    const document = {
      ...monetaryDoc,
      layers: monetaryDoc.layers.map(layer => layer.layer === 'M1'
        ? { ...layer, supply: { ...layer.supply, counterBypassedHoldings: [{ amountBaseUnits: '-1' }] } }
        : layer),
    };
    const setup = setupMonetary(document);
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('FAILED');
  });

  test('supports explicit v2 M0 fields and historical M2 baseline with current issuance', async () => {
    const document = {
      ...monetaryDoc,
      layers: monetaryDoc.layers.map(layer => layer.layer === 'M0'
        ? { ...layer, supply: { status: 'VERIFIED_ON_CHAIN', genesisSeedBaseUnits: FIVE_Q,
          postAllocationReservesBaseUnits: FIVE_Q } }
        : layer.layer === 'M2'
          ? { ...layer, supply: { ...layer.supply, baselineBlockNumber: 5 } } : layer),
    };
    const setup = setupMonetary(document, { m2: 999n, historicalM2: 0n });
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('COMPLETED');
    const verdict = JSON.parse(result.stdoutTail);
    expect(verdict.sequenceStatus).toBe('SEQUENCE_COMPLETE');
    expect(verdict.monetaryLayers.find((layer: { layer: string }) => layer.layer === 'M2')).toMatchObject({
      baselineBlockNumber: 5, observedBaseUnits: '0', snapshotBaseUnits: '999', status: 'VERIFIED_ON_CHAIN',
    });
  });

  test('accepts richer instrument definitions but never claims pending M3/M4 complete', async () => {
    const document = {
      ...monetaryDoc,
      layers: monetaryDoc.layers.map(layer => ['M3', 'M4'].includes(layer.layer)
        ? { ...layer, carrier: { contract: 'KoreBond', address: BOND, deploymentStatus: 'DEPLOYED' },
          supply: { status: 'PENDING_INSTRUMENT_DEFINITION' } } : layer),
    };
    const setup = setupMonetary(document);
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('COMPLETED');
    const verdict = JSON.parse(result.stdoutTail);
    expect(verdict.sequenceStatus).toBe('BLOCKED');
    expect(verdict.pendingOwnerInputs).toEqual(['M3', 'M4']);
    expect(verdict.blockers.join(' ')).toContain('instrument definition');
  });

  test('parses the actual canonical v2 definition before applying live role checks', async () => {
    const document: unknown = JSON.parse(readFileSync(
      join(__dirname, '../../../config/blockchain/genesis-monetary-layers.v2.json'), 'utf8'));
    const setup = setupMonetary(document, { roleHeld: false });
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('is not held by');
  });

  test('refuses block reorganization before writing completion evidence', async () => {
    const setup = setupMonetary(monetaryDoc, { execute: true });
    const rpc = setup.ports.rpc;
    setup.ports.writeEvidence = jest.fn();
    setup.ports.rpc = async (method, params) => method === 'eth_getBlockByNumber' && params[0] === '0x3f9'
      ? { number: '0x3f9', hash: '0x' + 'ff'.repeat(32) } : rpc(method, params);
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, { ...setup.params, mode: 'EXECUTE' }, setup.ports);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('Pinned block changed');
    expect(setup.ports.writeEvidence).not.toHaveBeenCalled();
  });

  test('rejects duplicate monetary layers and malformed role ABI responses', async () => {
    const duplicate = setupMonetary({ ...monetaryDoc, layers: [
      monetaryDoc.layers[0], monetaryDoc.layers[1], monetaryDoc.layers[2],
      monetaryDoc.layers[3], monetaryDoc.layers[3],
    ] });
    const invalid = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, duplicate.params, duplicate.ports);
    expect(invalid.status).toBe('FAILED');
    const setup = setupMonetary(monetaryDoc);
    const rpc = setup.ports.rpc;
    setup.ports.rpc = async (method, params) => method === 'eth_call' ? '0x1' : rpc(method, params);
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('Invalid hasRole ABI response');
  });

  test.each(['M0', 'M1', 'M2'])('never skips core %s verification using a signal status', async name => {
    const setup = setupMonetary({
      ...monetaryDoc,
      layers: monetaryDoc.layers.map(layer => layer.layer === name
        ? { ...layer, supply: { status: 'SIGNAL_LAYER' } } : layer),
    });
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('core monetary verification');
  });

  test('requires role definitions to agree with monetary addresses before contacting RPC', async () => {
    const setup = setupMonetary({
      ...monetaryDoc,
      layers: monetaryDoc.layers.map(layer => layer.layer === 'M1'
        ? { ...layer, carrier: { contract: 'KoreStableV2', address: M2, runtimeCodeSha256: 'aa'.repeat(32) } } : layer),
    });
    setup.ports.rpc = jest.fn();
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('Role mapping and monetary definition disagree');
    expect(setup.ports.rpc).not.toHaveBeenCalled();
  });

  test('blocks malformed uint responses and incorrect ABI selector declarations', async () => {
    const invalidSelector = setupMonetary({
      ...monetaryDoc,
      reserveModel: { ...monetaryDoc.reserveModel, verifySelectors: {
        ...monetaryDoc.reserveModel.verifySelectors, 'm0SovereignReserves()': '0x00000000',
      } },
    });
    const invalid = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, invalidSelector.params, invalidSelector.ports);
    expect(invalid.status).toBe('FAILED');
    expect(invalid.stderrTail).toContain('missing or invalid selector');
    const setup = setupMonetary(monetaryDoc);
    const rpc = setup.ports.rpc;
    setup.ports.rpc = async (method, params) => {
      const request = params[0] as { data?: string };
      return method === 'eth_call' && request.data === '0xc383d344' ? '0x1' : rpc(method, params);
    };
    const result = await dispatchGenesisMasterSequenceRunbook(
      CORR, GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, setup.params, setup.ports);
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('Invalid uint256 ABI response');
  });

  test('packages the current monetary definition for canonical builds and staging', () => {
    for (const name of ['Tools/runbook-executor/Dockerfile', 'Scripts/deploy/stage-runbook-executor-context.ps1']) {
      expect(readFileSync(join(__dirname, '../../..', name), 'utf8'))
        .toContain('config/blockchain/genesis-monetary-layers.v2.json');
    }
  });
});
