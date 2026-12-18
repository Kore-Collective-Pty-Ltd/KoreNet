/**
 * Domain errors + a `Result` type for fail-closed control flow.
 *
 * The control plane never throws opaque errors across boundaries: application
 * services return `Result<T>` so that every failure is explicit, carries a
 * correlationId + category, and can be routed to the correct error topic.
 */

import type { ErrorCategory, Severity } from "./events";

export class ControlPlaneError extends Error {
  constructor(
    message: string,
    readonly code: string,
    readonly category: ErrorCategory,
    readonly severity: Severity,
    readonly correlationId: string,
    readonly retryable: boolean = false,
    readonly context?: Record<string, unknown>,
  ) {
    super(message);
    this.name = "ControlPlaneError";
  }
}

/** Raised when a mandatory governance precondition fails (fail-closed). */
export class GovernanceViolation extends ControlPlaneError {
  constructor(
    message: string,
    correlationId: string,
    context?: Record<string, unknown>,
  ) {
    super(
      message,
      "GOVERNANCE_VIOLATION",
      "compliance",
      "CRITICAL",
      correlationId,
      false,
      context,
    );
    this.name = "GovernanceViolation";
  }
}

export type Result<T> =
  | { readonly ok: true; readonly value: T }
  | { readonly ok: false; readonly error: ControlPlaneError };

export const ok = <T>(value: T): Result<T> => ({ ok: true, value });
export const err = <T>(error: ControlPlaneError): Result<T> => ({
  ok: false,
  error,
});
