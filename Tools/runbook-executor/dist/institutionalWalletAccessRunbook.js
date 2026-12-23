"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID = void 0;
exports.executeInstitutionalWalletAccessRunbook = executeInstitutionalWalletAccessRunbook;
const keyvault_secrets_1 = require("@azure/keyvault-secrets");
const crypto_1 = require("crypto");
exports.INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID = 'RUNBOOK-INST-WALLET-ACCESS-BRYAN-GOV-20260528';
const DEFAULT_DEPOSIT_SCOPES = ['deposits:create', 'address:read', 'attestations:read'];
const DEFAULT_TREASURY_SCOPES = ['withdrawals:request', 'approvals:sign', 'runbooks:propose'];
function pickString(value, fallback) {
    return typeof value === 'string' && value.trim().length > 0 ? value.trim() : fallback;
}
function pickScopes(value, fallback) {
    if (!Array.isArray(value))
        return fallback;
    const scopes = value.filter((scope) => typeof scope === 'string' && scope.trim().length > 0);
    return scopes.length > 0 ? scopes.map((scope) => scope.trim()) : fallback;
}
function secretDigest(secret) {
    return (0, crypto_1.createHash)('sha256').update(secret).digest('hex');
}
function generateSecret(prefix) {
    return `${prefix}_${(0, crypto_1.randomBytes)(32).toString('base64url')}`;
}
function buildClientId(prefix) {
    return `${prefix}_${(0, crypto_1.randomBytes)(12).toString('hex')}`;
}
async function setJsonSecret(client, name, value, tags) {
    await client.setSecret(name, JSON.stringify(value), {
        contentType: 'application/json',
        tags,
    });
}
async function executeInstitutionalWalletAccessRunbook(args) {
    const keyVaultUrl = args.keyVaultUrl ?? process.env['RUNBOOK_KEY_VAULT_URL'] ?? process.env['KEY_VAULT_URL'];
    if (!keyVaultUrl) {
        throw new Error('RUNBOOK_KEY_VAULT_URL or KEY_VAULT_URL is required for institutional wallet access issuance');
    }
    const principal = pickString(args.parameters.principal, 'Bryan@korenet.cloud');
    const role = pickString(args.parameters.role, 'sovereign principal and governor');
    const depositScopes = pickScopes(args.parameters.depositInitiationScopes, DEFAULT_DEPOSIT_SCOPES);
    const treasuryScopes = pickScopes(args.parameters.treasuryApprovalScopes, DEFAULT_TREASURY_SCOPES);
    const issuedAt = new Date().toISOString();
    const client = new keyvault_secrets_1.SecretClient(keyVaultUrl, args.credential);
    const depositKeyId = buildClientId('kore_dep_bryan_gov');
    const depositSecret = generateSecret('kdep');
    const treasuryKeyId = buildClientId('kore_treas_bryan_gov');
    const treasurySecret = generateSecret('ktrs');
    const envelopeId = `kwbg_${(0, crypto_1.randomBytes)(12).toString('hex')}`;
    const baseTags = {
        runbookId: exports.INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID,
        principal,
        correlationId: args.correlationId,
        managedBy: 'mcp-runbook-executor',
    };
    const depositSecretName = 'inst-wallet-bryan-gov-deposit-api';
    const treasurySecretName = 'inst-wallet-bryan-gov-treasury-api';
    const breakGlassSecretName = 'inst-wallet-bryan-gov-break-glass-envelope';
    await setJsonSecret(client, depositSecretName, {
        keyId: depositKeyId,
        apiSecret: depositSecret,
        principal,
        role,
        scopes: depositScopes,
        issuedAt,
        rotationDays: 30,
        delivery: 'one-time reveal via Azure Key Vault RBAC operator workflow',
    }, { ...baseTags, accessType: 'deposit-initiation' });
    await setJsonSecret(client, treasurySecretName, {
        keyId: treasuryKeyId,
        apiSecret: treasurySecret,
        principal,
        role,
        scopes: treasuryScopes,
        issuedAt,
        rotationDays: 30,
        delivery: 'one-time reveal via Azure Key Vault RBAC operator workflow',
    }, { ...baseTags, accessType: 'treasury-approval' });
    await setJsonSecret(client, breakGlassSecretName, {
        envelopeId,
        principal,
        role,
        issuedAt,
        status: 'PENDING_DUAL_APPROVAL',
        releasePath: 'HSM_KEY_VAULT_ONE_TIME_REVEAL',
        walletPrivateKeyDisclosure: 'FORBIDDEN_UNTIL_DUAL_APPROVAL_AND_HSM_RELEASE',
        note: 'This envelope tracks break-glass export authorization only; it does not contain wallet private keys.',
    }, { ...baseTags, accessType: 'break-glass-wallet-export' });
    return {
        status: 'ISSUED',
        runbookId: exports.INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID,
        correlationId: args.correlationId,
        principal,
        role,
        keyVaultUrl,
        issuedAt,
        apiCredentials: [
            {
                keyId: depositKeyId,
                secretName: depositSecretName,
                scopes: depositScopes,
                secretSha256: secretDigest(depositSecret),
            },
            {
                keyId: treasuryKeyId,
                secretName: treasurySecretName,
                scopes: treasuryScopes,
                secretSha256: secretDigest(treasurySecret),
            },
        ],
        breakGlassWalletExport: {
            envelopeId,
            secretName: breakGlassSecretName,
            status: 'PENDING_DUAL_APPROVAL',
            releasePath: 'HSM_KEY_VAULT_ONE_TIME_REVEAL',
        },
        reveal: {
            method: 'AZURE_KEY_VAULT_RBAC_ONE_TIME_OPERATOR_REVEAL',
            recipient: principal,
            instructions: [
                `Open Azure Key Vault ${keyVaultUrl}`,
                `Reveal ${depositSecretName} and ${treasurySecretName} only to ${principal} through the approved one-time operator channel.`,
                `Do not paste API secrets or wallet private keys into chat, PDFs, GitHub, or logs.`,
                `Break-glass wallet export remains pending until dual approval and HSM release for envelope ${envelopeId}.`,
            ],
        },
    };
}
//# sourceMappingURL=institutionalWalletAccessRunbook.js.map