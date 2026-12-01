import {
  acquireH2hAccessToken,
  DECIMAL,
  H2hTransportConfig,
  HttpsRequest,
  loadH2hTransportConfig,
  nodeHttpsRequest,
  requiredObject,
  requiredString,
  SHA256,
  sha256Hex,
  submitH2hJson,
  UUID_V4,
} from './h2hTransport';

export const CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID = 'RB-CAPITEC-H2H-PAIN001-TEST-001';
export const CAPITEC_H2H_TENANT = 'capitec@korenet.cloud' as const;
const EXPECTED_AMOUNT = '1000.00';
const EXPECTED_CURRENCY = 'ZAR';
const SENDER_BIC = 'CABLZAJJ';
const ENV_PREFIX = 'CAPITEC_H2H_';

export type CapitecH2HPain001Result = {
  status: 'COMPLETED';
  runbookId: typeof CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  verificationOnly: false;
  movementExecuted: false;
  bankInstructionSent: true;
  paymentOrSettlementTriggered: true;
  executionStatus: 'SUBMITTED_PENDING_BANK_STATUS';
  tenant: typeof CAPITEC_H2H_TENANT;
  uetr: string;
  endToEndId: string;
  messageId: string;
  bankPaymentId: string;
  bankStatus: string;
  instructionHash: string;
};

type ExecuteOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
  config?: H2hTransportConfig;
  request?: HttpsRequest;
};

export function loadCapitecH2HConfig(): H2hTransportConfig {
  return loadH2hTransportConfig(ENV_PREFIX, {
    scopeDefault: 'payments host_to_host',
    tokenEndpointEnv: `${ENV_PREFIX}TOKEN_ENDPOINT`,
  });
}

export async function executeCapitecH2HPain001(options: ExecuteOptions): Promise<CapitecH2HPain001Result> {
  const { parameters, correlationId } = options;
  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID) throw new Error('executionIntentObject.runbookId mismatch');
  if (intent['requestedAction'] !== 'SUBMIT_CAPITEC_H2H_PAIN001_TEST') {
    throw new Error('executionIntentObject.requestedAction must be SUBMIT_CAPITEC_H2H_PAIN001_TEST');
  }
  if (intent['verificationOnly'] === true) throw new Error('executionIntentObject.verificationOnly must not be true');

  const tenant = requiredString(parameters['tenant'], 'tenant');
  if (tenant.toLowerCase() !== CAPITEC_H2H_TENANT) throw new Error(`tenant must be ${CAPITEC_H2H_TENANT}`);
  const uetr = requiredString(parameters['uetr'], 'uetr');
  const endToEndId = requiredString(parameters['endToEndId'], 'endToEndId');
  const messageId = requiredString(parameters['messageId'], 'messageId');
  const amount = requiredString(parameters['amount'], 'amount');
  const currency = requiredString(parameters['currency'], 'currency').toUpperCase();
  const requestedExecutionDate = requiredString(parameters['requestedExecutionDate'], 'requestedExecutionDate');
  const debtorAccount = requiredString(parameters['debtorAccount'], 'debtorAccount');
  const creditorAccount = requiredString(parameters['creditorAccount'], 'creditorAccount');
  const pain001Xml = requiredString(parameters['pain001Xml'], 'pain001Xml');
  const pain001Sha256 = requiredString(parameters['pain001Sha256'], 'pain001Sha256').toLowerCase();

  if (!UUID_V4.test(uetr)) throw new Error('uetr must be an RFC 4122 UUID v4');
  if (!DECIMAL.test(amount) || amount !== EXPECTED_AMOUNT) {
    throw new Error(`amount must equal ${EXPECTED_AMOUNT} exactly; a test rail carries a fixed amount`);
  }
  if (currency !== EXPECTED_CURRENCY) throw new Error(`currency must be ${EXPECTED_CURRENCY}`);
  if (!SHA256.test(pain001Sha256)) throw new Error('pain001Sha256 must be a SHA-256 digest');
  if (sha256Hex(pain001Xml) !== pain001Sha256) throw new Error('pain001Sha256 does not match pain001Xml');

  const config = options.config ?? loadCapitecH2HConfig();
  if (config.allowedHosts.length === 0) throw new Error(`${ENV_PREFIX}ALLOWED_HOSTS is empty`);
  const request = options.request ?? nodeHttpsRequest;
  const accessToken = await acquireH2hAccessToken(config, request);

  const instructionHash = sha256Hex(JSON.stringify({
    tenant: CAPITEC_H2H_TENANT, uetr, endToEndId, messageId,
    amount, currency, debtorAccount, creditorAccount, requestedExecutionDate, pain001Sha256,
  }));
  const responseJson = await submitH2hJson(config, request, {
    tenant: CAPITEC_H2H_TENANT,
    channel: 'HOST_TO_HOST',
    messageType: 'pain.001.001.09',
    uetr,
    endToEndId,
    messageId,
    debtorBic: SENDER_BIC,
    debtorAccount,
    creditorAccount,
    amount,
    currency,
    requestedExecutionDate,
    chargeBearer: 'DEBT',
    iso20022Xml: pain001Xml,
    idempotencyKey: uetr,
    instructionHash,
  }, { accessToken, correlationId, uetr, tenant: CAPITEC_H2H_TENANT });

  // A bank acknowledgement requires the bank's own identifier; absent means UNKNOWN, never synthesised.
  const bankPaymentId = requiredString(responseJson['paymentId'] ?? responseJson['payment_id'], 'Capitec acknowledgment paymentId');
  const bankStatus = requiredString(responseJson['status'], 'Capitec acknowledgment status');

  return {
    status: 'COMPLETED', runbookId: CAPITEC_H2H_PAIN001_TEST_RUNBOOK_ID, correlationId,
    executedAt: new Date().toISOString(), verificationOnly: false, movementExecuted: false,
    bankInstructionSent: true, paymentOrSettlementTriggered: true,
    executionStatus: 'SUBMITTED_PENDING_BANK_STATUS', tenant: CAPITEC_H2H_TENANT,
    uetr, endToEndId, messageId, bankPaymentId, bankStatus, instructionHash,
  };
}
