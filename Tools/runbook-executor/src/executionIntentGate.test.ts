import { hasExecutionFlag, hasExecutionIntentObject } from './executionIntent';

describe('execution intent gate helpers', () => {
  it('requires an intent object for execute:true', () => {
    const parameters = { execute: true };

    expect(hasExecutionFlag(parameters)).toBe(true);
    expect(hasExecutionIntentObject(parameters)).toBe(false);
  });

  it('recognizes an execution intent object alongside execute:true', () => {
    expect(hasExecutionIntentObject({
      execute: true,
      executionIntentObject: { runbookId: 'X' },
    })).toBe(true);
  });

  it.each([
    { executionFlag: true },
    { execution_flag: true },
  ])('continues to recognize legacy execution flags: %o', (parameters) => {
    expect(hasExecutionFlag(parameters)).toBe(true);
  });

  it.each([
    { execute: false },
    { dryRun: true },
    {},
  ])('does not recognize non-execution parameters: %o', (parameters) => {
    expect(hasExecutionFlag(parameters)).toBe(false);
  });

  it.each([
    [],
    null,
    'not an object',
  ])('does not recognize non-object execution intent values: %o', (executionIntentObject) => {
    expect(hasExecutionIntentObject({ executionIntentObject })).toBe(false);
  });
});
