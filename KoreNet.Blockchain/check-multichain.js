// Sweep all known KoreNet wallets for USDT/USDC across major EVM chains.
const { ethers } = require("ethers");

const WALLETS = {
  multisig: "0xaf3e508335c7853ba433fa2543fa22db8cfbcec5",
  bryan: "0xfded8728b1FD7518Be6E0945F14beF342C242721",
  guy: "0xAf4ca70896EFcbd6A02cC1ba64FE6f2631281a1e",
  owner1: "0xEd157eFd7bba38db1e615409ad0125124d6ee49e",
  deployer: "0xf20c7a7ec13b326736dd34aeb036d4978f17ffc4",
  vaultB4: "0x85DE8b1885eE9C2D3e8096dA9A861102A14d13A1",
  kcVault: "0xcB03db4c504Ef877d431E8E94545dD55e57d530E",
  kusdv2signer: "0x93a3391480E96F229AFa27204d69ad6D00207316",
  m1africa: "0x5a2ADD23d597430F90D14d345cB48738f7a78d60",
  m1bank: "0x80D98Ef3654c8B057660DAa3dA7df4d8f6783e78",
  m1float: "0xCB749c91246DFE9f197AD64c6DC2b9886FDAF598",
  m1reserve: "0x99165fFd8d5CDfDFa48A906949D4316F0AA45E5E",
  dv1: "0x62B6A807f04b8f9494Cd2529c9E6362dFEAC6Dda",
  dv2: "0x3e34F8fAE506218B459B696Db4DE31fd6dba011D",
  dv3: "0x977D6Ce3597785D5a177C64e314b8178d5a55E55",
  dv4: "0x25Eb0B8281f1D5A412AdA76838BAdE7958Af02C8",
  dv5: "0x6ad8748d2b61e06798CC2FCAD81e9ca1D4959352",
  dv6: "0x89ea61E3f0CCd9D36134D4142cF7bA19FF0D4630",
  dv7: "0xE02beD62a4cE7C22695C09f42a83e67377119f82",
  dv8: "0x03Dd457E8697CF633a11DA786835bdA0Cd424dbA",
  dv9: "0x402Eb865AdF30CE7D752E8f31099416CF358662E",
  dv10: "0x29d1cE1C01Fa2c1614c9Ff98352572eA0c749830",
  dv11: "0x846Fea0e0A8832fF2D5199c51437B35D7f8cda16",
  dv12: "0x5500D76A0e79F02fb3f4E5eEF40e627eEf59DEA0",
  dv13: "0x0B50565156636fC9465f3efF303a8cA0018a94af",
  custodial: "0x276FD46d8E0684471b1d21C80E8208C72a4C7Df3",
  hot: "0x438372206ce93f3d7a7e7ef9eb1b635d14b43524",
  relayer: "0xe2eb33397e23ae07c1d42abd9550a6d690e3179f",
};

const CHAINS = {
  ethereum: "https://ethereum-rpc.publicnode.com",
  bsc: "https://bsc-rpc.publicnode.com",
  polygon: "https://polygon-bor-rpc.publicnode.com",
  arbitrum: "https://arbitrum-one-rpc.publicnode.com",
  base: "https://base-rpc.publicnode.com",
  optimism: "https://optimism-rpc.publicnode.com",
};
// USDT + USDC addresses per chain (native issuance)
const STABLES = {
  ethereum: { USDT: "0xdAC17F958D2ee523a2206206994597C13D831ec7", USDC: "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48" },
  bsc: { USDT: "0x55d398326f99059fF775485246999027B3197955", USDC: "0x8AC76a51cc950d9822D68b83fE1Ad97B32Cd580d" },
  polygon: { USDT: "0xc2132D05D31c914a87C6611C10748AEb04B58e8F", USDC: "0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359" },
  arbitrum: { USDT: "0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9", USDC: "0xaf88d065e77c8cC2239327C5EDb3A432268e5831" },
  base: { USDT: "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2", USDC: "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913" },
  optimism: { USDT: "0x94b008aA00579c1307B0EF2c499aD98a8ce58e58", USDC: "0x0b2C639c533813f4Aa9D7837CAf62653d097Ff85" },
};
const ERC20 = ["function balanceOf(address) view returns (uint256)"];

(async () => {
  for (const [chain, rpc] of Object.entries(CHAINS)) {
    let p;
    try { p = new ethers.JsonRpcProvider(rpc); await p.getBlockNumber(); }
    catch (e) { console.log(`${chain}: RPC unreachable`); continue; }
    const cs = {};
    for (const [sym, addr] of Object.entries(STABLES[chain])) cs[sym] = new ethers.Contract(addr, ERC20, p);
    let hits = 0;
    for (const [wn, wa] of Object.entries(WALLETS)) {
      for (const [sym, c] of Object.entries(cs)) {
        try {
          const b = await c.balanceOf(wa);
          if (b > 0n) { console.log(`HIT ${chain} ${wn} ${sym} = ${ethers.formatUnits(b, 6)}`); hits++; }
        } catch (e) {}
      }
    }
    if (!hits) console.log(`${chain}: all wallets empty`);
  }
  console.log("sweep done");
})().catch(e => { console.error("ERR", e.message); process.exit(1); });
