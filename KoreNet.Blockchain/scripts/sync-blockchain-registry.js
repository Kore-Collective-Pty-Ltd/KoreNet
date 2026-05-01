const fs = require("fs");
const path = require("path");

const blockchainRoot = path.resolve(__dirname, "..");
const workspaceRoot = path.resolve(blockchainRoot, "..");
const registryPath = path.join(blockchainRoot, "deployments", "contract-registry.json");
const docsPath = path.join(workspaceRoot, "docs", "BLOCKCHAIN_ASSET_REGISTRY.md");

function readJson(filePath) {
  return JSON.parse(fs.readFileSync(filePath, "utf8"));
}

function writeJson(filePath, value) {
  fs.writeFileSync(filePath, `${JSON.stringify(value, null, 2)}\n`);
}

function fileExists(filePath) {
  return fs.existsSync(filePath);
}

function findLatestFile(dirPath, matcher, filter) {
  if (!fileExists(dirPath)) {
    return null;
  }

  const candidates = fs
    .readdirSync(dirPath)
    .filter((name) => matcher.test(name))
    .map((name) => path.join(dirPath, name))
    .filter((filePath) => {
      if (!filter) {
        return true;
      }

      try {
        return filter(readJson(filePath), filePath);
      } catch {
        return false;
      }
    })
    .sort((left, right) => fs.statSync(right).mtimeMs - fs.statSync(left).mtimeMs);

  return candidates[0] ?? null;
}

function toBacktickAddress(address) {
  return address ? `\`${address}\`` : "Not published in current workspace manifests";
}

function toStatus(status) {
  return status ?? "Unpublished";
}

function getCoreProductionArtifact() {
  return findLatestFile(
    path.join(blockchainRoot, "deployments"),
    /^korechain_\d+\.json$/,
    (content) => content?.network?.chainId === 7777
  );
}

function getMonetaryArtifact() {
  const deploymentsDir = path.join(blockchainRoot, "deployments");
  const preferred = [
    path.join(deploymentsDir, "monetary-layer-v2-korechain.json"),
    path.join(deploymentsDir, "monetary-layer-v2-hardhat.json"),
    path.join(deploymentsDir, "monetary-layer-v2-localhost.json"),
  ];

  return preferred.find(fileExists) ?? null;
}

function getPrivatePairsArtifact() {
  const deploymentsDir = path.join(blockchainRoot, "deployments");
  const preferred = [
    path.join(deploymentsDir, "private-korestable-pairs-korechain.json"),
    path.join(deploymentsDir, "private-korestable-pairs-hardhat.json"),
  ];

  return preferred.find(fileExists) ?? null;
}

function getBridgeArtifact(fileStem) {
  const deploymentsDir = path.join(blockchainRoot, "deployments");
  const preferred = [
    path.join(deploymentsDir, `${fileStem}-korechain.json`),
    path.join(deploymentsDir, `${fileStem}-hardhat.json`),
    path.join(deploymentsDir, `${fileStem}-localhost.json`),
  ];

  return preferred.find(fileExists) ?? null;
}

function getExternalContractsArtifact() {
  return getBridgeArtifact("external-contracts");
}

function getEcosystemArtifact() {
  const candidates = [
    findLatestFile(path.join(blockchainRoot, "deployments"), /^ecosystem-.*\.json$/),
    path.join(workspaceRoot, "deployments", "mainnet", "hardhat-ecosystem.json"),
  ];

  return candidates.find((filePath) => filePath && fileExists(filePath)) ?? null;
}

function setAddress(target, address, status) {
  target.address = address ?? null;
  target.addressStatus = status;
}

function ensureContractEntry(registry, contractName, defaults = {}) {
  registry.contracts[contractName] = registry.contracts[contractName] ?? { registrationStatus: "REGISTERED", ...defaults };
  return registry.contracts[contractName];
}

function syncRegistry() {
  const registry = readJson(registryPath);

  const coreArtifactPath = getCoreProductionArtifact();
  const monetaryArtifactPath = getMonetaryArtifact();
  const ecosystemArtifactPath = getEcosystemArtifact();
  const privatePairsArtifactPath = getPrivatePairsArtifact();
  const korebtcBridgeArtifactPath = getBridgeArtifact("korebtc-bridge");
  const lockmintBridgeArtifactPath = getBridgeArtifact("lockmint-bridge");
  const externalContractsArtifactPath = getExternalContractsArtifact();

  const coreArtifact = coreArtifactPath ? readJson(coreArtifactPath) : null;
  const monetaryArtifact = monetaryArtifactPath ? readJson(monetaryArtifactPath) : null;
  const ecosystemArtifact = ecosystemArtifactPath ? readJson(ecosystemArtifactPath) : null;
  const privatePairsArtifact = privatePairsArtifactPath ? readJson(privatePairsArtifactPath) : null;
  const korebtcBridgeArtifact = korebtcBridgeArtifactPath ? readJson(korebtcBridgeArtifactPath) : null;
  const lockmintBridgeArtifact = lockmintBridgeArtifactPath ? readJson(lockmintBridgeArtifactPath) : null;
  const externalContractsArtifact = externalContractsArtifactPath ? readJson(externalContractsArtifactPath) : null;

  if (coreArtifact?.contracts) {
    for (const [contractName, address] of Object.entries(coreArtifact.contracts)) {
      const entry = ensureContractEntry(registry, contractName);
      setAddress(entry, address, "Production");
    }
  }

  if (monetaryArtifact?.contracts) {
    for (const [contractName, address] of Object.entries(monetaryArtifact.contracts)) {
      const entry = ensureContractEntry(registry, contractName);
      setAddress(entry, address, monetaryArtifact.network === "korechain" ? "Production" : "Hardhat reference");
    }
  }

  if (ecosystemArtifact?.deploy) {
    const ecosystemContracts = {
      KoreCoin: ecosystemArtifact.deploy.tokens?.KoreCoin?.address,
      KoreSilver: ecosystemArtifact.deploy.tokens?.KoreSilver?.address,
      KoreSovereignCoin: ecosystemArtifact.deploy.tokens?.KoreSovereign?.address,
      PaymentMirrorToken: ecosystemArtifact.deploy.tokens?.PMIR?.address,
      KorePaymentMirror: ecosystemArtifact.deploy.controllers?.KorePaymentMirror?.address,
      AFRIToken: ecosystemArtifact.deploy.tokens?.AFRI?.address,
      FUXToken: ecosystemArtifact.deploy.tokens?.FUX?.address,
      HELPToken: ecosystemArtifact.deploy.tokens?.HELP?.address,
      KoreBond: ecosystemArtifact.deploy.instruments?.KoreBond?.address,
      KoreUBI: ecosystemArtifact.deploy.instruments?.KoreUBI?.address,
      KoreCard: ecosystemArtifact.deploy.instruments?.KoreCard?.address,
      KoreTimelock: ecosystemArtifact.deploy.governance?.KoreTimelock?.address,
      KoreDAO: ecosystemArtifact.deploy.governance?.KoreDAO?.address,
    };

    for (const [contractName, address] of Object.entries(ecosystemContracts)) {
      const entry = ensureContractEntry(registry, contractName);
      setAddress(entry, address ?? null, "Hardhat reference");
    }
  }

  if (privatePairsArtifact) {
    const factoryEntry = ensureContractEntry(registry, "PrivateKoreLiquidityFactory");
    setAddress(factoryEntry, privatePairsArtifact.factory ?? null, "Hardhat reference");
  }

  for (const artifact of [korebtcBridgeArtifact, lockmintBridgeArtifact, externalContractsArtifact]) {
    if (!artifact?.contracts) {
      continue;
    }

    const status = artifact?.network?.name === "korechain" || artifact?.network?.chainId === 7777
      ? "Production"
      : "Hardhat reference";

    for (const [contractName, address] of Object.entries(artifact.contracts)) {
      const entry = ensureContractEntry(registry, contractName);
      setAddress(entry, address ?? null, status);
    }
  }

  if (registry.tokens?.KUSD) {
    setAddress(registry.tokens.KUSD, registry.contracts?.KoreStable?.address ?? null, registry.contracts?.KoreStable?.addressStatus ?? "Unpublished");
  }
  if (registry.tokens?.["KORE-MW"]) {
    setAddress(registry.tokens["KORE-MW"], registry.contracts?.MasterWallet?.address ?? null, registry.contracts?.MasterWallet?.addressStatus ?? "Unpublished");
  }
  if (registry.tokens?.PMIR) {
    setAddress(registry.tokens.PMIR, registry.contracts?.PaymentMirrorToken?.address ?? null, registry.contracts?.PaymentMirrorToken?.addressStatus ?? "Unpublished");
  }
  if (registry.tokens?.KGOLD) {
    setAddress(registry.tokens.KGOLD, registry.contracts?.GoldBackedToken?.address ?? null, registry.contracts?.GoldBackedToken?.addressStatus ?? "Unpublished");
  }
  if (registry.tokens?.KBOL) {
    setAddress(registry.tokens.KBOL, registry.contracts?.BillOfLading?.address ?? null, registry.contracts?.BillOfLading?.addressStatus ?? "Unpublished");
  }

  registry.registrationSummary.lastUpdated = new Date().toISOString();

  writeJson(registryPath, registry);

  return {
    registry,
    artifactPaths: {
      coreArtifactPath,
      monetaryArtifactPath,
      ecosystemArtifactPath,
      privatePairsArtifactPath,
      korebtcBridgeArtifactPath,
      lockmintBridgeArtifactPath,
      externalContractsArtifactPath,
    },
  };
}

function renderDoc({ registry, artifactPaths }) {
  const contract = (name) => registry.contracts?.[name] ?? {};

  const tokenRows = [
    ["KoreStable USD, legacy", "KUSD", "ERC-20", "18", "KoreStable", toBacktickAddress(contract("KoreStable").address), toStatus(contract("KoreStable").addressStatus), "Token", "Legacy USD-pegged stablecoin registered in production"],
    ["KoreStable v2", "KUSDv2", "ERC-20", "6", "KoreStableV2", toBacktickAddress(contract("KoreStableV2").address), toStatus(contract("KoreStableV2").addressStatus), "Token", "M1 reserve-backed transactional stablecoin"],
    ["KoreGold Token", "KGOLD", "ERC-20", "18", "GoldBackedToken", toBacktickAddress(contract("GoldBackedToken").address), toStatus(contract("GoldBackedToken").addressStatus), "Token", "LBMA gold-backed token"],
    ["KoreSilver", "KAG", "ERC-20", "18", "KoreSilver", toBacktickAddress(contract("KoreSilver").address), toStatus(contract("KoreSilver").addressStatus), "Token", "Silver-backed commodity token"],
    ["KoreCoin", "KORECOIN", "ERC-20", "18", "KoreCoin", toBacktickAddress(contract("KoreCoin").address), toStatus(contract("KoreCoin").addressStatus), "Token", "Governance and utility token, no external peg"],
    ["KoreSovereign, legacy", "KSOV", "ERC-20", "18", "KoreSovereignCoin", toBacktickAddress(contract("KoreSovereignCoin").address), toStatus(contract("KoreSovereignCoin").addressStatus), "Token", "Reserve-linked sovereign issuance token"],
    ["KoreSovereign v2", "KSOVv2", "ERC-20", "6", "KoreSovereignV2", toBacktickAddress(contract("KoreSovereignV2").address), toStatus(contract("KoreSovereignV2").addressStatus), "Token", "M2 sovereign reserve token"],
    ["PaymentMirror Token", "PMIR", "ERC-20", "18", "PaymentMirrorToken", toBacktickAddress(contract("PaymentMirrorToken").address), toStatus(contract("PaymentMirrorToken").addressStatus), "Token", "On-chain mirror of off-chain payment tranches per UETR"],
    ["Wrapped KoreBTC", "wKBTC", "ERC-20", "8", "WrappedKoreBTC", toBacktickAddress(contract("WrappedKoreBTC").address), toStatus(contract("WrappedKoreBTC").addressStatus), "Token", "Wrapped bridge asset for KoreBTC"],
    ["AFRI Coin", "AFRI", "ERC-20", "18", "AFRIToken", toBacktickAddress(contract("AFRIToken").address), toStatus(contract("AFRIToken").addressStatus), "Token", "Pan-African ecosystem staking and governance token"],
    ["FUX Token", "FUX", "ERC-20", "18", "FUXToken", toBacktickAddress(contract("FUXToken").address), toStatus(contract("FUXToken").addressStatus), "Token", "Ecosystem token, no peg declared"],
    ["HELP Token", "HELP", "ERC-20", "18", "HELPToken", toBacktickAddress(contract("HELPToken").address), toStatus(contract("HELPToken").addressStatus), "Token", "Ecosystem token, no peg declared"],
    ["KoreNet Master Wallet", "KORE-MW", "ERC-721", "-", "MasterWallet", toBacktickAddress(contract("MasterWallet").address), toStatus(contract("MasterWallet").addressStatus), "NFT", "Wallet capacity and metadata NFT"],
    ["KoreGateway Bill of Lading", "KBOL", "ERC-721", "-", "BillOfLading", toBacktickAddress(contract("BillOfLading").address), toStatus(contract("BillOfLading").addressStatus), "NFT", "Tokenized trade document NFT"],
  ];

  const renderTable = (headers, rows) => {
    const separator = `| ${headers.map(() => "---").join(" | ")} |`;
    return [
      `| ${headers.join(" | ")} |`,
      separator,
      ...rows.map((row) => `| ${row.join(" | ")} |`),
    ].join("\n");
  };

  const coreSnapshotLabel = artifactPaths.coreArtifactPath ? path.relative(workspaceRoot, artifactPaths.coreArtifactPath).replace(/\\/g, "/") : "not found";
  const monetarySnapshotLabel = artifactPaths.monetaryArtifactPath ? path.relative(workspaceRoot, artifactPaths.monetaryArtifactPath).replace(/\\/g, "/") : "not found";
  const ecosystemSnapshotLabel = artifactPaths.ecosystemArtifactPath ? path.relative(workspaceRoot, artifactPaths.ecosystemArtifactPath).replace(/\\/g, "/") : "not found";
  const privatePairsSnapshotLabel = artifactPaths.privatePairsArtifactPath ? path.relative(workspaceRoot, artifactPaths.privatePairsArtifactPath).replace(/\\/g, "/") : "not found";
  const korebtcBridgeSnapshotLabel = artifactPaths.korebtcBridgeArtifactPath ? path.relative(workspaceRoot, artifactPaths.korebtcBridgeArtifactPath).replace(/\\/g, "/") : "not found";
  const lockmintBridgeSnapshotLabel = artifactPaths.lockmintBridgeArtifactPath ? path.relative(workspaceRoot, artifactPaths.lockmintBridgeArtifactPath).replace(/\\/g, "/") : "not found";
  const externalContractsSnapshotLabel = artifactPaths.externalContractsArtifactPath ? path.relative(workspaceRoot, artifactPaths.externalContractsArtifactPath).replace(/\\/g, "/") : "not found";

  const latestDeploymentRows = Object.entries(registry.contracts)
    .filter(([, value]) => value.address)
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([name, value]) => [name, `\`${value.address}\``, value.addressStatus ?? "Unknown"]);

  return `# Blockchain Asset Registry

This document consolidates the blockchain-side asset inventory from the current
workspace. It combines the baked deployment-orchestrator registry with repo
contract evidence so the symbol, standard, backing model, contract address, and
address provenance are in one place.

Naming convention used below:

- \`Asset\` is the human-facing asset name used consistently across this document.
- \`Symbol\` is the on-chain ticker emitted by the contract or the operator-facing
  native-coin label.
- \`Contract\` is the Solidity contract name or primary implementation name.
- \`Contract Address\` is the currently known deployed address when present.
- \`Address Status\` explains whether the address is production, a reference-only
  deployment artifact, unpublished, or intentionally absent because the asset is
  a native coin.

## Token Registry

${renderTable(
    ["Asset", "Symbol", "Standard", "Decimals", "Contract", "Contract Address", "Address Status", "Category", "Peg / Backing / Meaning"],
    tokenRows
  )}

## Coin Registry

${renderTable(
    ["Asset", "Symbol", "Network", "Type", "Contract Address", "Address Status", "Notes"],
    [["KoreBTC", "KoreBTC", "KoreBTC Mainnet", "Native Coin", "No smart-contract address", "Native coin", "KoreBTC is a sovereign mined UTXO coin, so its identity is defined by network and genesis artifacts rather than an ERC contract address"]]
  )}

## Pegging And Backing Map

${renderTable(
    ["Asset", "Backing / Peg / Pairing"],
    [
      ["KoreStable USD, legacy", "Explicitly registered as a USD-pegged stablecoin"],
      ["KoreStable v2", "Reserve-backed M1 token enforced by MonetaryLayerV2 against attested reserves"],
      ["KoreSovereign, legacy", "Reserve-linked sovereign issuance by reserve bucket"],
      ["KoreSovereign v2", "M2 sovereign token in the two-layer monetary model"],
      ["KoreGold Token", "Backed by LBMA-certified physical gold reserves"],
      ["KoreSilver", "Backed by silver custody batches"],
      ["PaymentMirror Token", "Mirrors off-chain payment tranches 1:1 at the accounting layer, not a free-floating fiat peg"],
      ["Wrapped KoreBTC", "Wrapped representation of KoreBTC through bridge custody and minting"],
      ["Private KoreDEX pairs", "M0/KoreStable, M1/KoreStable, M2/KoreStable, M3/KoreStable, M4/KoreStable, USDC/KoreStable, USDT/KoreStable, TRC20/KoreStable, BTC/KoreStable, KoreBTC/KoreStable, XRP/KoreStable"],
    ]
  )}

## Contract Inventory

### Tokens And Asset Contracts

${renderTable(
    ["Contract", "Role"],
    [
      ["KoreStable", "Legacy stablecoin"],
      ["KoreStableV2", "Current M1 stablecoin"],
      ["KoreSovereignCoin", "Legacy reserve-linked sovereign token"],
      ["KoreSovereignV2", "Current M2 sovereign token"],
      ["KoreCoin", "Governance and utility token"],
      ["AFRIToken", "Pan-African staking and governance token"],
      ["GoldBackedToken", "Gold-backed ERC-20 token"],
      ["KoreSilver", "Silver-backed ERC-20 token"],
      ["FUXToken", "Ecosystem token"],
      ["HELPToken", "Ecosystem token"],
      ["PaymentMirrorToken", "On-chain mirror token for payment tranches"],
      ["WrappedKoreBTC", "Wrapped KoreBTC bridge asset"],
      ["WrappedAsset", "Generic wrapped bridge asset"],
      ["MasterWallet", "Wallet capacity and metadata NFT"],
      ["BillOfLading", "Tokenized trade finance NFT"],
      ["KoreBond", "ERC-1155 bond instrument"],
      ["KoreCard", "Card and program instrument"],
      ["KoreUBI", "UBI distribution instrument"],
    ]
  )}

### Monetary, Liquidity, And Settlement Contracts

${renderTable(
    ["Contract", "Role"],
    [
      ["MonetaryLayerV2", "Enforces reserve-backed M1 and M2 issuance and retirement"],
      ["ReserveAttestationRegistry", "Tracks attested reserves"],
      ["DissolutionClaimRegistry", "Tracks dissolution and retirement claim inputs"],
      ["PrivateKoreLiquidityFactory", `Factory for curated private liquidity pairs${contract("PrivateKoreLiquidityFactory").address ? `, with a ${String(contract("PrivateKoreLiquidityFactory").addressStatus || "reference").toLowerCase()} deployment at \`${contract("PrivateKoreLiquidityFactory").address}\`` : ""}`],
      ["PrivateKoreLiquidityPair", "Whitelist-gated private AMM pair"],
      ["KorePaymentMirror", "Controller for PMIR mint and burn flows"],
      ["SplitForwarder", "Treasury, operations, and reserve split logic"],
      ["CentralBankEscrowSystem", "Central-bank escrow operations"],
      ["KoreEscrow", "ITT settlement escrow"],
      ["OmniversalEscrow", "Cross-chain, fiat, and CBDC escrow surface"],
    ]
  )}

### Bridge, Banking, Sync, And Governance Contracts

${renderTable(
    ["Contract", "Role"],
    [
      ["EscrowVault", "Origin-side custody for bridge flows"],
      ["LockMintBridge", "Lock-and-mint bridge contract"],
      ["KoreBTCBridge", "Federation bridge for KoreBTC"],
      ["ABSANostroConnector", "ABSA Ghana STP and Nostro connector"],
      ["LedgerSynchronizationSystem", "Banking ledger synchronization"],
      ["KoreNetProofOfFundsRegistry", "Proof-of-funds and AML/risk grading registry"],
      ["RegulatoryRegistrationSystem", "Licensing and regulatory registration"],
      ["KoreVault", "Quantum-resistant vault security"],
      ["KoreNow", "Performance layer"],
      ["KoreNetIntegrated", "Unified vault and performance interface"],
      ["KoreChainNotary", "Document anchoring"],
      ["KoreDAO", "DAO governance contract"],
      ["KoreTimelock", "Timelock controller"],
    ]
  )}

## Latest Deployment Index

${renderTable(["Contract", "Address", "Address Status"], latestDeploymentRows)}

## Current Primary Symbols

${renderTable(
    ["Asset", "Preferred Symbol"],
    [
      ["KoreStable v2", "KUSDv2"],
      ["KoreCoin", "KORECOIN"],
      ["KoreGold Token", "KGOLD"],
      ["KoreSilver", "KAG"],
      ["KoreSovereign v2", "KSOVv2"],
      ["PaymentMirror Token", "PMIR"],
      ["Wrapped KoreBTC", "wKBTC"],
    ]
  )}

## Important Naming Split

- \`KUSD\` is the legacy production-registered stablecoin symbol.
- \`KUSDv2\` is the current v2 monetary-layer stablecoin symbol in code.
- \`KSOV\` is the legacy sovereign token symbol.
- \`KSOVv2\` is the current v2 sovereign monetary token symbol.
- \`KoreBTC\` is the operator-facing native coin label and therefore does not have an ERC-style contract address.
- \`KBTC\` is the preset deployment symbol currently used by the deployment orchestrator for the KoreBTC chain launch template.

## Source Anchors

- Production registry: [KoreNet.Blockchain/deployments/contract-registry.json](../KoreNet.Blockchain/deployments/contract-registry.json)
- Production KoreChain deployment: [${coreSnapshotLabel}](../${coreSnapshotLabel})
- Monetary layer reference deployment: [${monetarySnapshotLabel}](../${monetarySnapshotLabel})
- Ecosystem reference deployment: [${ecosystemSnapshotLabel}](../${ecosystemSnapshotLabel})
- Private KoreStable pairs reference deployment: [${privatePairsSnapshotLabel}](../${privatePairsSnapshotLabel})
- KoreBTC bridge deployment: [${korebtcBridgeSnapshotLabel}](../${korebtcBridgeSnapshotLabel})
- LockMint bridge deployment: [${lockmintBridgeSnapshotLabel}](../${lockmintBridgeSnapshotLabel})
- External contracts deployment: [${externalContractsSnapshotLabel}](../${externalContractsSnapshotLabel})
- Token contracts: [KoreNet.Blockchain/contracts](../KoreNet.Blockchain/contracts), [KoreNet.Blockchain/contracts_v2](../KoreNet.Blockchain/contracts_v2)
- Gold token source: [src/core/smartContracts/GoldBackedToken.sol](../src/core/smartContracts/GoldBackedToken.sol)
`;
}

function main() {
  const result = syncRegistry();
  fs.writeFileSync(docsPath, renderDoc(result));
  console.log(`Synced registry: ${path.relative(workspaceRoot, registryPath)}`);
  console.log(`Synced doc: ${path.relative(workspaceRoot, docsPath)}`);
}

main();