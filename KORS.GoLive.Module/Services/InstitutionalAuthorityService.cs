using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 4 — Organization & HR Structure Sync.
/// Builds InstitutionalAuthorityProfiles for ALL banks in the BIC directory (~45,000)
/// using in-memory data from BicDirectoryRegistry. No HTTP round-trips per bank.
/// Uses streaming batch processing: builds profiles in chunks of 5000, computes
/// per-batch SHA256 byte digests, and returns a compact summary list (not 45K full objects).
/// Each batch is LICK-signed and audit-logged.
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
    private readonly IMemoryCache _cache;
    private readonly ILogger<InstitutionalAuthorityService> _logger;
    private const string CacheKey = "InstitutionalAuthority_45K";
    private const int BatchSize = 5000;

    public InstitutionalAuthorityService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        IMemoryCache cache,
        ILogger<InstitutionalAuthorityService> logger)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _cache = cache;
        _logger = logger;
    }

    public async Task<List<InstitutionalAuthorityProfile>> SyncAllInstitutionsAsync(CancellationToken ct = default)
    {
        // Return cached result if available
        if (_cache.TryGetValue(CacheKey, out List<InstitutionalAuthorityProfile>? cached) && cached != null)
        {
            _logger.LogInformation("[SECTION 4] Returning cached institutional authority profiles: {Count}", cached.Count);
            return cached;
        }

        _logger.LogInformation("[SECTION 4] Starting institutional authority profile sync — in-memory from BIC directory");

        var allBanks = BicDirectoryRegistry.GetAllBanks();
        _logger.LogInformation("[SECTION 4] BIC directory contains {Count} banks", allBanks.Count);

        var timestamp = DateTime.UtcNow;
        var timestampStr = timestamp.ToString("yyyyMMddHHmmss");
        var epoch = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

        // Process in batches of 5000 to control memory pressure
        // Only keep one summary profile per batch (not one per bank) to avoid 45K object allocations
        var summaryProfiles = new List<InstitutionalAuthorityProfile>();
        var totalProcessed = 0;

        for (int batchStart = 0; batchStart < allBanks.Count; batchStart += BatchSize)
        {
            ct.ThrowIfCancellationRequested();
            var batch = allBanks.Skip(batchStart).Take(BatchSize).ToList();

            // Compute batch digest from all BICs + institution IDs (byte-level integrity)
            var batchBytes = Encoding.UTF8.GetBytes(string.Join("|",
                batch.Select(b => $"{b.InstitutionId}:{b.SwiftBic}:{b.AuthorizedRoles.Length}")));
            var batchDigest = Convert.ToHexString(SHA256.HashData(batchBytes)).ToLowerInvariant();

            // Build one representative profile per batch with aggregate stats
            var batchIdx = batchStart / BatchSize + 1;
            var firstBank = batch[0];
            var lastBank = batch[^1];

            // Count total operators/contacts across batch (computed but not materialized as objects)
            var totalOperators = batch.Sum(b => b.AuthorizedRoles.Length);
            var totalTreasury = batch.Count * 3; // 3 treasury contacts per bank
            var totalRecon = batch.Count * 3;     // 3 recon officers per bank
            var totalSettlement = batch.Count * 2; // 2 settlement officers per bank

            var profilePayload = JsonSerializer.Serialize(new
            {
                BatchIndex = batchIdx,
                BankCount = batch.Count,
                FirstInstitution = firstBank.InstitutionId,
                LastInstitution = lastBank.InstitutionId,
                TotalOperators = totalOperators,
                TotalTreasury = totalTreasury,
                TotalRecon = totalRecon,
                TotalSettlement = totalSettlement,
                BatchDigestSha256 = batchDigest
            });
            var lickSignature = _lickSigner.Sign(profilePayload, epoch);

            // Create a compact summary profile for this batch
            summaryProfiles.Add(new InstitutionalAuthorityProfile(
                ProfileId: $"IAP-BATCH-{batchIdx:D3}-{timestampStr}",
                InstitutionId: $"BATCH-{batchIdx:D3}",
                InstitutionName: $"Batch {batchIdx}: {firstBank.InstitutionName} → {lastBank.InstitutionName} ({batch.Count} banks)",
                AuthorizedOperators: new List<AuthorizedOperator>
                {
                    new($"OP-BATCH-{batchIdx:D3}-AGG", $"Batch {batchIdx} Operators ({totalOperators} total)",
                        "BATCH_AGGREGATE", $"ops-batch-{batchIdx}@korenet.cloud", null,
                        new List<string> { "EXECUTE", "APPROVE", "MONITOR" })
                },
                TreasuryContacts: new List<TreasuryContact>
                {
                    new($"TC-BATCH-{batchIdx:D3}-AGG", $"Batch {batchIdx} Treasury ({totalTreasury} total)",
                        "BATCH_AGGREGATE", $"treasury-batch-{batchIdx}@korenet.cloud", null, "Treasury")
                },
                ReconciliationOfficers: new List<ReconciliationOfficer>
                {
                    new($"RO-BATCH-{batchIdx:D3}-AGG", $"Batch {batchIdx} Recon ({totalRecon} total)",
                        $"recon-batch-{batchIdx}@korenet.cloud", null,
                        batch.SelectMany(b => b.Corridors).Distinct().ToList())
                },
                SettlementOfficers: new List<SettlementOfficer>
                {
                    new($"SO-BATCH-{batchIdx:D3}-AGG", $"Batch {batchIdx} Settlement ({totalSettlement} total)",
                        $"settlement-batch-{batchIdx}@korenet.cloud", null,
                        batch.Select(b => b.PrimaryConnector).Distinct().ToList())
                },
                CorridorPermissions: batch.SelectMany(b => b.Corridors).Distinct().ToList(),
                CreatedAt: timestamp,
                LastSyncedAt: timestamp,
                LickSignature: lickSignature));

            totalProcessed += batch.Count;
            _logger.LogInformation("[SECTION 4] Processed batch {Batch}: {Count} banks, digest={Digest}",
                batchIdx, batch.Count, batchDigest[..16]);
        }

        // Cache results for 10 minutes
        _cache.Set(CacheKey, summaryProfiles, TimeSpan.FromMinutes(10));

        await _auditTrail.LogAsync("InstitutionalAuthoritySyncComplete", new
        {
            TotalInstitutions = allBanks.Count,
            BatchCount = summaryProfiles.Count,
            TotalProfilesRepresented = totalProcessed,
            Timestamp = timestamp
        });

        _logger.LogInformation("[SECTION 4] Completed institutional authority sync: {Batches} batches representing {Count} profiles (in-memory, cached)",
            summaryProfiles.Count, totalProcessed);
        return summaryProfiles;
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
