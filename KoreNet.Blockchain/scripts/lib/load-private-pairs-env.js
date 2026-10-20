/**
 * load-private-pairs-env.js
 *
 * Optional env loader for the private-pairs liquidity scripts. Tolerantly
 * sources .env-style files if present; never required for deploy jobs —
 * the deployer image injects KORECHAIN_* vars directly.
 */
const fs = require("fs");
const path = require("path");

function loadPrivatePairsEnv() {
  const candidates = [
    path.join(__dirname, "..", ".env.private-pairs"),
    path.join(__dirname, "..", "..", ".env"),
  ];
  for (const file of candidates) {
    if (!fs.existsSync(file)) continue;
    for (const line of fs.readFileSync(file, "utf8").split(/\r?\n/)) {
      const m = line.match(/^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$/);
      if (m && process.env[m[1]] === undefined) {
        process.env[m[1]] = m[2].replace(/^["']|["']$/g, "");
      }
    }
  }
}

module.exports = { loadPrivatePairsEnv };
