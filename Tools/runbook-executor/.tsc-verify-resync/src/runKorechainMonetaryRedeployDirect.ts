/**
 * Direct-execution driver for RB-KORECHAIN-MONETARY-REDEPLOY-001.
 *
 * Equivalent to the stage-8 pattern (Scripts/rb_korechain_contract_registry_001.py):
 * owner-authorized direct dispatch of the registered adapter with local
 * kubectl + evidence dir, bypassing only the MCP transport layer — the
 * adapter's own fail-closed checks all still apply.
 *
 * Usage:
 *   KORECHAIN_RPC_URL=... KORENET_EVIDENCE_DIR=... \
 *     npx ts-node src/runKorechainMonetaryRedeployDirect.ts <params-file.json>
 */
import fs from 'node:fs';
import { dispatchKorechainMonetaryRedeployRunbook } from './korechainMonetaryRedeployRunbook';

async function main(): Promise<void> {
  const paramsFile = process.argv[2];
  if (!paramsFile) throw new Error('usage: runKorechainMonetaryRedeployDirect.ts <params.json>');
  const parameters = JSON.parse(fs.readFileSync(paramsFile, 'utf8')) as Record<string, unknown>;
  for (const key of Object.keys(parameters)) {
    if (key.startsWith('_')) delete parameters[key];
  }
  const result = await dispatchKorechainMonetaryRedeployRunbook(
    parameters.correlationId as string,
    'RB-KORECHAIN-MONETARY-REDEPLOY-001',
    parameters,
  );
  console.log(JSON.stringify(result, null, 1));
  process.exitCode = result.exitCode;
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
