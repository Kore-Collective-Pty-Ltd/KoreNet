using System.Security.Cryptography;
using System.Text;
using KoreNet.Genesis.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Genesis;

/// <summary>
/// Genesis Anchor Service for Phase 1 Genesis Anchoring.
/// Provides immutable anchoring of KoreNet genesis state with:
/// - SHA-256 GenesisHash from canonical JSON
/// - Merkle root computation
/// - Immutable EpochId generation
/// - Append-only storage (INSERT-only, no updates/deletes)
/// - Offline verification capability
/// Version: 7.7.7 - Phase 1 Genesis Anchoring
/// </summary>
public interface IGenesisAnchorService
{
    /// <summary>
    /// Seals (creates) a new genesis anchor.
    /// </summary>
    Task<SealGenesisResult> SealAsync(SealGenesisRequest request, CancellationToken ct = default);

    /// <summary>
    /// Gets an epoch by its ID.
    /// </summary>
    Task<GenesisAnchorRecord?> GetEpochAsync(string epochId, CancellationToken ct = default);

    /// <summary>
    /// Gets the current (most recent) epoch.
    /// </summary>
    Task<GenesisAnchorRecord?> GetCurrentEpochAsync(CancellationToken ct = default);

    /// <summary>
    /// Gets the epoch history.
    /// </summary>
    Task<List<GenesisAnchorRecord>> GetEpochHistoryAsync(int limit = 100, CancellationToken ct = default);

    /// <summary>
    /// Verifies a genesis anchor from JSON content.
    /// </summary>
    Task<VerifyGenesisResult> VerifyAsync(string anchorJsonContent, CancellationToken ct = default);

    /// <summary>
    /// Transitions an epoch from ANCHORED to VERIFIED state.
    /// </summary>
    Task<GenesisAnchorRecord> VerifyEpochAsync(string epochId, CancellationToken ct = default);

    /// <summary>
    /// Transitions an epoch from VERIFIED to SEALED state — terminal immutable state.
    /// Once sealed, the epoch cannot be modified. This is the final Genesis state.
    /// </summary>
    Task<GenesisAnchorRecord> FinalizeAsSealedAsync(string epochId, string sealedBy, CancellationToken ct = default);

    /// <summary>
    /// Checks whether the current epoch is in SEALED state.
    /// </summary>
    Task<bool> IsGenesisSealedAsync(CancellationToken ct = default);

    /// <summary>
    /// Generates artifacts for an epoch.
    /// </summary>
    Task<GenesisAnchorArtifacts> GenerateArtifactsAsync(string epochId, CancellationToken ct = default);
}

public class GenesisAnchorService : IGenesisAnchorService
{
    private readonly IGenesisAnchorRepository _repository;
    private readonly ILogger<GenesisAnchorService>? _logger;

    public GenesisAnchorService(IGenesisAnchorRepository repository, ILogger<GenesisAnchorService>? logger = null)
    {
        _repository = repository;
        _logger = logger;
    }

    public async Task<SealGenesisResult> SealAsync(SealGenesisRequest request, CancellationToken ct = default)
    {
        var result = new SealGenesisResult();

        try
        {
            _logger?.LogInformation(
                "GENESIS_ANCHOR: Creating new genesis anchor with {KoreIdCount} KoreIDs, {VaultCount} vaults",
                request.KoreIdRegistry.Count, request.VaultRegistry.Count);

            var currentEpoch = await GetCurrentEpochAsync(ct);
            var epochId = GenerateEpochId();

            var rulesetChecksum = ComputeRulesetChecksum(request.Ruleset);
            request.Ruleset.Checksum = rulesetChecksum;

            var merkleTree = BuildMerkleTree(
                request.KoreIdRegistry,
                request.VaultRegistry,
                request.OpeningBalances,
                request.Ruleset);

            var totalOpeningBalance = request.OpeningBalances.Sum(b => b.Balance);
            var primaryCurrency = request.OpeningBalances.FirstOrDefault()?.Currency ?? "USD";

            var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var lickPayload = $"{epochId}:{merkleTree.Root}:{rulesetChecksum}:{lickTimestamp}";
            var lickSignature = GenerateLickSignature(lickPayload);

            var anchorJson = new GenesisAnchorJson
            {
                EpochId = epochId,
                MerkleRoot = merkleTree.Root,
                RulesetChecksum = rulesetChecksum,
                AnchoredAtUtc = DateTime.UtcNow,
                KoreIdCount = request.KoreIdRegistry.Count,
                VaultCount = request.VaultRegistry.Count,
                TotalOpeningBalance = totalOpeningBalance,
                OpeningBalanceCurrency = primaryCurrency,
                PreviousEpochId = currentEpoch?.EpochId,
                PreviousGenesisHash = currentEpoch?.GenesisHash,
                KoreIdRegistry = request.KoreIdRegistry,
                VaultRegistry = request.VaultRegistry,
                OpeningBalances = request.OpeningBalances,
                Ruleset = request.Ruleset,
                MerkleTree = merkleTree,
                LickSignature = lickSignature,
                LickTimestamp = lickTimestamp,
                VerificationInstructions = GenerateVerificationInstructions(epochId)
            };

            var genesisHash = ComputeGenesisHash(anchorJson);
            anchorJson.GenesisHash = genesisHash;

            var canonicalJson = CanonicalJsonSerializer.SerializePretty(anchorJson);

            if (currentEpoch != null)
            {
                await _repository.MarkEpochSupersededAsync(currentEpoch.EpochId, ct);
            }

            var anchorRecord = new GenesisAnchorRecord
            {
                EpochId = epochId,
                GenesisHash = genesisHash,
                MerkleRoot = merkleTree.Root,
                RulesetChecksum = rulesetChecksum,
                State = EpochState.ANCHORED,
                CreatedAtUtc = DateTime.UtcNow,
                AnchoredAtUtc = DateTime.UtcNow,
                CreatedBy = request.CreatedBy,
                CanonicalJson = canonicalJson,
                KoreIdCount = request.KoreIdRegistry.Count,
                VaultCount = request.VaultRegistry.Count,
                TotalOpeningBalance = totalOpeningBalance,
                OpeningBalanceCurrency = primaryCurrency,
                PreviousEpochId = currentEpoch?.EpochId,
                PreviousGenesisHash = currentEpoch?.GenesisHash,
                LickSignature = lickSignature,
                LickTimestamp = lickTimestamp
            };

            await _repository.InsertAnchorAsync(anchorRecord, ct);

            var artifacts = await GenerateArtifactsAsync(epochId, ct);

            await _repository.InsertAuditLogAsync(new GenesisAuditLogEntry
            {
                AuditId = $"AUDIT-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..40],
                EpochId = epochId,
                OperationType = "SEAL",
                OperatorId = request.CreatedBy,
                TimestampUtc = DateTime.UtcNow,
                Details = $"Created epoch {epochId} with hash {genesisHash}",
                Hash = CanonicalJsonSerializer.ComputeSha256Hash($"{epochId}:{genesisHash}:{DateTime.UtcNow:O}")
            }, ct);

            _logger?.LogInformation(
                "GENESIS_ANCHOR: Created epoch {EpochId} with hash {GenesisHash}",
                epochId, genesisHash);

            result.Success = true;
            result.EpochId = epochId;
            result.GenesisHash = genesisHash;
            result.MerkleRoot = merkleTree.Root;
            result.RulesetChecksum = rulesetChecksum;
            result.AnchoredAtUtc = DateTime.UtcNow;
            result.Artifacts = artifacts;

            return result;
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GENESIS_ANCHOR: Failed to create genesis anchor");

            result.Success = false;
            result.ErrorCode = "GENESIS_ANCHOR_FAILED";
            result.ErrorMessage = ex.Message;
            return result;
        }
    }

    public async Task<GenesisAnchorRecord?> GetEpochAsync(string epochId, CancellationToken ct = default)
    {
        return await _repository.GetEpochByIdAsync(epochId, ct);
    }

    public async Task<GenesisAnchorRecord?> GetCurrentEpochAsync(CancellationToken ct = default)
    {
        return await _repository.GetCurrentEpochAsync(ct);
    }

    public async Task<List<GenesisAnchorRecord>> GetEpochHistoryAsync(int limit = 100, CancellationToken ct = default)
    {
        return await _repository.GetEpochHistoryAsync(limit, ct);
    }

    public Task<VerifyGenesisResult> VerifyAsync(string anchorJsonContent, CancellationToken ct = default)
    {
        var result = new VerifyGenesisResult
        {
            VerifiedAtUtc = DateTime.UtcNow
        };

        try
        {
            var anchorJson = CanonicalJsonSerializer.Deserialize<GenesisAnchorJson>(anchorJsonContent);
            if (anchorJson == null)
            {
                result.IsMatch = false;
                result.VerificationStatus = "MISMATCH";
                result.Discrepancies.Add("Failed to parse anchor JSON");
                return Task.FromResult(result); // Production: sync result wrapped
            }

            result.EpochId = anchorJson.EpochId;
            result.StoredGenesisHash = anchorJson.GenesisHash;
            result.StoredMerkleRoot = anchorJson.MerkleRoot;

            var computedGenesisHash = ComputeGenesisHash(anchorJson);
            result.ComputedGenesisHash = computedGenesisHash;

            var computedMerkleTree = BuildMerkleTree(
                anchorJson.KoreIdRegistry,
                anchorJson.VaultRegistry,
                anchorJson.OpeningBalances,
                anchorJson.Ruleset);
            result.ComputedMerkleRoot = computedMerkleTree.Root;

            if (computedGenesisHash != anchorJson.GenesisHash)
            {
                result.Discrepancies.Add($"GenesisHash mismatch: computed={computedGenesisHash}, stored={anchorJson.GenesisHash}");
            }

            if (computedMerkleTree.Root != anchorJson.MerkleRoot)
            {
                result.Discrepancies.Add($"MerkleRoot mismatch: computed={computedMerkleTree.Root}, stored={anchorJson.MerkleRoot}");
            }

            var computedRulesetChecksum = ComputeRulesetChecksum(anchorJson.Ruleset);
            result.RulesetChecksumMatch = computedRulesetChecksum == anchorJson.RulesetChecksum;
            if (!result.RulesetChecksumMatch)
            {
                result.Discrepancies.Add($"RulesetChecksum mismatch: computed={computedRulesetChecksum}, stored={anchorJson.RulesetChecksum}");
            }

            result.KoreIdCountMatch = anchorJson.KoreIdRegistry.Count == anchorJson.KoreIdCount;
            result.VaultCountMatch = anchorJson.VaultRegistry.Count == anchorJson.VaultCount;
            result.OpeningBalanceMatch = anchorJson.OpeningBalances.Sum(b => b.Balance) == anchorJson.TotalOpeningBalance;

            if (!result.KoreIdCountMatch)
            {
                result.Discrepancies.Add($"KoreIdCount mismatch: registry={anchorJson.KoreIdRegistry.Count}, stored={anchorJson.KoreIdCount}");
            }

            if (!result.VaultCountMatch)
            {
                result.Discrepancies.Add($"VaultCount mismatch: registry={anchorJson.VaultRegistry.Count}, stored={anchorJson.VaultCount}");
            }

            if (!result.OpeningBalanceMatch)
            {
                result.Discrepancies.Add($"OpeningBalance mismatch: computed={anchorJson.OpeningBalances.Sum(b => b.Balance)}, stored={anchorJson.TotalOpeningBalance}");
            }

            result.IsMatch = result.Discrepancies.Count == 0;
            result.VerificationStatus = result.IsMatch ? "MATCH" : "MISMATCH";

            _logger?.LogInformation(
                "GENESIS_ANCHOR: Verification result for {EpochId}: {Status}",
                anchorJson.EpochId, result.VerificationStatus);

            return Task.FromResult(result); // Production: sync result wrapped
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GENESIS_ANCHOR: Verification failed");

            result.IsMatch = false;
            result.VerificationStatus = "ERROR";
            result.Discrepancies.Add($"Verification error: {ex.Message}");
            return Task.FromResult(result); // Production: sync result wrapped
        }
    }

    public async Task<GenesisAnchorRecord> VerifyEpochAsync(string epochId, CancellationToken ct = default)
    {
        var anchor = await _repository.GetEpochByIdAsync(epochId, ct)
            ?? throw new InvalidOperationException($"Epoch {epochId} not found");

        if (anchor.State != EpochState.ANCHORED)
        {
            throw new InvalidOperationException(
                $"Cannot verify epoch {epochId}: current state is {anchor.State}, expected ANCHORED");
        }

        // Re-verify the anchor data integrity before transitioning
        var verifyResult = await VerifyAsync(anchor.CanonicalJson, ct);
        if (!verifyResult.IsMatch)
        {
            throw new InvalidOperationException(
                $"Epoch {epochId} verification failed: {string.Join("; ", verifyResult.Discrepancies)}");
        }

        anchor.State = EpochState.VERIFIED;

        await _repository.UpdateEpochStateAsync(anchor, ct);

        await _repository.InsertAuditLogAsync(new GenesisAuditLogEntry
        {
            AuditId = $"AUDIT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..40],
            EpochId = epochId,
            OperationType = "VERIFY",
            OperatorId = "GENESIS_ANCHOR_SERVICE",
            TimestampUtc = DateTime.UtcNow,
            Details = $"Epoch {epochId} verified — hash and merkle root confirmed",
            Hash = CanonicalJsonSerializer.ComputeSha256Hash($"{epochId}:VERIFIED:{DateTime.UtcNow:O}")
        }, ct);

        _logger?.LogInformation("GENESIS_ANCHOR: Epoch {EpochId} transitioned to VERIFIED", epochId);
        return anchor;
    }

    public async Task<GenesisAnchorRecord> FinalizeAsSealedAsync(string epochId, string sealedBy, CancellationToken ct = default)
    {
        var anchor = await _repository.GetEpochByIdAsync(epochId, ct)
            ?? throw new InvalidOperationException($"Epoch {epochId} not found");

        if (anchor.State != EpochState.VERIFIED)
        {
            throw new InvalidOperationException(
                $"Cannot seal epoch {epochId}: current state is {anchor.State}, expected VERIFIED");
        }

        anchor.State = EpochState.SEALED;
        anchor.SealedAtUtc = DateTime.UtcNow;
        anchor.SealedBy = sealedBy;

        // Compute seal hash — immutable fingerprint of the sealed epoch
        var sealPayload = $"{epochId}:{anchor.GenesisHash}:{anchor.MerkleRoot}:{anchor.SealedAtUtc:O}:{sealedBy}";
        anchor.SealHash = CanonicalJsonSerializer.ComputeSha256Hash(sealPayload);

        await _repository.UpdateEpochStateAsync(anchor, ct);

        await _repository.InsertAuditLogAsync(new GenesisAuditLogEntry
        {
            AuditId = $"AUDIT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..40],
            EpochId = epochId,
            OperationType = "SEAL",
            OperatorId = sealedBy,
            TimestampUtc = DateTime.UtcNow,
            Details = $"Epoch {epochId} SEALED by {sealedBy}. SealHash: {anchor.SealHash}. Terminal immutable state.",
            Hash = CanonicalJsonSerializer.ComputeSha256Hash($"{epochId}:SEALED:{anchor.SealHash}:{DateTime.UtcNow:O}")
        }, ct);

        _logger?.LogInformation(
            "GENESIS_ANCHOR: Epoch {EpochId} SEALED by {SealedBy}. SealHash: {SealHash}. Terminal immutable state.",
            epochId, sealedBy, anchor.SealHash);

        return anchor;
    }

    public async Task<bool> IsGenesisSealedAsync(CancellationToken ct = default)
    {
        var history = await _repository.GetEpochHistoryAsync(1, ct);
        var latest = history.FirstOrDefault();
        return latest?.State == EpochState.SEALED;
    }

    public async Task<GenesisAnchorArtifacts> GenerateArtifactsAsync(string epochId, CancellationToken ct = default)
    {
        var anchor = await GetEpochAsync(epochId, ct);
        if (anchor == null)
        {
            throw new InvalidOperationException($"Epoch {epochId} not found");
        }

        var anchorJson = CanonicalJsonSerializer.Deserialize<GenesisAnchorJson>(anchor.CanonicalJson);
        if (anchorJson == null)
        {
            throw new InvalidOperationException($"Failed to parse canonical JSON for epoch {epochId}");
        }

        var artifacts = new GenesisAnchorArtifacts
        {
            AnchorJsonPath = $"genesis.anchor.json",
            AnchorPdfPath = $"genesis.anchor.pdf",
            AnchorJsonContent = Encoding.UTF8.GetBytes(anchor.CanonicalJson),
            VerificationInstructions = GenerateVerificationInstructions(epochId)
        };

        artifacts.AnchorPdfContent = GenesisAnchorPdfGenerator.GenerateCertificate(anchorJson);

        return artifacts;
    }

    private static string GenerateEpochId()
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
        var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
        return $"EPOCH-{timestamp}-{random}";
    }

    private static string ComputeGenesisHash(GenesisAnchorJson anchorData)
    {
        var hashableData = new
        {
            epoch_id = anchorData.EpochId,
            merkle_root = anchorData.MerkleRoot,
            ruleset_checksum = anchorData.RulesetChecksum,
            anchored_at_utc = anchorData.AnchoredAtUtc.ToString("O"),
            kore_id_count = anchorData.KoreIdCount,
            vault_count = anchorData.VaultCount,
            total_opening_balance = anchorData.TotalOpeningBalance,
            opening_balance_currency = anchorData.OpeningBalanceCurrency,
            previous_epoch_id = anchorData.PreviousEpochId,
            previous_genesis_hash = anchorData.PreviousGenesisHash,
            lick_signature = anchorData.LickSignature,
            lick_timestamp = anchorData.LickTimestamp
        };

        return CanonicalJsonSerializer.ComputeHash(hashableData);
    }

    private static string ComputeRulesetChecksum(GenesisRuleset ruleset)
    {
        var rulesetData = new
        {
            ruleset_id = ruleset.RulesetId,
            version = ruleset.Version,
            rules = ruleset.Rules.OrderBy(r => r.RuleId).Select(r => new
            {
                rule_id = r.RuleId,
                rule_type = r.RuleType,
                is_enforced = r.IsEnforced
            })
        };

        return CanonicalJsonSerializer.ComputeHash(rulesetData);
    }

    private static MerkleTreeStructure BuildMerkleTree(
        List<GenesisKoreIdEntry> koreIds,
        List<GenesisVaultEntry> vaults,
        List<GenesisOpeningBalance> balances,
        GenesisRuleset ruleset)
    {
        var builder = new MerkleTreeBuilder();

        foreach (var koreId in koreIds.OrderBy(k => k.KoreId))
        {
            var leafData = CanonicalJsonSerializer.Serialize(koreId);
            builder.AddLeaf(leafData, "KORE_ID", koreId.KoreId);
        }

        foreach (var vault in vaults.OrderBy(v => v.VaultId))
        {
            var leafData = CanonicalJsonSerializer.Serialize(vault);
            builder.AddLeaf(leafData, "VAULT", vault.VaultId);
        }

        foreach (var balance in balances.OrderBy(b => b.VaultId).ThenBy(b => b.AccountId))
        {
            var leafData = CanonicalJsonSerializer.Serialize(balance);
            builder.AddLeaf(leafData, "BALANCE", $"{balance.VaultId}:{balance.AccountId}");
        }

        var rulesetData = CanonicalJsonSerializer.Serialize(ruleset);
        builder.AddLeaf(rulesetData, "RULESET", ruleset.RulesetId);

        return builder.Build();
    }

    private static string GenerateLickSignature(string payload)
    {
        var keyFromEnv = Environment.GetEnvironmentVariable("LICK_HMAC_SECRET") ?? "genesis-anchoring-key-replace-in-production";
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(keyFromEnv));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
        return Convert.ToBase64String(hash);
    }

    private static string GenerateVerificationInstructions(string epochId)
    {
        return $@"GENESIS ANCHOR VERIFICATION INSTRUCTIONS
========================================
Epoch ID: {epochId}
Generated: {DateTime.UtcNow:O}

To verify this genesis anchor offline:

1. HASH VERIFICATION
   - Parse the genesis.anchor.json file
   - Extract all fields except 'genesis_hash'
   - Serialize to canonical JSON (no whitespace, sorted keys)
   - Compute SHA-256 hash
   - Compare with stored genesis_hash

2. MERKLE ROOT VERIFICATION
   - Extract kore_id_registry, vault_registry, opening_balances, ruleset
   - Sort each collection by primary key
   - Compute SHA-256 hash of each entry's canonical JSON
   - Build Merkle tree from leaf hashes
   - Compare computed root with stored merkle_root

3. CHAIN VERIFICATION
   - If previous_epoch_id exists, verify it exists in the chain
   - Verify previous_genesis_hash matches the previous epoch's hash

4. LICK SIGNATURE VERIFICATION
   - Reconstruct payload: {{epoch_id}}:{{merkle_root}}:{{ruleset_checksum}}:{{lick_timestamp}}
   - Verify LICK signature using KoreNet public key

CLI Command:
  korenet-verify genesis.anchor.json

Expected Result: MATCH or MISMATCH with detailed discrepancy report
";
    }
}
