"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.FNB_THORIUM_EFT_RUNBOOK_ID = void 0;
exports.prepareThoriumEft = prepareThoriumEft;
exports.executeThoriumEft = executeThoriumEft;
const node_crypto_1 = require("node:crypto");
const zod_1 = require("zod");
const fnbR1EftRunbook_1 = require("./fnbR1EftRunbook");
exports.FNB_THORIUM_EFT_RUNBOOK_ID = 'RB-FNB-THORIUM-EFT-001';
const tenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const hash = (value) => (0, node_crypto_1.createHash)('sha256').update(value).digest('hex');
const account = zod_1.z.string().regex(/^\d{8,20}$/);
const date = zod_1.z.string().regex(/^\d{4}-\d{2}-\d{2}$/).refine(value => {
    const parsed = new Date(`${value}T00:00:00Z`);
    return Number.isFinite(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
});
const requestSchema = zod_1.z.object({
    tenantId: zod_1.z.literal(tenantId),
    amount: zod_1.z.string().regex(/^(0|[1-9]\d{0,13})\.\d{2}$/),
    currency: zod_1.z.literal('ZAR'),
    destination: zod_1.z.object({ name: zod_1.z.string().trim().min(1).max(70), accountNumber: account,
        bank: zod_1.z.string().trim().min(1).max(100).optional(),
        branchCode: zod_1.z.string().regex(/^\d{6}$/) }).strict(),
    sourceAccountSha256: zod_1.z.string().regex(/^[a-f0-9]{64}$/),
    executionDate: date,
    creationDateTime: zod_1.z.string().datetime(),
    reference: zod_1.z.string().regex(/^[A-Z0-9-]{1,35}$/),
    idempotencyId: zod_1.z.string().uuid(), causationId: zod_1.z.string().uuid(),
    execute: zod_1.z.boolean().default(false),
    executionIntentObject: zod_1.z.object({ runbookId: zod_1.z.literal(exports.FNB_THORIUM_EFT_RUNBOOK_ID),
        requestedAction: zod_1.z.literal('FNB_THORIUM_EFT') }).strict(),
}).strict();
function exactNumericAmount(amount) {
    const [whole, fraction] = amount.split('.');
    const cents = BigInt(whole) * 100n + BigInt(fraction);
    if (cents <= 0n || cents > BigInt(Number.MAX_SAFE_INTEGER))
        throw new Error('Amount is outside the exact supported range');
    const numeric = Number(amount);
    const serialized = JSON.stringify(numeric);
    if (!/^\d+(\.\d{1,2})?$/.test(serialized))
        throw new Error('Amount cannot be serialized exactly');
    const [wireWhole, wireFraction = ''] = serialized.split('.');
    if (BigInt(wireWhole) * 100n + BigInt(wireFraction.padEnd(2, '0')) !== cents) {
        throw new Error('Amount cannot be serialized exactly');
    }
    return numeric;
}
function prepareThoriumEft(parameters, env, now = new Date()) {
    const request = requestSchema.parse(parameters);
    const sourceAccount = account.parse(env['FNB_QA_ACCOUNT_ID']);
    if (!sourceAccount.endsWith('9385') || hash(sourceAccount) !== request.sourceAccountSha256) {
        throw new Error('Thorium source account does not match the signed reference');
    }
    if (sourceAccount === request.destination.accountNumber)
        throw new Error('Source and destination must differ');
    if (Math.abs(Date.parse(request.creationDateTime) - now.valueOf()) > 300_000)
        throw new Error('Instruction creation time must be within five minutes');
    const amount = exactNumericAmount(request.amount);
    const payload = {
        groupHeader: { messageId: request.reference, creationDateTime: request.creationDateTime,
            initiatingPartyName: 'THORIUM QA', initiatingPartyBIC: 'FIRNZAJJ', totalNumberOfTransactions: 1, totalControlSum: amount },
        paymentInformation: [{ paymentInformationId: request.reference, paymentInformationMethod: 'TRF', batchBooking: true,
                numberOfTransactions: 1, controlSum: amount, paymentTypeInformationServiceLevelCode: 'SDVA',
                requestedExecutionDate: request.executionDate, debtor: { name: 'THORIUM QA' },
                debtorAccount: { accountNumber: sourceAccount, accountType: 'CACC' },
                creditTransferTransactionInformation: [{ endToEndId: request.reference, amount: { currency: 'ZAR', value: amount },
                        creditor: { name: request.destination.name }, creditorAccount: { accountNumber: request.destination.accountNumber, accountType: 'CACC' },
                        creditorAgent: { branchId: request.destination.branchCode }, remittanceInformationUnstructured: request.reference }] }],
    };
    const body = JSON.stringify(payload);
    const bindingSha256 = request.destination.bank === undefined ? hash(body)
        : hash(JSON.stringify({ body, destinationBank: request.destination.bank }));
    return { request: { amount: request.amount, currency: 'ZAR', environment: 'QA', tenantId,
            causationId: request.causationId, reference: request.reference, idempotencyId: request.idempotencyId,
            creationDateTime: request.creationDateTime, execute: request.execute, bindingSha256 },
        body, payloadSha256: hash(body), paymentBacking: undefined };
}
async function executeThoriumEft(options) {
    const prepared = prepareThoriumEft(options.parameters, options.env ?? process.env, options.now);
    return (0, fnbR1EftRunbook_1.executePreparedFnbEft)(options, prepared, exports.FNB_THORIUM_EFT_RUNBOOK_ID, 'FNB_THORIUM_ALLOW_SEND');
}
//# sourceMappingURL=fnbThoriumEftRunbook.js.map