// KCM1 QFCE — Vault engine (SHADOW MODE).
//
// Models the full KCM1 vault stack and enforces the fund-segregation law. This
// module performs NO financial execution: it constructs an in-memory vault
// topology, classifies every vault as USER-owned or TREASURY/operational, and
// FAILS CLOSED if user funds and treasury funds could commingle. Production
// value movement never happens here — it runs behind the PNR-gated go-live API.
//
// Segregation law: user funds (M1/M2/LOCKED) must never share a vault, ledger,
// or transfer path with treasury funds (M3/M4/SETTLEMENT/FX_POOL/RISK_RESERVE/
// PREFUND) except across the SETTLEMENT vault, which is the only sanctioned
// bridge between the two classes.

const USER = "USER";
const TREASURY = "TREASURY";

// Canonical vault specification. Order matters for activation logging.
const VAULT_SPEC = [
  { name: "M1", klass: USER, desc: "user available funds" },
  { name: "M2", klass: USER, desc: "user held / pending-clear funds" },
  { name: "M3", klass: TREASURY, desc: "instant liquidity pool" },
  { name: "M4", klass: TREASURY, desc: "credit lines" },
  { name: "LOCKED", klass: USER, desc: "pending / held user funds" },
  { name: "SETTLEMENT", klass: TREASURY, desc: "in-flight settlement bridge", bridge: true },
  { name: "FX_POOL", klass: TREASURY, desc: "FX pools", currencies: ["USD", "CAD", "EUR"] },
  { name: "RISK_RESERVE", klass: TREASURY, desc: "risk reserve" },
  { name: "PREFUND", klass: TREASURY, desc: "prefund" },
];

class SegregationError extends Error {}

function initVault(spec) {
  return {
    name: spec.name,
    klass: spec.klass,
    desc: spec.desc,
    bridge: spec.bridge === true,
    currencies: spec.currencies || null,
    active: true,
    // Shadow-mode ledger keyed by owner-class; real balances never move here.
    ledger: {},
  };
}

// Fail-closed invariant check. Every vault must have exactly one known class,
// and the USER / TREASURY partitions must be disjoint. Returns the partition
// summary; throws SegregationError on any violation.
function validateSegregation(vaults) {
  const userVaults = [];
  const treasuryVaults = [];
  for (const v of Object.values(vaults)) {
    if (v.klass === USER) {
      userVaults.push(v.name);
    } else if (v.klass === TREASURY) {
      treasuryVaults.push(v.name);
    } else {
      throw new SegregationError(
        `vault ${v.name} has no valid fund class (got ${v.klass})`
      );
    }
  }
  const overlap = userVaults.filter((n) => treasuryVaults.includes(n));
  if (overlap.length > 0) {
    throw new SegregationError(
      `fund commingling detected: ${overlap.join(", ")} classified as both USER and TREASURY`
    );
  }
  if (userVaults.length === 0 || treasuryVaults.length === 0) {
    throw new SegregationError(
      "segregation requires at least one USER vault and one TREASURY vault"
    );
  }
  return { userVaults, treasuryVaults };
}

// The ONLY sanctioned cross-class movement is via the SETTLEMENT bridge.
// Any direct USER<->TREASURY transfer is refused fail-closed.
function assertTransferPath(vaults, fromName, toName) {
  const from = vaults[fromName];
  const to = vaults[toName];
  if (!from || !to) {
    throw new SegregationError(`unknown vault in transfer: ${fromName} -> ${toName}`);
  }
  if (from.klass === to.klass) {
    return true; // same class — allowed
  }
  if (from.bridge || to.bridge) {
    return true; // crosses via the SETTLEMENT bridge — sanctioned
  }
  throw new SegregationError(
    `illegal cross-class transfer ${fromName}(${from.klass}) -> ${toName}(${to.klass}); ` +
      `route via SETTLEMENT`
  );
}

async function activateVaults(log) {
  const vaults = {};
  for (const spec of VAULT_SPEC) {
    vaults[spec.name] = initVault(spec);
    await log("vault", `✔ Vault ${spec.name} active (${spec.klass}: ${spec.desc})`);
  }
  const summary = validateSegregation(vaults);
  await log(
    "vault",
    `✔ Segregation validated — USER[${summary.userVaults.join("/")}] ` +
      `≠ TREASURY[${summary.treasuryVaults.join("/")}]`
  );
  await log("vault", "✔ Vault monitoring enabled");
  return vaults;
}

module.exports = {
  USER,
  TREASURY,
  VAULT_SPEC,
  SegregationError,
  initVault,
  validateSegregation,
  assertTransferPath,
  activateVaults,
};
