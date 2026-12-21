// deploy-dc-coin.js — deploy DCCoin to KoreChain and seed a Uniswap V3
// pool against a portion of the reserve tranche.
//
// Owner directive: DC trades against a PORTION of the 100Q reserve, and
// total reserves must stay under 99Q (enforced on-chain via RESERVE_CAP).
//
// Env:
//   RPC_URL / KORECHAIN_RPC     — KoreChain endpoint (default http://127.0.0.1:8545)
//   DEPLOYER_KEY                — deployer private key (hex)
//   ADMIN_ADDRESS               — controller/admin (default: deployer)
//   DC_INITIAL_SUPPLY           — human units minted at deploy (default 0)
//   POOL_PORTION_USD            — USD value of DC seeded to the pool
//   POOL_PAIR_TOKEN             — counter-asset address (wkUSD/USDT) for the pool
//   POOL_FEE                    — V3 fee tier (default 3000 = 0.3%)
//   POSITION_MANAGER            — V3 NonfungiblePositionManager (default canonical)
//   FACTORY                     — V3 factory (default canonical 0x1F98431c8...)
//   DRY_RUN=1                   — print plan, send nothing

const { ethers } = require("ethers");
const fs = require("fs");
const path = require("path");

const FACTORY = process.env.FACTORY ?? "0x1F98431c8aD98523631AE4a59f267346ea31F984";
const POSITION_MANAGER =
  process.env.POSITION_MANAGER ?? "0xC36442b4a4522E871399CD717aBDD847Ab11FE88";

const RESERVE_CAP_UNITS = 99_000_000_000_000_000n; // < 99Q hard ceiling (USD whole units)

async function main() {
  const rpc =
    process.env.KORECHAIN_RPC_URL ??
    process.env.RPC_URL ??
    process.env.KORECHAIN_RPC ??
    "https://rpc.korenet.cloud";
  const provider = new ethers.JsonRpcProvider(rpc);
  const key = process.env.KORECHAIN_DEPLOYER_KEY ?? process.env.DEPLOYER_KEY;
  if (!key) throw new Error("KORECHAIN_DEPLOYER_KEY required");
  const wallet = new ethers.Wallet(key, provider);
  const admin = process.env.ADMIN_ADDRESS ?? wallet.address;

  const portionUsd = BigInt(process.env.POOL_PORTION_USD ?? "0");
  const initialSupply = BigInt(process.env.DC_INITIAL_SUPPLY ?? "0");
  const pairToken = process.env.POOL_PAIR_TOKEN;
  const fee = Number(process.env.POOL_FEE ?? 3000);

  const plan = {
    deployer: wallet.address,
    admin,
    reserveCapUsd: "under 99Q (RESERVE_CAP enforced on-chain)",
    dcInitialSupply: initialSupply.toString(),
    pool: pairToken
      ? { pairToken, fee, portionUsd: portionUsd.toString() }
      : "SKIPPED (POOL_PAIR_TOKEN not set)",
  };
  console.log("DC deploy plan:", JSON.stringify(plan, null, 2));
  if (portionUsd >= RESERVE_CAP_UNITS)
    throw new Error("pool portion must be under the 99Q reserve cap");
  if (process.env.DRY_RUN === "1") return;

  const artifactPaths = [
    path.join(__dirname, "artifacts", "contracts_v2", "DCCoin.sol", "DCCoin.json"),
    path.join(__dirname, "artifacts_v2", "contracts_v2", "DCCoin.sol", "DCCoin.json"),
  ];
  const artifactFile = artifactPaths.find((p) => fs.existsSync(p));
  if (!artifactFile)
    throw new Error("DCCoin artifact not found — run: npx hardhat compile --config hardhat-v2.config.js");
  const artifact = JSON.parse(fs.readFileSync(artifactFile, "utf8"));
  const dc = await new ethers.ContractFactory(artifact.abi, artifact.bytecode, wallet).deploy(admin);
  await dc.waitForDeployment();
  const dcAddr = await dc.getAddress();
  console.log("DCCoin deployed:", dcAddr);

  if (initialSupply > 0n) {
    const tx = await dc.mint(wallet.address, initialSupply * 1_000_000n);
    await tx.wait();
    console.log("minted", initialSupply.toString(), "DC to", wallet.address);
  }

  if (pairToken && portionUsd > 0n) {
    const nft = new ethers.Contract(
      POSITION_MANAGER,
      [
        "function createAndInitializePoolIfNecessary(address,address,uint24,uint160) payable returns (address)",
        "function mint((address,address,uint24,int24,int24,uint256,uint256,uint256,uint256,address,uint256)) payable returns (uint256,uint128,uint256,uint256)",
      ],
      wallet
    );
    const erc20 = new ethers.Contract(
      pairToken,
      ["function approve(address,uint256) returns (bool)", "function decimals() view returns (uint8)"],
      wallet
    );
    const pairDec = await erc20.decimals();
    // sqrtPriceX96 for 1:1 USD parity adjusted for decimal difference (DC=6)
    const adjust = 10n ** BigInt(Math.abs(Number(pairDec) - 6));
    const price = pairDec > 6 ? 1n << 96n : (1n << 96n) * adjust;
    const sqrtPriceX96 = pairDec > 6 ? (1n << 96n) / adjust : 1n << 96n;
    const tx0 = await nft.createAndInitializePoolIfNecessary(
      dcAddr, pairToken, fee, sqrtPriceX96, { gasLimit: 5_000_000 }
    );
    await tx0.wait();
    console.log("pool initialized:", dcAddr, "/", pairToken, "fee", fee);

    await (await dc.approve(POSITION_MANAGER, portionUsd * 1_000_000n)).wait();
    await (await erc20.approve(POSITION_MANAGER, portionUsd * (10n ** BigInt(Number(pairDec))))).wait();
    const amountDC = portionUsd * 1_000_000n;
    const amountPair = portionUsd * (10n ** BigInt(Number(pairDec)));
    const [t0, t1] = dcAddr.toLowerCase() < pairToken.toLowerCase()
      ? [amountDC, amountPair] : [amountPair, amountDC];
    const deadline = Math.floor(Date.now() / 1000) + 1800;
    const tx1 = await nft.mint(
      {
        token0: dcAddr.toLowerCase() < pairToken.toLowerCase() ? dcAddr : pairToken,
        token1: dcAddr.toLowerCase() < pairToken.toLowerCase() ? pairToken : dcAddr,
        fee,
        tickLower: -887220, tickUpper: 887220, // full range
        amount0Desired: t0, amount1Desired: t1,
        amount0Min: 0n, amount1Min: 0n,
        recipient: wallet.address, deadline,
      },
      { gasLimit: 1_000_000 }
    );
    const receipt = await tx1.wait();
    console.log("liquidity seeded, tx:", receipt.hash);
  }

  const out = {
    dc: dcAddr, admin, portionUsd: portionUsd.toString(),
    pairToken: pairToken ?? null, fee, deployedAt: new Date().toISOString(),
  };
  fs.writeFileSync(
    path.join(__dirname, "deployments", `dc-coin-${Date.now()}.json`),
    JSON.stringify(out, null, 2)
  );
}

main().catch((e) => { console.error(e); process.exit(1); });
