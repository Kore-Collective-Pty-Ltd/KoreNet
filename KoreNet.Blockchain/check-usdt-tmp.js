const { ethers } = require("ethers");
(async () => {
  const eth = new ethers.JsonRpcProvider("https://ethereum-rpc.publicnode.com");
  const usdt = new ethers.Contract("0xdAC17F958D2ee523a2206206994597C13D831ec7",
    ["function balanceOf(address) view returns (uint256)"], eth);
  for (const a of ["0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524","0xaF3e508335c7853BA433fA2543fA22db8cFbcec5"]) {
    console.log(a, "USDT:", ethers.formatUnits(await usdt.balanceOf(a), 6));
  }
})().catch(e => console.error("ERR", e.message));
