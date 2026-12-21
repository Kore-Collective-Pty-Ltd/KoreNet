// Check treasury multisig + signers token balances on Ethereum mainnet.
const { ethers } = require("ethers");
const ETH_RPC = process.env.ETH_RPC || "https://eth-pokt.nodies.app";
const MULTISIG = "0xaF3e508335c7853BA433fA2543fA22db8cFbcec5";
const OWNERS = [
  "0xfded8728b1FD7518Be6E0945F14beF342C242721",
  "0xAf4ca70896EFcbd6A02cC1ba64FE6f2631281a1e",
];
const TOKENS = {
  KUSDv2: "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1",
  USDT: "0xdAC17F958D2ee523a2206206994597C13D831ec7",
  USDC: "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
  WETH: "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
  DAI: "0x6B175474E89094C44Da98b954EedeAC495271d0F",
};
const ERC20 = ["function balanceOf(address) view returns (uint256)", "function decimals() view returns (uint8)", "function symbol() view returns (string)"];

(async () => {
  const ep = new ethers.JsonRpcProvider(ETH_RPC);
  console.log("block:", await ep.getBlockNumber());
  for (const acct of [MULTISIG, ...OWNERS]) {
    const eth = await ep.getBalance(acct);
    console.log(`\n${acct}  ETH=${ethers.formatEther(eth)}`);
    for (const [sym, addr] of Object.entries(TOKENS)) {
      try {
        const c = new ethers.Contract(addr, ERC20, ep);
        const [bal, dec] = await Promise.all([c.balanceOf(acct), c.decimals()]);
        if (bal > 0n) console.log(`  ${sym}: ${ethers.formatUnits(bal, dec)}`);
      } catch (e) { /* skip */ }
    }
  }
})().catch((e) => { console.error("ERR", e.message); process.exit(1); });
