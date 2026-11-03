// load-private-pairs-env.js
// Optional .env loader for the private-KoreStable-pairs tooling.
// Tolerant by design: missing env files are skipped silently so Hardhat can
// still parse the config without secrets (fail-closed at deploy time).
const fs = require("fs");
const path = require("path");

function loadPrivatePairsEnv() {
  try {
    require("dotenv");
  } catch (_) {
    // dotenv is a devDependency; if it is absent we fall back to a tiny parser.
  }
  const candidates = [
    path.join(__dirname, "..", ".env"),
    path.join(__dirname, "..", "..", ".env"),
    path.join(__dirname, "..", "..", ".env.private-pairs"),
    path.join(process.cwd(), ".env"),
    path.join(process.cwd(), ".env.private-pairs"),
  ];
  for (const file of candidates) {
    try {
      if (!fs.existsSync(file)) continue;
      const lines = fs.readFileSync(file, "utf8").split(/\r?\n/);
      for (const line of lines) {
        const m = line.match(/^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$/);
        if (!m || m[1].startsWith("#")) continue;
        if (process.env[m[1]] === undefined) {
          process.env[m[1]] = m[2].replace(/^["']|["']$/g, "");
        }
      }
    } catch (_) {
      // unreadable file -> skip
    }
  }
}

module.exports = { loadPrivatePairsEnv };
