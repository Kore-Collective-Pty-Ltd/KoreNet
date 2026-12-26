const pairs = [
  ["KUSDv2", "0x6Bc64a1d9C066440Bd2dC2e1e0f1A584999651e7", "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1"],
  ["KSOVv2", "0x48fe93D1871C073950c9F2BB57Df74808986495d", "0x5b61f82e9d8495dd33957D449746780348e3F50b"],
  ["MonetaryLayerV2", "0x2cC708B1dc8A0c323bFd30fc8b1e4a335919deb4", "0xb28c23931275AbA9C791Ee6Eaa7A0dEF168C01D3"],
  ["LockMintBridge", "0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e", "0x47ab5Ce1fBA3b429634Bfd51C35CdCcF51FfE8c4"],
  ["KUSD-KUSDv2-pair", "0x92A102D5740e3cCe3F2D7Eb8e29Eb77ec298BC08", "0xF655502509fEC2D7D15bf7a361F990A037850a28"],
];
const EX = "https://explorer.korenet.cloud";
const UA = { "User-Agent": "korenet-verify/1.0 (ops@korenet.cloud)" };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  for (const [name, kc, eth] of pairs) {
    try {
      const s = await (await fetch(`https://sourcify.dev/server/v2/contract/1/${eth}?fields=metadata,sources,creationBytecode,compilation`, { headers: UA })).json();
      const m = s.metadata;
      const [path, cname] = Object.entries(m.settings.compilationTarget)[0];
      const settings = { ...m.settings }; delete settings.compilationTarget;
      settings.outputSelection = { "*": { "*": ["abi", "evm.bytecode", "evm.deployedBytecode", "metadata"] } };
      const input = { language: "Solidity", sources: Object.fromEntries(Object.entries(s.sources).map(([k, v]) => [k, { content: v.content }])), settings };
      const kcInfo = await (await fetch(`${EX}/api/v2/smart-contracts/${kc}`)).json();
      const kcCreate = (kcInfo.creation_bytecode || "").toLowerCase();
      const recompiled = (s.creationBytecode.recompiledBytecode || "").toLowerCase();
      const prefixOk = kcCreate.startsWith(recompiled);
      const args = prefixOk ? kcCreate.slice(recompiled.length) : "";
      const body = new URLSearchParams({
        codeformat: "solidity-standard-json-input", contractaddress: kc,
        contractname: `${path}:${cname}`, compilerversion: "v" + m.compiler.version,
        constructorArguements: args, sourceCode: JSON.stringify(input),
      });
      const sub = await (await fetch(`${EX}/api?module=contract&action=verifysourcecode`, { method: "POST", body })).json();
      let st = "?";
      for (let i = 0; i < 12; i++) {
        await sleep(15000);
        st = (await (await fetch(`${EX}/api?module=contract&action=checkverifystatus&guid=${sub.result}`)).json()).result;
        if (!/Pending/.test(st)) break;
      }
      console.log(`${name} ${kc} | ${path}:${cname} solc ${m.compiler.version} | initcode-prefix-match=${prefixOk} args=${args.length / 2}B | ${st}`);
    } catch (e) { console.log(`${name} ERR ${e.message}`); }
  }
})();
