import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  validateVectorZuluStandardBankH2HInstruction,
  VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID,
} from './vectorZuluStandardBankH2HRunbook';

const correlationId = 'f2b5656e-aa10-4cd5-9f62-d33fcc2c611b';
const pain001Xml = `
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.09">
  <CstmrCdtTrfInitn>
    <GrpHdr><MsgId>VZ-STB-MSG-001</MsgId></GrpHdr>
    <PmtInf>
      <DbtrAcct><Id><Othr><Id>ordering-account-sensitive</Id></Othr></Id></DbtrAcct>
      <CdtTrfTxInf>
        <PmtId>
          <EndToEndId>VZ-PROP-a77a1edcbe7d435eb1907aa0</EndToEndId>
          <UETR>d13a4cb3-518d-4eeb-84d6-b117c198159d</UETR>
        </PmtId>
        <Amt><InstdAmt Ccy="ZAR">1.00</InstdAmt></Amt>
        <CdtrAgt><FinInstnId><BICFI>SBZAZAJJ</BICFI></FinInstnId></CdtrAgt>
        <CdtrAcct><Id><Othr><Id>beneficiary-account-sensitive</Id></Othr></Id></CdtrAcct>
      </CdtTrfTxInf>
    </PmtInf>
  </CstmrCdtTrfInitn>
</Document>`.trim();
const parameters = {
  causationId: 'f804816f-34cf-4550-9f7e-78736c91f6a6',
  tenantId: 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
  transferId: 'VZ-PROP-a77a1edcbe7d435eb1907aa0',
  uetr: 'd13a4cb3-518d-4eeb-84d6-b117c198159d',
  messageId: 'VZ-STB-MSG-001',
  amount: '1.00',
  currency: 'ZAR',
  orderingAccountId: 'ordering-account-sensitive',
  beneficiaryInstruction: {
    accountReference: 'beneficiary-account-sensitive',
    bankIdentifier: 'SBZAZAJJ',
  },
  railInstruction: {
    rail: 'STANDARD_BANK_H2H',
    messageType: 'pain.001.001.09',
    adapterRunbookId: VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID,
  },
  pain001Xml,
  pain001Sha256: createHash('sha256').update(pain001Xml).digest('hex'),
  executionIntentObject: {
    runbookId: VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID,
    transferId: 'VZ-PROP-a77a1edcbe7d435eb1907aa0',
    requestedAction: 'VALIDATE_STANDARD_BANK_H2H_INSTRUCTION',
    verificationOnly: true,
  },
};

describe(VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID, () => {
  it('is registered as a non-transmitting in-process validator', () => {
    const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
    const spec = readFileSync(
      join(__dirname, '..', '..', '..', 'config', 'runbooks', 'rb-vector-zulu-standard-bank-h2h-001.yaml'),
      'utf8'
    );

    expect(source).toContain('runbookId: VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID');
    expect(source).toContain("executionPath: 'in-process-shadow-validator'");
    expect(source).toContain('result = validateVectorZuluStandardBankH2HInstruction({');
    expect(spec).toContain('status: ACTIVE_SHADOW_VALIDATION');
    expect(spec).toContain('instructionTransmitted: false');
    expect(spec).toContain('paymentOrSettlementTriggered: false');
  });

  it('validates and redacts a Standard Bank H2H instruction without transmitting', () => {
    const result = validateVectorZuluStandardBankH2HInstruction({ parameters, correlationId });

    expect(result.executionStatus).toBe('VALIDATED_PENDING_AUTHORIZED_BANK_SUBMISSION');
    expect(result.rail).toBe('STANDARD_BANK_H2H');
    expect(result.messageType).toBe('pain.001.001.09');
    expect(result.transmitted).toBe(false);
    expect(result.bankInstructionSent).toBe(false);
    expect(result.paymentOrSettlementTriggered).toBe(false);
    expect(result.movementExecuted).toBe(false);
    expect(result.instructionSummary.validationEvidenceSha256).toMatch(/^[a-f0-9]{64}$/);
    expect(JSON.stringify(result)).not.toContain('beneficiary-account-sensitive');
    expect(JSON.stringify(result)).not.toContain('ordering-account-sensitive');
    expect(JSON.stringify(result)).not.toContain(parameters.transferId);
    expect(JSON.stringify(result)).not.toContain(parameters.uetr);
    expect(JSON.stringify(result)).not.toContain(parameters.messageId);
    expect(JSON.stringify(result)).not.toContain(`"${parameters.amount}"`);
    expect(JSON.stringify(result)).not.toContain(parameters.beneficiaryInstruction.bankIdentifier);

    const repeated = validateVectorZuluStandardBankH2HInstruction({ parameters, correlationId });
    expect(repeated.instructionSummary.validationEvidenceSha256).toBe(
      result.instructionSummary.validationEvidenceSha256
    );
  });

  it('rejects any other rail adapter identity', () => {
    expect(() => validateVectorZuluStandardBankH2HInstruction({
      correlationId,
      parameters: {
        ...parameters,
        railInstruction: {
          ...parameters.railInstruction,
          adapterRunbookId: 'RB-OTHER-RAIL-001',
        },
      },
    })).toThrow(/adapterRunbookId must be/);
  });

  it('rejects a modified pain.001 payload', () => {
    expect(() => validateVectorZuluStandardBankH2HInstruction({
      correlationId,
      parameters: { ...parameters, pain001Xml: pain001Xml.replace('>1.00<', '>2.00<') },
    })).toThrow('pain001Sha256 does not match pain001Xml');
  });

  it('rejects a well-formed pain.001 whose fields do not match the instruction', () => {
    const mismatchedXml = pain001Xml.replace('>1.00<', '>2.00<');
    expect(() => validateVectorZuluStandardBankH2HInstruction({
      correlationId,
      parameters: {
        ...parameters,
        pain001Xml: mismatchedXml,
        pain001Sha256: createHash('sha256').update(mismatchedXml).digest('hex'),
      },
    })).toThrow('pain001Xml InstdAmt does not match instruction');
  });

  it('rejects malformed or non-pain.001 XML', () => {
    const malformedXml = '<Document><CstmrCdtTrfInitn></Document>';
    expect(() => validateVectorZuluStandardBankH2HInstruction({
      correlationId,
      parameters: {
        ...parameters,
        pain001Xml: malformedXml,
        pain001Sha256: createHash('sha256').update(malformedXml).digest('hex'),
      },
    })).toThrow('pain001Xml is not well-formed XML');
  });

  it('rejects DTD/entity declarations', () => {
    const entityXml = `<!DOCTYPE Document [<!ENTITY account "sensitive">]>${pain001Xml}`;
    expect(() => validateVectorZuluStandardBankH2HInstruction({
      correlationId,
      parameters: {
        ...parameters,
        pain001Xml: entityXml,
        pain001Sha256: createHash('sha256').update(entityXml).digest('hex'),
      },
    })).toThrow('pain001Xml DTD and entity declarations are forbidden');
  });

  it.each(['executePayment', 'executeSettlement', 'moveFunds', 'submitPayment', 'transmit'])(
    'rejects forbidden action key %s',
    (action) => {
      expect(() => validateVectorZuluStandardBankH2HInstruction({
        correlationId,
        parameters: { ...parameters, [action]: true },
      })).toThrow(`${action} is forbidden`);
    }
  );

  it('requires an explicitly verification-only intent', () => {
    expect(() => validateVectorZuluStandardBankH2HInstruction({
      correlationId,
      parameters: {
        ...parameters,
        executionIntentObject: {
          ...parameters.executionIntentObject,
          verificationOnly: false,
        },
      },
    })).toThrow('executionIntentObject.verificationOnly must be true');
  });
});
