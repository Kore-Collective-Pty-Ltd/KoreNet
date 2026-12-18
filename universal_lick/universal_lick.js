#!/usr/bin/env node
// Universal LICK launcher - chooses runtime and mode and delegates to the appropriate signer
const { spawnSync } = require('child_process');
const path = require('path');

function runPython(args) {
  const python = process.env.PYTHON || 'python';
  const script = path.join(__dirname, 'runtimes', 'python_signer.py');
  const res = spawnSync(python, [script, ...args], { stdio: 'inherit' });
  process.exit(res.status);
}

function runNode(args) {
  const script = path.join(__dirname, 'runtimes', 'node_signer.js');
  const res = spawnSync('node', [script, ...args], { stdio: 'inherit' });
  process.exit(res.status);
}

const runtime = process.argv[2];
const mode = process.argv[3];
const rest = process.argv.slice(4);

if (!runtime || !mode) {
  console.log('Usage: universal_lick.js <python|node> <bulk|live> [...args]');
  process.exit(2);
}

if (runtime === 'python') runPython([mode, ...rest]);
else if (runtime === 'node') runNode([mode, ...rest]);
else {
  console.error('Unknown runtime: ' + runtime);
  process.exit(2);
}
