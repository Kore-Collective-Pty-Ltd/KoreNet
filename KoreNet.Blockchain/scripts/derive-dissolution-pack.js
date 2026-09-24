/* eslint-disable no-console */
const {
  loadPackFromEnvOrArgs,
  parseArgs,
  writeJson,
  computeDerivedFields,
} = require("./lib/dissolution-pack");

async function main() {
  const argv = process.argv.slice(2);
  const args = parseArgs(argv);
  const { packPath, pack } = loadPackFromEnvOrArgs(argv);
  const derived = computeDerivedFields(pack);

  const updatedPack = {
    ...pack,
    derived: {
      ...(pack.derived || {}),
      claimIdHex: derived.claimIdHex,
      evidenceHashHex: derived.evidenceHashHex,
      ...(derived.reserveAttestationIdHex
        ? { reserveAttestationIdHex: derived.reserveAttestationIdHex }
        : {}),
    },
  };

  if (args.write === true) {
    writeJson(packPath, updatedPack);
  }

  console.log(
    JSON.stringify(
      {
        packPath,
        updated: args.write === true,
        derived: updatedPack.derived,
        hashMaterialJson: derived.hashMaterialJson,
      },
      null,
      2
    )
  );
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});