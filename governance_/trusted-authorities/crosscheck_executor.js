#!/usr/bin/env node
/*
 * Cross-language verifier: proves a Python-signed approval envelope is accepted
 * by the runbook-executor's OWN canonicalization. Uses the compiled executor
 * module (dist/approvalEnvelope.js) exports `approvalSigningPayload` and
 * `hashApprovalParameters` — the exact functions the executor uses — so this is
 * a real byte-for-byte compatibility check, not a re-implementation.
 *
 * Usage:  node crosscheck_executor.js <input.json> [executorDistDir]
 *   input.json = { "envelope": {...}, "publicKeyPem": "...", "parameters": {...} }
 * Exit 0 + "PASS" on success; non-zero + reason otherwise.
 */
'use strict';
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

function main() {
  const inputPath = process.argv[2];
  if (!inputPath) {
    console.error('USAGE: node crosscheck_executor.js <input.json> [executorDistDir]');
    process.exit(2);
  }
  const distDir =
    process.argv[3] || path.resolve(__dirname, '..', '..', 'Tools', 'runbook-executor', 'dist');
  const modPath = path.join(distDir, 'approvalEnvelope.js');
  if (!fs.existsSync(modPath)) {
    console.error('EXECUTOR_DIST_MISSING ' + modPath);
    process.exit(5);
  }

  const input = JSON.parse(fs.readFileSync(inputPath, 'utf8'));
  const { envelope, publicKeyPem, parameters } = input;
  const executor = require(modPath);

  // 1) parametersSha256 must match the executor's own parameter hashing.
  const paramHash = executor.hashApprovalParameters(parameters);
  if (paramHash !== envelope.parametersSha256) {
    console.error(`PARAM_HASH_MISMATCH executor=${paramHash} envelope=${envelope.parametersSha256}`);
    process.exit(3);
  }

  // 2) signature must verify over the executor's canonical signing payload.
  const { signature, ...unsigned } = envelope;
  const payload = executor.approvalSigningPayload(unsigned);
  const publicKey = crypto.createPublicKey(publicKeyPem);
  const ok =
    publicKey.asymmetricKeyType === 'rsa' &&
    crypto.verify(
      'sha256',
      payload,
      { key: publicKey, padding: crypto.constants.RSA_PKCS1_PADDING },
      Buffer.from(signature, 'base64')
    );
  if (!ok) {
    console.error('SIGNATURE_MISMATCH');
    process.exit(4);
  }
  console.log('PASS');
}

main();
