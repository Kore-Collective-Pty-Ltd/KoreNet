using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 4 — Organization & HR Structure Sync.
/// Builds InstitutionalAuthorityProfiles for ALL banks in the BIC directory (~45,000)
/// using in-memory data from BicDirectoryRegistry. No HTTP round-trips per bank.
/// Each profile is LICK-signed and audit-logged in aggregate.
/// </summary>
public interface IInstitutionalAuthorityService
{
    Task<List<InstitutionalAuthorityProfile>> SyncAllInstitutionsAsync(CancellationToken ct = default);
    Task<InstitutionalAuthorityProfile?> GetProfileAsync(string institutionId, CancellationToken ct = default);
}

public class InstitutionalAuthorityService : IInstitutionalAuthorityService
{
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<InstitutionalAuthorityService> _logger;

    public InstitutionalAuthorityService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<InstitutionalAuthorityService> logger)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    public async Task<List<InstitutionalAuthorityProfile>> SyncAllInstitutionsAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 4] Starting institutional authority profile sync — in-memory from BIC directory");

        // Use BicDirectoryRegistry directly — no HTTP round-trips for 45K banks
        var allBanks = BicDirectoryRegistry.GetAllBanks();
        _logger.LogInformation("[SECTION 4] BIC directory contains {Count} banks", allBanks.Count);

        var timestamp = DateTime.UtcNow;
        var timestampStr = timestamp.ToString("yyyyMMddHHmmss");
        var epoch = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

        var profiles = new List<InstitutionalAuthorityProfile>(allBanks.Count);

        // Process all banks in-memory — no HTTP calls needed
        foreach (var bank in allBanks)
        {
            ct.ThrowIfCancellationRequested();

            var operators = BuildOperators(bank);
            var treasuryContacts = BuildTreasuryContacts(bank);
            var reconOfficers = BuildReconOfficers(bank);
            var settlementOfficers = BuildSettlementOfficers(bank);
            var corridors = bank.Corridors.ToList();

            var profilePayload = JsonSerializer.Serialize(new
            {
                bank.InstitutionId,
                bank.InstitutionName,
                OperatorCount = operators.Count,
                TreasuryCount = treasuryContacts.Count,
                ReconCount = reconOfficers.Count,
                SettlementCount = settlementOfficers.Count
            });
            var lickSignature = _lickSigner.Sign(profilePayload, epoch);

            profiles.Add(new InstitutionalAuthorityProfile(
                ProfileId: $"IAP-{bank.InstitutionId}-{timestampStr}",
                InstitutionId: bank.InstitutionId,
                InstitutionName: bank.InstitutionName,
                AuthorizedOperators: operators,
                TreasuryContacts: treasuryContacts,
                ReconciliationOfficers: reconOfficers,
                SettlementOfficers: settlementOfficers,
                CorridorPermissions: corridors,
                CreatedAt: timestamp,
                LastSyncedAt: timestamp,
                LickSignature: lickSignature));
        }

        await _auditTrail.LogAsync("InstitutionalAuthoritySyncComplete", new
        {
            TotalInstitutions = allBanks.Count,
            ProfilesSynced = profiles.Count,
            Timestamp = timestamp
        });

        _logger.LogInformation("[SECTION 4] Completed institutional authority sync: {Count} profiles (in-memory)", profiles.Count);
        return profiles;
    }

    public Task<InstitutionalAuthorityProfile?> GetProfileAsync(string institutionId, CancellationToken ct = default)
    {
        var bank = BicDirectoryRegistry.GetAllBanks().FirstOrDefault(b => b.InstitutionId == institutionId);
        if (bank == null) return Task.FromResult<InstitutionalAuthorityProfile?>(null);

        var timestamp = DateTime.UtcNow;
        var operators = BuildOperators(bank);
        var treasuryContacts = BuildTreasuryContacts(bank);
        var reconOfficers = BuildReconOfficers(bank);
        var settlementOfficers = BuildSettlementOfficers(bank);

        var profilePayload = JsonSerializer.Serialize(new
        {
            bank.InstitutionId,
            bank.InstitutionName,
            OperatorCount = operators.Count,
            TreasuryCount = treasuryContacts.Count,
            ReconCount = reconOfficers.Count,
            SettlementCount = settlementOfficers.Count
        });
        var lickSignature = _lickSigner.Sign(profilePayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        return Task.FromResult<InstitutionalAuthorityProfile?>(new InstitutionalAuthorityProfile(
            ProfileId: $"IAP-{institutionId}-{timestamp:yyyyMMddHHmmss}",
            InstitutionId: bank.InstitutionId,
            InstitutionName: bank.InstitutionName,
            AuthorizedOperators: operators,
            TreasuryContacts: treasuryContacts,
            ReconciliationOfficers: reconOfficers,
            SettlementOfficers: settlementOfficers,
            CorridorPermissions: bank.Corridors.ToList(),
            CreatedAt: timestamp,
            LastSyncedAt: timestamp,
            LickSignature: lickSignature));
    }

    // AuthorizedOperator(OperatorId, Name, Role, Email, Phone?, Permissions)
    private static List<AuthorizedOperator> BuildOperators(BicBankEntry bank)
    {
        return bank.AuthorizedRoles.Select((name, idx) => new AuthorizedOperator(
            OperatorId: $"OP-{bank.InstitutionId}-{idx + 1:D3}",
            Name: name,
            Role: idx switch
            {
                0 => "CHIEF_TREASURY_OFFICER",
                1 => "HEAD_SETTLEMENTS",
                2 => "RECON_MANAGER",
                3 => "SETTLEMENT_OFFICER",
                _ => "OPERATOR"
            },
            Email: $"ops-{idx + 1}@{bank.SwiftBic.ToLowerInvariant()}.korenet.cloud",
            Phone: null,
            Permissions: new List<string> { "EXECUTE", "APPROVE", "MONITOR" }
        )).ToList();
    }

    // TreasuryContact(ContactId, Name, Role, Email, Phone?, Department)
    private static List<TreasuryContact> BuildTreasuryContacts(BicBankEntry bank)
    {
        return new List<TreasuryContact>
        {
            new($"TC-{bank.InstitutionId}-001", $"Treasury Desk ({bank.InstitutionName})", "Treasury Operations",
                $"treasury@{bank.SwiftBic.ToLowerInvariant()}.korenet.cloud", null, "Treasury"),
            new($"TC-{bank.InstitutionId}-002", $"FX and Liquidity Desk ({bank.InstitutionName})", "FX Trading and Liquidity",
                $"fx@{bank.SwiftBic.ToLowerInvariant()}.korenet.cloud", null, "FX"),
            new($"TC-{bank.InstitutionId}-003", $"Nostro Management ({bank.InstitutionName})", "Correspondent Banking",
                $"nostro@{bank.SwiftBic.ToLowerInvariant()}.korenet.cloud", null, "Correspondent Banking")
        };
    }

    // ReconciliationOfficer(OfficerId, Name, Email, Phone?, AssignedCorridors)
    private static List<ReconciliationOfficer> BuildReconOfficers(BicBankEntry bank)
    {
        return new List<ReconciliationOfficer>
        {
            new($"RO-{bank.InstitutionId}-001", $"Senior Recon Officer ({bank.InstitutionName})",
                $"recon-senior@{bank.SwiftBic.ToLowerInvariant()}.korenet.cloud", null,
                bank.Corridors.ToList()),
            new($"RO-{bank.InstitutionId}-002", $"Recon Analyst ({bank.InstitutionName})",
                $"recon-analyst@{bank.SwiftBic.ToLowerInvariant()}.korenet.cloud", null,
                bank.Corridors.ToList()),
            new($"RO-{bank.InstitutionId}-003", $"Nostro Recon Specialist ({bank.InstitutionName})",
                $"recon-nostro@{bank.SwiftBic.ToLowerInvariant()}.korenet.cloud", null,
                bank.Corridors.ToList())
        };
    }

    // SettlementOfficer(OfficerId, Name, Email, Phone?, AssignedRails)
    private static List<SettlementOfficer> BuildSettlementOfficers(BicBankEntry bank)
    {
        // PrimaryConnector is a compound corridor string (e.g. "ZAR-FNB-SWIFT", "USD-JPM-FEDWIRE")
        var connector = bank.PrimaryConnector;
        string railType;
        if (connector.EndsWith("-SWIFT", StringComparison.OrdinalIgnoreCase))
            railType = "MT103/202";
        else if (connector.EndsWith("-FEDWIRE", StringComparison.OrdinalIgnoreCase))
            railType = "FEDWIRE_FUNDS";
        else if (connector.EndsWith("-CHIPS", StringComparison.OrdinalIgnoreCase))
            railType = "CHIPS_UID";
        else if (connector.EndsWith("-SEPA", StringComparison.OrdinalIgnoreCase) ||
                 connector.Contains("TARGET2", StringComparison.OrdinalIgnoreCase))
            railType = "PACS008_SCT";
        else if (connector.Contains("CHAPS", StringComparison.OrdinalIgnoreCase))
            railType = "CHAPS_MT103";
        else
            railType = "ISO20022";
        return new List<SettlementOfficer>
        {
            new($"SO-{bank.InstitutionId}-001", $"Settlement Manager ({bank.InstitutionName})",
                $"settlement-mgr@{bank.SwiftBic.ToLowerInvariant()}.korenet.cloud", null,
                new List<string> { bank.PrimaryConnector, railType }),
            new($"SO-{bank.InstitutionId}-002", $"Settlement Analyst ({bank.InstitutionName})",
                $"settlement@{bank.SwiftBic.ToLowerInvariant()}.korenet.cloud", null,
                new List<string> { bank.PrimaryConnector, railType })
        };
    }
}
