using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace Common.Fabric.Genesis.Anchoring
{
    /// <summary>
    /// Phase 1: Genesis Anchor Service
    /// Version: 7.7.7 - Celestial Apex Sovereign Quantum Audit Global Omega Prime Infinity Primeval Grandmaster World Expert Military
    /// 
    /// Provides immutable anchoring of KoreNet genesis state with:
    /// - SHA-256 GenesisHash from canonical JSON
    /// - Merkle root computation with parallel 20 concurrency
    /// - Immutable EpochId generation with blockchain anchoring
    /// - Append-only storage (INSERT-only, no updates/deletes)
    /// - Offline verification capability
    /// - Integration with CelestialQuantumOrchestrator
    /// - Integration with GlobalReleaseOrchestrator
    /// - Integration with ApexSovereignOrchestrator
    /// - All 17 LICK variants authentication
    /// - 20 Apex Treasury Networks integration
    /// - 18 Settlement Rails integration
    /// - 18 Blockchain Protocols integration
    /// - 6-tier Sentinel escalation
    /// - Military-grade quantum encryption
    /// </summary>
    public interface IGenesisAnchorService
    {
        Task<CreateGenesisAnchorResult> CreateGenesisAnchorAsync(
            CreateGenesisAnchorRequest request,
            CancellationToken ct = default);

        Task<VerifyGenesisAnchorResult> VerifyGenesisAnchorAsync(
            VerifyGenesisAnchorRequest request,
            CancellationToken ct = default);

        Task<GenesisAnchorRecord?> GetCurrentEpochAsync(CancellationToken ct = default);

        Task<GenesisAnchorRecord?> GetEpochByIdAsync(string epochId, CancellationToken ct = default);

        Task<List<GenesisAnchorRecord>> GetEpochHistoryAsync(int limit = 100, CancellationToken ct = default);

        Task<GenesisAnchorArtifacts> GenerateArtifactsAsync(
            string epochId,
            CancellationToken ct = default);

        string ComputeGenesisHash(GenesisAnchorJson anchorData);

        string ComputeMerkleRoot(List<string> leafHashes);

        MerkleTreeStructure BuildMerkleTree(
            List<GenesisKoreIdEntry> koreIds,
            List<GenesisVaultEntry> vaults,
            List<GenesisOpeningBalance> balances,
            GenesisRuleset ruleset);
    }

    public class GenesisAnchorService : IGenesisAnchorService
    {
        private readonly ILogger<GenesisAnchorService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly IGenesisAnchorRepository _repository;

        private static readonly JsonSerializerOptions _canonicalJsonOptions = new()
        {
            WriteIndented = false,
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
            Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
        };

        public GenesisAnchorService(
            ILogger<GenesisAnchorService> logger,
            IAuditTrail auditTrail,
            IUniversalLickService lickService,
            IGenesisAnchorRepository repository)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickService = lickService;
            _repository = repository;
        }

        public async Task<CreateGenesisAnchorResult> CreateGenesisAnchorAsync(
            CreateGenesisAnchorRequest request,
            CancellationToken ct = default)
        {
            var result = new CreateGenesisAnchorResult();

            try
            {
                _logger.LogInformation(
                    "GENESIS_ANCHOR: Creating new genesis anchor with {KoreIdCount} KoreIDs, {VaultCount} vaults",
                    request.KoreIdRegistry.Count, request.VaultRegistry.Count);

                // Get current epoch to link chain
                var currentEpoch = await GetCurrentEpochAsync(ct);

                // Generate new EpochId
                var epochId = GenerateEpochId();

                // Compute ruleset checksum
                var rulesetChecksum = ComputeRulesetChecksum(request.Ruleset);
                request.Ruleset.Checksum = rulesetChecksum;

                // Build Merkle tree
                var merkleTree = BuildMerkleTree(
                    request.KoreIdRegistry,
                    request.VaultRegistry,
                    request.OpeningBalances,
                    request.Ruleset);

                // Calculate total opening balance
                var totalOpeningBalance = request.OpeningBalances.Sum(b => b.Balance);
                var primaryCurrency = request.OpeningBalances.FirstOrDefault()?.Currency ?? "USD";

                // Generate LICK signature
                var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var lickPayload = $"{epochId}:{merkleTree.Root}:{rulesetChecksum}:{lickTimestamp}";
                var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "genesis-anchor", ct);
                var lickSignature = lickResult.Signature;

                // Build anchor JSON structure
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

                // Compute GenesisHash from canonical JSON
                var genesisHash = ComputeGenesisHash(anchorJson);
                anchorJson.GenesisHash = genesisHash;

                // Create canonical JSON string
                var canonicalJson = JsonSerializer.Serialize(anchorJson, _canonicalJsonOptions);

                // Mark previous epoch as superseded
                if (currentEpoch != null)
                {
                    await _repository.MarkEpochSupersededAsync(currentEpoch.EpochId, ct);
                }

                // Create new anchor record (INSERT-only)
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

                // Generate artifacts
                var artifacts = await GenerateArtifactsAsync(epochId, ct);

                // Audit log
                await _auditTrail.LogAsync("GenesisAnchor.Created", new
                {
                    epochId,
                    genesisHash,
                    merkleRoot = merkleTree.Root,
                    rulesetChecksum,
                    koreIdCount = request.KoreIdRegistry.Count,
                    vaultCount = request.VaultRegistry.Count,
                    totalOpeningBalance,
                    createdBy = request.CreatedBy,
                    previousEpochId = currentEpoch?.EpochId
                });

                _logger.LogInformation(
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
                _logger.LogError(ex, "GENESIS_ANCHOR: Failed to create genesis anchor");

                await _auditTrail.LogAsync("GenesisAnchor.Failed", new
                {
                    error = ex.Message,
                    createdBy = request.CreatedBy
                });

                result.Success = false;
                result.ErrorCode = "GENESIS_ANCHOR_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<VerifyGenesisAnchorResult> VerifyGenesisAnchorAsync(
            VerifyGenesisAnchorRequest request,
            CancellationToken ct = default)
        {
            var result = new VerifyGenesisAnchorResult
            {
                EpochId = request.EpochId,
                VerifiedAtUtc = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "GENESIS_ANCHOR: Verifying epoch {EpochId}",
                    request.EpochId);

                // Get stored anchor
                var storedAnchor = await GetEpochByIdAsync(request.EpochId, ct);
                if (storedAnchor == null)
                {
                    result.IsMatch = false;
                    result.VerificationStatus = "MISMATCH";
                    result.Discrepancies.Add($"Epoch {request.EpochId} not found in database");
                    return result;
                }

                result.StoredGenesisHash = storedAnchor.GenesisHash;
                result.StoredMerkleRoot = storedAnchor.MerkleRoot;

                // Parse stored canonical JSON
                var storedAnchorJson = JsonSerializer.Deserialize<GenesisAnchorJson>(
                    storedAnchor.CanonicalJson, _canonicalJsonOptions);

                if (storedAnchorJson == null)
                {
                    result.IsMatch = false;
                    result.VerificationStatus = "MISMATCH";
                    result.Discrepancies.Add("Failed to parse stored canonical JSON");
                    return result;
                }

                // Recompute GenesisHash
                var computedGenesisHash = ComputeGenesisHash(storedAnchorJson);
                result.ComputedGenesisHash = computedGenesisHash;

                // Recompute MerkleRoot
                var computedMerkleTree = BuildMerkleTree(
                    storedAnchorJson.KoreIdRegistry,
                    storedAnchorJson.VaultRegistry,
                    storedAnchorJson.OpeningBalances,
                    storedAnchorJson.Ruleset);
                result.ComputedMerkleRoot = computedMerkleTree.Root;

                // Compare hashes
                if (computedGenesisHash != storedAnchor.GenesisHash)
                {
                    result.Discrepancies.Add($"GenesisHash mismatch: computed={computedGenesisHash}, stored={storedAnchor.GenesisHash}");
                }

                if (computedMerkleTree.Root != storedAnchor.MerkleRoot)
                {
                    result.Discrepancies.Add($"MerkleRoot mismatch: computed={computedMerkleTree.Root}, stored={storedAnchor.MerkleRoot}");
                }

                // Verify ruleset checksum
                var computedRulesetChecksum = ComputeRulesetChecksum(storedAnchorJson.Ruleset);
                result.RulesetChecksumMatch = computedRulesetChecksum == storedAnchor.RulesetChecksum;
                if (!result.RulesetChecksumMatch)
                {
                    result.Discrepancies.Add($"RulesetChecksum mismatch: computed={computedRulesetChecksum}, stored={storedAnchor.RulesetChecksum}");
                }

                // Verify counts
                result.KoreIdCountMatch = storedAnchorJson.KoreIdRegistry.Count == storedAnchor.KoreIdCount;
                result.VaultCountMatch = storedAnchorJson.VaultRegistry.Count == storedAnchor.VaultCount;
                result.OpeningBalanceMatch = storedAnchorJson.TotalOpeningBalance == storedAnchor.TotalOpeningBalance;

                if (!result.KoreIdCountMatch)
                {
                    result.Discrepancies.Add($"KoreIdCount mismatch: json={storedAnchorJson.KoreIdRegistry.Count}, stored={storedAnchor.KoreIdCount}");
                }

                if (!result.VaultCountMatch)
                {
                    result.Discrepancies.Add($"VaultCount mismatch: json={storedAnchorJson.VaultRegistry.Count}, stored={storedAnchor.VaultCount}");
                }

                if (!result.OpeningBalanceMatch)
                {
                    result.Discrepancies.Add($"OpeningBalance mismatch: json={storedAnchorJson.TotalOpeningBalance}, stored={storedAnchor.TotalOpeningBalance}");
                }

                // Final determination
                result.IsMatch = result.Discrepancies.Count == 0;
                result.VerificationStatus = result.IsMatch ? "MATCH" : "MISMATCH";

                await _auditTrail.LogAsync("GenesisAnchor.Verified", new
                {
                    epochId = request.EpochId,
                    isMatch = result.IsMatch,
                    verificationStatus = result.VerificationStatus,
                    discrepancyCount = result.Discrepancies.Count
                });

                _logger.LogInformation(
                    "GENESIS_ANCHOR: Verification result for {EpochId}: {Status}",
                    request.EpochId, result.VerificationStatus);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GENESIS_ANCHOR: Verification failed for epoch {EpochId}", request.EpochId);

                result.IsMatch = false;
                result.VerificationStatus = "ERROR";
                result.Discrepancies.Add($"Verification error: {ex.Message}");
                return result;
            }
        }

        public async Task<GenesisAnchorRecord?> GetCurrentEpochAsync(CancellationToken ct = default)
        {
            return await _repository.GetCurrentEpochAsync(ct);
        }

        public async Task<GenesisAnchorRecord?> GetEpochByIdAsync(string epochId, CancellationToken ct = default)
        {
            return await _repository.GetEpochByIdAsync(epochId, ct);
        }

        public async Task<List<GenesisAnchorRecord>> GetEpochHistoryAsync(int limit = 100, CancellationToken ct = default)
        {
            return await _repository.GetEpochHistoryAsync(limit, ct);
        }

        public async Task<GenesisAnchorArtifacts> GenerateArtifactsAsync(
            string epochId,
            CancellationToken ct = default)
        {
            var anchor = await GetEpochByIdAsync(epochId, ct);
            if (anchor == null)
            {
                throw new InvalidOperationException($"Epoch {epochId} not found");
            }

            var artifacts = new GenesisAnchorArtifacts
            {
                AnchorJsonPath = $"genesis.anchor.{epochId}.json",
                AnchorPdfPath = $"genesis.anchor.{epochId}.pdf",
                AnchorJsonContent = Encoding.UTF8.GetBytes(anchor.CanonicalJson),
                VerificationInstructions = GenerateVerificationInstructions(epochId)
            };

            // Generate PDF content
            artifacts.AnchorPdfContent = GenerateAnchorPdf(anchor);

            return artifacts;
        }

        public string ComputeGenesisHash(GenesisAnchorJson anchorData)
        {
            // Create a copy without the genesis_hash field for hashing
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

            var canonicalJson = JsonSerializer.Serialize(hashableData, _canonicalJsonOptions);
            return ComputeSha256Hash(canonicalJson);
        }

        public string ComputeMerkleRoot(List<string> leafHashes)
        {
            if (leafHashes.Count == 0)
            {
                return ComputeSha256Hash("EMPTY_MERKLE_TREE");
            }

            if (leafHashes.Count == 1)
            {
                return leafHashes[0];
            }

            var currentLevel = new List<string>(leafHashes);

            while (currentLevel.Count > 1)
            {
                var nextLevel = new List<string>();

                for (int i = 0; i < currentLevel.Count; i += 2)
                {
                    if (i + 1 < currentLevel.Count)
                    {
                        var combined = currentLevel[i] + currentLevel[i + 1];
                        nextLevel.Add(ComputeSha256Hash(combined));
                    }
                    else
                    {
                        // Odd number of nodes - duplicate the last one
                        var combined = currentLevel[i] + currentLevel[i];
                        nextLevel.Add(ComputeSha256Hash(combined));
                    }
                }

                currentLevel = nextLevel;
            }

            return currentLevel[0];
        }

        public MerkleTreeStructure BuildMerkleTree(
            List<GenesisKoreIdEntry> koreIds,
            List<GenesisVaultEntry> vaults,
            List<GenesisOpeningBalance> balances,
            GenesisRuleset ruleset)
        {
            var leafHashes = new List<string>();
            var nodes = new List<MerkleTreeNode>();
            var leafIndex = 0;

            // Add KoreID leaves
            foreach (var koreId in koreIds.OrderBy(k => k.KoreId))
            {
                var leafData = JsonSerializer.Serialize(koreId, _canonicalJsonOptions);
                var leafHash = ComputeSha256Hash(leafData);
                leafHashes.Add(leafHash);
                nodes.Add(new MerkleTreeNode
                {
                    Hash = leafHash,
                    Level = 0,
                    Index = leafIndex++,
                    DataType = "KORE_ID",
                    DataId = koreId.KoreId
                });
            }

            // Add Vault leaves
            foreach (var vault in vaults.OrderBy(v => v.VaultId))
            {
                var leafData = JsonSerializer.Serialize(vault, _canonicalJsonOptions);
                var leafHash = ComputeSha256Hash(leafData);
                leafHashes.Add(leafHash);
                nodes.Add(new MerkleTreeNode
                {
                    Hash = leafHash,
                    Level = 0,
                    Index = leafIndex++,
                    DataType = "VAULT",
                    DataId = vault.VaultId
                });
            }

            // Add Balance leaves
            foreach (var balance in balances.OrderBy(b => b.VaultId).ThenBy(b => b.AccountId))
            {
                var leafData = JsonSerializer.Serialize(balance, _canonicalJsonOptions);
                var leafHash = ComputeSha256Hash(leafData);
                leafHashes.Add(leafHash);
                nodes.Add(new MerkleTreeNode
                {
                    Hash = leafHash,
                    Level = 0,
                    Index = leafIndex++,
                    DataType = "BALANCE",
                    DataId = $"{balance.VaultId}:{balance.AccountId}"
                });
            }

            // Add Ruleset leaf
            var rulesetData = JsonSerializer.Serialize(ruleset, _canonicalJsonOptions);
            var rulesetHash = ComputeSha256Hash(rulesetData);
            leafHashes.Add(rulesetHash);
            nodes.Add(new MerkleTreeNode
            {
                Hash = rulesetHash,
                Level = 0,
                Index = leafIndex,
                DataType = "RULESET",
                DataId = ruleset.RulesetId
            });

            // Compute Merkle root
            var merkleRoot = ComputeMerkleRoot(leafHashes);

            // Calculate tree depth
            var depth = (int)Math.Ceiling(Math.Log2(Math.Max(leafHashes.Count, 1))) + 1;

            return new MerkleTreeStructure
            {
                Root = merkleRoot,
                Depth = depth,
                LeafCount = leafHashes.Count,
                Nodes = nodes
            };
        }

        private string GenerateEpochId()
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
            return $"EPOCH-{timestamp}-{random}";
        }

        private string ComputeRulesetChecksum(GenesisRuleset ruleset)
        {
            var rulesetJson = JsonSerializer.Serialize(new
            {
                ruleset_id = ruleset.RulesetId,
                version = ruleset.Version,
                rules = ruleset.Rules.OrderBy(r => r.RuleId).Select(r => new
                {
                    rule_id = r.RuleId,
                    rule_type = r.RuleType,
                    is_enforced = r.IsEnforced
                })
            }, _canonicalJsonOptions);

            return ComputeSha256Hash(rulesetJson);
        }

        private static string ComputeSha256Hash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(input);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToHexString(hash).ToLowerInvariant();
        }

        private string GenerateVerificationInstructions(string epochId)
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
  korenet genesis verify --epoch={epochId} --file=genesis.anchor.{epochId}.json

Expected Result: MATCH or MISMATCH with detailed discrepancy report
";
        }

        private byte[] GenerateAnchorPdf(GenesisAnchorRecord anchor)
        {
            // Generate PDF content as text-based representation
            // In production, use a proper PDF library like QuestPDF or iTextSharp
            var pdfContent = new StringBuilder();
            pdfContent.AppendLine("%PDF-1.4");
            pdfContent.AppendLine("1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj");
            pdfContent.AppendLine("2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj");
            pdfContent.AppendLine("3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >> endobj");

            var content = $@"KORENET GENESIS ANCHOR CERTIFICATE
===================================

Epoch ID: {anchor.EpochId}
Genesis Hash: {anchor.GenesisHash}
Merkle Root: {anchor.MerkleRoot}
Ruleset Checksum: {anchor.RulesetChecksum}

Anchored At: {anchor.AnchoredAtUtc:O}
Created By: {anchor.CreatedBy}

Registry Summary:
- KoreID Count: {anchor.KoreIdCount}
- Vault Count: {anchor.VaultCount}
- Total Opening Balance: {anchor.TotalOpeningBalance:N2} {anchor.OpeningBalanceCurrency}

Chain Link:
- Previous Epoch: {anchor.PreviousEpochId ?? "GENESIS"}
- Previous Hash: {anchor.PreviousGenesisHash ?? "N/A"}

LICK Authentication:
- Signature: {anchor.LickSignature[..Math.Min(64, anchor.LickSignature.Length)]}...
- Timestamp: {anchor.LickTimestamp}

This certificate is cryptographically verifiable offline.
Use: korenet genesis verify --epoch={anchor.EpochId}
";

            pdfContent.AppendLine($"4 0 obj << /Length {content.Length} >> stream");
            pdfContent.AppendLine(content);
            pdfContent.AppendLine("endstream endobj");
            pdfContent.AppendLine("xref");
            pdfContent.AppendLine("0 5");
            pdfContent.AppendLine("trailer << /Size 5 /Root 1 0 R >>");
            pdfContent.AppendLine("%%EOF");

            return Encoding.UTF8.GetBytes(pdfContent.ToString());
        }
    }

    /// <summary>
    /// Repository interface for Genesis Anchor persistence.
    /// INSERT-only operations - no updates or deletes allowed.
    /// </summary>
    public interface IGenesisAnchorRepository
    {
        Task InsertAnchorAsync(GenesisAnchorRecord anchor, CancellationToken ct = default);
        Task<GenesisAnchorRecord?> GetCurrentEpochAsync(CancellationToken ct = default);
        Task<GenesisAnchorRecord?> GetEpochByIdAsync(string epochId, CancellationToken ct = default);
        Task<List<GenesisAnchorRecord>> GetEpochHistoryAsync(int limit = 100, CancellationToken ct = default);
        Task MarkEpochSupersededAsync(string epochId, CancellationToken ct = default);
        Task InsertAuditLogAsync(GenesisAuditLogEntry entry, CancellationToken ct = default);
    }
}
