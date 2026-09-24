// Node.js signer for Universal LICK Module
// - loadPfx: attempt to load PKCS#12 using node-forge if available
// - signPayload: sign a JSON payload (PKCS#1 v1.5 with SHA256) or fallback to HMAC
// - bulkResign: sign all JSON files in an input directory -> output directory
// - autoSignAndPost: sign a single JSON and optionally post to a vault endpoint

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

let forge = null;
try {
  forge = require('node-forge');
} catch (e) {
  // node-forge optional; we'll fall back to HMAC when absent
}

function loadPfx(pfxPath, password) {
  if (pfxPath && fs.existsSync(pfxPath) && forge) {
    try {
      const data = fs.readFileSync(pfxPath);
      const p12Asn1 = forge.asn1.fromDer(data.toString('binary'));
      const p12 = forge.pkcs12.pkcs12FromAsn1(p12Asn1, password);
      // return private key and cert
      const bags = p12.getBags({ bagType: forge.pki.oids.keyBag });
      const key = bags[forge.pki.oids.keyBag] && bags[forge.pki.oids.keyBag][0];
      return { type: 'pfx', key: key, cert: null };
    } catch (e) {
      console.warn('Failed to load PFX with node-forge, falling back to HMAC', e);
    }
  }
  const secret = process.env.UNIVERSAL_LICK_SECRET || crypto.createHash('sha256').update(process.cwd()).digest('hex');
  return { type: 'hmac', secret: secret };
}

function signPayload(payload, keyMaterial, certRef) {
  const payloadJson = JSON.stringify(payload);
  const timestamp = new Date().toISOString();
  let signature;
  let signMethod;
  if (keyMaterial.type === 'pfx' && keyMaterial.key) {
    // Attempt a PKCS#1 v1.5 sign using node-forge
    try {
      const md = forge.md.sha256.create();
      md.update(payloadJson, 'utf8');
      const sig = keyMaterial.key.sign(md);
      signature = Buffer.from(sig, 'binary').toString('base64');
      signMethod = 'pfx-pkcs1v15-sha256';
    } catch (e) {
      console.warn('PFX signing failed, falling back to HMAC', e);
    }
  }
  if (!signature) {
    // HMAC fallback
    const hm = crypto.pbkdf2Sync(payloadJson, keyMaterial.secret, 1000, 32, 'sha256');
    signature = hm.toString('base64');
    signMethod = 'hmac-pbkdf2-sha256';
  }
  const vaultProof = crypto.createHash('sha256').update(payloadJson + signature).digest('hex');
  return {
    payload: payload,
    signed_at: timestamp,
    cert_ref: certRef || process.env.UNIVERSAL_LICK_CERT_REF || 'UNSET',
    sign_method: signMethod,
    signature: signature,
    vault_proof: vaultProof
  };
}

function bulkResign(inputDir, outputDir, pfxPath, pfxPassword) {
  inputDir = path.resolve(inputDir || 'transactions');
  outputDir = path.resolve(outputDir || 'signed_transactions');
  if (!fs.existsSync(outputDir)) fs.mkdirSync(outputDir, { recursive: true });
  const keyMaterial = loadPfx(pfxPath, pfxPassword);
  const files = fs.readdirSync(inputDir).filter(f => f.endsWith('.json'));
  let processed = 0;
  for (const f of files) {
    try {
      const full = path.join(inputDir, f);
      const payload = JSON.parse(fs.readFileSync(full, 'utf8'));
      const signed = signPayload(payload, keyMaterial, pfxPath);
      fs.writeFileSync(path.join(outputDir, f), JSON.stringify(signed, null, 2), 'utf8');
      processed++;
      console.log(`Signed: ${f}`);
    } catch (e) {
      console.warn(`Skipping ${f}: ${e}`);
    }
  }
  console.log(`Bulk resign complete: ${processed} files processed`);
  return processed;
}

async function autoSignAndPost(filePath, outputDir = 'signed_transactions', pfxPath, pfxPassword, postFlag = false) {
  const p = path.resolve(filePath);
  if (!fs.existsSync(p)) {
    console.error('File not found: ' + p);
    return false;
  }
  const payload = JSON.parse(fs.readFileSync(p, 'utf8'));
  const keyMaterial = loadPfx(pfxPath, pfxPassword);
  const signed = signPayload(payload, keyMaterial, pfxPath);
  if (!fs.existsSync(outputDir)) fs.mkdirSync(outputDir, { recursive: true });
  const outPath = path.join(outputDir, path.basename(p));
  fs.writeFileSync(outPath, JSON.stringify(signed, null, 2), 'utf8');
  console.log('Auto-signed file saved: ' + outPath);

  const vaultUrl = process.env.UNIVERSAL_LICK_VAULT_URL;
  if (postFlag || vaultUrl) {
    const allow = process.env.UNIVERSAL_LICK_ALLOW_POST === '1';
    if (!allow) {
      console.warn('Vault posting disabled (set UNIVERSAL_LICK_ALLOW_POST=1 to enable)');
      return true;
    }
    try {
      const fetch = require('node-fetch');
      const res = await fetch(vaultUrl || '', { method: 'POST', body: JSON.stringify(signed), headers: { 'Content-Type': 'application/json' } });
      console.log('Posted to vault, status: ' + res.status);
      return res.status === 200;
    } catch (e) {
      console.error('Failed to post to vault: ' + e);
      return false;
    }
  }
  return true;
}

module.exports = { loadPfx, signPayload, bulkResign, autoSignAndPost };

// If invoked directly, provide a small CLI
if (require.main === module) {
  const argv = process.argv.slice(2);
  const mode = argv[0];
  if (mode === 'bulk') {
    const input = argv[1] || 'transactions';
    const out = argv[2] || 'signed_transactions';
    bulkResign(input, out, process.env.UNIVERSAL_LICK_PFX, process.env.UNIVERSAL_LICK_PFX_PASS);
  } else if (mode === 'live') {
    const file = argv[1];
    const out = argv[2] || 'signed_transactions';
    autoSignAndPost(file, out, process.env.UNIVERSAL_LICK_PFX, process.env.UNIVERSAL_LICK_PFX_PASS, argv.includes('--post'))
      .then(res => process.exit(res ? 0 : 2));
  } else {
    console.log('Usage: node node_signer.js <bulk|live> [args]');
  }
}
