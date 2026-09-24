// An automated treasury role is bounded by code, not by manifest prose. These
// pin the two restrictions so a later edit cannot quietly widen them.

import {
  evaluateTreasuryApprovalPolicy,
  isTreasuryRole,
  parseAmountMinorUnits,
  resolveAutomatedCheckerCeiling,
} from './treasuryAuthorityPolicy';

const CEILING = 100_000n; // 1000.00

function decide(
  authorityRole: string,
  position: 'maker' | 'checker' | 'sole',
  parameters: unknown = { amount: '10.00', currency: 'ZAR' },
  ceilingMinorUnits = CEILING,
  authorityIsAutomated = true,
) {
  return evaluateTreasuryApprovalPolicy({
    authorityRole,
    authorityIsAutomated,
    position,
    parameters,
    ceilingMinorUnits,
  });
}

describe('treasury role identification', () => {
  it.each(['commander-of-the-treasury', 'governor-of-the-treasury'])('recognises %s', (role) => {
    expect(isTreasuryRole(role)).toBe(true);
    expect(isTreasuryRole(role.toUpperCase())).toBe(true);
  });

  it.each(['treasurer', 'board-member', '', 'commander', undefined, null, 7])(
    'does not treat %s as a treasury role',
    (role) => {
      expect(isTreasuryRole(role)).toBe(false);
    },
  );
});

describe('the bound attaches to the authority, not the role name', () => {
  // A person holding the title must not be locked out of it.
  it.each(['maker', 'checker', 'sole'] as const)(
    'a human holding the treasury title is unrestricted as %s',
    (position) => {
      expect(decide('commander-of-the-treasury', position, {}, CEILING, false)).toEqual({
        allowed: true,
      });
    },
  );

  it('a human is unrestricted even above the ceiling', () => {
    expect(
      decide('commander-of-the-treasury', 'checker', { amount: '9999999.00' }, CEILING, false),
    ).toEqual({ allowed: true });
  });

  it('an agent holding the same title is still bounded', () => {
    expect(decide('commander-of-the-treasury', 'maker', {}, CEILING, true)).toMatchObject({
      allowed: false,
      reason: 'TREASURY_AUTOMATED_ROLE_AS_MAKER',
    });
  });
});

describe('restriction 1: checker-only, never maker', () => {
  it('rejects an automated treasury role as maker', () => {
    const result = decide('commander-of-the-treasury', 'maker');
    expect(result).toMatchObject({ allowed: false, reason: 'TREASURY_AUTOMATED_ROLE_AS_MAKER' });
  });

  it('rejects an automated treasury role as the sole approver', () => {
    const result = decide('commander-of-the-treasury', 'sole');
    expect(result).toMatchObject({
      allowed: false,
      reason: 'TREASURY_AUTOMATED_ROLE_AS_SOLE_APPROVER',
    });
  });

  it('permits it as checker below the ceiling', () => {
    expect(decide('commander-of-the-treasury', 'checker')).toEqual({ allowed: true });
  });

  it('leaves non-treasury roles untouched in every position', () => {
    for (const position of ['maker', 'checker', 'sole'] as const) {
      expect(decide('treasurer', position, {})).toEqual({ allowed: true });
    }
  });
});

describe('restriction 2: ceiling requires a human checker', () => {
  it('rejects at the ceiling, not merely above it', () => {
    const result = decide('commander-of-the-treasury', 'checker', { amount: '1000.00' });
    expect(result).toMatchObject({
      allowed: false,
      reason: 'TREASURY_CEILING_REQUIRES_HUMAN_CHECKER',
    });
  });

  it('permits one minor unit below the ceiling', () => {
    expect(decide('commander-of-the-treasury', 'checker', { amount: '999.99' })).toEqual({
      allowed: true,
    });
  });

  it.each([{}, { amount: 1000 }, { amount: '1000' }, { amount: '1e3.00' }, { amount: '-5.00' }, null])(
    'refuses when the amount cannot be determined from %s',
    (parameters) => {
      const result = decide('commander-of-the-treasury', 'checker', parameters);
      expect(result).toMatchObject({ allowed: false, reason: 'TREASURY_AMOUNT_UNDETERMINED' });
    },
  );
});

describe('amount parsing is exact', () => {
  it.each([
    ['0.00', 0n],
    ['0.01', 1n],
    ['1000.00', 100_000n],
    ['99999999999999999.99', 9_999_999_999_999_999_999n],
  ])('parses %s without float error', (amount, expected) => {
    expect(parseAmountMinorUnits({ amount })).toBe(expected);
  });
  it.each(['1.005', '1.0', '01.00', ' ', 'abc', '1,000.00'])('rejects %s', (amount) => {
    expect(parseAmountMinorUnits({ amount })).toBeNull();
  });
});

describe('ceiling resolution fails closed', () => {
  it.each([undefined, '', 'abc', '-1', '1.5'])(
    'treats %s as a zero ceiling so nothing is auto-approved',
    (value) => {
      expect(resolveAutomatedCheckerCeiling(value)).toBe(0n);
    },
  );

  it('reads a configured ceiling', () => {
    expect(resolveAutomatedCheckerCeiling('250000')).toBe(250_000n);
  });

  it('an unconfigured ceiling blocks even a zero-value request', () => {
    const result = decide('commander-of-the-treasury', 'checker', { amount: '0.00' }, 0n);
    expect(result).toMatchObject({
      allowed: false,
      reason: 'TREASURY_CEILING_REQUIRES_HUMAN_CHECKER',
    });
  });
});
