"use strict";
var __importDefault = (this && this.__importDefault) || function (mod) {
    return (mod && mod.__esModule) ? mod : { "default": mod };
};
Object.defineProperty(exports, "__esModule", { value: true });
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
const node_fs_1 = __importDefault(require("node:fs"));
const korechainMonetaryRedeployRunbook_1 = require("./korechainMonetaryRedeployRunbook");
async function main() {
    const paramsFile = process.argv[2];
    if (!paramsFile)
        throw new Error('usage: runKorechainMonetaryRedeployDirect.ts <params.json>');
    const parameters = JSON.parse(node_fs_1.default.readFileSync(paramsFile, 'utf8'));
    for (const key of Object.keys(parameters)) {
        if (key.startsWith('_'))
            delete parameters[key];
    }
    const result = await (0, korechainMonetaryRedeployRunbook_1.dispatchKorechainMonetaryRedeployRunbook)(parameters.correlationId, 'RB-KORECHAIN-MONETARY-REDEPLOY-001', parameters);
    console.log(JSON.stringify(result, null, 1));
    process.exitCode = result.exitCode;
}
main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
});
//# sourceMappingURL=runKorechainMonetaryRedeployDirect.js.map