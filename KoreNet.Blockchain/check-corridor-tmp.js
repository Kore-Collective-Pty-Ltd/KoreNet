const { ethers } = require("ethers");
(async () => {
  const eth = new ethers.JsonRpcProvider("https://ethereum-rpc.publicnode.com");
  const wa = new ethers.Contract("0x34dc0951BF681B4016Fc9e814ab1e42F9F274888",
    ["function totalSupply() view returns (uint256)","function balanceOf(address) view returns (uint256)"], eth);
  const ts = await wa.totalSupply();
  const msBal = await wa.balanceOf("0xaF3e508335c7853BA433fA2543fA22db8cFbcec5");
  console.log("NEW wKUSD totalSupply:", ethers.formatUnits(ts, 18), "MS_ETH balance:", ethers.formatUnits(msBal, 18));
  const oldwa = new ethers.Contract("0x34f55e6Ab5cad63A6Bc54c7fc9009bfAB70e4810",
    ["function totalSupply() view returns (uint256)"], eth);
  console.log("OLD wKUSDv2 totalSupply:", ethers.formatUnits(await oldwa.totalSupply(), 6));
  const kore = new ethers.JsonRpcProvider("https://rpc.korenet.cloud");
  const kusd = new ethers.Contract("0x215B6fb3AbaA85Eb210Eb3990a326d939679Db4f",
    ["function balanceOf(address) view returns (uint256)"], kore);
  console.log("KoreChain holder 0xCB749c KUSD balance:", ethers.formatUnits(await kusd.balanceOf("0xCB749c91246DFE9f197AD64c6DC2b9886FDAF598"), 18));
  console.log("KoreChain EV 0x8dcB3B KUSD balance:", ethers.formatUnits(await kusd.balanceOf("0x8dcB3Bb941949eD18682e46e16Cad88c72cD61ff"), 18));
})().catch(e => console.error("ERR", e.message));
