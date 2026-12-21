const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

const ABI = [
  "function getContractStats() view returns (uint256,uint256,uint256,uint256,bool,bool)",
  "function owner() view returns (address)",
  "function name() view returns (string)",
  "function symbol() view returns (string)",
  "function paused() view returns (bool)",
  "function publicMintEnabled() view returns (bool)",
  "function mintingFee() view returns (uint256)",
  "function feeRecipient() view returns (address)",
  "function MAX_SUPPLY() view returns (uint256)",
  "function totalWallets() view returns (uint256)"
];

async function main() {
  const dir = path.join(__dirname, "..", "deployments");
  const network = (await ethers.provider.getNetwork());
  const name = network.name === "unknown" ? `chain-${network.chainId}` : network.name;
  const file = fs.readdirSync(dir)
    .filter(f => f.startsWith(`master-wallets-tf-m1-${name}-`) && f.endsWith(".json"))
    .sort().slice(-1)[0];
  if (!file) throw new Error("no deployment report for " + name);
  const data = JSON.parse(fs.readFileSync(path.join(dir, file), "utf8"));
  const out = { network: name, chainId: Number(network.chainId), wallets: [] };
  for (const w of data.masterWallets) {
    const c = new ethers.Contract(w.address, ABI, ethers.provider);
    const stats = await c.getContractStats();
    out.wallets.push({
      name: await c.name(), symbol: await c.symbol(), address: w.address,
      designation: w.designation || w.name,
      owner: await c.owner(),
      totalSupply: stats[0].toString(), maxSupply: stats[1].toString(),
      available: (stats[1]-stats[0]).toString(),
      paused: stats[5], publicMint: stats[4],
      mintingFee: ethers.formatEther(stats[3]),
      feeRecipient: await c.feeRecipient(), totalWallets: (await c.totalWallets()).toString()
    });
  }
  const p = path.join(dir, `master-wallets-snapshot-${name}-${Date.now()}.json`);
  fs.writeFileSync(p, JSON.stringify(out, null, 2));
  console.log(JSON.stringify(out, null, 2));
}
main().then(()=>process.exit(0)).catch(e=>{console.error(e.message);process.exit(1)});
