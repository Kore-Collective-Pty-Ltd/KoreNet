using KoreNet.Ksscp;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Ksscp.Tests;

/// <summary>Shared fixture: a fully-wired KSSCP with an in-memory event sink.</summary>
public sealed class KsscpFixture
{
    public IServiceProvider Provider { get; }
    public InMemoryKsscpEventSink Events { get; } = new();

    public KsscpFixture()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddSingleton<IKsscpEventSink>(Events);
        services.AddKoreNetKsscp(new KoreNet.Ksscp.Persistence.InMemoryKsscpRegistryFactory());
        Provider = services.BuildServiceProvider();
    }

    public T Get<T>() where T : notnull => Provider.GetRequiredService<T>();

    public static string Correlation() => Guid.NewGuid().ToString("N");

    /// <summary>A country boundary that delegates nothing by default.</summary>
    public static CountrySovereigntyBoundary ZaCountry(params string[] delegated) => new()
    {
        CountryId = "ZA",
        Jurisdiction = "ZA",
        CompetentAuthorities = ["SARB", "National Treasury", "FSCA"],
        CentralBank = "SARB",
        Treasury = "National Treasury",
        Regulators = ["FSCA", "PAS A"],
        ReservedPowers = new HashSet<string> { "monetary-policy", "currency-issuance" },
        DelegatedPowers = delegated.ToHashSet(),
        NonDelegatedPowers = new HashSet<string> { "constitutional-amendment" },
        PermittedInfrastructureFunctions = new HashSet<string> { "messaging", "evidence", "reconciliation" }
    };

    public static KingdomAuthorityBoundary RoyalKingdom(params string[] delegatedFunctions) => new()
    {
        KingdomId = "ROYAL-SIKHOMO",
        TraditionalAuthority = "Royal Sikhomo Council",
        RecognisedJurisdiction = "ZA-KZN",
        CulturalAuthority = new HashSet<string> { "succession", "ceremony" },
        EconomicAuthority = new HashSet<string> { "community-land" },
        DelegatedFunctions = delegatedFunctions.ToHashSet(),
        ProtectedFunctions = new HashSet<string> { "succession", "ceremony" }
    };

    public static Mandate BankMandate(string id, string grantedBy, params string[] scopes) => new()
    {
        MandateId = id,
        GrantedBy = grantedBy,
        GrantorKind = ParticipantKind.Bank,
        GrantedTo = "KORENATION",
        Scopes = scopes.ToHashSet(),
        Jurisdiction = "ZA",
        IssuedAt = DateTimeOffset.UtcNow,
        ExpiresAt = DateTimeOffset.UtcNow.AddDays(90),
        Signature = "sig",
        CertificateThumbprint = "thumb-bank",
        Version = "1"
    };

    public static DelegationRecord BankDelegation(string id, string mandateId, string delegator,
        string delegateId, string[] ops, string[] scopes) => new()
    {
        DelegationId = id,
        MandateId = mandateId,
        DelegatorId = delegator,
        DelegatorKind = ParticipantKind.Bank,
        DelegateId = delegateId,
        Operations = ops.ToHashSet(),
        Scopes = scopes.ToHashSet(),
        Jurisdiction = "ZA",
        IssuedAt = DateTimeOffset.UtcNow,
        ExpiresAt = DateTimeOffset.UtcNow.AddDays(30),
        Signature = "sig",
        CertificateThumbprint = "thumb-bank"
    };

    public static NodeIdentity BankNode() => new()
    {
        NodeId = "BANKNODE-01",
        InstitutionId = "BANK-ZA-01",
        TenantId = "tenant-bank-za-01",
        Kind = NodeKind.BankAgentNode,
        Jurisdiction = "ZA",
        Capabilities = new HashSet<string> { "payment_receive", "payment_status", "ledger_observation" },
        CertificateThumbprint = "thumb-bank-node",
        CertificateExpiresAt = DateTimeOffset.UtcNow.AddDays(365)
    };

    public static FinalityEvidence Evidence(string koreId, TruthDimension dim,
        EvidenceClass cls, EvidenceObservation state = EvidenceObservation.Confirmed) => new()
    {
        KoreId = koreId,
        InstitutionId = "BANK-ZA-01",
        SourceSystem = $"test-{cls}",
        Dimension = dim,
        ObservedState = state,
        AuthorityClass = cls,
        ObservedAt = DateTimeOffset.UtcNow,
        Jurisdiction = "ZA",
        Signature = "sig",
        SignerIdentity = "test",
        CertificateThumbprint = "thumb"
    };
}
