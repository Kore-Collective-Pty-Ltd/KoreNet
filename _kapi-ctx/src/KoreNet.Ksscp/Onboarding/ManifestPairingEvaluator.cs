using KoreNet.Ksscp.Domain;

namespace KoreNet.Ksscp.Onboarding;

/// <summary>The outcome of evaluating a request claim against a pairing manifest.</summary>
public sealed record PairingEvaluation
{
    public required bool Allowed { get; init; }
    public required bool Trusted { get; init; }
    public string Reason { get; init; } = "";
}

/// <summary>
/// Evaluates request claims against a <see cref="PairingManifest"/> — the same
/// fail-closed semantics as the Python <c>pairing.py</c> guard in bank-agent-node
/// and edge-gateway, shared by .NET hosts and the KSSCP sidecar (spec §19–21,
/// §27–30).
/// </summary>
public static class ManifestPairingEvaluator
{
    private static readonly HashSet<string> TreasuryClasses =
        new(StringComparer.OrdinalIgnoreCase)
        { "PAYMENT", "SETTLEMENT", "TREASURY", "LEDGER", "RECONCILIATION" };

    private static readonly HashSet<string> OpsClasses =
        new(StringComparer.OrdinalIgnoreCase)
        { "OPS", "TECHNICAL", "SECURITY", "GOVERNANCE", "MANDATE", "COMPLIANCE", "INVESTIGATION" };

    public static string State(PairingManifest? manifest, bool manifestInvalid, DateTimeOffset now)
        => manifest is null ? (manifestInvalid ? "invalid" : "unconfigured")
           : string.Equals(manifest.RevocationState, "Revoked", StringComparison.OrdinalIgnoreCase) ? "revoked"
           : string.Equals(manifest.RevocationState, "Expired", StringComparison.OrdinalIgnoreCase) || manifest.ExpiresAt <= now ? "expired"
           : "active";

    public static bool IsActive(PairingManifest? manifest, DateTimeOffset now)
        => State(manifest, manifestInvalid: false, now) == "active";

    /// <summary>
    /// Evaluate a claim. <paramref name="manifestInvalid"/> is true when a manifest
    /// was configured but could not be parsed — every trusted claim then denies.
    /// </summary>
    public static PairingEvaluation Check(
        PairingManifest? manifest,
        bool manifestInvalid,
        string nodeId,
        string? claimedPairingId = null,
        string? operation = null,
        string? messageClass = null,
        DateTimeOffset? now = null)
    {
        var at = now ?? DateTimeOffset.UtcNow;
        var state = State(manifest, manifestInvalid, at);
        var treasuryClass = messageClass is { } mc && TreasuryClasses.Contains(mc);

        if (state != "active")
        {
            if (treasuryClass)
                return Deny("DENIED — NO_ACTIVE_PAIRING for treasury-class traffic");
            return new PairingEvaluation { Allowed = true, Trusted = false, Reason = state };
        }
        var m = manifest!;

        if (nodeId != m.BankNodeId && nodeId != m.EdgeNodeId)
            return Deny($"DENIED — node {nodeId} is not a party to pairing {m.PairingId}");
        if (claimedPairingId is not null && claimedPairingId != m.PairingId)
            return Deny("DENIED — claimed pairing does not match this node's pairing");
        if (operation is not null && !m.AllowedOperations.Contains(operation))
            return Deny($"DENIED — operation {operation} is not in the pairing's allowed set");
        if (messageClass is { } cls)
        {
            if (TreasuryClasses.Contains(cls) && !m.AllowedCommunicationScopes.Contains("treasury"))
                return Deny("DENIED — pairing lacks treasury communication scope");
            if (OpsClasses.Contains(cls) && !m.AllowedCommunicationScopes.Contains("ops"))
                return Deny("DENIED — pairing lacks ops communication scope");
        }
        return new PairingEvaluation { Allowed = true, Trusted = true };

        static PairingEvaluation Deny(string reason) => new() { Allowed = false, Trusted = false, Reason = reason };
    }
}
