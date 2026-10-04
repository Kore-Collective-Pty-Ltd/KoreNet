using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;

namespace Fabric.LedgerApi.Services;

public static class FabricInstitutionTopologyCatalog
{
    private const string RegionalTopologyResourceName =
        "Fabric.LedgerApi.Data.regional-edge-routes.json";

    private static readonly InstitutionSeed[] ExplicitSeeds =
    [
        SourceConsistent("ABSA", "Absa Bank Limited", "ABSAZAJJ", "config/accounts/absa.yaml"),
        SourceConflicted(
            "BIDVEST",
            "Bidvest Bank Limited",
            "config/accounts/correspondents/africa_south.json; config/edge-routing/nginx-edge-bidvest-sa.conf",
            "Repository sources disagree on BIDBZAJJ versus BIDVZAJJ; external identity must be resolved before trust validation."),
        SourceConsistent("FNB", "First National Bank / FirstRand Bank Limited", "FIRNZAJJ", "config/accounts/fnb.yaml"),
        SourceConsistent("CAPITEC", "Capitec Bank Limited", "CABLZAJJ", "config/accounts/capitec.yaml"),
        SourceConsistent("INVESTEC", "Investec Bank Limited", "IVESZAJJ", "config/accounts/investec.yaml"),
        SourceConsistent("NEDBANK", "Nedbank Limited", "NEDSZAJJ", "config/accounts/nedbank.yaml"),
        SourceConsistent("ABN_AMRO", "ABN AMRO Bank N.V.", "ABNANL2A", "config/accounts/abn-amro.yaml"),
        SourceConsistent("RABOBANK", "Cooperatieve Rabobank U.A.", "RABONL2U", "config/accounts/rabobank.yaml"),
        SourceConsistent("JPMORGAN", "JPMorgan Chase Bank, N.A.", "CHASUS33", "config/accounts/jpmorgan.yaml"),
        SourceConsistent("BANK_OF_AMERICA", "Bank of America, N.A.", "BOFAUS3N", "config/accounts/bank-of-america.yaml"),
        SourceConflicted(
            "US_BANK",
            "U.S. Bank National Association",
            "config/accounts/correspondents/americas_north-1.json; config/runbooks/rb-swift-rma-wells-fargo-us-bank-001.yaml",
            "Repository sources disagree on USBKUS4T versus USBKUS44; external identity must be resolved before trust validation."),
        SourceConsistent("CITIBANK_NY", "Citibank, N.A. (New York)", "CITIUS33", "config/accounts/citibank.yaml"),
        SourceConsistent("TRUIST", "Truist Financial", "TRUSUS33", "config/accounts/truist.yaml"),
        SourceConflicted(
            "WISE",
            "Wise Payments Limited",
            "config/accounts/wise.yaml; config/vaults/wise-revolut-vault-pairing.yaml",
            "Repository sources disagree on TRWIGB2L versus TRWIGB22; external identity must be resolved before trust validation."),
        SourceConsistent("REVOLUT", "Revolut Ltd", "REVOGB21", "config/banks/revolut.yaml"),
    ];

    private static readonly Lazy<InstitutionSeed[]> SeedCache = new(BuildSeeds);

    private static InstitutionSeed[] Seeds => SeedCache.Value;

    public static int RequiredInstitutionCount => Seeds.Length;

    public static async Task InitializeAsync(FabricDbContext db, CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        if (db.Database.ProviderName == "Microsoft.EntityFrameworkCore.InMemory")
        {
            var existingKeys = (await db.FabricInstitutionTopologies
                    .Select(item => item.InstitutionKey)
                    .ToListAsync(ct))
                .ToHashSet(StringComparer.Ordinal);
            db.FabricInstitutionTopologies.AddRange(
                Seeds.Where(seed => !existingKeys.Contains(seed.InstitutionKey)).Select(seed => ToEntity(seed, now)));
            await db.SaveChangesAsync(ct);
            return;
        }

        foreach (var seed in Seeds)
        {
            var entity = ToEntity(seed, now);
            if (db.Database.IsSqlServer())
            {
                await db.Database.ExecuteSqlInterpolatedAsync(
                    $"""
                    MERGE fabric_institution_topologies WITH (HOLDLOCK) AS t
                    USING (SELECT {entity.Id} AS id, {entity.InstitutionKey} AS institution_key,
                                  {entity.DisplayName} AS display_name, {entity.Bic} AS bic,
                                  {entity.EvidenceSource} AS evidence_source, {entity.IdentityStatus} AS identity_status,
                                  {entity.TopologyRegistrationStatus} AS topology_registration_status,
                                  {entity.ExternalTrustStatus} AS external_trust_status,
                                  {entity.CredentialStatus} AS credential_status,
                                  {entity.FabricLedgerStatus} AS fabric_ledger_status,
                                  {entity.ReadinessBlocker} AS readiness_blocker,
                                  {entity.TransactionExecutionEnabled} AS transaction_execution_enabled,
                                  {entity.ExecutionMode} AS execution_mode,
                                  {entity.CreatedAt} AS created_at, {entity.UpdatedAt} AS updated_at) AS s
                    ON t.institution_key = s.institution_key
                    WHEN NOT MATCHED THEN INSERT (
                        id, institution_key, display_name, bic, evidence_source, identity_status,
                        topology_registration_status, external_trust_status, credential_status,
                        fabric_ledger_status, readiness_blocker, transaction_execution_enabled,
                        execution_mode, created_at, updated_at)
                    VALUES (s.id, s.institution_key, s.display_name, s.bic, s.evidence_source,
                        s.identity_status, s.topology_registration_status, s.external_trust_status,
                        s.credential_status, s.fabric_ledger_status, s.readiness_blocker,
                        s.transaction_execution_enabled, s.execution_mode, s.created_at, s.updated_at);
                    """,
                    ct);
            }
            else
            {
                await db.Database.ExecuteSqlInterpolatedAsync(
                    $"""
                    INSERT INTO fabric_institution_topologies (
                        id, institution_key, display_name, bic, evidence_source, identity_status,
                        topology_registration_status, external_trust_status, credential_status,
                        fabric_ledger_status, readiness_blocker, transaction_execution_enabled,
                        execution_mode, created_at, updated_at)
                    VALUES (
                        {entity.Id}, {entity.InstitutionKey}, {entity.DisplayName}, {entity.Bic},
                        {entity.EvidenceSource}, {entity.IdentityStatus}, {entity.TopologyRegistrationStatus},
                        {entity.ExternalTrustStatus}, {entity.CredentialStatus}, {entity.FabricLedgerStatus},
                        {entity.ReadinessBlocker}, {entity.TransactionExecutionEnabled}, {entity.ExecutionMode},
                        {entity.CreatedAt}, {entity.UpdatedAt})
                    ON CONFLICT (institution_key) DO NOTHING;
                    """,
                    ct);
            }
        }
    }

    private static FabricInstitutionTopologyEntity ToEntity(InstitutionSeed seed, DateTime now) => new()
    {
        Id = DeterministicGuid($"fabric-institution-topology:{seed.InstitutionKey}"),
        InstitutionKey = seed.InstitutionKey,
        DisplayName = seed.DisplayName,
        Bic = seed.Bic,
        EvidenceSource = seed.EvidenceSource,
        IdentityStatus = seed.IdentityStatus,
        TopologyRegistrationStatus = "REGISTERED",
        ExternalTrustStatus = "UNVERIFIED",
        CredentialStatus = "UNVERIFIED",
        FabricLedgerStatus = "SHADOW_READY",
        ReadinessBlocker = seed.ReadinessBlocker,
        TransactionExecutionEnabled = false,
        ExecutionMode = "SHADOW",
        CreatedAt = now,
        UpdatedAt = now,
    };

    private static InstitutionSeed[] BuildSeeds()
    {
        var seeds = ExplicitSeeds.ToDictionary(seed => seed.InstitutionKey, StringComparer.Ordinal);
        using var stream = typeof(FabricInstitutionTopologyCatalog).Assembly
            .GetManifestResourceStream(RegionalTopologyResourceName)
            ?? throw new InvalidDataException(
                $"Embedded topology resource '{RegionalTopologyResourceName}' is missing.");
        using var document = JsonDocument.Parse(stream);
        if (!document.RootElement.TryGetProperty("nodes", out var nodes)
            || nodes.ValueKind != JsonValueKind.Array)
        {
            throw new InvalidDataException("Regional topology resource must contain a nodes array.");
        }

        var edgeBankKeys = new HashSet<string>(StringComparer.Ordinal);
        foreach (var node in nodes.EnumerateArray())
        {
            if (!TryGetString(node, "bic", out var bic))
            {
                continue;
            }

            var institutionKey = GetRequiredString(node, "bankKey").ToUpperInvariant();
            var displayName = GetRequiredString(node, "corridorBank");
            if (!edgeBankKeys.Add(institutionKey))
            {
                throw new InvalidDataException(
                    $"Regional topology contains duplicate bankKey '{institutionKey}'.");
            }
            if (institutionKey.Length > 64)
            {
                throw new InvalidDataException(
                    $"Regional topology bankKey '{institutionKey}' exceeds 64 characters.");
            }
            if (!IsValidBic(bic))
            {
                throw new InvalidDataException(
                    $"Regional topology BIC '{bic}' for '{institutionKey}' is invalid.");
            }

            seeds.TryAdd(
                institutionKey,
                SourceDeclared(
                    institutionKey,
                    displayName,
                    bic,
                    $"config/edge-routing/regional-edge-routes.json#nodes[bankKey={institutionKey}]"));
        }

        if (edgeBankKeys.Count == 0)
        {
            throw new InvalidDataException("Regional topology contains no bank nodes.");
        }

        return seeds.Values.OrderBy(seed => seed.InstitutionKey, StringComparer.Ordinal).ToArray();
    }

    private static string GetRequiredString(JsonElement element, string propertyName)
    {
        if (!TryGetString(element, propertyName, out var value))
        {
            throw new InvalidDataException(
                $"Regional topology bank node requires non-empty '{propertyName}'.");
        }

        return value;
    }

    private static bool TryGetString(
        JsonElement element,
        string propertyName,
        out string value)
    {
        value = string.Empty;
        if (!element.TryGetProperty(propertyName, out var property)
            || property.ValueKind != JsonValueKind.String)
        {
            return false;
        }

        value = property.GetString()?.Trim() ?? string.Empty;
        return value.Length > 0;
    }

    private static bool IsValidBic(string bic) =>
        bic.Length is 8 or 11
        && bic.All(character => char.IsAsciiLetterOrDigit(character))
        && bic == bic.ToUpperInvariant();

    private static InstitutionSeed SourceConsistent(
        string institutionKey,
        string displayName,
        string bic,
        string evidenceSource) =>
        new(institutionKey, displayName, bic, evidenceSource, "SOURCE_CONSISTENT", null);

    private static InstitutionSeed SourceDeclared(
        string institutionKey,
        string displayName,
        string bic,
        string evidenceSource) =>
        new(institutionKey, displayName, bic, evidenceSource, "SOURCE_DECLARED", null);

    private static InstitutionSeed SourceConflicted(
        string institutionKey,
        string displayName,
        string evidenceSource,
        string readinessBlocker) =>
        new(institutionKey, displayName, null, evidenceSource, "SOURCE_CONFLICT", readinessBlocker);

    private static Guid DeterministicGuid(string value)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(value));
        return new Guid(hash.AsSpan(0, 16));
    }

    private sealed record InstitutionSeed(
        string InstitutionKey,
        string DisplayName,
        string? Bic,
        string EvidenceSource,
        string IdentityStatus,
        string? ReadinessBlocker);
}