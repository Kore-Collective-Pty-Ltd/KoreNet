namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// §3/§36 evidence verification workflow. Transitions operator-submitted
/// evidence from Asserted to Verified or Rejected. The rules are structural,
/// not advisory:
///   - only operator-sourced Asserted records are verifiable — measured
///     evidence (probes) is verified by construction and already-final records
///     cannot be re-opened;
///   - the verifier must be independent of the submitter — verifying your own
///     claim is the failure mode the gate exists for;
///   - the verifier must carry a "verify" or "audit" permission.
/// A rejection records the reason; a verification records the verifier. The
/// record itself is the audit trail.
/// </summary>
public sealed class OmegaEvidenceVerifier
{
    public sealed record VerifyResult(OmegaEndStateEvidence? Evidence, string? Error)
    {
        public bool Ok => Evidence is not null && Error is null;
    }

    public async Task<VerifyResult> VerifyAsync(
        IEndStateEvidenceStore store,
        string catalogueId,
        string verifierIdentity,
        IReadOnlyList<string> verifierPermissions,
        bool approve,
        string? reason = null,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(verifierIdentity))
            return new(null, "verifier identity is required");
        if (!verifierPermissions.Any(p =>
                p.Equals("verify", StringComparison.OrdinalIgnoreCase)
                || p.Equals("audit", StringComparison.OrdinalIgnoreCase)))
            return new(null, "verifier lacks 'verify' or 'audit' permission");

        var all = await store.LoadAsync(cancellationToken);
        if (!all.TryGetValue(catalogueId, out var current))
            return new(null, $"no evidence recorded for '{catalogueId}'");
        if (current.Verification != OmegaEvidenceVerification.Asserted)
            return new(null, $"evidence for '{catalogueId}' is already {current.Verification} — final states cannot be re-opened");
        if (current.Source?.StartsWith("operator:", StringComparison.Ordinal) != true)
            return new(null, "only operator-submitted evidence requires verification — measured evidence is verified by construction");
        if (string.Equals(current.SubmittedBy, verifierIdentity, StringComparison.OrdinalIgnoreCase))
            return new(null, "verifier must be independent of the submitter");

        var updated = current with
        {
            Verification = approve ? OmegaEvidenceVerification.Verified : OmegaEvidenceVerification.Rejected,
            VerifiedBy = verifierIdentity,
            VerificationReason = reason,
        };
        await store.SaveAsync(updated, cancellationToken);
        return new(updated, null);
    }
}
