#!/usr/bin/env node
/**
 * Sovereign quorum / witness signing CLI — Node.js equivalent of
 * Scripts/sovereign_sign_quorum.py `sign`, for signers who have Node but no
 * Python toolchain.
 *
 * Usage:
 *   node docs/runbooks/tools/sign_quorum.js <signerId> --request <path-to-request.json> [--vault koreconfigsa] [--out <sig-file.json>]
 *
 * What it does (identical semantics to the Python signer):
 *   - Fetches YOUR Ed25519 private seed (base64, 32 bytes) from Key Vault
 *     secret `sovereign-signing-key-<signerId>` via `az keyvault secret show`
 *     (or from env SOVEREIGN_SIGNING_KEY if set).
 *   - Verifies the seed derives the public key published in your
 *     authorizedSigners entry — refuses if it doesn't.
 *   - Signs the canonical payload: json.dumps-style compact-sorted JSON over
 *     exactly canonicalPayloadFields (ensure_ascii equivalent).
 *   - Appends { signerId, signatureB64, signedUtc } to the request's
 *     signatures array AND writes a detached <signerId>.sig.json for
 *     collation (--out or alongside the request file).
 *
 * The key is NEVER printed, logged, or committed. The agent holds no keys.
 * Requires: node >= 18, az CLI logged in with get permission on the secret.
 */
'use strict';

const { execSync } = require('node:child_process');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const PKCS8_ED25519_PREFIX = Buffer.from('302e020100300506032b657004220420', 'hex');

function die(msg) {
  console.error(`ERROR: ${msg}`);
  process.exit(2);
}

function parseArgs(argv) {
  const args = { positional: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--request' || a === '--vault' || a === '--out') {
      args[a.slice(2)] = argv[++i];
    } else if (a.startsWith('--')) {
      die(`unknown flag: ${a}`);
    } else {
      args.positional.push(a);
    }
  }
  return args;
}

/** Compact JSON with recursively sorted keys — matches Python
 *  json.dumps(payload, separators=(',',':'), sort_keys=True) which defaults
 *  to ensure_ascii=True (non-ASCII escaped as \uXXXX). */
function canonicalize(value) {
  if (value === null) return 'null';
  if (typeof value === 'number' || typeof value === 'boolean') return JSON.stringify(value);
  if (typeof value === 'string') {
    // ensure_ascii: escape non-ASCII as \uXXXX like Python
    let out = '"';
    for (const ch of value) {
      const code = ch.codePointAt(0);
      if (code === 0x22 || code === 0x5c) out += '\\' + ch;
      else if (code === 0x08) out += '\\b';
      else if (code === 0x09) out += '\\t';
      else if (code === 0x0a) out += '\\n';
      else if (code === 0x0c) out += '\\f';
      else if (code === 0x0d) out += '\\r';
      else if (code < 0x20 || code > 0x7e) {
        if (code <= 0xffff) out += '\\u' + code.toString(16).padStart(4, '0');
        else {
          // surrogate pair for astral characters, like Python ensure_ascii
          const c = code - 0x10000;
          out += '\\u' + (0xd800 + (c >> 10)).toString(16).padStart(4, '0')
               + '\\u' + (0xdc00 + (c & 0x3ff)).toString(16).padStart(4, '0');
        }
      } else out += ch;
    }
    return out + '"';
  }
  if (Array.isArray(value)) return '[' + value.map(canonicalize).join(',') + ']';
  if (typeof value === 'object') {
    const keys = Object.keys(value).sort();
    return '{' + keys.map((k) => canonicalize(k) + ':' + canonicalize(value[k])).join(',') + '}';
  }
  throw new Error(`cannot canonicalize type ${typeof value}`);
}

function fetchSeed(signer, vault) {
  if (process.env.SOVEREIGN_SIGNING_KEY) return process.env.SOVEREIGN_SIGNING_KEY.trim();
  if (!vault) die('no signing key: set SOVEREIGN_SIGNING_KEY or pass --vault <keyvault-name>');
  const az = process.platform === 'win32' ? 'az.cmd' : 'az';
  let out;
  try {
    out = execSync(
      `${az} keyvault secret show --vault-name ${vault} --name sovereign-signing-key-${signer} --query value -o tsv`,
      { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }
    ).trim();
  } catch (e) {
    die(`Key Vault fetch failed for 'sovereign-signing-key-${signer}': ${e.stderr ? e.stderr.toString().trim() : e.message}`);
  }
  if (!out) die(`empty secret 'sovereign-signing-key-${signer}'`);
  return out;
}

function utc() {
  return new Date().toISOString().replace('T', 'T').replace(/\.\d+Z$/, (m) => m) // keep millis
    .replace('+00:00', 'Z');
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  const signer = (args.positional[0] || '').toLowerCase();
  if (!/^[a-z0-9][a-z0-9-]{1,62}$/.test(signer)) die('usage: sign_quorum.js <signerId> --request <file> [--vault koreconfigsa] [--out sig.json]');
  if (!args.request) die('--request <path-to-request.json> is required');

  const reqPath = path.resolve(args.request);
  if (!fs.existsSync(reqPath)) die(`request file not found: ${reqPath}`);
  const doc = JSON.parse(fs.readFileSync(reqPath, 'utf8'));

  const entry = (doc.authorizedSigners || []).find((s) => s.signerId === signer);
  if (!entry) die(`'${signer}' is not a registered signer in ${path.basename(reqPath)}`);
  if (!entry.publicKey) die(`'${signer}' has no published public key — register first`);

  const seedB64 = fetchSeed(signer, args.vault);
  const seed = Buffer.from(seedB64, 'base64');
  if (seed.length !== 32) die(`bad seed length ${seed.length} — expected 32-byte Ed25519 seed`);

  const pkcs8 = Buffer.concat([PKCS8_ED25519_PREFIX, seed]);
  const priv = crypto.createPrivateKey({ key: pkcs8, format: 'der', type: 'pkcs8' });

  const derivedPub = crypto.createPublicKey(priv)
    .export({ format: 'der', type: 'spki' }).subarray(-32).toString('base64');
  if (derivedPub !== entry.publicKey) {
    die(`private key for '${signer}' does not match published public key — refusing`);
  }

  const payload = {};
  for (const f of doc.canonicalPayloadFields || []) {
    if (!(f in doc)) die(`canonical payload field missing from request: ${f}`);
    payload[f] = doc[f];
  }
  const message = Buffer.from(canonicalize(payload), 'utf8');
  const signatureB64 = crypto.sign(null, message, priv).toString('base64');

  const sigEntry = { signerId: signer, signatureB64, signedUtc: new Date().toISOString() };
  doc.signatures = (doc.signatures || []).filter((s) => s.signerId !== signer);
  doc.signatures.push(sigEntry);
  doc.currentState = {
    signaturesPresent: doc.signatures.length,
    signaturesRequired: doc.quorumPolicy?.quorumSize ?? null,
    quorumObtained: doc.signatures.length >= (doc.quorumPolicy?.quorumSize ?? Infinity),
  };
  doc.registeredUpdatedUtc = new Date().toISOString();
  fs.writeFileSync(reqPath, JSON.stringify(doc, null, 2) + '\n', 'utf8');

  const outPath = args.out
    ? path.resolve(args.out)
    : path.join(path.dirname(reqPath), 'signer', `${signer}.sig.json`);
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, JSON.stringify(sigEntry, null, 2) + '\n', 'utf8');

  console.log(`SIGNED — ${signer}`);
  console.log(`  request updated : ${reqPath}`);
  console.log(`  detached sig    : ${outPath}`);
  console.log(`  signatures      : ${doc.currentState.signaturesPresent}/${doc.currentState.signaturesRequired}`);
}

main();
