const fs = require('node:fs');
const crypto = require('node:crypto');

const BASE_IMAGE = 'korenetsacr.azurecr.io/mcp/runbook-executor@sha256:a90880bd017e290c8b8c3e9613092de792109451d1422637e2a3063ad6a79a04';
const BASE_CONTROLLER_SHA256 = 'd040c220e016c1e2f287733f1b1204fcc6494fa274d48f3a8b936f29d7b54c6b';
const hash = value => crypto.createHash('sha256').update(value).digest('hex');

function patchController(input) {
  if (hash(input) !== BASE_CONTROLLER_SHA256) {
    throw new Error('Unreviewed executor baseline; reconcile the live image before patching');
  }
  const source = input.toString('utf8');
  const marker = 'else if (runbookId === GLOBALPIPELINES_IMAGE_BUILD_RUNBOOK_ID) {';
  const start = source.indexOf(marker);
  if (start < 0 || source.indexOf(marker, start + marker.length) !== -1) {
    throw new Error('Expected exactly one GlobalPipelines build dispatcher');
  }
  if (!source.includes('async function dispatchSimplePythonRunbookAsync(')) {
    throw new Error('Reviewed baseline must already contain the asynchronous dispatcher');
  }
  const end = source.indexOf('else if (runbookId ===', start + marker.length);
  if (end < 0) throw new Error('Dispatcher boundary was not found');
  const branch = source.slice(start, end);
  const before = "const dispatched = dispatchSimplePythonRunbook(node_path_1.default.join('Scripts', 'rb_globalpipelines_image_build_001.py'), corrId, confirmationPhrase, runbookId, parameters);";
  const after = before.replace('= dispatchSimplePythonRunbook(', '= await dispatchSimplePythonRunbookAsync(');
  if (branch.split(before).length !== 2) throw new Error('Reviewed dispatch expression differs');
  const offset = start + branch.indexOf(before);
  const output = Buffer.from(source.slice(0, offset) + after + source.slice(offset + before.length));
  if (!output.toString('utf8').includes(after)
      || output.toString('utf8').replace(after, before) !== source) {
    throw new Error('Patch changed bytes outside the reviewed dispatch expression');
  }
  return {
    output,
    provenance: {
      baseImage: BASE_IMAGE,
      baseControllerSha256: BASE_CONTROLLER_SHA256,
      controllerSha256: hash(output),
      change: 'Await existing asynchronous GlobalPipelines image-build dispatcher',
      unchanged: ['approval', 'PNR', 'kill-switch', 'nonce', 'tenant', 'runbook parameters', 'timeout', 'all other dispatchers'],
    },
  };
}

if (require.main === module) {
  const [inputPath, outputPath, provenancePath] = process.argv.slice(2);
  if (!inputPath || !outputPath || !provenancePath) throw new Error('Input, output and provenance paths are required');
  const result = patchController(fs.readFileSync(inputPath));
  fs.writeFileSync(outputPath, result.output, { flag: 'wx' });
  fs.writeFileSync(provenancePath, JSON.stringify(result.provenance, null, 2) + '\n', { flag: 'wx' });
}

module.exports = { patchController };
