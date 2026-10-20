import { z } from 'zod';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

export const KORECHAIN_GENESIS_RESET_RUNBOOK_ID = 'RB-KORECHAIN-GENESIS-RESET-001';

const hash = z.string().regex(/^[a-f0-9]{64}$/);
const blockHash = z.string().regex(/^0x[0-9a-fA-F]{64}$/);
const address = z.string().regex(/^0x[0-9a-fA-F]{40}$/);

const parametersSchema = z.object({
  archiveEvidenceSha256: hash,
  dataPreserveEvidenceSha256: hash,
  newGenesisConfigMapSha256: hash,
  previousGenesisHash: blockHash,
  expectedNewGenesisHash: blockHash,
  newSignerAddress: address,
  expectedChainId: z.literal(7777),
  workload: z.object({
    kind: z.enum(['Deployment', 'StatefulSet']),
    name: z.string().min(1),
    namespace: z.string().min(1),
    context: z.string().min(1),
  }).strict(),
  pvcName: z.string().min(1),
  pvcNames: z.array(z.string().min(1)).optional(),
  replicas: z.number().int().min(1).max(10).default(1),
  newSignerAddresses: z.array(address).min(1).optional(),
  correlationId: z.string().uuid(),
  execute: z.boolean().default(false),
  executionIntentObject: z.object({
    requestedAction: z.literal('RESET_KORECHAIN_GENESIS'),
    movesMoney: z.literal(false),
  }).strict(),
}).strict().refine(value => value.previousGenesisHash.toLowerCase() !== value.expectedNewGenesisHash.toLowerCase(), {
  message: 'a reset that reproduces the same genesis hash is not a reset',
});

export type GenesisResetParameters = z.infer<typeof parametersSchema>;

export function parseGenesisResetParameters(
  correlationId: string,
  runbookId: string,
  parameters: Record<string, unknown>,
): GenesisResetParameters {
  const parsed = parametersSchema.safeParse(parameters);
  if (runbookId !== KORECHAIN_GENESIS_RESET_RUNBOOK_ID || !parsed.success
    || parsed.data.correlationId !== correlationId) {
    throw new Error('Invalid KoreChain genesis reset parameters or correlation binding');
  }
  return parsed.data;
}

export type JsonRpc = (method: string, params: unknown[]) => Promise<unknown>;
export type GenesisResetPorts = {
  command: (program: string, args: string[]) => string;
  rpc: JsonRpc;
  evidence: (digest: string) => Buffer;
  evidencePath: (digest: string) => string;
  now: () => number;
};
export type GenesisResetResult = {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number;
  stdoutTail: string;
  stderrTail: string;
};

function run(program: string, args: string[]): string {
  const result = spawnSync(program, args, { encoding: 'utf8', timeout: 660_000, maxBuffer: 8 * 1024 * 1024 });
  if (result.status !== 0) throw new Error(`${program} ${args[0] ?? ''} failed: ${(result.stderr ?? '').slice(0, 500)}`);
  return result.stdout;
}

function defaults(): GenesisResetPorts {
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
    now: Date.now,
  };
}

// Evidence files are written as `<label>-<digest16>.json` by stage runbooks;
// accept either that layout or a literal `<digest>.json`.
function resolveEvidencePath(digest: string): string {
  const directory = process.env['KORENET_EVIDENCE_DIR'];
  if (!directory || !/^[a-f0-9]{64}$/.test(digest)) throw new Error('KoreNet evidence directory is required');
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

function kubectl(ports: GenesisResetPorts, input: GenesisResetParameters, args: string[]): string {
  return ports.command('kubectl', ['--context', input.workload.context, '-n', input.workload.namespace, ...args]);
}

function evidence(ports: GenesisResetPorts, digest: string): unknown {
  const raw = ports.evidence(digest);
  if (createHash('sha256').update(raw).digest('hex') !== digest) throw new Error('evidence hash mismatch');
  return JSON.parse(raw.toString('utf8'));
}

const archiveSchema = z.object({
  runbookId: z.literal('RB-KORECHAIN-EVIDENCE-ARCHIVE-001'),
  chainId: z.literal(7777),
  genesisHash: blockHash,
  headBlockNumber: z.number().int().nonnegative(),
}).passthrough();
const preserveSchema = z.object({
  runbookId: z.literal('RB-KORENET-DATA-PRESERVE-001'),
  requestedAction: z.literal('PRESERVE_KORENET_DATA_SOURCES'),
}).passthrough();
const genesisManifestSchema = z.object({
  kind: z.literal('ConfigMap'),
  metadata: z.object({ name: z.string().min(1), namespace: z.string().optional() }).passthrough(),
}).passthrough();

async function blockNumber(ports: GenesisResetPorts): Promise<number> {
  return parseInt(await ports.rpc('eth_blockNumber', []) as string, 16);
}

export async function dispatchKorechainGenesisResetRunbook(
  correlationId: string, runbookId: string, parameters: Record<string, unknown>, ports: GenesisResetPorts = defaults(),
): Promise<GenesisResetResult> {
  let input: GenesisResetParameters | undefined;
  let pvcDeleted = false;
  try {
    input = parseGenesisResetParameters(correlationId, runbookId, parameters);
    const { workload } = input;
    const kindLower = workload.kind.toLowerCase();

    // Preservation gates: both evidence documents must exist, hash-verify, and
    // bind to the chain being retired. A reset without a verified archive is a
    // memory wipe — refused.
    const archive = archiveSchema.parse(evidence(ports, input.archiveEvidenceSha256));
    if (archive.genesisHash.toLowerCase() !== input.previousGenesisHash.toLowerCase()) {
      throw new Error('archive evidence does not bind to the declared previous genesis hash');
    }
    preserveSchema.parse(evidence(ports, input.dataPreserveEvidenceSha256));
    const manifest = genesisManifestSchema.parse(evidence(ports, input.newGenesisConfigMapSha256));

    // Live-chain binding: the chain we are about to retire must be the one the
    // archive documented.
    const chainId = parseInt(await ports.rpc('eth_chainId', []) as string, 16);
    if (chainId !== input.expectedChainId) throw new Error(`chainId ${chainId} is not the declared target`);
    const genesis = await ports.rpc('eth_getBlockByNumber', ['0x0', false]) as { hash?: string } | null;
    if (!genesis?.hash || genesis.hash.toLowerCase() !== input.previousGenesisHash.toLowerCase()) {
      throw new Error('live genesis hash does not match the archived previous genesis hash');
    }

    if (!input.execute) {
      return {
        status: 'COMPLETED', exitCode: 0,
        stdoutTail: JSON.stringify({
          correlationId, mode: 'DRY_RUN', workload, pvcName: input.pvcName,
          retiringGenesisHash: input.previousGenesisHash, newGenesisHash: input.expectedNewGenesisHash,
          newSigner: input.newSignerAddress, archivedHead: archive.headBlockNumber,
        }),
        stderrTail: '',
      };
    }

    const pvcNames = input.pvcNames ?? [input.pvcName];
    kubectl(ports, input, ['scale', kindLower, workload.name, '--replicas=0']);
    kubectl(ports, input, ['wait', '--for=delete', `pod`, '-l', `app.kubernetes.io/name=${workload.name}`, '--timeout=300s']);
    for (const pvc of pvcNames) {
      kubectl(ports, input, ['delete', 'pvc', pvc, '--wait=true', '--timeout=120s']);
    }
    pvcDeleted = true;
    kubectl(ports, input, ['apply', '-f', ports.evidencePath(input.newGenesisConfigMapSha256)]);
    kubectl(ports, input, ['scale', kindLower, workload.name, `--replicas=${input.replicas}`]);
    kubectl(ports, input, ['rollout', 'status', `${kindLower}/${workload.name}`, '--timeout=600s']);

    const newGenesis = await ports.rpc('eth_getBlockByNumber', ['0x0', false]) as { hash?: string } | null;
    if (!newGenesis?.hash || newGenesis.hash.toLowerCase() !== input.expectedNewGenesisHash.toLowerCase()) {
      throw new Error('post-reset genesis hash mismatch — chain did not boot the declared genesis');
    }
    const newChainId = parseInt(await ports.rpc('eth_chainId', []) as string, 16);
    if (newChainId !== input.expectedChainId) throw new Error('post-reset chainId mismatch');
    const head = await blockNumber(ports);
    if (head >= 7) {
      throw new Error(`chain reached block ${head} before the ceremony — sovereign window lost, do not proceed`);
    }
    const expectedSigners = (input.newSignerAddresses ?? [input.newSignerAddress])
      .map(signer => signer.toLowerCase())
      .sort();
    const signers = await ports.rpc('clique_getSigners', ['latest']) as string[];
    const actualSigners = (Array.isArray(signers) ? signers : []).map(signer => signer.toLowerCase()).sort();
    if (actualSigners.length !== expectedSigners.length
      || !expectedSigners.every((signer, index) => signer === actualSigners[index])) {
      throw new Error('post-reset Clique signer set does not match the declared signer authority');
    }

    return {
      status: 'COMPLETED', exitCode: 0,
      stdoutTail: JSON.stringify({
        correlationId, mode: 'APPLIED', configMap: manifest.metadata.name,
        genesisHash: newGenesis.hash, chainId: newChainId, headBlock: head,
        signer: input.newSignerAddress, retiredGenesisHash: input.previousGenesisHash,
      }),
      stderrTail: '',
    };
  } catch (error: unknown) {
    return {
      status: 'FAILED', exitCode: 1,
      stdoutTail: JSON.stringify({ correlationId, pvcDeleted, severity: pvcDeleted ? 'CRITICAL' : 'HIGH' }),
      stderrTail: error instanceof Error ? error.message : 'KoreChain genesis reset failed',
    };
  }
}
