"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.fabricAmountRecoverySchema = exports.FABRIC_AMOUNT_RECOVERY_ID = exports.FABRIC_AMOUNT_MIGRATION_ID = void 0;
exports.fabricAmountOuterApprovalOptions = fabricAmountOuterApprovalOptions;
exports.executeFabricAmountMigrationRunbook = executeFabricAmountMigrationRunbook;
exports.recoverFabricAmountMigration = recoverFabricAmountMigration;
const sqlFacade_1 = require("./sqlFacade");
const zod_1 = require("zod");
const approvalEnvelope_1 = require("./approvalEnvelope");
const ledgerFreezePersistence_1 = require("./ledgerFreezePersistence");
const pnrPreflight_1 = require("./pnrPreflight");
const fabricAmountMigration_1 = require("./fabricAmountMigration");
var fabricAmountMigration_2 = require("./fabricAmountMigration");
Object.defineProperty(exports, "FABRIC_AMOUNT_MIGRATION_ID", { enumerable: true, get: function () { return fabricAmountMigration_2.FABRIC_AMOUNT_MIGRATION_ID; } });
exports.FABRIC_AMOUNT_RECOVERY_ID = 'RB-FABRICDB-AMOUNT-RECOVERY-001';
exports.fabricAmountRecoverySchema = zod_1.z.object({
    tenantId: zod_1.z.string().uuid(), correlationId: zod_1.z.string().uuid(),
    request: fabricAmountMigration_1.fabricAmountMigrationSchema.refine(request => request.execute, 'Original execution request required'),
}).strict();
// The inner migration spends the nonce inside its own locked transaction, so the outer
// dispatch gate must verify the same envelope without consuming it first.
function fabricAmountOuterApprovalOptions(runbookId) {
    return runbookId === fabricAmountMigration_1.FABRIC_AMOUNT_MIGRATION_ID ? { consumeNonce: false } : undefined;
}
function migrationPool(request, dependencies) {
    const pool = new sqlFacade_1.Pool((0, ledgerFreezePersistence_1.ledgerFreezePoolConfig)({ ...dependencies.env,
        LEDGER_FREEZE_SQL_SERVER: request.host, LEDGER_FREEZE_SQL_DATABASE: request.database }));
    pool.on('error', dependencies.onPoolError);
    return pool;
}
function buildMigration(pool, tenantId, dependencies) {
    return new fabricAmountMigration_1.FabricAmountMigration(pool, { tenantId,
        loadCurrentAuthorities: dependencies.loadCurrentAuthorities, nonceStore: dependencies.nonceStore,
        receiptSigner: dependencies.receiptSigner, preflight: (0, pnrPreflight_1.loadPreflightConfigFromEnv)(dependencies.env),
        reportFailure: dependencies.reportFailure });
}
async function executeFabricAmountMigrationRunbook(input, correlationId, confirmationPhrase, envelope, dependencies) {
    const request = fabricAmountMigration_1.fabricAmountMigrationSchema.parse(input);
    if (request.correlationId !== correlationId || envelope.correlationId !== correlationId
        || envelope.runbookId !== fabricAmountMigration_1.FABRIC_AMOUNT_MIGRATION_ID)
        throw new Error('Migration invocation correlation or runbook mismatch');
    const tenantId = zod_1.z.string().uuid().parse(dependencies.env.EXECUTOR_TENANT_ID);
    const pool = migrationPool(request, dependencies);
    try {
        return await buildMigration(pool, tenantId, dependencies).run(request, { confirmationPhrase, envelope });
    }
    finally {
        await pool.end();
    }
}
async function recoverFabricAmountMigration(input, envelope, dependencies) {
    const recovery = exports.fabricAmountRecoverySchema.parse(input);
    const tenantId = zod_1.z.string().uuid().parse(dependencies.env.EXECUTOR_TENANT_ID);
    if (recovery.tenantId !== tenantId)
        throw new Error('Migration recovery tenant mismatch');
    const authorities = await dependencies.loadCurrentAuthorities();
    if (!Array.isArray(authorities) || authorities.filter(authority => authority.authorityId === envelope.authorityId).length !== 1)
        throw new Error('Recovery authority missing or ambiguous');
    const decision = await (0, approvalEnvelope_1.verifyApprovalEnvelope)(envelope, authorities, dependencies.nonceStore, { runbookId: exports.FABRIC_AMOUNT_RECOVERY_ID, correlationId: recovery.correlationId, parameters: recovery }, dependencies.receiptSigner, { consumeNonce: false });
    if (!decision.allowed)
        throw new Error('Migration recovery authorization refused');
    const pool = migrationPool(recovery.request, dependencies);
    try {
        return await buildMigration(pool, tenantId, dependencies)
            .reconcile({ request: recovery.request, correlationId: recovery.correlationId }, async (scope) => {
            if (scope.tenantId !== tenantId || scope.parametersSha256 !== (0, approvalEnvelope_1.hashApprovalParameters)(recovery.request))
                throw new Error('Recovery read scope changed');
        });
    }
    finally {
        await pool.end();
    }
}
//# sourceMappingURL=fabricAmountMigrationRunbook.js.map