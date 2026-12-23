import { dedupeRunbookRegistrations } from './runbookRegistryDedupe';

describe('dedupeRunbookRegistrations', () => {
  test('collapses exact duplicate rows and reports the suppression', () => {
    const entry = { runbookId: 'RB-ONE', title: 'One', executable: true, implementationStatus: 'READY' };
    const result = dedupeRunbookRegistrations([entry, { ...entry }]);

    expect(result.runbooks).toEqual([entry]);
    expect(result.duplicateRunbookIds).toEqual(['RB-ONE']);
    expect(result.suppressedRegistrationCount).toBe(1);
    expect(result.suppressedDuplicates[0]).toMatchObject({ runbookId: 'RB-ONE', keptIndex: 0, suppressedIndexes: [1] });
  });

  test('keeps a bound READY registration over an earlier registration-only pending row', () => {
    const stale = {
      runbookId: 'RB-GO-LIVE',
      title: 'registration shadow',
      executable: true,
      executionPath: 'registration-only',
      implementationStatus: 'PENDING',
    };
    const bound = {
      runbookId: 'RB-GO-LIVE',
      title: 'bound registration',
      executable: true,
      executionPath: 'python-script',
      scriptPath: 'Scripts/rb_generic_spec_handler.py',
      implementationStatus: 'READY',
    };

    const result = dedupeRunbookRegistrations([stale, bound]);

    expect(result.runbooks).toEqual([bound]);
    expect(result.suppressedDuplicates[0]).toMatchObject({
      runbookId: 'RB-GO-LIVE',
      keptIndex: 1,
      suppressedIndexes: [0],
      keptImplementationStatus: 'READY',
      suppressedImplementationStatuses: ['PENDING'],
    });
  });

  test('enriches the winning row with missing executable binding metadata without overriding conflicts', () => {
    const sparseReady = {
      runbookId: 'RB-BOUND',
      title: 'registry shadow',
      executable: false,
      executionPath: 'python-script',
      implementationStatus: 'READY',
      risk: 'HIGH',
    };
    const boundDetails = {
      runbookId: 'RB-BOUND',
      title: 'script binding',
      executable: true,
      executionPath: 'python-script',
      scriptPath: 'Scripts/rb_bound.py',
      confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-BOUND',
      requiredParams: ['executionIntentObject'],
    };

    const result = dedupeRunbookRegistrations([sparseReady, boundDetails]);

    expect(result.runbooks).toHaveLength(1);
    expect(result.runbooks[0]).toMatchObject({
      executable: false,
      scriptPath: 'Scripts/rb_bound.py',
      confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-BOUND',
      requiredParams: ['executionIntentObject'],
    });
    expect(result.suppressedDuplicates[0]?.mergedFields).toEqual(
      expect.arrayContaining(['scriptPath', 'confirmationPhrase', 'requiredParams'])
    );
  });

  test('keeps first-seen order for equal quality and preserves pattern-only rows', () => {
    const first = { runbookId: 'RB-SAME', title: 'first', executable: true };
    const second = { runbookId: 'RB-SAME', title: 'second', executable: true };
    const pattern = { runbookIdPattern: 'RB-TEMPLATE-<id>', title: 'template' };

    const result = dedupeRunbookRegistrations([first, pattern, second]);

    expect(result.runbooks).toEqual([first, pattern]);
  });
});
