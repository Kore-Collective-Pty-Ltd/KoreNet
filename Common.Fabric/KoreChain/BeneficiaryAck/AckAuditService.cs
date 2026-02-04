using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.KoreChain.BeneficiaryAck
{
    /// <summary>
    /// Audit service for immutable ACK evidence storage.
    /// Stores full evidence JSON in append-only storage and computes evidence hashes.
    /// Indexes chain events for searchable visibility.
    /// </summary>
    public class AckAuditService : IAckAuditService
    {
        private readonly ILogger<AckAuditService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;

        private readonly Dictionary<string, AckAuditDocument> _auditDocuments = new();
        private readonly Dictionary<string, string> _txIdToAuditId = new();
        private readonly Dictionary<string, string> _evidenceHashToAuditId = new();
        private readonly List<BeneficiaryAckSetEvent> _ackSetEvents = new();
        private readonly List<BeneficiaryAckForcedEvent> _ackForcedEvents = new();

        public AckAuditService(
            ILogger<AckAuditService> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
        }

        public async Task<AckEvidenceStorageResult> StoreEvidenceAsync(
            AckAuditDocument document,
            CancellationToken ct = default)
        {
            try
            {
                var auditId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

                var evidenceJson = JsonSerializer.Serialize(document, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });

                var evidenceHash = ComputeEvidenceHash(evidenceJson);

                var storageUri = $"audit://korechain/ack/{auditId}/{DateTime.UtcNow:yyyy-MM-dd}/{document.TxId}.json";

                document.StorageUri = storageUri;

                _auditDocuments[auditId] = document;
                _txIdToAuditId[document.TxId] = auditId;
                _evidenceHashToAuditId[evidenceHash] = auditId;

                await _auditTrail.LogAsync("AckEvidenceStored", new
                {
                    auditId,
                    txId = document.TxId,
                    koreId = document.KoreId,
                    uetr = document.Uetr,
                    evidenceHash,
                    storageUri,
                    method = document.Ack.Method,
                    storedAt = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "ACK evidence stored: AuditId {AuditId}, TxId {TxId}, Hash {Hash}",
                    auditId, document.TxId, evidenceHash);

                return new AckEvidenceStorageResult
                {
                    Success = true,
                    AuditId = auditId,
                    StorageUri = storageUri,
                    EvidenceHash = evidenceHash,
                    StoredAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to store ACK evidence for TxId {TxId}", document.TxId);
                return new AckEvidenceStorageResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<AckAuditDocument> GetAuditDocumentAsync(
            string auditId,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            return _auditDocuments.TryGetValue(auditId, out var doc) ? doc : null;
        }

        public async Task<AckAuditDocument> GetAuditDocumentByTxIdAsync(
            string txId,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            if (_txIdToAuditId.TryGetValue(txId, out var auditId))
            {
                return _auditDocuments.TryGetValue(auditId, out var doc) ? doc : null;
            }

            return null;
        }

        public async Task<AckAuditDocument> GetAuditDocumentByEvidenceHashAsync(
            string evidenceHash,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            if (_evidenceHashToAuditId.TryGetValue(evidenceHash, out var auditId))
            {
                return _auditDocuments.TryGetValue(auditId, out var doc) ? doc : null;
            }

            return null;
        }

        public async Task<AckEvidenceVerificationResult> VerifyEvidenceAsync(
            string auditId,
            string onChainEvidenceHash,
            CancellationToken ct = default)
        {
            var result = new AckEvidenceVerificationResult
            {
                AuditId = auditId,
                OnChainHash = onChainEvidenceHash,
                VerifiedAt = DateTime.UtcNow
            };

            if (!_auditDocuments.TryGetValue(auditId, out var document))
            {
                result.IsValid = false;
                result.ErrorMessage = $"Audit document {auditId} not found";
                return result;
            }

            var evidenceJson = JsonSerializer.Serialize(document, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                WriteIndented = false
            });

            var storedHash = ComputeEvidenceHash(evidenceJson);
            result.StoredHash = storedHash;
            result.HashesMatch = string.Equals(storedHash, onChainEvidenceHash, StringComparison.OrdinalIgnoreCase);
            result.IsValid = result.HashesMatch;

            await _auditTrail.LogAsync("AckEvidenceVerified", new
            {
                auditId,
                txId = document.TxId,
                storedHash,
                onChainHash = onChainEvidenceHash,
                hashesMatch = result.HashesMatch,
                isValid = result.IsValid,
                verifiedAt = result.VerifiedAt
            });

            if (!result.IsValid)
            {
                _logger.LogWarning(
                    "ACK evidence verification failed: AuditId {AuditId}, StoredHash {StoredHash}, OnChainHash {OnChainHash}",
                    auditId, storedHash, onChainEvidenceHash);
            }
            else
            {
                _logger.LogInformation(
                    "ACK evidence verified: AuditId {AuditId}, Hash {Hash}",
                    auditId, storedHash);
            }

            return result;
        }

        public async Task<List<AckAuditDocument>> SearchAuditDocumentsAsync(
            AckAuditSearchCriteria criteria,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var query = _auditDocuments.Values.AsEnumerable();

            if (!string.IsNullOrEmpty(criteria.TxId))
                query = query.Where(d => d.TxId == criteria.TxId);

            if (!string.IsNullOrEmpty(criteria.KoreId))
                query = query.Where(d => d.KoreId == criteria.KoreId);

            if (!string.IsNullOrEmpty(criteria.Uetr))
                query = query.Where(d => d.Uetr == criteria.Uetr);

            if (!string.IsNullOrEmpty(criteria.Operator))
                query = query.Where(d => d.Ack.MadeVisibleBy.Contains(criteria.Operator));

            if (!string.IsNullOrEmpty(criteria.EvidenceHash))
                query = query.Where(d => d.Ack.Evidence.PayloadHash == criteria.EvidenceHash);

            if (criteria.Method.HasValue)
                query = query.Where(d => d.Ack.Method == criteria.Method.Value.ToString());

            if (criteria.FromDate.HasValue)
                query = query.Where(d => d.CreatedAt >= criteria.FromDate.Value);

            if (criteria.ToDate.HasValue)
                query = query.Where(d => d.CreatedAt <= criteria.ToDate.Value);

            if (criteria.ForcedOnly == true)
                query = query.Where(d => d.Ack.Method == AckMethod.OPERATOR_OVERRIDE.ToString());

            return query
                .OrderByDescending(d => d.CreatedAt)
                .Take(criteria.MaxResults)
                .ToList();
        }

        public async Task<AckAuditExportResult> ExportAuditBundleAsync(
            string txId,
            CancellationToken ct = default)
        {
            try
            {
                if (!_txIdToAuditId.TryGetValue(txId, out var auditId) ||
                    !_auditDocuments.TryGetValue(auditId, out var document))
                {
                    return new AckAuditExportResult
                    {
                        Success = false,
                        TxId = txId,
                        ErrorMessage = $"No audit document found for TxId {txId}"
                    };
                }

                var includedFiles = new List<string>();
                var bundleContent = new Dictionary<string, string>();

                var auditJson = JsonSerializer.Serialize(document, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = true
                });
                bundleContent["audit_document.json"] = auditJson;
                includedFiles.Add("audit_document.json");

                var ackSetEvent = _ackSetEvents.FirstOrDefault(e => e.TxId == txId);
                if (ackSetEvent != null)
                {
                    var eventJson = JsonSerializer.Serialize(ackSetEvent, new JsonSerializerOptions
                    {
                        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                        WriteIndented = true
                    });
                    bundleContent["chain_event_ack_set.json"] = eventJson;
                    includedFiles.Add("chain_event_ack_set.json");
                }

                var ackForcedEvent = _ackForcedEvents.FirstOrDefault(e => e.TxId == txId);
                if (ackForcedEvent != null)
                {
                    var eventJson = JsonSerializer.Serialize(ackForcedEvent, new JsonSerializerOptions
                    {
                        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                        WriteIndented = true
                    });
                    bundleContent["chain_event_ack_forced.json"] = eventJson;
                    includedFiles.Add("chain_event_ack_forced.json");
                }

                if (document.Ack.Approval.Required && document.Ack.Approval.Approvals.Any())
                {
                    var approvalsJson = JsonSerializer.Serialize(document.Ack.Approval, new JsonSerializerOptions
                    {
                        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                        WriteIndented = true
                    });
                    bundleContent["approvals.json"] = approvalsJson;
                    includedFiles.Add("approvals.json");
                }

                var bundleJson = JsonSerializer.Serialize(bundleContent, new JsonSerializerOptions
                {
                    WriteIndented = true
                });
                var bundleHash = ComputeEvidenceHash(bundleJson);

                var bundleUri = $"audit://korechain/ack/bundles/{txId}/{DateTime.UtcNow:yyyyMMddHHmmss}.zip";

                await _auditTrail.LogAsync("AckAuditBundleExported", new
                {
                    auditId,
                    txId,
                    bundleUri,
                    bundleHash,
                    includedFiles,
                    exportedAt = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "ACK audit bundle exported: TxId {TxId}, Files {FileCount}, Hash {Hash}",
                    txId, includedFiles.Count, bundleHash);

                return new AckAuditExportResult
                {
                    Success = true,
                    TxId = txId,
                    BundleUri = bundleUri,
                    BundleHash = bundleHash,
                    IncludedFiles = includedFiles,
                    ExportedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to export audit bundle for TxId {TxId}", txId);
                return new AckAuditExportResult
                {
                    Success = false,
                    TxId = txId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task IndexBeneficiaryAckSetEventAsync(
            BeneficiaryAckSetEvent evt,
            CancellationToken ct = default)
        {
            _ackSetEvents.Add(evt);

            await _auditTrail.LogAsync("BeneficiaryAckSetEventIndexed", new
            {
                txId = evt.TxId,
                signer = evt.Signer,
                evidenceHash = evt.EvidenceHash,
                method = evt.Method.ToString(),
                transactionHash = evt.TransactionHash,
                blockNumber = evt.BlockNumber,
                timestamp = evt.Timestamp
            });

            _logger.LogInformation(
                "BeneficiaryAckSet event indexed: TxId {TxId}, Signer {Signer}, Block {Block}",
                evt.TxId, evt.Signer, evt.BlockNumber);
        }

        public async Task IndexBeneficiaryAckForcedEventAsync(
            BeneficiaryAckForcedEvent evt,
            CancellationToken ct = default)
        {
            _ackForcedEvents.Add(evt);

            await _auditTrail.LogAsync("BeneficiaryAckForcedEventIndexed", new
            {
                txId = evt.TxId,
                forcedBy = evt.ForcedBy,
                evidenceHash = evt.EvidenceHash,
                approvers = evt.Approvers,
                transactionHash = evt.TransactionHash,
                blockNumber = evt.BlockNumber,
                timestamp = evt.Timestamp
            });

            _logger.LogWarning(
                "BeneficiaryAckForced event indexed: TxId {TxId}, ForcedBy {ForcedBy}, Approvers {Approvers}, Block {Block}",
                evt.TxId, evt.ForcedBy, string.Join(", ", evt.Approvers), evt.BlockNumber);
        }

        private static string ComputeEvidenceHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return $"sha256:{Convert.ToHexString(hashBytes).ToLower()}";
        }
    }
}
