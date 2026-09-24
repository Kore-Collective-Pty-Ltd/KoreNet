/* eslint-disable no-console */
const { runDissolutionScript } = require("./lib/dissolution-executor");

async function main() {
  const summary = await runDissolutionScript({
    expectedTargetAsset: "KoreStable",
    invokedScript: "KoreNet.Blockchain/scripts/dissolve-claim-to-korestable.js",
  });
  console.log(JSON.stringify(summary, null, 2));
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});