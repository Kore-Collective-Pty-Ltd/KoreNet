import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { ContainerRegistryContentClient } from '@azure/container-registry';
import { DefaultAzureCredential } from '@azure/identity';
import { extract } from 'tar-stream';
import { z } from 'zod';

export type GenesisBuildEvidence = {
  image: string; sourceCommit: string; sourceTree: string; runtimeSha256: string; workflowRunId: string;
};
export type GenesisBuildReader = {
  github: (path: string) => Promise<unknown>;
  manifest: (digest: string) => Promise<Buffer>;
  blob: (digest: string) => Promise<Buffer>;
};
const LIMIT = 64 * 1024 * 1024;
const digestSchema = z.string().regex(/^sha256:[a-f0-9]{64}$/);
const commitSchema = z.string().regex(/^[a-f0-9]{40}$/);
export const genesisImageSchema = z.string()
  .regex(/^korenetsacr\.azurecr\.io\/(?:mcp\/)?genesis@sha256:[a-f0-9]{64}$/);

export function parseGenesisImageReference(image: string) {
  const reference = genesisImageSchema.parse(image);
  return {
    repository: reference.startsWith('korenetsacr.azurecr.io/mcp/genesis@')
      ? 'mcp/genesis' as const : 'genesis' as const,
    digest: digestSchema.parse(reference.split('@')[1]),
  };
}

function sha256(bytes: Buffer): string {
  return createHash('sha256').update(bytes).digest('hex');
}

async function bounded(stream: NodeJS.ReadableStream, limit = LIMIT): Promise<Buffer> {
  const chunks: Buffer[] = [];
  let length = 0;
  for await (const chunk of stream) {
    const bytes = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk as string);
    length += bytes.length;
    if (length > limit) throw new Error('Genesis evidence download exceeds limit');
    chunks.push(bytes);
  }
  return Buffer.concat(chunks);
}

function reader(repository: 'mcp/genesis' | 'genesis'): GenesisBuildReader {
  const tokenFile = process.env['GENESIS_ROLLOUT_GITHUB_TOKEN_FILE'];
  if (!tokenFile) throw new Error('Genesis GitHub read credential file is required');
  const token = readFileSync(tokenFile, 'utf8').trim();
  if (!token) throw new Error('Genesis GitHub read credential is empty');
  const registry = new ContainerRegistryContentClient('https://korenetsacr.azurecr.io', repository, new DefaultAzureCredential());
  return {
    github: async path => {
      const response = await fetch(`https://api.github.com/repos/Kore-Collective-Pty-Ltd/KoreNet/${path}`, {
        headers: { Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' },
        redirect: 'error', signal: AbortSignal.timeout(20_000),
      });
      if (!response.ok || !response.body) throw new Error(`Genesis GitHub read failed (${response.status})`);
      const chunks: Uint8Array[] = [];
      let length = 0;
      for await (const chunk of response.body) {
        length += chunk.length;
        if (length > 4 * 1024 * 1024) throw new Error('Genesis GitHub response exceeds limit');
        chunks.push(chunk);
      }
      return JSON.parse(Buffer.concat(chunks).toString('utf8')) as unknown;
    },
    manifest: async digest => {
      const result = await registry.getManifest(digestSchema.parse(digest), { abortSignal: AbortSignal.timeout(20_000) });
      if (result.content.length > 1024 * 1024) throw new Error('Genesis manifest exceeds limit');
      return result.content;
    },
    blob: async digest => {
      const result = await registry.downloadBlob(digestSchema.parse(digest), { abortSignal: AbortSignal.timeout(60_000) });
      return bounded(result.content);
    },
  };
}

export async function runtimeHashInLayer(bytes: Buffer, mediaType: string): Promise<string | undefined> {
  const gzip = ['application/vnd.oci.image.layer.v1.tar+gzip', 'application/vnd.docker.image.rootfs.diff.tar.gzip'].includes(mediaType);
  if (!gzip && mediaType !== 'application/vnd.oci.image.layer.v1.tar') throw new Error('Unsupported Genesis image layer media type');
  if (bytes.length > LIMIT) throw new Error('Genesis layer exceeds limit');
  const tar = gzip ? gunzipSync(bytes, { maxOutputLength: LIMIT }) : bytes;
  return new Promise((resolve, reject) => {
    const archive = extract();
    let found: string | undefined;
    let invalid = false;
    archive.on('entry', (header, stream, next) => {
      const name = header.name.replace(/^(\.\/)+/, '').replace(/\/$/, '');
      const ancestors = ['app', 'app/dist', 'app/dist/index.js'];
      const whiteouts = ['.wh.app', '.wh..wh..opq', 'app/.wh.dist', 'app/.wh..wh..opq', 'app/dist/.wh.index.js', 'app/dist/.wh..wh..opq'];
      if (whiteouts.includes(name) || (ancestors.includes(name) && !['file', 'directory'].includes(header.type ?? 'file'))) invalid = true;
      const hash = createHash('sha256');
      if (name === 'app/dist/index.js') {
        if (found || header.type !== 'file') invalid = true;
        stream.on('data', chunk => {
          if (!Buffer.isBuffer(chunk)) archive.destroy(new Error('Invalid Genesis archive chunk'));
          else hash.update(chunk);
        });
        stream.on('end', () => { found = hash.digest('hex'); next(); });
      } else { stream.on('end', next); stream.resume(); }
      stream.on('error', reject);
    });
    archive.on('error', reject);
    archive.on('finish', () => invalid ? reject(new Error('Genesis runtime layer contains ambiguous links or whiteouts')) : resolve(found));
    archive.end(tar);
  });
}

export async function verifyGenesisBuildEvidence(build: GenesisBuildEvidence, supplied?: GenesisBuildReader): Promise<void> {
  const { repository, digest } = parseGenesisImageReference(build.image);
  const source = supplied ?? reader(repository);
  const workflow = z.object({ head_sha: commitSchema, status: z.literal('completed'), conclusion: z.literal('success'), path: z.literal('.github/workflows/genesis-block07-canonical-ci.yml') })
    .parse(await source.github(`actions/runs/${build.workflowRunId}`));
  if (workflow.head_sha !== build.sourceCommit) throw new Error('Genesis source CI commit mismatch');
  const commit = z.object({ sha: commitSchema, tree: z.object({ sha: commitSchema }) }).parse(await source.github(`git/commits/${build.sourceCommit}`));
  if (commit.sha !== build.sourceCommit) throw new Error('Genesis source commit mismatch');
  let treeSha = commit.tree.sha;
  for (const part of ['Tools', 'mcp-genesis-server']) {
    const tree = z.object({ truncated: z.literal(false), tree: z.array(z.object({ path: z.string(), type: z.string(), sha: commitSchema })) })
      .parse(await source.github(`git/trees/${treeSha}`));
    const entry = tree.tree.find(item => item.path === part && item.type === 'tree');
    if (!entry) throw new Error('Genesis source directory missing');
    treeSha = entry.sha;
  }
  if (treeSha !== build.sourceTree) throw new Error('Genesis source tree mismatch');
  const raw = await source.manifest(digest);
  if (raw.length > 1024 * 1024) throw new Error('Genesis manifest exceeds limit');
  if (`sha256:${sha256(raw)}` !== digest) throw new Error('Genesis manifest digest mismatch');
  let document: unknown = JSON.parse(raw.toString('utf8'));
  if (document && typeof document === 'object' && 'manifests' in document) {
    const index = z.object({
      schemaVersion: z.literal(2),
      mediaType: z.enum(['application/vnd.oci.image.index.v1+json',
        'application/vnd.docker.distribution.manifest.list.v2+json']),
      manifests: z.array(z.object({
        digest: digestSchema,
        size: z.number().int().positive().max(1024 * 1024),
        mediaType: z.enum(['application/vnd.oci.image.manifest.v1+json',
          'application/vnd.docker.distribution.manifest.v2+json']),
        platform: z.object({
          os: z.string(), architecture: z.string(), variant: z.string().optional(),
        }).optional(),
      })).min(1).max(16),
    }).parse(document);
    const matches = index.manifests.filter(item => item.platform?.os === 'linux'
      && item.platform.architecture === 'amd64' && !item.platform.variant);
    if (matches.length !== 1) throw new Error('Genesis image must have exactly one linux/amd64 manifest');
    const selected = matches[0];
    const platformBytes = await source.manifest(selected.digest);
    if (platformBytes.length !== selected.size
        || `sha256:${sha256(platformBytes)}` !== selected.digest) {
      throw new Error('Genesis platform manifest digest or size mismatch');
    }
    document = JSON.parse(platformBytes.toString('utf8')) as unknown;
    if (document && typeof document === 'object' && 'manifests' in document) {
      throw new Error('Nested Genesis image indexes are not supported');
    }
  }
  const manifest = z.object({
    schemaVersion: z.literal(2),
    mediaType: z.enum(['application/vnd.oci.image.manifest.v1+json',
      'application/vnd.docker.distribution.manifest.v2+json']).optional(),
    layers: z.array(z.object({
    digest: digestSchema, size: z.number().int().nonnegative().max(LIMIT), mediaType: z.string(),
  })).min(1).max(64) }).parse(document);
  let downloaded = 0;
  for (const layer of [...manifest.layers].reverse()) {
    downloaded += layer.size;
    if (downloaded > LIMIT * 4) throw new Error('Genesis layer inspection exceeds total bound');
    const bytes = await source.blob(layer.digest);
    if (bytes.length !== layer.size || `sha256:${sha256(bytes)}` !== layer.digest) throw new Error('Genesis layer digest mismatch');
    const actual = await runtimeHashInLayer(bytes, layer.mediaType);
    if (actual !== undefined) {
      if (actual !== build.runtimeSha256) throw new Error('Genesis runtime artifact mismatch');
      return;
    }
  }
  throw new Error('Genesis runtime artifact is absent');
}
