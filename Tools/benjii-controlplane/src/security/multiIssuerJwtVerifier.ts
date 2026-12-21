/**
 * MultiIssuerJwtVerifier — JwtVerifierPort composite that accepts tokens from
 * more than one issuer (e.g. Entra RS256 for interactive users AND the legacy
 * KoreNet HS256 scheme for service-to-service callers).
 *
 * Verifiers are tried in order; the first success wins. A token is only
 * rejected when EVERY delegate rejects it — fail-closed is preserved because
 * each delegate is itself fail-closed. The returned scopes union is taken
 * from the winning verifier only, so a token can never borrow scopes across
 * issuers.
 */

import type { JwtVerifierPort } from "../core/ports";

export class MultiIssuerJwtVerifier implements JwtVerifierPort {
  constructor(private readonly verifiers: readonly JwtVerifierPort[]) {
    if (verifiers.length === 0) {
      throw new Error("MultiIssuerJwtVerifier requires at least one verifier");
    }
  }

  async verify(
    token: string,
  ): Promise<{ subject: string; scopes: readonly string[] }> {
    let lastError: unknown;
    for (const v of this.verifiers) {
      try {
        return await v.verify(token);
      } catch (e) {
        lastError = e;
      }
    }
    throw lastError instanceof Error
      ? lastError
      : new Error("all JWT verifiers rejected token");
  }
}
