import {
  RUNBOOK_RECEIPT_BOUNDARY,
  createRunbookAuditReceipt,
  downloadRunbookAuditReceipt,
  serializeRunbookAuditReceipt
} from './runbookAuditReceipt';

describe('runbook audit receipt', () => {
  const correlationId = 'd949f6e9-a2b8-4af8-b621-97d9bd0e59a6';
  const generatedAt = '2026-07-23T09:15:30.000Z';

  it('creates a review-only receipt with the supplied evidence references', () => {
    const receipt = createRunbookAuditReceipt(
      {
        runbookReference: ' RB-HUMAN-COMPLETE-001 ',
        evidenceReference: ' evidence/receipt-001.json ',
        generatedBy: ' operator@korenet.cloud '
      },
      { correlationId, generatedAt }
    );

    expect(receipt.receiptId).toBe('KORE-AUDIT-20260723091530-D949F6E9');
    expect(receipt.correlationId).toBe(correlationId);
    expect(receipt.source).toEqual({
      runbookReference: 'RB-HUMAN-COMPLETE-001',
      evidenceReference: 'evidence/receipt-001.json'
    });
    expect(receipt.status).toBe('READY_FOR_REVIEW');
    expect(receipt.attestations.existingApprovedWorkflowRemainsSeparate).toBe(true);
  });

  it('keeps every financial and credential capability disabled', () => {
    const receipt = createRunbookAuditReceipt(
      { runbookReference: 'RB-1', evidenceReference: 'EVIDENCE-1', generatedBy: 'operator' },
      { correlationId, generatedAt }
    );

    expect(Object.values(receipt.prohibitedCapabilities)).toEqual([
      false,
      false,
      false,
      false,
      false,
      false
    ]);
    expect(receipt.boundaryStatement).toBe(RUNBOOK_RECEIPT_BOUNDARY);
  });

  it('serializes download content as formatted JSON with a final newline', () => {
    const receipt = createRunbookAuditReceipt(
      { runbookReference: 'RB-1', evidenceReference: 'EVIDENCE-1', generatedBy: 'operator' },
      { correlationId, generatedAt }
    );
    const serialized = serializeRunbookAuditReceipt(receipt);

    expect(serialized.endsWith('\n')).toBe(true);
    expect(JSON.parse(serialized)).toEqual(receipt);
  });

  it('downloads the receipt JSON with its receipt ID as the filename', () => {
    jest.useFakeTimers();
    const receipt = createRunbookAuditReceipt(
      { runbookReference: 'RB-1', evidenceReference: 'EVIDENCE-1', generatedBy: 'operator' },
      { correlationId, generatedAt }
    );
    const createObjectURL = jest.fn(() => 'blob:audit-receipt');
    const revokeObjectURL = jest.fn();
    Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: createObjectURL });
    Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: revokeObjectURL });
    const click = jest.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    const append = jest.spyOn(document.body, 'appendChild');

    downloadRunbookAuditReceipt(receipt);

    const anchor = append.mock.calls[0][0] as HTMLAnchorElement;
    expect(createObjectURL).toHaveBeenCalledWith(expect.any(Blob));
    expect(anchor.href).toBe('blob:audit-receipt');
    expect(anchor.download).toBe(`${receipt.receiptId}.json`);
    expect(click).toHaveBeenCalledTimes(1);
    expect(document.body.contains(anchor)).toBe(false);
    jest.runAllTimers();
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:audit-receipt');

    append.mockRestore();
    click.mockRestore();
    jest.useRealTimers();
  });
});