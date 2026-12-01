// Enumerate Uniswap V3 pools for KUSDv2 across quote assets and fee tiers.
const { ethers } = require("ethers");
const ETH_RPC = process.env.ETH_RPC || "https://eth-pokt.nodies.app";
const KUSDV2 = "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1";
const FACTORY = "0x1F98431c8aD98523631AE4a59f267346ea31F984";
const QUOTES = {
  USDT: "0xdAC17F958D2ee523a2206206994597C13D831ec7",
  USDC: "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
  WETH: "0xC02aaA39b223FE8D0A0e5C4F127eAD9083C756Cc2",
  DAI: "0x6B175474E89094C44Da98b954EedeAC495271d0F",
};
const FACTORY_ABI = ["function getPool(address,address,uint24) view returns (address)"];
const POOL_ABI = [
  "function slot0() view returns (uint160,int24,uint16,uint16,uint16,uint8,bool)",
  "function liquidity() view returns (uint128)",
  "function token0() view returns (address)",
  "function token1() view returns (address)",
];
const ZERO = "0x0000000000000000000000000000000000000000";

function tickToPrice(t) { return Math.pow(1.0001, t); }

(async () => {
  const ep = new ethers.JsonRpcProvider(ETH_RPC);
  const f = new ethers.Contract(FACTORY, FACTORY_ABI, ep);
  for (const [qsym, q] of Object.entries(QUOTES)) {
    for (const fee of [100, 500, 3000, 10000]) {
      let p;
      try { p = await f.getPool(KUSDV2, q, fee); } catch { continue; }
      if (p === ZERO) continue;
      try {
        const pool = new ethers.Contract(p, POOL_ABI, ep);
        const [s0, liq] = await Promise.all([pool.slot0(), pool.liquidity()]);
        const tick = Number(s0[1]);
        const price = tickToPrice(tick);
        console.log(`${qsym} fee=${fee} pool=${p} tick=${tick} activeLiq=${liq} priceRaw=${price.toFixed(6)}`);
      } catch (e) { console.log(`${qsym} fee=${fee} pool=${p} (read failed: ${e.code || e.message})`); }
    }
  }
  console.log("done");
})().catch((e) => { console.error("ERR", e.message); process.exit(1); });
