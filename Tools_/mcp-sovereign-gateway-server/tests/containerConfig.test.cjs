const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

test('container healthcheck follows the configured gateway port and installs locked dependencies', () => {
  const dockerfile = fs.readFileSync(path.resolve(__dirname, '../Dockerfile'), 'utf8');
  assert.match(dockerfile, /HEALTHCHECK[\s\S]*\$\{HEALTH_PORT:-\$\{PORT:-8080\}\}/);
  assert.match(dockerfile, /\/health(\s|"|$)/);
  assert.match(dockerfile, /RUN npm ci --ignore-scripts/);
  assert.match(dockerfile, /RUN npm ci --omit=dev --ignore-scripts/);
  assert.equal(dockerfile.includes('npm install'), false);
});
