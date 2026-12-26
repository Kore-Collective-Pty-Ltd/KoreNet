"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
const promises_1 = require("node:fs/promises");
const node_crypto_1 = require("node:crypto");
const node_util_1 = require("node:util");
const yaml_1 = require("yaml");
const fnbR1EftRunbook_1 = require("./fnbR1EftRunbook");
const fnbR1Activation_1 = require("./fnbR1Activation");
const fnbR1ProvisionRunbook_1 = require("./fnbR1ProvisionRunbook");
const correlationId = (0, node_crypto_1.randomUUID)();
async function main() {
    const { values } = (0, node_util_1.parseArgs)({
        options: {
            'activation-deployment': { type: 'string' },
            'activation-out': { type: 'string' },
            image: { type: 'string' },
            'binding-sha256': { type: 'string' },
            'provisioning-out': { type: 'string' },
            projection: { type: 'string' },
            binding: { type: 'string' },
            spec: { type: 'string' },
            'beneficiary-record': { type: 'string' },
            'binding-out': { type: 'string' },
            'valid-until': { type: 'string' },
            environment: { type: 'string' },
            reference: { type: 'string' },
            'idempotency-id': { type: 'string' },
            'causation-id': { type: 'string' },
            execute: { type: 'string', default: 'false' },
            help: { type: 'boolean', default: false },
        },
        strict: true,
        allowPositionals: false,
    });
    if (values.help) {
        process.stdout.write('Usage: node dist/prepareFnbR1Eft.js --binding <protected-file> --environment QA|LIVE --reference <reviewed-reference> --idempotency-id <uuid> --causation-id <uuid> [--execute true|false]\nOutputs validated approval parameters only. Does not sign, authorize, or submit a payment.\n');
        process.stdout.write('Binding creation: --spec <reviewed-yaml> --beneficiary-record <reviewed-yaml> --binding-out <new-protected-file> --valid-until <UTC-timestamp>\nReads the source account only from FNB_QA_ACCOUNT_ID. Refuses overwrite; prints only the binding digest.\n');
        process.stdout.write('Activation preparation: --activation-deployment <deployment-json> --activation-out <new-file> --image <immutable-digest-reference> --binding-sha256 <digest>\nProduces a review package only; never applies Kubernetes changes or submits a payment.\n');
        process.stdout.write('Provisioning request: --activation-deployment <deployment-json> --provisioning-out <new-protected-file> --image <immutable-digest-reference> --binding <protected-binding> --projection <reviewed-spc-yaml> [--execute true|false]\nWrites protected runbook parameters, not an approval. Prints only hashes; never provisions or submits.\n');
        return;
    }
    if (values['provisioning-out'] || values.projection) {
        if (!values['provisioning-out'] || !values.projection || !values['activation-deployment'] || !values.image
            || !values.binding || values['activation-out'] || values['binding-sha256'] || values.spec
            || values['beneficiary-record'] || values['binding-out'] || values['valid-until']
            || values.environment || values.reference || values['idempotency-id'] || values['causation-id']
            || !['true', 'false'].includes(values.execute)) {
            throw new Error('Provisioning preparation inputs are missing or mixed with another mode');
        }
        const parameters = (0, fnbR1ProvisionRunbook_1.buildFnbR1ProvisionParameters)(JSON.parse(await (0, promises_1.readFile)(values['activation-deployment'], 'utf8')), values.image, await (0, promises_1.readFile)(values.binding, 'utf8'), (0, yaml_1.parse)(await (0, promises_1.readFile)(values.projection, 'utf8')), values.execute === 'true');
        await (0, promises_1.writeFile)(values['provisioning-out'], JSON.stringify(parameters, null, 2), { encoding: 'utf8', flag: 'wx', mode: 0o600 });
        process.stdout.write(`${JSON.stringify({ correlationId, causationId: correlationId,
            source: 'fnb-r1-preparation', severity: 'LOW', timestamp: new Date().toISOString(),
            event: 'FNB_R1_PROVISIONING_REQUEST_PREPARED', bindingSha256: parameters.bindingSha256,
            credentialProjectionSha256: parameters.credentialProjectionSha256,
            status: 'PREPARED_NOT_APPLIED', paymentSubmitted: false })}\n`);
        return;
    }
    if (values['activation-deployment'] || values['activation-out'] || values.image || values['binding-sha256']) {
        if (!values['activation-deployment'] || !values['activation-out'] || !values.image || !values['binding-sha256']
            || values.binding || values.spec || values['beneficiary-record'] || values['binding-out']
            || values['valid-until'] || values.environment || values.reference || values['idempotency-id']
            || values['causation-id'] || values.execute !== 'false') {
            throw new Error('Activation preparation requires deployment snapshot, new output file, image and binding digest only');
        }
        const plan = (0, fnbR1Activation_1.buildFnbR1Activation)(JSON.parse(await (0, promises_1.readFile)(values['activation-deployment'], 'utf8')), {
            image: values.image, bindingSha256: values['binding-sha256'], correlationId,
        });
        await (0, promises_1.writeFile)(values['activation-out'], JSON.stringify(plan, null, 2), {
            encoding: 'utf8', flag: 'wx', mode: 0o600,
        });
        process.stdout.write(`${JSON.stringify({
            correlationId, causationId: correlationId, source: 'fnb-r1-preparation', severity: 'LOW',
            timestamp: new Date().toISOString(), event: 'FNB_R1_ACTIVATION_PREPARED',
            status: plan.status, bindingSha256: plan.bindingSha256, paymentSubmitted: false,
        })}\n`);
        return;
    }
    if (values.spec || values['beneficiary-record'] || values['binding-out'] || values['valid-until']) {
        if (!values.spec || !values['beneficiary-record'] || !values['binding-out'] || !values['valid-until']
            || values.binding || values.environment || values.reference || values['idempotency-id']
            || values['causation-id'] || values.execute !== 'false') {
            throw new Error('Binding creation requires an explicit specification, beneficiary record, new output file and expiry only');
        }
        const binding = (0, fnbR1EftRunbook_1.prepareFnbR1BindingFromSpec)((0, yaml_1.parse)(await (0, promises_1.readFile)(values.spec, 'utf8')), (0, yaml_1.parse)(await (0, promises_1.readFile)(values['beneficiary-record'], 'utf8')), process.env['FNB_QA_ACCOUNT_ID'], values['valid-until']);
        await (0, promises_1.writeFile)(values['binding-out'], binding, { encoding: 'utf8', flag: 'wx', mode: 0o600 });
        process.stdout.write(`${JSON.stringify({
            correlationId, causationId: correlationId, source: 'fnb-r1-preparation', severity: 'LOW',
            timestamp: new Date().toISOString(), event: 'FNB_R1_BINDING_PREPARED',
            bindingSha256: (0, node_crypto_1.createHash)('sha256').update(binding).digest('hex'),
            environment: 'QA', financialEffect: 'REAL_MONEY', paymentSubmitted: false,
        })}\n`);
        return;
    }
    if (!values.binding || !values.reference || !values['idempotency-id'] || !values['causation-id']
        || !['QA', 'LIVE'].includes(values.environment ?? '') || !['true', 'false'].includes(values.execute)) {
        throw new Error('Required preparation inputs are missing or invalid');
    }
    const parameters = (0, fnbR1EftRunbook_1.prepareFnbR1Parameters)({
        environment: values.environment,
        reference: values.reference,
        idempotencyId: values['idempotency-id'],
        causationId: values['causation-id'],
        execute: values.execute === 'true',
    }, await (0, promises_1.readFile)(values.binding, 'utf8'));
    process.stdout.write(`${JSON.stringify(parameters, null, 2)}\n`);
}
main().catch(() => {
    process.stderr.write(`${JSON.stringify({
        correlationId, causationId: correlationId,
        source: 'fnb-r1-preparation', severity: 'HIGH', timestamp: new Date().toISOString(),
        event: 'FNB_R1_PREPARATION_FAILED', paymentSubmitted: false,
        message: 'Check required arguments, protected binding access, routing, expiry, and environment. No request was prepared.',
    })}\n`);
    process.exitCode = 1;
});
//# sourceMappingURL=prepareFnbR1Eft.js.map