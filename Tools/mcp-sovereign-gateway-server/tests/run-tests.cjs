const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const files = fs.readdirSync(__dirname)
  .filter(file => file.endsWith('.test.cjs'))
  .sort()
  .map(file => path.join(__dirname, file));

if (files.length === 0) {
  console.error('No node:test files found');
  process.exit(1);
}

const result = spawnSync(process.execPath, ['--experimental-transform-types', '--test', ...files], { stdio: 'inherit' });
process.exit(result.status ?? 1);
