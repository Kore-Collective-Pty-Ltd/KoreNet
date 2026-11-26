using KoreNet.Ksscp;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;
using KoreNet.Ksscp.Persistence;
using KoreNet.Qgm;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Qgm.Tests;

/// <summary>Shared fixture: KSSCP core + QGM fabric over an in-memory event sink.</summary>
public sealed class QgmFixture
{
    public IServiceProvider Provider { get; }
    public InMemoryKsscpEventSink Events { get; } = new();

    public QgmFixture()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddSingleton<IKsscpEventSink>(Events);
        // Explicit test-only store: production hosts still require SQL writer configuration.
        services.AddKoreNetKsscp(new InMemoryKsscpRegistryFactory());
        services.AddKoreNetQgm();
        Provider = services.BuildServiceProvider();
    }

    public T Get<T>() where T : notnull => Provider.GetRequiredService<T>();
    public KsscpRegistries Registries => Get<KsscpRegistries>();

    public static string Correlation() => Guid.NewGuid().ToString("N");

    public static string Kid(string tag) => $"KID-{tag}-{Guid.NewGuid():N}"[..32].ToUpperInvariant();

    public static Mandate ObserverMandate(string id, string grantedTo, params string[] scopes) => new()
    {
        MandateId = id,
        GrantedBy = "BANK-ZA-01",
        GrantorKind = ParticipantKind.Bank,
        GrantedTo = grantedTo,
        Scopes = scopes.ToHashSet(),
        Jurisdiction = "ZA",
        IssuedAt = DateTimeOffset.UtcNow,
        ExpiresAt = DateTimeOffset.UtcNow.AddDays(90),
        Signature = "sig",
        CertificateThumbprint = "thumb",
        Version = "1"
    };

    public static Domain.KoreIdFacet Facet(string koreId, Domain.KoreIdFacetType type, string value,
        Domain.FacetVisibility visibility = Domain.FacetVisibility.MandatedObservers,
        string issuer = "BANK-ZA-01") => new()
    {
        FacetId = $"F-{Guid.NewGuid():N}"[..16].ToUpperInvariant(),
        KoreId = koreId,
        FacetType = type,
        FacetValue = value,
        Issuer = issuer,
        Jurisdiction = "ZA",
        ValidFrom = DateTimeOffset.UtcNow.AddMinutes(-1),
        Visibility = visibility
    };

    public static Domain.EntanglementRecord Entanglement(string a, string b,
        Domain.EntanglementRelationshipType type, string purpose, string? mandateId = null,
        params Domain.KoreIdFacetType[] allowedFacets) => new()
    {
        EntanglementKoreId = "",
        ParentKoreIdA = a,
        ParentKoreIdB = b,
        RelationshipType = type,
        Purpose = purpose,
        MandateId = mandateId,
        Jurisdiction = "ZA",
        AllowedFacets = allowedFacets.ToHashSet(),
        CreatedAt = DateTimeOffset.UtcNow
    };

    public static Domain.ObservationRecord Observation(string observer, string subject,
        string type, string outcome) => new()
    {
        ObservationKoreId = $"OBS-{Guid.NewGuid():N}"[..20].ToUpperInvariant(),
        ObserverKoreId = observer,
        SubjectKoreId = subject,
        ObservationType = type,
        ObservedAt = DateTimeOffset.UtcNow,
        Outcome = outcome,
        EvidenceHash = Convert.ToHexString(
            System.Security.Cryptography.SHA256.HashData(
                System.Text.Encoding.UTF8.GetBytes($"{subject}|{outcome}")))
    };

    public static Domain.BankTruthAssertion Assertion(string koreId, Domain.BankTruthView view,
        string state) => new()
    {
        AssertionId = $"BTA-{Guid.NewGuid():N}"[..20].ToUpperInvariant(),
        KoreId = koreId,
        View = view,
        State = state,
        EvidenceHash = "hash-" + Guid.NewGuid().ToString("N")[..8],
        SourceSystem = "test",
        ObservedAt = DateTimeOffset.UtcNow,
        BankNodeSignature = "sig"
    };
}
