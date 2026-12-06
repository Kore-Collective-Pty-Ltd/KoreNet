using System.Text.Json;
using System.Text.Json.Serialization;
using KoreNet.Ksscp.Domain;

namespace KoreNet.Ksscp.Onboarding;

/// <summary>
/// Spec §21/§32 — the deployable artifact of a trusted pairing. Serialised to the
/// node's mount path and consumed by the pairing guard in bank-agent-node /
/// edge-gateway. Identity and scope only — never credentials.
/// </summary>
public sealed record PairingManifest
{
    [JsonPropertyName("manifestVersion")] public string ManifestVersion { get; init; } = "1.0.0";
    /// <summary>Legacy manifests may omit this; absence is treated as Active for compatibility.</summary>
    [JsonPropertyName("revocationState")] public string RevocationState { get; init; } = "Active";
    [JsonPropertyName("pairingId")] public required string PairingId { get; init; }
    [JsonPropertyName("bankNodeId")] public required string BankNodeId { get; init; }
    [JsonPropertyName("edgeNodeId")] public required string EdgeNodeId { get; init; }
    [JsonPropertyName("bankTenantId")] public required string BankTenantId { get; init; }
    [JsonPropertyName("koreTenantId")] public required string KoreTenantId { get; init; }
    [JsonPropertyName("trustAnchorId")] public required string TrustAnchorId { get; init; }
    [JsonPropertyName("mandateId")] public required string MandateId { get; init; }
    [JsonPropertyName("delegationId")] public required string DelegationId { get; init; }
    [JsonPropertyName("pairingCertificate")] public required string PairingCertificate { get; init; }
    [JsonPropertyName("allowedOperations")] public required IReadOnlySet<string> AllowedOperations { get; init; }
    [JsonPropertyName("allowedMessageTypes")] public required IReadOnlySet<string> AllowedMessageTypes { get; init; }
    [JsonPropertyName("allowedLedgerScopes")] public required IReadOnlySet<string> AllowedLedgerScopes { get; init; }
    [JsonPropertyName("allowedSettlementScopes")] public required IReadOnlySet<string> AllowedSettlementScopes { get; init; }
    [JsonPropertyName("allowedCommunicationScopes")] public required IReadOnlySet<string> AllowedCommunicationScopes { get; init; }
    [JsonPropertyName("jurisdiction")] public required string Jurisdiction { get; init; }
    [JsonPropertyName("issuedAt")] public required DateTimeOffset IssuedAt { get; init; }
    [JsonPropertyName("expiresAt")] public required DateTimeOffset ExpiresAt { get; init; }
}

public static class PairingManifestExporter
{
    private static readonly JsonSerializerOptions Json = Persistence.KsscpJson.Indented;

    public static PairingManifest FromPairing(NodePairingIdentity pairing) => new()
    {
        PairingId = pairing.PairingId,
        RevocationState = pairing.Revocation.ToString(),
        BankNodeId = pairing.BankNodeId,
        EdgeNodeId = pairing.EdgeNodeId,
        BankTenantId = pairing.BankTenantId,
        KoreTenantId = pairing.KoreTenantId,
        TrustAnchorId = pairing.TrustAnchorId,
        MandateId = pairing.MandateId,
        DelegationId = pairing.DelegationId,
        PairingCertificate = pairing.PairingCertificate,
        AllowedOperations = pairing.AllowedOperations,
        AllowedMessageTypes = pairing.AllowedMessageTypes,
        AllowedLedgerScopes = pairing.AllowedLedgerScopes,
        AllowedSettlementScopes = pairing.AllowedSettlementScopes,
        AllowedCommunicationScopes = pairing.AllowedCommunicationScopes,
        Jurisdiction = pairing.Jurisdiction,
        IssuedAt = pairing.CreatedAt,
        ExpiresAt = pairing.ExpiresAt
    };

    public static string Serialize(NodePairingIdentity pairing) =>
        JsonSerializer.Serialize(FromPairing(pairing), Json);

    public static PairingManifest Deserialize(string json) =>
        JsonSerializer.Deserialize<PairingManifest>(json, Json)
        ?? throw new FormatException("pairing manifest is empty or invalid");
}
