using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Common.Fabric.Services;

public enum EvidenceDisclosureClass { Public, Partner, Regulator, Internal }

public sealed record TransparencyEvidenceItem
{
    public required string EvidenceId { get; init; }
    public required string EvidenceType { get; init; }
    public required string Status { get; init; }
    public required DateTime GeneratedAtUtc { get; init; }
    public required string EvidenceSha256 { get; init; }
    public required EvidenceDisclosureClass DisclosureClass { get; init; }
    public required IReadOnlyDictionary<string, string> Attributes { get; init; }
}

public sealed record TransparencyEvidenceView(
    string EvidenceId, string EvidenceType, string Status, DateTime GeneratedAtUtc,
    string EvidenceSha256, IReadOnlyDictionary<string, string> Attributes);

public sealed record TrustTransparencyCatalogue
{
    public required string EventType { get; init; }
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required string ViewerRole { get; init; }
    public required IReadOnlyList<TransparencyEvidenceView> Items { get; init; }
    public required string CatalogueSha256 { get; init; }
}

public sealed class TrustTransparencyService
{
    private static readonly HashSet<string> SensitiveKeys = new(StringComparer.OrdinalIgnoreCase)
    { "secret", "token", "password", "privateKey", "accountNumber", "pan" };

    public TrustTransparencyCatalogue BuildCatalogue(
        string correlationId, string causationId, string viewerRole,
        IReadOnlyList<TransparencyEvidenceItem> items)
    {
        if (string.IsNullOrWhiteSpace(correlationId) || string.IsNullOrWhiteSpace(causationId) ||
            string.IsNullOrWhiteSpace(viewerRole)) throw new ArgumentException("Correlation, causation and viewer role are required");
        if (items.Select(item => item.EvidenceId).Distinct(StringComparer.Ordinal).Count() != items.Count ||
            items.Any(item => string.IsNullOrWhiteSpace(item.EvidenceId) || string.IsNullOrWhiteSpace(item.EvidenceType) ||
                item.GeneratedAtUtc.Kind != DateTimeKind.Utc || !IsHash(item.EvidenceSha256)))
            throw new ArgumentException("Transparency evidence identity, timestamp or hash is invalid");
        var visible = items.Where(item => Allowed(viewerRole, item.DisclosureClass))
            .OrderBy(item => item.EvidenceId, StringComparer.Ordinal)
            .Select(item => new TransparencyEvidenceView(
                item.EvidenceId, item.EvidenceType, item.Status, item.GeneratedAtUtc, item.EvidenceSha256,
                new SortedDictionary<string, string>(item.Attributes.ToDictionary(
                    pair => pair.Key,
                    pair => SensitiveKeys.Contains(pair.Key) ? "[REDACTED]" : pair.Value,
                    StringComparer.Ordinal), StringComparer.Ordinal)))
            .ToArray();
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
        { correlationId, causationId, viewerRole, Items = visible })))).ToLowerInvariant();
        return new TrustTransparencyCatalogue
        {
            EventType = "trust.transparency.catalogue.generated", CorrelationId = correlationId,
            CausationId = causationId, ViewerRole = viewerRole, Items = visible, CatalogueSha256 = hash
        };
    }

    private static bool Allowed(string role, EvidenceDisclosureClass classification) => role switch
    {
        "public" => classification == EvidenceDisclosureClass.Public,
        "partner" => classification is EvidenceDisclosureClass.Public or EvidenceDisclosureClass.Partner,
        "regulator" => classification is not EvidenceDisclosureClass.Internal,
        "internal-audit" => true,
        _ => false
    };
    private static bool IsHash(string value) => System.Text.RegularExpressions.Regex.IsMatch(value, "^[a-f0-9]{64}$");
}