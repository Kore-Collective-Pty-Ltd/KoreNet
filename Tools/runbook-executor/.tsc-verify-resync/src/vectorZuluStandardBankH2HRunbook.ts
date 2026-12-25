import { createHash } from 'node:crypto';
import { XMLParser, XMLValidator } from 'fast-xml-parser';

export const VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID =
  'RB-VECTOR-ZULU-STANDARD-BANK-H2H-001';

const KORENET_TENANT_ID = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const STANDARD_BANK_H2H_RAIL = 'STANDARD_BANK_H2H';
const PAIN_001_MESSAGE_TYPE = 'pain.001.001.09';
const MAX_PAIN_001_BYTES = 1_048_576;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const SHA256 = /^[a-f0-9]{64}$/;
const DECIMAL = /^(?:0|[1-9]\d*)(?:\.\d{1,2})?$/;
const FORBIDDEN_ACTIONS = [
  'executePayment',
  'executeSettlement',
  'moveFunds',
  'submitPayment',
  'transmit',
] as const;

export type VectorZuluStandardBankH2HResult = {
  status: 'COMPLETED';
  message: string;
  runbookId: typeof VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID;
  correlationId: string;
  causationId: string;
  tenantId: typeof KORENET_TENANT_ID;
  timestampUtc: string;
  eventType: 'VECTOR_ZULU_STANDARD_BANK_H2H_INSTRUCTION_VALIDATED';
  verificationOnly: true;
  executionStatus: 'VALIDATED_PENDING_AUTHORIZED_BANK_SUBMISSION';
  rail: typeof STANDARD_BANK_H2H_RAIL;
  messageType: typeof PAIN_001_MESSAGE_TYPE;
  transmitted: false;
  bankInstructionSent: false;
  paymentOrSettlementTriggered: false;
  movementExecuted: false;
  instructionSummary: {
    validationEvidenceSha256: string;
    pain001Sha256: string;
  };
};

export type VectorZuluStandardBankH2HOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
};

function requiredString(value: unknown, name: string): string {
  if (typeof value !== 'string' || value.trim() === '') {
    throw new Error(`Missing required parameter: ${name}`);
  }
  return value.trim();
}

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

function validateUuid(value: string, name: string): void {
  if (!UUID.test(value)) throw new Error(`${name} must be a UUID`);
}

function sha256(value: string): string {
  return createHash('sha256').update(value, 'utf8').digest('hex');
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
  if (typeof id['IBAN'] === 'string' && id['IBAN'].trim() !== '') return id['IBAN'].trim();
  const other = singleXmlObject(id, 'Othr', `${path}.Id.Othr`);
  return xmlText(other, 'Id', `${path}.Id.Othr.Id`);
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

function validatePain001(
  pain001Xml: string,
  expected: {
    transferId: string;
    uetr: string;
    messageId: string;
    amount: string;
    currency: string;
    orderingAccountId: string;
    beneficiaryReference: string;
    beneficiaryBankIdentifier: string;
  }
): void {
  if (Buffer.byteLength(pain001Xml, 'utf8') > MAX_PAIN_001_BYTES) {
    throw new Error('pain001Xml exceeds the 1 MiB validation limit');
  }
  if (/<!DOCTYPE|<!ENTITY/i.test(pain001Xml)) {
    throw new Error('pain001Xml DTD and entity declarations are forbidden');
  }
  if (XMLValidator.validate(pain001Xml) !== true) {
    throw new Error('pain001Xml is not well-formed XML');
  }
  if (
    !/<Document\b[^>]*\bxmlns=["']urn:iso:std:iso:20022:tech:xsd:pain\.001\.001\.09["'][^>]*>/.test(
      pain001Xml
    )
  ) {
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
  const transaction = singleXmlObject(
    paymentInfo,
    'CdtTrfTxInf',
    'CstmrCdtTrfInitn.PmtInf.CdtTrfTxInf'
  );
  const paymentId = singleXmlObject(transaction, 'PmtId', 'CdtTrfTxInf.PmtId');
  const amount = singleXmlObject(transaction, 'Amt', 'CdtTrfTxInf.Amt');
  const instructedAmount = singleXmlObject(amount, 'InstdAmt', 'CdtTrfTxInf.Amt.InstdAmt');
  const creditorAgent = singleXmlObject(transaction, 'CdtrAgt', 'CdtTrfTxInf.CdtrAgt');
  const financialInstitution = singleXmlObject(
    creditorAgent,
    'FinInstnId',
    'CdtTrfTxInf.CdtrAgt.FinInstnId'
  );
  const debtorAccount = singleXmlObject(paymentInfo, 'DbtrAcct', 'PmtInf.DbtrAcct');
  const creditorAccount = singleXmlObject(transaction, 'CdtrAcct', 'CdtTrfTxInf.CdtrAcct');

  const comparisons: Array<[string, string, string]> = [
    ['GrpHdr.MsgId', xmlText(groupHeader, 'MsgId', 'GrpHdr.MsgId'), expected.messageId],
    ['PmtId.EndToEndId', xmlText(paymentId, 'EndToEndId', 'PmtId.EndToEndId'), expected.transferId],
    ['PmtId.UETR', xmlText(paymentId, 'UETR', 'PmtId.UETR'), expected.uetr],
    ['DbtrAcct', xmlAccountId(debtorAccount, 'PmtInf.DbtrAcct'), expected.orderingAccountId],
    ['CdtrAcct', xmlAccountId(creditorAccount, 'CdtTrfTxInf.CdtrAcct'), expected.beneficiaryReference],
    [
      'CdtrAgt.BICFI',
      xmlText(financialInstitution, 'BICFI', 'CdtTrfTxInf.CdtrAgt.FinInstnId.BICFI'),
      expected.beneficiaryBankIdentifier,
    ],
    ['InstdAmt.Ccy', xmlText(instructedAmount, '@_Ccy', 'InstdAmt.@_Ccy'), expected.currency],
  ];
  for (const [field, actual, expectedValue] of comparisons) {
    if (actual !== expectedValue) throw new Error(`pain001Xml ${field} does not match instruction`);
  }
  const xmlAmount = xmlText(instructedAmount, '#text', 'InstdAmt.#text');
  if (minorUnits(xmlAmount, 'pain001Xml InstdAmt') !== minorUnits(expected.amount, 'amount')) {
    throw new Error('pain001Xml InstdAmt does not match instruction');
  }
}

export function validateVectorZuluStandardBankH2HInstruction(
  options: VectorZuluStandardBankH2HOptions
): VectorZuluStandardBankH2HResult {
  const { parameters, correlationId } = options;
  validateUuid(correlationId, 'correlationId');

  for (const action of FORBIDDEN_ACTIONS) {
    if (Object.prototype.hasOwnProperty.call(parameters, action)) {
      throw new Error(`${action} is forbidden: this runbook validates instructions only`);
    }
  }

  const causationId = requiredString(parameters['causationId'], 'causationId');
  validateUuid(causationId, 'causationId');
  const tenantId = requiredString(parameters['tenantId'], 'tenantId');
  if (tenantId !== KORENET_TENANT_ID) throw new Error('tenantId is not the KoreNet Entra tenant');

  const transferId = requiredString(parameters['transferId'], 'transferId');
  if (!/^VZ-PROP-[A-Za-z0-9]+$/.test(transferId)) {
    throw new Error('transferId must use the VZ-PROP-<identifier> format');
  }
  const uetr = requiredString(parameters['uetr'], 'uetr');
  validateUuid(uetr, 'uetr');
  const messageId = requiredString(parameters['messageId'], 'messageId');
  const amount = requiredString(parameters['amount'], 'amount');
  minorUnits(amount, 'amount');
  const currency = requiredString(parameters['currency'], 'currency').toUpperCase();
  if (!/^[A-Z]{3}$/.test(currency)) throw new Error('currency must be an ISO 4217 alpha-3 code');

  const beneficiary = requiredObject(
    parameters['beneficiaryInstruction'],
    'beneficiaryInstruction'
  );
  const beneficiaryReference = requiredString(
    beneficiary['accountReference'],
    'beneficiaryInstruction.accountReference'
  );
  const beneficiaryBankIdentifier = requiredString(
    beneficiary['bankIdentifier'],
    'beneficiaryInstruction.bankIdentifier'
  );
  const orderingAccountId = requiredString(parameters['orderingAccountId'], 'orderingAccountId');

  const rail = requiredObject(parameters['railInstruction'], 'railInstruction');
  if (requiredString(rail['rail'], 'railInstruction.rail') !== STANDARD_BANK_H2H_RAIL) {
    throw new Error(`railInstruction.rail must be ${STANDARD_BANK_H2H_RAIL}`);
  }
  if (requiredString(rail['messageType'], 'railInstruction.messageType') !== PAIN_001_MESSAGE_TYPE) {
    throw new Error(`railInstruction.messageType must be ${PAIN_001_MESSAGE_TYPE}`);
  }
  if (
    requiredString(rail['adapterRunbookId'], 'railInstruction.adapterRunbookId') !==
    VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID
  ) {
    throw new Error(
      `railInstruction.adapterRunbookId must be ${VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID}`
    );
  }

  const pain001Xml = requiredString(parameters['pain001Xml'], 'pain001Xml');
  const pain001Sha256 = requiredString(parameters['pain001Sha256'], 'pain001Sha256').toLowerCase();
  if (!SHA256.test(pain001Sha256)) throw new Error('pain001Sha256 must be a SHA-256 digest');
  if (sha256(pain001Xml) !== pain001Sha256) {
    throw new Error('pain001Sha256 does not match pain001Xml');
  }
  validatePain001(pain001Xml, {
    transferId,
    uetr,
    messageId,
    amount,
    currency,
    orderingAccountId,
    beneficiaryReference,
    beneficiaryBankIdentifier,
  });

  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID) {
    throw new Error('executionIntentObject.runbookId mismatch');
  }
  if (intent['transferId'] !== transferId) {
    throw new Error('executionIntentObject.transferId mismatch');
  }
  if (intent['requestedAction'] !== 'VALIDATE_STANDARD_BANK_H2H_INSTRUCTION') {
    throw new Error(
      'executionIntentObject.requestedAction must be VALIDATE_STANDARD_BANK_H2H_INSTRUCTION'
    );
  }
  if (intent['verificationOnly'] !== true) {
    throw new Error('executionIntentObject.verificationOnly must be true');
  }

  return {
    status: 'COMPLETED',
    message:
      'Vector Zulu Standard Bank H2H instruction validated; authorized human bank submission remains required.',
    runbookId: VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID,
    correlationId,
    causationId,
    tenantId: KORENET_TENANT_ID,
    timestampUtc: new Date().toISOString(),
    eventType: 'VECTOR_ZULU_STANDARD_BANK_H2H_INSTRUCTION_VALIDATED',
    verificationOnly: true,
    executionStatus: 'VALIDATED_PENDING_AUTHORIZED_BANK_SUBMISSION',
    rail: STANDARD_BANK_H2H_RAIL,
    messageType: PAIN_001_MESSAGE_TYPE,
    transmitted: false,
    bankInstructionSent: false,
    paymentOrSettlementTriggered: false,
    movementExecuted: false,
    instructionSummary: {
      validationEvidenceSha256: sha256(
        JSON.stringify({
          tenantId,
          transferId,
          uetr,
          messageId,
          amount,
          currency,
          orderingAccountId,
          beneficiaryReference,
          beneficiaryBankIdentifier,
          pain001Sha256,
        })
      ),
      pain001Sha256,
    },
  };
}
