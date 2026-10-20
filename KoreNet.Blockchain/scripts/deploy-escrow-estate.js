/* eslint-disable no-console */
// Deploy the full KoreNet escrow contract estate to KoreChain (Besu, chainId 7777).
// Standalone: compiles with bundled solc-js, deploys with ethers v6.
// Usage: KORECHAIN_RPC_URL=... KORECHAIN_DEPLOYER_KEY=0x... node scripts/deploy-escrow-estate.js
const fs = require("fs");
const path = require("path");
const solc = require("solc");
const { ethers } = require("ethers");

const ROOT = path.join(__dirname, "..");
const CONTRACTS = {
  "contracts/external/OmniversalEscrowEntry.sol": ["OmniversalEscrow", []],
  "contracts/external/KoreEscrowEntry.sol": ["KoreEscrow", null], // args need deployer addr
  "contracts/bridge/EscrowVault.sol": ["EscrowVault", null],      // [admin, threshold]
  "contracts/escrow/CentralBankEscrowSystem.sol": ["CentralBankEscrowSystem", []],
  // expanded variants — deployed under distinct labels
  "../Infrastructure/blockchain/omniversal-escrow-contract.sol": ["OmniversalEscrow", [], "OmniversalEscrowGlobal"],
  "../ITT-Transmission-Settlement-Escrow/contracts/KoreEscrow.sol": ["KoreEscrow", null, "KoreEscrowITT"],
};

function compile(sources) {
  const input = {
    language: "Solidity",
    sources,
    settings: {
      viaIR: true,
      evmVersion: "london",
      optimizer: { enabled: true, runs: 200 },
      outputSelection: { "*": { "*": ["abi", "evm.bytecode"] } },
    },
  };
  const find = (importPath) => {
    const candidates = [
      path.join(ROOT, importPath),
      path.join(ROOT, "node_modules", importPath),
    ];
    for (const c of candidates) {
      if (fs.existsSync(c)) return { contents: fs.readFileSync(c, "utf8") };
    }
    return { error: `not found: ${importPath}` };
  };
  const out = JSON.parse(solc.compile(JSON.stringify(input), { import: find }));
  const errs = (out.errors || []).filter((e) => e.severity === "error");
  if (errs.length) {
    errs.forEach((e) => console.error(e.formattedMessage));
    throw new Error("compilation failed");
  }
  return out.contracts;
}

async function main() {
  const rpc = process.env.KORECHAIN_RPC_URL || "http://127.0.0.1:8545";
  const key = process.env.KORECHAIN_DEPLOYER_KEY;
  if (!key) throw new Error("KORECHAIN_DEPLOYER_KEY env required");

  const provider = new ethers.JsonRpcProvider(rpc);
  const wallet = new ethers.Wallet(key.startsWith("0x") ? key : "0x" + key, provider);
  const net = await provider.getNetwork();
  const block = await provider.getBlock("latest");
  console.log(`chainId=${net.chainId} block=${block.number} gasLimit=${block.gasLimit} deployer=${wallet.address}`);

  const sources = {};
  for (const f of Object.keys(CONTRACTS)) {
    sources[f] = { content: fs.readFileSync(path.join(ROOT, f), "utf8") };
  }
  const compiled = compile(sources);

  const admin = process.env.ADMIN_ADDRESS || wallet.address;
  const oracle = process.env.ORACLE_ADDRESS || wallet.address;
  const threshold = parseInt(process.env.VAULT_THRESHOLD || "1", 10);

  const gasLimit = block.gasLimit > 30_000_000n ? 15_000_000n : (block.gasLimit * 9n) / 10n;
  const results = { network: { chainId: Number(net.chainId) }, deployer: wallet.address, deployedAt: new Date().toISOString(), contracts: {}, receipts: {} };

  const only = (process.env.DEPLOY_ONLY || "").split(",").map((s) => s.trim()).filter(Boolean);
  for (const [file, def] of Object.entries(CONTRACTS)) {
    const [name] = def;
    const label = def[2] || name;
    if (only.length && !only.includes(name) && !only.includes(label) && !only.includes(file)) continue;
    let args = def[1];
    if (name === "KoreEscrow") args = [admin, oracle];
    if (name === "EscrowVault") args = [admin, threshold];
    const art = compiled[file][name];
    const factory = new ethers.ContractFactory(art.abi, art.evm.bytecode.object, wallet);
    console.log(`deploying ${label}...`);
    const c = await factory.deploy(...args, { gasLimit, gasPrice: 0 });
    const rcpt = await c.deploymentTransaction().wait();
    const addr = await c.getAddress();
    const code = await provider.getCode(addr);
    if (code === "0x") throw new Error(`${label} deployed at ${addr} but no code present`);
    results.contracts[label] = addr;
    results.receipts[label] = { txHash: rcpt.hash, blockNumber: rcpt.blockNumber, status: rcpt.status, codeBytes: (code.length - 2) / 2 };
    console.log(`${label} -> ${addr} (tx ${rcpt.hash} block ${rcpt.blockNumber} status ${rcpt.status})`);
  }

  const outFile = path.join(ROOT, "deployments", `escrow-estate-korechain-${Date.now()}.json`);
  fs.writeFileSync(outFile, JSON.stringify(results, null, 2));
  console.log(`recorded: ${outFile}`);
}

main().catch((e) => { console.error(e.message || e); process.exit(1); });
