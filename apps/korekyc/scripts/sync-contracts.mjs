import { readFile, mkdir, writeFile, access } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { resolve, dirname } from 'node:path';
import assert from 'node:assert/strict';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const repository = resolve(root, '../..');
const references = ['config/fleet/eventbus-message-schema.v1.json', 'services/shared/omegafinal_product_fabric.v1.json'];
const output = resolve(root, 'config/shared-contracts.json');
let available = true;
for (const path of references) {
  try { await access(resolve(repository, path)); }
  catch (error) { if (error.code !== 'ENOENT') throw error; available = false; }
}
if (!available) {
  const snapshot = JSON.parse(await readFile(output, 'utf8'));
  assert.equal(snapshot.schema, 'korenet.kyc.shared-contracts/v1');
  process.stdout.write('Using packaged shared-contract snapshot; upstream freshness not verified.\n');
} else {
  const sources = await Promise.all(references.map(async path => {
    const bytes = await readFile(resolve(repository, path));
    return { path, sha256: createHash('sha256').update(bytes).digest('hex'), document: JSON.parse(bytes.toString()) };
  }));
  assert.equal(sources[0].document.$id, 'https://schema.korenet.cloud/fleet/eventbus-message.v1.json');
  assert.equal(sources[1].document.schema, 'korenet.omegafinal-product-fabric/v1');
  const snapshot = { schema: 'korenet.kyc.shared-contracts/v1',
    sources: sources.map(({ path, sha256 }) => ({ path, sha256 })),
    eventEnvelope: sources[0].document,
    productFabric: { schema: sources[1].document.schema, mode: sources[1].document.mode,
      executionMode: sources[1].document.executionMode,
      clientSurfaces: Object.keys(sources[1].document.sharedIntegration.clientSurfaces),
      transportTrunks: sources[1].document.sharedIntegration.transportTrunks.required } };
  await mkdir(dirname(output), { recursive: true });
  await writeFile(output, `${JSON.stringify(snapshot, null, 2)}\n`);
  process.stdout.write('Synchronized versioned shared event and product-fabric contracts.\n');
}