// Bounds on treasury roles held by automated (non-human) authorities.
//
// A role string in the trusted registry confers nothing by itself: the registry
// only checks membership. These are the restrictions that give an automated
// treasury role an actual shape, enforced here rather than described in a
// manifest, so the dangerous configuration cannot be expressed by editing prose.
//
// The bound attaches to the AUTHORITY, not the role name. A treasury role can be
// held by a person or by an agent; only the agent is restricted. Keying off the
// role alone would lock a human out of a title they legitimately hold.
//
// Two rules:
//   1. An automated treasury authority may never be the MAKER, and may never be
//      the SOLE approver. It can withhold or confirm; it cannot originate.
//   2. As CHECKER it is sufficient only below a configured ceiling. At or above
//      the ceiling — or when the amount cannot be determined — a human checker
//      is required.
//
// Non-treasury roles are not affected by any of this.

export const TREASURY_ROLES: ReadonlySet<string> = new Set([
  'commander-of-the-treasury',
  'governor-of-the-treasury',
]);

export type ApprovalPosition = 'maker' | 'checker' | 'sole';

export type TreasuryPolicyDecision =
  | { allowed: true }
  | { allowed: false; reason: string; detail: string };

// Matches the decimal-string convention the runbooks already use ("1000.00").
const AMOUNT_PATTERN = /^(0|[1-9]\d{0,17})\.(\d{2})$/;

export function isTreasuryRole(role: unknown): boolean {
  return typeof role === 'string' && TREASURY_ROLES.has(role.trim().toLowerCase());
}

/**
 * Exact minor units, or null when the amount is absent or not a well-formed
 * decimal string. Never rounds and never coerces a float.
 */
export function parseAmountMinorUnits(parameters: unknown): bigint | null {
  if (typeof parameters !== 'object' || parameters === null) return null;
  const raw = (parameters as Record<string, unknown>)['amount'];
  if (typeof raw !== 'string') return null;
  const match = AMOUNT_PATTERN.exec(raw.trim());
  if (!match) return null;
  return BigInt(match[1]) * 100n + BigInt(match[2]);
}

/**
 * Unset means zero, so an unconfigured ceiling makes an automated checker
 * insufficient for every amount rather than sufficient for all of them.
 */
export function resolveAutomatedCheckerCeiling(
  value = process.env['KORENET_TREASURY_AUTOMATED_CHECKER_CEILING_MINOR'],
): bigint {
  if (typeof value !== 'string' || !/^\d+$/.test(value.trim())) return 0n;
  return BigInt(value.trim());
}

export function evaluateTreasuryApprovalPolicy(input: {
  authorityRole: string;
  authorityIsAutomated: boolean;
  position: ApprovalPosition;
  parameters: unknown;
  ceilingMinorUnits: bigint;
}): TreasuryPolicyDecision {
  if (!isTreasuryRole(input.authorityRole)) return { allowed: true };
  // A person holding the title is bounded by the ordinary gate, not by this.
  if (!input.authorityIsAutomated) return { allowed: true };

  if (input.position === 'maker') {
    return {
      allowed: false,
      reason: 'TREASURY_AUTOMATED_ROLE_AS_MAKER',
      detail:
        `Role '${input.authorityRole}' is checker-only and may never originate an approval`,
    };
  }
  if (input.position === 'sole') {
    return {
      allowed: false,
      reason: 'TREASURY_AUTOMATED_ROLE_AS_SOLE_APPROVER',
      detail:
        `Role '${input.authorityRole}' may never be the only approver; a human authority is required`,
    };
  }

  const amount = parseAmountMinorUnits(input.parameters);
  if (amount === null) {
    return {
      allowed: false,
      reason: 'TREASURY_AMOUNT_UNDETERMINED',
      detail:
        `Role '${input.authorityRole}' cannot approve a request whose amount cannot be ` +
        'determined; a human checker is required',
    };
  }
  if (amount >= input.ceilingMinorUnits) {
    return {
      allowed: false,
      reason: 'TREASURY_CEILING_REQUIRES_HUMAN_CHECKER',
      detail:
        `Amount ${amount} minor units is at or above the automated ceiling ` +
        `${input.ceilingMinorUnits}; a human checker is required`,
    };
  }
  return { allowed: true };
}
