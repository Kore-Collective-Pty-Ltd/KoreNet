import { SecretClient } from '@azure/keyvault-secrets';
import type { TokenCredential } from '@azure/core-auth';
import { randomBytes, createHash } from 'crypto';

export const INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID =
  'RUNBOOK-INST-WALLET-ACCESS-BRYAN-GOV-20260528';

export type InstitutionalWalletAccessParameters = {
  principal?: unknown;
  role?: unknown;
  storageTarget?: unknown;
  delivery?: unknown;
  secretDisclosure?: unknown;
  depositInitiationScopes?: unknown;
  treasuryApprovalScopes?: unknown;
};

export type InstitutionalWalletAccessResult = {
  status: 'ISSUED';
  runbookId: typeof INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID;
  correlationId: string;
  principal: string;
  role: string;
  keyVaultUrl: string;
  issuedAt: string;
  apiCredentials: Array<{
    keyId: string;
    secretName: string;
    scopes: string[];
    secretSha256: string;
  }>;
  breakGlassWalletExport: {
    envelopeId: string;
    secretName: string;
    status: 'PENDING_DUAL_APPROVAL';
    releasePath: 'HSM_KEY_VAULT_ONE_TIME_REVEAL';
  };
  reveal: {
    method: 'AZURE_KEY_VAULT_RBAC_ONE_TIME_OPERATOR_REVEAL';
    recipient: string;
    instructions: string[];
  };
};

const DEFAULT_DEPOSIT_SCOPES = ['deposits:create', 'address:read', 'attestations:read'];
const DEFAULT_TREASURY_SCOPES = ['withdrawals:request', 'approvals:sign', 'runbooks:propose'];

function pickString(value: unknown, fallback: string): string {
  return typeof value === 'string' && value.trim().length > 0 ? value.trim() : fallback;
}

function pickScopes(value: unknown, fallback: string[]): string[] {
  if (!Array.isArray(value)) return fallback;
  const scopes = value.filter((scope): scope is string => typeof scope === 'string' && scope.trim().length > 0);
  return scopes.length > 0 ? scopes.map((scope) => scope.trim()) : fallback;
}

function secretDigest(secret: string): string {
  return createHash('sha256').update(secret).digest('hex');
}

function generateSecret(prefix: string): string {
  return `${prefix}_${randomBytes(32).toString('base64url')}`;
}

function buildClientId(prefix: string): string {
  return `${prefix}_${randomBytes(12).toString('hex')}`;
}

async function setJsonSecret(
  client: SecretClient,
  name: string,
  value: Record<string, unknown>,
  tags: Record<string, string>
): Promise<void> {
  await client.setSecret(name, JSON.stringify(value), {
    contentType: 'application/json',
    tags,
  });
}

export async function executeInstitutionalWalletAccessRunbook(args: {
  parameters: InstitutionalWalletAccessParameters;
  correlationId: string;
  credential: TokenCredential;
  keyVaultUrl?: string;
}): Promise<InstitutionalWalletAccessResult> {
  const keyVaultUrl = args.keyVaultUrl ?? process.env['RUNBOOK_KEY_VAULT_URL'] ?? process.env['KEY_VAULT_URL'];
  if (!keyVaultUrl) {
    throw new Error('RUNBOOK_KEY_VAULT_URL or KEY_VAULT_URL is required for institutional wallet access issuance');
  }

  const principal = pickString(args.parameters.principal, 'Bryan@korenet.cloud');
  const role = pickString(args.parameters.role, 'sovereign principal and governor');
  const depositScopes = pickScopes(args.parameters.depositInitiationScopes, DEFAULT_DEPOSIT_SCOPES);
  const treasuryScopes = pickScopes(args.parameters.treasuryApprovalScopes, DEFAULT_TREASURY_SCOPES);
  const issuedAt = new Date().toISOString();
  const client = new SecretClient(keyVaultUrl, args.credential);

  const depositKeyId = buildClientId('kore_dep_bryan_gov');
  const depositSecret = generateSecret('kdep');
  const treasuryKeyId = buildClientId('kore_treas_bryan_gov');
  const treasurySecret = generateSecret('ktrs');
  const envelopeId = `kwbg_${randomBytes(12).toString('hex')}`;

  const baseTags = {
    runbookId: INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID,
    principal,
    correlationId: args.correlationId,
    managedBy: 'mcp-runbook-executor',
  };

  const depositSecretName = 'inst-wallet-bryan-gov-deposit-api';
  const treasurySecretName = 'inst-wallet-bryan-gov-treasury-api';
  const breakGlassSecretName = 'inst-wallet-bryan-gov-break-glass-envelope';

  await setJsonSecret(
    client,
    depositSecretName,
    {
      keyId: depositKeyId,
      apiSecret: depositSecret,
      principal,
      role,
      scopes: depositScopes,
      issuedAt,
      rotationDays: 30,
      delivery: 'one-time reveal via Azure Key Vault RBAC operator workflow',
    },
    { ...baseTags, accessType: 'deposit-initiation' }
  );

  await setJsonSecret(
    client,
    treasurySecretName,
    {
      keyId: treasuryKeyId,
      apiSecret: treasurySecret,
      principal,
      role,
      scopes: treasuryScopes,
      issuedAt,
      rotationDays: 30,
      delivery: 'one-time reveal via Azure Key Vault RBAC operator workflow',
    },
    { ...baseTags, accessType: 'treasury-approval' }
  );

  await setJsonSecret(
    client,
    breakGlassSecretName,
    {
      envelopeId,
      principal,
      role,
      issuedAt,
      status: 'PENDING_DUAL_APPROVAL',
      releasePath: 'HSM_KEY_VAULT_ONE_TIME_REVEAL',
      walletPrivateKeyDisclosure: 'FORBIDDEN_UNTIL_DUAL_APPROVAL_AND_HSM_RELEASE',
      note: 'This envelope tracks break-glass export authorization only; it does not contain wallet private keys.',
    },
    { ...baseTags, accessType: 'break-glass-wallet-export' }
  );

  return {
    status: 'ISSUED',
    runbookId: INSTITUTIONAL_WALLET_ACCESS_RUNBOOK_ID,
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
