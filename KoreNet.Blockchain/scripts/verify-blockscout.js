// Verify a deployed contract on the KoreChain Blockscout explorer.
// Env: BLOCKSCOUT_URL (default https://explorer.korenet.cloud), VERIFY_ADDRESS, BUILD_INFO (optional)
const fs = require('fs');
const path = require('path');

const BASE = process.env.BLOCKSCOUT_URL || 'https://explorer.korenet.cloud';
const ADDRESS = process.env.VERIFY_ADDRESS || '0x574794091cF674317a5b276C499b5Bca9084B370';

(async () => {
  // find build-info containing the contract whose runtime matches onchain
  const rpc = process.env.RPC_URL || 'https://rpc.korenet.cloud';
  const chainRes = await fetch(rpc, { method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'eth_getCode', params: [ADDRESS, 'latest'] }) });
  const { result: chain } = await chainRes.json();
  if (!chain || chain === '0x') throw new Error('no code at address on ' + rpc);

  let match = null;
  for (const f of fs.readdirSync('artifacts/build-info')) {
    const bi = JSON.parse(fs.readFileSync(path.join('artifacts/build-info', f), 'utf8'));
    for (const [src, contracts] of Object.entries(bi.output.contracts)) {
      for (const [name, c] of Object.entries(contracts)) {
        const rt = '0x' + c.evm.deployedBytecode.object;
        if (rt === chain) { match = { f, bi, name }; }
      }
    }
  }
  if (!match) {
    // fall back to prefix match (metadata tail can differ)
    for (const f of fs.readdirSync('artifacts/build-info')) {
      const bi = JSON.parse(fs.readFileSync(path.join('artifacts/build-info', f), 'utf8'));
      for (const [src, contracts] of Object.entries(bi.output.contracts)) {
        for (const [name, c] of Object.entries(contracts)) {
          const rt = '0x' + c.evm.deployedBytecode.object;
          if (rt.length === chain.length && chain.startsWith(rt.slice(0, 200))) match = { f, bi, name };
        }
      }
    }
  }
  if (!match) throw new Error('no build-info matches onchain bytecode');
  console.log('matched:', match.name, 'in', match.f, 'solc', match.bi.solcLongVersion);

  const compiler = 'v' + match.bi.solcLongVersion; // e.g. v0.8.24+commit.e11b9ed9
  const form = new FormData();
  form.set('compiler_version', compiler);
  form.set('license_type', 'none');
  form.set('files[0]', new Blob([JSON.stringify(match.bi.input)], { type: 'application/json' }), 'input.json');
  const r = await fetch(`${BASE}/api/v2/smart-contracts/${ADDRESS}/verification/via/standard-input`, {
    method: 'POST', body: form
  });
  const text = await r.text();
  console.log(r.status, text.slice(0, 600));
})().catch(e => { console.error(e.message || e); process.exit(1); });
