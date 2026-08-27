import { createHash } from 'node:crypto';
import https from 'node:https';
import { XMLParser, XMLValidator } from 'fast-xml-parser';

export const STANDARD_BANK_OPERATIONAL_EXPENSES_RUNBOOK_ID =
  'RB-STANDARD-BANK-OPERATIONAL-EXPENSES-9500000-001';

const EXPECTED_AMOUNT_MINOR = 950_000_000n;
const EXPECTED_BENEFICIARY_ACCOUNT = '10277185279';
const EXPECTED_BENEFICIARY_BIC = 'SBZAZAJJ';
const EXPECTED_CURRENCY = 'ZAR';
const EXPECTED_PAYMENT_TYPE = 'INTRA';
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const SHA256 = /^[a-f0-9]{64}$/;
const DECIMAL = /^(?:0|[1-9]\d*)(?:\.\d{1,2})?$/;

export type StandardBankOperationalExpensesConfig = {
  apiBaseUrl: string;
  bearerToken: string;
  allowedHosts: string[];
  approvedSourceVaultId: string;
  approvedOrderingAccountId: string;
  timeoutMs: number;
};

export type StandardBankApiRequestInput = {
  url: URL;
  headers: Record<string, string>;
  body: string;
  timeoutMs: number;
};

export type StandardBankApiRequestResult = { statusCode: number; body: string };
export type StandardBankApiRequest = (
  input: StandardBankApiRequestInput
) => Promise<StandardBankApiRequestResult>;

export type StandardBankOperationalExpensesResult = {
  status: 'COMPLETED';
  runbookId: typeof STANDARD_BANK_OPERATIONAL_EXPENSES_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  verificationOnly: false;
  movementExecuted: false;
  bankInstructionSent: true;
  paymentOrSettlementTriggered: true;
  executionStatus: 'SUBMITTED_PENDING_BANK_STATUS';
  uetr: string;
  koreId: string;
  bankPaymentId: string;
  bankStatus: string;
  instructionHash: string;
  bankAuthorizationReference: string;
};

type ExecuteOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
  config?: StandardBankOperationalExpensesConfig;
  request?: StandardBankApiRequest;
};

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

function requiredString(value: unknown, name: string): string {
  if (typeof value !== 'string' || value.trim() === '') {
    throw new Error(`Missing required parameter: ${name}`);
  }
  return value.trim();
}

function requiredEnv(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) throw new Error(`Missing required Standard Bank operational expenses configuration: ${name}`);
  return value;
}

function minorUnits(value: string, name: string): bigint {
  if (!DECIMAL.test(value)) {
    throw new Error(`${name} must be a positive decimal string with at most two decimal places`);
  }
  const [whole, fraction = ''] = value.split('.');
  const units = BigInt(whole) * 100n + BigInt(fraction.padEnd(2, '0'));
  if (units <= 0n) throw new Error(`${name} must be greater than zero`);
  return units;
}

function validateSha256(value: string, name: string): void {
  if (!SHA256.test(value)) throw new Error(`${name} must be a lowercase SHA-256 digest`);
}

function xmlObject(value: unknown, path: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`pain001Xml is missing ${path}`);
  }
  return value as Record<string, unknown>;
}

function singleXmlObject(
  parent: Record<string, unknown>,
  key: string,
  path: string
): Record<string, unknown> {
  const value = parent[key];
  if (Array.isArray(value)) {
    if (value.length !== 1) throw new Error(`pain001Xml must contain exactly one ${path}`);
    return xmlObject(value[0], path);
  }
  return xmlObject(value, path);
}

function xmlText(parent: Record<string, unknown>, key: string, path: string): string {
  const value = parent[key];
  if (typeof value !== 'string' || value.trim() === '') {
    throw new Error(`pain001Xml is missing ${path}`);
  }
  return value.trim();
}

function xmlAccountId(account: Record<string, unknown>, path: string): string {
  const id = singleXmlObject(account, 'Id', `${path}.Id`);
  const other = singleXmlObject(id, 'Othr', `${path}.Id.Othr`);
  return xmlText(other, 'Id', `${path}.Id.Othr.Id`);
}

function validatePain001(
  pain001Xml: string,
  expected: {
    uetr: string;
    messageId: string;
    transactionId: string;
    orderingAccountId: string;
  }
): void {
  if (Buffer.byteLength(pain001Xml, 'utf8') > 1_048_576) {
    throw new Error('pain001Xml exceeds the 1 MiB validation limit');
  }
  if (/<!DOCTYPE|<!ENTITY/i.test(pain001Xml)) {
    throw new Error('pain001Xml DTD and entity declarations are forbidden');
  }
  if (XMLValidator.validate(pain001Xml) !== true) {
    throw new Error('pain001Xml is not well-formed XML');
  }
  if (!pain001Xml.includes('urn:iso:std:iso:20022:tech:xsd:pain.001.001.09')) {
    throw new Error('pain001Xml Document namespace must be pain.001.001.09');
  }

  const parsed = new XMLParser({
    ignoreAttributes: false,
    removeNSPrefix: true,
    parseTagValue: false,
    parseAttributeValue: false,
    trimValues: true,
  }).parse(pain001Xml) as Record<string, unknown>;
  const document = singleXmlObject(parsed, 'Document', 'Document');
  const initiation = singleXmlObject(document, 'CstmrCdtTrfInitn', 'Document.CstmrCdtTrfInitn');
  const groupHeader = singleXmlObject(initiation, 'GrpHdr', 'CstmrCdtTrfInitn.GrpHdr');
  const paymentInfo = singleXmlObject(initiation, 'PmtInf', 'CstmrCdtTrfInitn.PmtInf');
  const transaction = singleXmlObject(paymentInfo, 'CdtTrfTxInf', 'PmtInf.CdtTrfTxInf');
  const paymentId = singleXmlObject(transaction, 'PmtId', 'CdtTrfTxInf.PmtId');
  const amount = singleXmlObject(transaction, 'Amt', 'CdtTrfTxInf.Amt');
  const instructedAmount = singleXmlObject(amount, 'InstdAmt', 'CdtTrfTxInf.Amt.InstdAmt');
  const creditorAgent = singleXmlObject(transaction, 'CdtrAgt', 'CdtTrfTxInf.CdtrAgt');
  const financialInstitution = singleXmlObject(creditorAgent, 'FinInstnId', 'CdtrAgt.FinInstnId');
  const debtorAccount = singleXmlObject(paymentInfo, 'DbtrAcct', 'PmtInf.DbtrAcct');
  const creditorAccount = singleXmlObject(transaction, 'CdtrAcct', 'CdtTrfTxInf.CdtrAcct');
  const remittanceInformation = singleXmlObject(
    transaction,
    'RmtInf',
    'CdtTrfTxInf.RmtInf'
  );

  const comparisons: Array<[string, string, string]> = [
    ['GrpHdr.MsgId', xmlText(groupHeader, 'MsgId', 'GrpHdr.MsgId'), expected.messageId],
    ['PmtId.EndToEndId', xmlText(paymentId, 'EndToEndId', 'PmtId.EndToEndId'), expected.transactionId],
    ['PmtId.UETR', xmlText(paymentId, 'UETR', 'PmtId.UETR'), expected.uetr],
    ['DbtrAcct', xmlAccountId(debtorAccount, 'PmtInf.DbtrAcct'), expected.orderingAccountId],
    ['CdtrAcct', xmlAccountId(creditorAccount, 'CdtTrfTxInf.CdtrAcct'), EXPECTED_BENEFICIARY_ACCOUNT],
    ['CdtrAgt.BICFI', xmlText(financialInstitution, 'BICFI', 'CdtrAgt.FinInstnId.BICFI'), EXPECTED_BENEFICIARY_BIC],
    ['InstdAmt.Ccy', xmlText(instructedAmount, '@_Ccy', 'InstdAmt.@_Ccy'), EXPECTED_CURRENCY],
  ];
  for (const [field, actual, expectedValue] of comparisons) {
    if (actual !== expectedValue) throw new Error(`pain001Xml ${field} does not match instruction`);
  }
  if (minorUnits(xmlText(instructedAmount, '#text', 'InstdAmt.#text'), 'pain001Xml InstdAmt') !== EXPECTED_AMOUNT_MINOR) {
    throw new Error('pain001Xml InstdAmt does not match ZAR 9,500,000.00');
  }
  if (
    xmlText(remittanceInformation, 'Ustrd', 'CdtTrfTxInf.RmtInf.Ustrd') !==
    'Operational expenses'
  ) {
    throw new Error('pain001Xml remittance purpose must be Operational expenses');
  }
}

export function loadStandardBankOperationalExpensesConfig(): StandardBankOperationalExpensesConfig {
  const timeoutMs = Number(process.env['STANDARD_BANK_OPERATIONAL_EXPENSES_TIMEOUT_MS'] ?? '30000');
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1000 || timeoutMs > 120000) {
    throw new Error('STANDARD_BANK_OPERATIONAL_EXPENSES_TIMEOUT_MS must be an integer between 1000 and 120000');
  }
  return {
    apiBaseUrl: requiredEnv('STANDARD_BANK_OPERATIONAL_EXPENSES_API_BASE_URL'),
    bearerToken: requiredEnv('STANDARD_BANK_OPERATIONAL_EXPENSES_API_TOKEN'),
    allowedHosts: requiredEnv('STANDARD_BANK_OPERATIONAL_EXPENSES_ALLOWED_HOSTS')
      .split(',').map((host) => host.trim().toLowerCase()).filter(Boolean),
    approvedSourceVaultId: requiredEnv('STANDARD_BANK_OPERATIONAL_EXPENSES_SOURCE_VAULT_ID'),
    approvedOrderingAccountId: requiredEnv('STANDARD_BANK_OPERATIONAL_EXPENSES_ORDERING_ACCOUNT_ID'),
    timeoutMs,
  };
}

function validateEndpoint(config: StandardBankOperationalExpensesConfig): URL {
  const url = new URL('/api/v1/standardbank/iso20022/initiate', config.apiBaseUrl);
  if (url.protocol !== 'https:') throw new Error('Standard Bank operational expenses API must use HTTPS');
  if (!config.allowedHosts.includes(url.hostname.toLowerCase())) {
    throw new Error('Standard Bank operational expenses API host is not allowlisted');
  }
  return url;
}

export const nodeStandardBankApiRequest: StandardBankApiRequest = (input) =>
  new Promise((resolve, reject) => {
    const request = https.request(input.url, {
      method: 'POST',
      headers: input.headers,
      rejectUnauthorized: true,
      minVersion: 'TLSv1.2',
      timeout: input.timeoutMs,
    }, (response) => {
      const chunks: Buffer[] = [];
      response.on('data', (chunk: Buffer | string) =>
        chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk)));
      response.on('end', () => resolve({
        statusCode: response.statusCode ?? 0,
        body: Buffer.concat(chunks).toString('utf8'),
      }));
    });
    request.on('timeout', () => request.destroy(new Error(`Standard Bank operational expenses request timed out after ${input.timeoutMs}ms`)));
    request.on('error', reject);
    request.end(input.body);
  });

function parseJson(body: string): Record<string, unknown> {
  try {
    return requiredObject(JSON.parse(body) as unknown, 'Standard Bank API response');
  } catch (error) {
    throw new Error(`Standard Bank API returned malformed JSON: ${error instanceof Error ? error.message : String(error)}`);
  }
}

export async function executeStandardBankOperationalExpenses(
  options: ExecuteOptions
): Promise<StandardBankOperationalExpensesResult> {
  const { parameters, correlationId } = options;
  if (!UUID.test(correlationId)) throw new Error('correlationId must be a UUID');
  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== STANDARD_BANK_OPERATIONAL_EXPENSES_RUNBOOK_ID) {
    throw new Error('executionIntentObject.runbookId mismatch');
  }
  if (intent['requestedAction'] !== 'SUBMIT_STANDARD_BANK_OPERATIONAL_EXPENSES') {
    throw new Error('executionIntentObject.requestedAction must be SUBMIT_STANDARD_BANK_OPERATIONAL_EXPENSES');
  }
  if (intent['movesMoney'] !== true) throw new Error('executionIntentObject.movesMoney must be true');

  const amount = requiredString(parameters['amount'], 'amount');
  if (minorUnits(amount, 'amount') !== EXPECTED_AMOUNT_MINOR) {
    throw new Error('amount must be exactly 9500000.00 ZAR');
  }
  const currency = requiredString(parameters['currency'], 'currency').toUpperCase();
  if (currency !== EXPECTED_CURRENCY) throw new Error('currency must be ZAR');
  const beneficiaryAccount = requiredString(parameters['beneficiaryAccount'], 'beneficiaryAccount');
  if (beneficiaryAccount !== EXPECTED_BENEFICIARY_ACCOUNT) {
    throw new Error('beneficiaryAccount does not match the approved Standard Bank account');
  }
  const beneficiaryBic = requiredString(parameters['beneficiaryBic'], 'beneficiaryBic').toUpperCase();
  if (beneficiaryBic !== EXPECTED_BENEFICIARY_BIC) throw new Error('beneficiaryBic must be SBZAZAJJ');

  const config = options.config ?? loadStandardBankOperationalExpensesConfig();
  if (config.allowedHosts.length === 0) throw new Error('Standard Bank operational expenses allowed host list is empty');
  const sourceVaultId = requiredString(parameters['sourceVaultId'], 'sourceVaultId');
  if (sourceVaultId !== config.approvedSourceVaultId) throw new Error('sourceVaultId is not approved');
  const orderingAccountId = requiredString(parameters['orderingAccountId'], 'orderingAccountId');
  if (orderingAccountId !== config.approvedOrderingAccountId) throw new Error('orderingAccountId is not approved');

  const bankAuthorizationReference = requiredString(parameters['bankAuthorizationReference'], 'bankAuthorizationReference');
  const bankAuthorizationSha256 = requiredString(parameters['bankAuthorizationSha256'], 'bankAuthorizationSha256').toLowerCase();
  const sourceBalanceEvidenceSha256 = requiredString(parameters['sourceBalanceEvidenceSha256'], 'sourceBalanceEvidenceSha256').toLowerCase();
  const operationalExpenseReference = requiredString(parameters['operationalExpenseReference'], 'operationalExpenseReference');
  const operationalExpenseEvidenceSha256 = requiredString(parameters['operationalExpenseEvidenceSha256'], 'operationalExpenseEvidenceSha256').toLowerCase();
  validateSha256(bankAuthorizationSha256, 'bankAuthorizationSha256');
  validateSha256(sourceBalanceEvidenceSha256, 'sourceBalanceEvidenceSha256');
  validateSha256(operationalExpenseEvidenceSha256, 'operationalExpenseEvidenceSha256');

  const uetr = requiredString(parameters['uetr'], 'uetr');
  if (!UUID.test(uetr)) throw new Error('uetr must be a UUID');
  const koreId = requiredString(parameters['koreId'], 'koreId');
  const transactionId = requiredString(parameters['transactionId'], 'transactionId');
  const messageId = requiredString(parameters['messageId'], 'messageId');
  const pain001Xml = requiredString(parameters['pain001Xml'], 'pain001Xml');
  const pain001Sha256 = requiredString(parameters['pain001Sha256'], 'pain001Sha256').toLowerCase();
  validateSha256(pain001Sha256, 'pain001Sha256');
  if (createHash('sha256').update(pain001Xml, 'utf8').digest('hex') !== pain001Sha256) {
    throw new Error('pain001Sha256 does not match pain001Xml');
  }
  validatePain001(pain001Xml, { uetr, messageId, transactionId, orderingAccountId });

  const instructionHash = createHash('sha256').update(JSON.stringify({
    runbookId: STANDARD_BANK_OPERATIONAL_EXPENSES_RUNBOOK_ID,
    amount,
    currency,
    beneficiaryAccount,
    beneficiaryBic,
    sourceVaultId,
    orderingAccountId,
    uetr,
    koreId,
    transactionId,
    messageId,
    pain001Sha256,
    bankAuthorizationReference,
    bankAuthorizationSha256,
    sourceBalanceEvidenceSha256,
    operationalExpenseReference,
    operationalExpenseEvidenceSha256,
  })).digest('hex');

  const payload = JSON.stringify({
    pain001Xml,
    uetr,
    koreId,
    runbookId: STANDARD_BANK_OPERATIONAL_EXPENSES_RUNBOOK_ID,
    transactionId,
    correlationId,
    idempotencyKey: uetr,
    orderingAccountId,
    beneficiaryBic,
    beneficiaryAccount,
    beneficiaryName: 'Bryan Wayne Maiden',
    amount: 9500000,
    currency,
    channel: 'HOST_TO_HOST',
    paymentType: EXPECTED_PAYMENT_TYPE,
  });
  const response = await (options.request ?? nodeStandardBankApiRequest)({
    url: validateEndpoint(config),
    headers: {
      authorization: `Bearer ${config.bearerToken}`,
      'content-type': 'application/json',
      accept: 'application/json',
      'x-correlation-id': correlationId,
      'x-idempotency-key': uetr,
      'content-length': Buffer.byteLength(payload).toString(),
    },
    body: payload,
    timeoutMs: config.timeoutMs,
  });
  if (response.statusCode < 200 || response.statusCode >= 300) {
    throw new Error(`Standard Bank operational expenses submission failed with HTTP ${response.statusCode}`);
  }
  const result = parseJson(response.body);
  if (result['success'] !== true) {
    throw new Error('Standard Bank operational expenses API did not report success');
  }
  const bankPaymentId = requiredString(result['standardBankPaymentId'], 'Standard Bank payment acknowledgment standardBankPaymentId');
  const bankStatus = requiredString(result['status'], 'Standard Bank payment acknowledgment status');

  return {
    status: 'COMPLETED',
    runbookId: STANDARD_BANK_OPERATIONAL_EXPENSES_RUNBOOK_ID,
    correlationId,
    executedAt: new Date().toISOString(),
    verificationOnly: false,
    movementExecuted: false,
    bankInstructionSent: true,
    paymentOrSettlementTriggered: true,
    executionStatus: 'SUBMITTED_PENDING_BANK_STATUS',
    uetr,
    koreId,
    bankPaymentId,
    bankStatus,
    instructionHash,
    bankAuthorizationReference,
  };
}