"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.genesisImageSchema = void 0;
exports.parseGenesisImageReference = parseGenesisImageReference;
exports.runtimeHashInLayer = runtimeHashInLayer;
exports.verifyGenesisBuildEvidence = verifyGenesisBuildEvidence;
const node_crypto_1 = require("node:crypto");
const node_fs_1 = require("node:fs");
const node_zlib_1 = require("node:zlib");
const container_registry_1 = require("@azure/container-registry");
const identity_1 = require("@azure/identity");
const tar_stream_1 = require("tar-stream");
const zod_1 = require("zod");
const LIMIT = 64 * 1024 * 1024;
const digestSchema = zod_1.z.string().regex(/^sha256:[a-f0-9]{64}$/);
const commitSchema = zod_1.z.string().regex(/^[a-f0-9]{40}$/);
exports.genesisImageSchema = zod_1.z.string()
    .regex(/^korenetsacr\.azurecr\.io\/(?:mcp\/)?genesis@sha256:[a-f0-9]{64}$/);
function parseGenesisImageReference(image) {
    const reference = exports.genesisImageSchema.parse(image);
    return {
        repository: reference.startsWith('korenetsacr.azurecr.io/mcp/genesis@')
            ? 'mcp/genesis' : 'genesis',
        digest: digestSchema.parse(reference.split('@')[1]),
    };
}
function sha256(bytes) {
    return (0, node_crypto_1.createHash)('sha256').update(bytes).digest('hex');
}
async function bounded(stream, limit = LIMIT) {
    const chunks = [];
    let length = 0;
    for await (const chunk of stream) {
        const bytes = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
        length += bytes.length;
        if (length > limit)
            throw new Error('Genesis evidence download exceeds limit');
        chunks.push(bytes);
    }
    return Buffer.concat(chunks);
}
function reader(repository) {
    const tokenFile = process.env['GENESIS_ROLLOUT_GITHUB_TOKEN_FILE'];
    if (!tokenFile)
        throw new Error('Genesis GitHub read credential file is required');
    const token = (0, node_fs_1.readFileSync)(tokenFile, 'utf8').trim();
    if (!token)
        throw new Error('Genesis GitHub read credential is empty');
    const registry = new container_registry_1.ContainerRegistryContentClient('https://korenetsacr.azurecr.io', repository, new identity_1.DefaultAzureCredential());
    return {
        github: async (path) => {
            const response = await fetch(`https://api.github.com/repos/Kore-Collective-Pty-Ltd/KoreNet/${path}`, {
                headers: { Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' },
                redirect: 'error', signal: AbortSignal.timeout(20_000),
            });
            if (!response.ok || !response.body)
                throw new Error(`Genesis GitHub read failed (${response.status})`);
            const chunks = [];
            let length = 0;
            for await (const chunk of response.body) {
                length += chunk.length;
                if (length > 4 * 1024 * 1024)
                    throw new Error('Genesis GitHub response exceeds limit');
                chunks.push(chunk);
            }
            return JSON.parse(Buffer.concat(chunks).toString('utf8'));
        },
        manifest: async (digest) => {
            const result = await registry.getManifest(digestSchema.parse(digest), { abortSignal: AbortSignal.timeout(20_000) });
            if (result.content.length > 1024 * 1024)
                throw new Error('Genesis manifest exceeds limit');
            return result.content;
        },
        blob: async (digest) => {
            const result = await registry.downloadBlob(digestSchema.parse(digest), { abortSignal: AbortSignal.timeout(60_000) });
            return bounded(result.content);
        },
    };
}
async function runtimeHashInLayer(bytes, mediaType) {
    const gzip = ['application/vnd.oci.image.layer.v1.tar+gzip', 'application/vnd.docker.image.rootfs.diff.tar.gzip'].includes(mediaType);
    if (!gzip && mediaType !== 'application/vnd.oci.image.layer.v1.tar')
        throw new Error('Unsupported Genesis image layer media type');
    if (bytes.length > LIMIT)
        throw new Error('Genesis layer exceeds limit');
    const tar = gzip ? (0, node_zlib_1.gunzipSync)(bytes, { maxOutputLength: LIMIT }) : bytes;
    return new Promise((resolve, reject) => {
        const archive = (0, tar_stream_1.extract)();
        let found;
        let invalid = false;
        archive.on('entry', (header, stream, next) => {
            const name = header.name.replace(/^(\.\/)+/, '').replace(/\/$/, '');
            const ancestors = ['app', 'app/dist', 'app/dist/index.js'];
            const whiteouts = ['.wh.app', '.wh..wh..opq', 'app/.wh.dist', 'app/.wh..wh..opq', 'app/dist/.wh.index.js', 'app/dist/.wh..wh..opq'];
            if (whiteouts.includes(name) || (ancestors.includes(name) && !['file', 'directory'].includes(header.type ?? 'file')))
                invalid = true;
            const hash = (0, node_crypto_1.createHash)('sha256');
            if (name === 'app/dist/index.js') {
                if (found || header.type !== 'file')
                    invalid = true;
                stream.on('data', chunk => {
                    if (!Buffer.isBuffer(chunk))
                        archive.destroy(new Error('Invalid Genesis archive chunk'));
                    else
                        hash.update(chunk);
                });
                stream.on('end', () => { found = hash.digest('hex'); next(); });
            }
            else {
                stream.on('end', next);
                stream.resume();
            }
            stream.on('error', reject);
        });
        archive.on('error', reject);
        archive.on('finish', () => invalid ? reject(new Error('Genesis runtime layer contains ambiguous links or whiteouts')) : resolve(found));
        archive.end(tar);
    });
}
async function verifyGenesisBuildEvidence(build, supplied) {
    const { repository, digest } = parseGenesisImageReference(build.image);
    const source = supplied ?? reader(repository);
    const workflow = zod_1.z.object({ head_sha: commitSchema, status: zod_1.z.literal('completed'), conclusion: zod_1.z.literal('success'), path: zod_1.z.literal('.github/workflows/genesis-block07-canonical-ci.yml') })
        .parse(await source.github(`actions/runs/${build.workflowRunId}`));
    if (workflow.head_sha !== build.sourceCommit)
        throw new Error('Genesis source CI commit mismatch');
    const commit = zod_1.z.object({ sha: commitSchema, tree: zod_1.z.object({ sha: commitSchema }) }).parse(await source.github(`git/commits/${build.sourceCommit}`));
    if (commit.sha !== build.sourceCommit)
        throw new Error('Genesis source commit mismatch');
    let treeSha = commit.tree.sha;
    for (const part of ['Tools', 'mcp-genesis-server']) {
        const tree = zod_1.z.object({ truncated: zod_1.z.literal(false), tree: zod_1.z.array(zod_1.z.object({ path: zod_1.z.string(), type: zod_1.z.string(), sha: commitSchema })) })
            .parse(await source.github(`git/trees/${treeSha}`));
        const entry = tree.tree.find(item => item.path === part && item.type === 'tree');
        if (!entry)
            throw new Error('Genesis source directory missing');
        treeSha = entry.sha;
    }
    if (treeSha !== build.sourceTree)
        throw new Error('Genesis source tree mismatch');
    const raw = await source.manifest(digest);
    if (raw.length > 1024 * 1024)
        throw new Error('Genesis manifest exceeds limit');
    if (`sha256:${sha256(raw)}` !== digest)
        throw new Error('Genesis manifest digest mismatch');
    let document = JSON.parse(raw.toString('utf8'));
    if (document && typeof document === 'object' && 'manifests' in document) {
        const index = zod_1.z.object({
            schemaVersion: zod_1.z.literal(2),
            mediaType: zod_1.z.enum(['application/vnd.oci.image.index.v1+json',
                'application/vnd.docker.distribution.manifest.list.v2+json']),
            manifests: zod_1.z.array(zod_1.z.object({
                digest: digestSchema,
                size: zod_1.z.number().int().positive().max(1024 * 1024),
                mediaType: zod_1.z.enum(['application/vnd.oci.image.manifest.v1+json',
                    'application/vnd.docker.distribution.manifest.v2+json']),
                platform: zod_1.z.object({
                    os: zod_1.z.string(), architecture: zod_1.z.string(), variant: zod_1.z.string().optional(),
                }).optional(),
            })).min(1).max(16),
        }).parse(document);
        const matches = index.manifests.filter(item => item.platform?.os === 'linux'
            && item.platform.architecture === 'amd64' && !item.platform.variant);
        if (matches.length !== 1)
            throw new Error('Genesis image must have exactly one linux/amd64 manifest');
        const selected = matches[0];
        const platformBytes = await source.manifest(selected.digest);
        if (platformBytes.length !== selected.size
            || `sha256:${sha256(platformBytes)}` !== selected.digest) {
            throw new Error('Genesis platform manifest digest or size mismatch');
        }
        document = JSON.parse(platformBytes.toString('utf8'));
        if (document && typeof document === 'object' && 'manifests' in document) {
            throw new Error('Nested Genesis image indexes are not supported');
        }
    }
    const manifest = zod_1.z.object({
        schemaVersion: zod_1.z.literal(2),
        mediaType: zod_1.z.enum(['application/vnd.oci.image.manifest.v1+json',
            'application/vnd.docker.distribution.manifest.v2+json']).optional(),
        layers: zod_1.z.array(zod_1.z.object({
            digest: digestSchema, size: zod_1.z.number().int().nonnegative().max(LIMIT), mediaType: zod_1.z.string(),
        })).min(1).max(64)
    }).parse(document);
    let downloaded = 0;
    for (const layer of [...manifest.layers].reverse()) {
        downloaded += layer.size;
        if (downloaded > LIMIT * 4)
            throw new Error('Genesis layer inspection exceeds total bound');
        const bytes = await source.blob(layer.digest);
        if (bytes.length !== layer.size || `sha256:${sha256(bytes)}` !== layer.digest)
            throw new Error('Genesis layer digest mismatch');
        const actual = await runtimeHashInLayer(bytes, layer.mediaType);
        if (actual !== undefined) {
            if (actual !== build.runtimeSha256)
                throw new Error('Genesis runtime artifact mismatch');
            return;
        }
    }
    throw new Error('Genesis runtime artifact is absent');
}
//# sourceMappingURL=genesisMcpBuildEvidence.js.map