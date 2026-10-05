import { createHash } from 'node:crypto';
import {
  dispatchGenesisMasterSequenceRunbook,
  GENESIS_MASTER_SEQUENCE_RUNBOOK_ID,
  type GenesisMasterSequencePorts,
} from './genesisMasterSequenceRunbook';

const sha256 = (bytes: Buffer | string) =>
  createHash('sha256').update(bytes).digest('hex');

const CORR = '8ce72503-94af-4816-adcd-566a444ede13';
const ADMIN = '0xEd157eFd7Bba38dB1e615409aD0125124D6ee49E';
const ML = '0xDB1f2eBAC21cF2Fc618a6e558D441b4561fa8A79';
const M1 = '0x4E46a1Fc8f86e6eD9AeD7049db4e4E9e636F74Eb';
const M2 = '0x572C02fdA78B51F6659c77A658f79E036171F74F';
const TL = '0x1169C36203d27FF1E58213974A5b9B3924CfD2f8';
const BOND = '0xc8029d1E47ddc0d531499e5366592E0f86C59a77';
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
  },
  onChainBindings: [
    { contract: 'MonetaryLayerV2', address: ML, role: 'DEFAULT_ADMIN_ROLE', holder: 'MONETARY_ADMIN' },
    { contract: 'KoreStableV2', address: M1, role: 'CONTROLLER_ROLE', holder: 'MONETARY_LAYER_V2' },
    { contract: 'KoreSovereignV2', address: M2, role: 'CONTROLLER_ROLE', holder: 'MONETARY_LAYER_V2' },
    { contract: 'KoreBond', address: BOND, role: 'ISSUER_ROLE', holder: 'MONETARY_ADMIN' },
  ],
};

const monetaryDoc = {
  version: '1.0.0', sequenceId: GENESIS_MASTER_SEQUENCE_RUNBOOK_ID, chainId: 7777,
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
    { layer: 'M3', currency: { status: 'OWNER_INPUT_REQUIRED' }, supply: { status: 'OWNER_INPUT_REQUIRED' } },
    { layer: 'M4', currency: { status: 'OWNER_INPUT_REQUIRED' }, supply: { status: 'OWNER_INPUT_REQUIRED' } },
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
      if (method === 'eth_blockNumber') return '0x3f9';
      if (method === 'net_version') return '7777';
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
        if (sel === '0xae90aeb1') return uintHex(opts.m1 ?? BigInt(FIVE_Q));
        if (sel === '0xc383d344') return uintHex(BigInt(10000));
        if (sel === '0x99f223a3') return uintHex(BigInt(4));
        if (sel === '0x18160ddd') {
          if (req.to === M2) return uintHex(opts.m2 ?? BigInt(0));
          return uintHex(opts.m1 ?? BigInt(FIVE_Q));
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
    expect(verdict.pendingOwnerInputs).toEqual(['M3', 'M4']);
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
});
