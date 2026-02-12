using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace Common.Fabric.KoreChain.BeneficiaryAck
{
    /// <summary>
    /// Production-ready beneficiary acknowledgment service using KoreChain blockchain integration.
    /// Handles normal ACK flows (beneficiary-signed) and forced ACK flows (operator override).
    
    /// </summary>
    public class BeneficiaryAckService : IBeneficiaryAckService
    {
        private readonly ILogger<BeneficiaryAckService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreChainClient _koreChainClient;
        private readonly IAckPolicyEngine _policyEngine;
        private readonly IAckAuditService _ackAuditService;
        private readonly IKoreIdService _koreIdService;
        private readonly AckOrchestratorConfig _config;

        private readonly Dictionary<string, KoreTxAckRecord> _txRecords = new();

        public BeneficiaryAckService(
            ILogger<BeneficiaryAckService> logger,
            IAuditTrail auditTrail,
            IKoreChainClient koreChainClient,
            IAckPolicyEngine policyEngine,
            IAckAuditService ackAuditService,
            IKoreIdService koreIdService,
            IOptions<AckOrchestratorConfig> config)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreChainClient = koreChainClient;
            _policyEngine = policyEngine;
            _ackAuditService = ackAuditService;
            _koreIdService = koreIdService;
            _config = config.Value;
        }

        public async Task<BeneficiaryAckResult> CreateTxAsync(
            CreateTxAckRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Creating TX ACK record for TxId {TxId}, KoreId {KoreId}, Beneficiary {Beneficiary}",
                    request.TxId, request.KoreId, request.Beneficiary);

                var txId = string.IsNullOrEmpty(request.TxId)
                    ? GenerateTxId(request.KoreId)
                    : request.TxId;

                var record = new KoreTxAckRecord
                {
                    TxId = txId,
                    KoreId = request.KoreId,
                    Uetr = request.Uetr,
                    Trn = request.Trn,
                    Sender = request.Sender,
                    Beneficiary = request.Beneficiary,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Status = TxStatus.INIT,
                    BeneficiaryAck = false,
                    AckVisible = false,
                    AckEvidenceHash = string.Empty,
                    AckMethod = AckMethod.NONE,
                    AckSignedBy = string.Empty,
                    CreatedAt = DateTime.UtcNow,
                    UpdatedAt = DateTime.UtcNow
                };

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("tx_creation", $"korechain://tx/{txId}", GenerateHash($"create-{txId}")),
                    ("sender", $"address://{request.Sender}", GenerateHash(request.Sender)),
                    ("beneficiary", $"address://{request.Beneficiary}", GenerateHash(request.Beneficiary)),
                    ("amount", $"amount://{request.Amount}/{request.Currency}", GenerateHash($"{request.Amount}{request.Currency}"))
                };

                var anchorRequest = new AnchorRequest(
                    request.Uetr,
                    $"PID-TX-{DateTime.UtcNow:yyyyMMddHHmmss}-{txId[^8..]}",
                    request.KoreId,
                    artifacts);

                var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

                _txRecords[txId] = record;

                await _auditTrail.LogAsync("TxAckRecordCreated", new
                {
                    txId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    sender = request.Sender,
                    beneficiary = request.Beneficiary,
                    amount = request.Amount,
                    currency = request.Currency,
                    anchorHash = anchorResult.AnchorHash,
                    transactionHash = anchorResult.TxId,
                    network = anchorResult.Network
                });

                _logger.LogInformation(
                    "TX ACK record created: TxId {TxId}, AnchorHash {AnchorHash}",
                    txId, anchorResult.AnchorHash);

                return new BeneficiaryAckResult
                {
                    Success = true,
                    TxId = txId,
                    TransactionHash = anchorResult.TxId,
                    AuditId = request.KoreId,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create TX ACK record for KoreId {KoreId}", request.KoreId);
                return new BeneficiaryAckResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<BeneficiaryAckResult> SetBeneficiaryAckAsync(
            SetBeneficiaryAckRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Setting beneficiary ACK for TxId {TxId}, Method {Method}, Signer {Signer}",
                    request.TxId, request.Method, request.Signer);

                if (!_txRecords.TryGetValue(request.TxId, out var record))
                {
                    return new BeneficiaryAckResult
                    {
                        Success = false,
                        TxId = request.TxId,
                        ErrorMessage = $"Transaction {request.TxId} not found"
                    };
                }

                if (record.BeneficiaryAck)
                {
                    return new BeneficiaryAckResult
                    {
                        Success = false,
                        TxId = request.TxId,
                        ErrorMessage = $"Transaction {request.TxId} already has beneficiary ACK"
                    };
                }

                var evidenceJson = JsonSerializer.Serialize(request.Evidence, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });
                var evidenceHash = string.IsNullOrEmpty(request.EvidenceHash)
                    ? GenerateHash(evidenceJson)
                    : request.EvidenceHash;

                var auditDoc = new AckAuditDocument
                {
                    TxId = request.TxId,
                    Uetr = record.Uetr,
                    KoreId = record.KoreId,
                    Ack = new AckDetails
                    {
                        Visible = true,
                        Method = request.Method.ToString(),
                        Evidence = request.Evidence,
                        MadeVisibleAt = DateTime.UtcNow,
                        MadeVisibleBy = request.Signer,
                        Approval = new AckApproval { Required = false }
                    },
                    CreatedAt = DateTime.UtcNow
                };

                var storageResult = await _ackAuditService.StoreEvidenceAsync(auditDoc, ct);

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("beneficiary_ack", $"korechain://tx/{request.TxId}/ack", GenerateHash($"ack-{request.TxId}")),
                    ("evidence_hash", $"hash://{evidenceHash}", evidenceHash),
                    ("signer", $"address://{request.Signer}", GenerateHash(request.Signer)),
                    ("method", $"method://{request.Method}", GenerateHash(request.Method.ToString()))
                };

                var anchorRequest = new AnchorRequest(
                    record.Uetr,
                    $"PID-ACK-{DateTime.UtcNow:yyyyMMddHHmmss}-{request.TxId[^8..]}",
                    record.KoreId,
                    artifacts);

                var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

                record.BeneficiaryAck = true;
                record.AckVisible = true;
                record.AckEvidenceHash = evidenceHash;
                record.AckTimestamp = DateTime.UtcNow;
                record.AckMethod = request.Method;
                record.AckSignedBy = request.Signer;
                record.UpdatedAt = DateTime.UtcNow;

                await _koreChainClient.BroadcastAsync(
                    record.KoreId,
                    record.Uetr,
                    $"PID-ACK-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    anchorResult.TxId,
                    ct);

                await _auditTrail.LogAsync("BeneficiaryAckSet", new
                {
                    txId = request.TxId,
                    koreId = record.KoreId,
                    uetr = record.Uetr,
                    signer = request.Signer,
                    method = request.Method.ToString(),
                    evidenceHash,
                    anchorHash = anchorResult.AnchorHash,
                    transactionHash = anchorResult.TxId,
                    network = anchorResult.Network,
                    storageUri = storageResult.StorageUri
                });

                _logger.LogInformation(
                    "Beneficiary ACK set for TxId {TxId}: Method {Method}, Signer {Signer}, TxHash {TxHash}",
                    request.TxId, request.Method, request.Signer, anchorResult.TxId);

                return new BeneficiaryAckResult
                {
                    Success = true,
                    TxId = request.TxId,
                    TransactionHash = anchorResult.TxId,
                    AuditId = storageResult.AuditId,
                    EvidenceHash = evidenceHash,
                    Method = request.Method,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to set beneficiary ACK for TxId {TxId}", request.TxId);
                return new BeneficiaryAckResult
                {
                    Success = false,
                    TxId = request.TxId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ForceAckResult> ForceBeneficiaryAckAsync(
            ForceAckRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Force ACK requested for TxId {TxId} by Operator {Operator}, Reason: {Reason}",
                    request.TxId, request.Operator, request.Reason);

                if (!_txRecords.TryGetValue(request.TxId, out var record))
                {
                    return new ForceAckResult
                    {
                        Success = false,
                        TxId = request.TxId,
                        ErrorMessage = $"Transaction {request.TxId} not found"
                    };
                }

                if (record.BeneficiaryAck)
                {
                    return new ForceAckResult
                    {
                        Success = false,
                        TxId = request.TxId,
                        ErrorMessage = $"Transaction {request.TxId} already has beneficiary ACK"
                    };
                }

                var policyRequest = new ForceAckPolicyRequest
                {
                    RequestId = _koreIdService.GenerateKoreId(KoreIdType.Transaction),
                    TxId = request.TxId,
                    KoreId = record.KoreId,
                    Operator = request.Operator,
                    Reason = request.Reason,
                    EvidenceHash = request.EvidenceHash,
                    RequestedAt = DateTime.UtcNow,
                    Approvals = request.Approvals,
                    RequiredApprovals = _config.ForcePolicy.RequiredApprovals,
                    RequiredApprovers = _config.ForcePolicy.Approvers
                };

                var canForce = await _policyEngine.ValidateForceAckAsync(policyRequest, ct);
                if (!canForce.IsApproved)
                {
                    _logger.LogWarning(
                        "Force ACK denied for TxId {TxId}: {Reason}",
                        request.TxId, canForce.DenialReason);

                    return new ForceAckResult
                    {
                        Success = false,
                        TxId = request.TxId,
                        ErrorMessage = $"Force ACK not approved: {canForce.DenialReason}"
                    };
                }

                var evidenceJson = JsonSerializer.Serialize(request.Evidence, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });
                var evidenceHash = string.IsNullOrEmpty(request.EvidenceHash)
                    ? GenerateHash(evidenceJson)
                    : request.EvidenceHash;

                var auditDoc = new AckAuditDocument
                {
                    TxId = request.TxId,
                    Uetr = record.Uetr,
                    KoreId = record.KoreId,
                    Ack = new AckDetails
                    {
                        Visible = true,
                        Method = AckMethod.OPERATOR_OVERRIDE.ToString(),
                        Evidence = request.Evidence,
                        MadeVisibleAt = DateTime.UtcNow,
                        MadeVisibleBy = $"operator:{request.Operator}",
                        Approval = new AckApproval
                        {
                            Required = true,
                            Approvals = request.Approvals,
                            Threshold = _config.ForcePolicy.RequiredApprovals
                        }
                    },
                    CreatedAt = DateTime.UtcNow
                };

                var storageResult = await _ackAuditService.StoreEvidenceAsync(auditDoc, ct);

                var approverAddresses = request.Approvals.Select(a => a.Approver).ToList();
                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("force_ack", $"korechain://tx/{request.TxId}/force-ack", GenerateHash($"force-{request.TxId}")),
                    ("evidence_hash", $"hash://{evidenceHash}", evidenceHash),
                    ("operator", $"operator://{request.Operator}", GenerateHash(request.Operator)),
                    ("reason", $"reason://{request.Reason}", GenerateHash(request.Reason)),
                    ("approvals", $"approvals://{string.Join(",", approverAddresses)}", GenerateHash(string.Join(",", approverAddresses)))
                };

                var anchorRequest = new AnchorRequest(
                    record.Uetr,
                    $"PID-FORCE-{DateTime.UtcNow:yyyyMMddHHmmss}-{request.TxId[^8..]}",
                    record.KoreId,
                    artifacts);

                var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

                record.BeneficiaryAck = true;
                record.AckVisible = true;
                record.AckEvidenceHash = evidenceHash;
                record.AckTimestamp = DateTime.UtcNow;
                record.AckMethod = AckMethod.OPERATOR_OVERRIDE;
                record.AckSignedBy = request.Operator;
                record.UpdatedAt = DateTime.UtcNow;

                await _koreChainClient.BroadcastAsync(
                    record.KoreId,
                    record.Uetr,
                    $"PID-FORCE-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    anchorResult.TxId,
                    ct);

                await _auditTrail.LogAsync("BeneficiaryAckForced", new
                {
                    txId = request.TxId,
                    koreId = record.KoreId,
                    uetr = record.Uetr,
                    forcedBy = request.Operator,
                    reason = request.Reason,
                    evidenceHash,
                    approvers = approverAddresses,
                    anchorHash = anchorResult.AnchorHash,
                    transactionHash = anchorResult.TxId,
                    network = anchorResult.Network,
                    storageUri = storageResult.StorageUri
                });

                _logger.LogWarning(
                    "Beneficiary ACK FORCED for TxId {TxId}: Operator {Operator}, Approvers {Approvers}, TxHash {TxHash}",
                    request.TxId, request.Operator, string.Join(", ", approverAddresses), anchorResult.TxId);

                return new ForceAckResult
                {
                    Success = true,
                    TxId = request.TxId,
                    TransactionHash = anchorResult.TxId,
                    AuditId = storageResult.AuditId,
                    EvidenceHash = evidenceHash,
                    ForcedBy = request.Operator,
                    Approvers = approverAddresses,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to force beneficiary ACK for TxId {TxId}", request.TxId);
                return new ForceAckResult
                {
                    Success = false,
                    TxId = request.TxId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<AckStatusResult> GetAckStatusAsync(string txId, CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            if (!_txRecords.TryGetValue(txId, out var record))
            {
                return new AckStatusResult
                {
                    TxId = txId,
                    TxStatus = TxStatus.INIT
                };
            }

            return MapToStatusResult(record);
        }

        public async Task<AckStatusResult> GetAckStatusByKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var record = _txRecords.Values.FirstOrDefault(r => r.KoreId == koreId);
            if (record == null)
            {
                return new AckStatusResult { KoreId = koreId, TxStatus = TxStatus.INIT };
            }

            return MapToStatusResult(record);
        }

        public async Task<AckStatusResult> GetAckStatusByUetrAsync(string uetr, CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var record = _txRecords.Values.FirstOrDefault(r => r.Uetr == uetr);
            if (record == null)
            {
                return new AckStatusResult { Uetr = uetr, TxStatus = TxStatus.INIT };
            }

            return MapToStatusResult(record);
        }

        public async Task<BeneficiaryAckResult> RevealAckAsync(
            string txId,
            string operatorId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Revealing ACK for TxId {TxId} by Operator {Operator}",
                    txId, operatorId);

                if (!_txRecords.TryGetValue(txId, out var record))
                {
                    return new BeneficiaryAckResult
                    {
                        Success = false,
                        TxId = txId,
                        ErrorMessage = $"Transaction {txId} not found"
                    };
                }

                if (!record.BeneficiaryAck)
                {
                    return new BeneficiaryAckResult
                    {
                        Success = false,
                        TxId = txId,
                        ErrorMessage = $"Transaction {txId} has no ACK to reveal"
                    };
                }

                if (record.AckVisible)
                {
                    return new BeneficiaryAckResult
                    {
                        Success = true,
                        TxId = txId,
                        EvidenceHash = record.AckEvidenceHash,
                        Method = record.AckMethod,
                        Timestamp = record.AckTimestamp
                    };
                }

                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("reveal_ack", $"korechain://tx/{txId}/reveal", GenerateHash($"reveal-{txId}")),
                    ("revealed_by", $"operator://{operatorId}", GenerateHash(operatorId))
                };

                var anchorRequest = new AnchorRequest(
                    record.Uetr,
                    $"PID-REVEAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{txId[^8..]}",
                    record.KoreId,
                    artifacts);

                var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

                record.AckVisible = true;
                record.UpdatedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("BeneficiaryAckRevealed", new
                {
                    txId,
                    koreId = record.KoreId,
                    uetr = record.Uetr,
                    revealedBy = operatorId,
                    anchorHash = anchorResult.AnchorHash,
                    transactionHash = anchorResult.TxId
                });

                _logger.LogInformation(
                    "ACK revealed for TxId {TxId} by Operator {Operator}",
                    txId, operatorId);

                return new BeneficiaryAckResult
                {
                    Success = true,
                    TxId = txId,
                    TransactionHash = anchorResult.TxId,
                    EvidenceHash = record.AckEvidenceHash,
                    Method = record.AckMethod,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to reveal ACK for TxId {TxId}", txId);
                return new BeneficiaryAckResult
                {
                    Success = false,
                    TxId = txId,
                    ErrorMessage = ex.Message
                };
            }
        }

        private static AckStatusResult MapToStatusResult(KoreTxAckRecord record)
        {
            return new AckStatusResult
            {
                TxId = record.TxId,
                KoreId = record.KoreId,
                Uetr = record.Uetr,
                BeneficiaryAck = record.BeneficiaryAck,
                AckVisible = record.AckVisible,
                Method = record.AckMethod,
                AckSignedBy = record.AckSignedBy,
                AckTimestamp = record.AckTimestamp,
                EvidenceHash = record.AckEvidenceHash,
                TxStatus = record.Status
            };
        }

        private static string GenerateTxId(string koreId)
        {
            var hash = GenerateHash(koreId + DateTime.UtcNow.Ticks);
            return $"0x{hash[..64]}";
        }

        private static string GenerateHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hashBytes).ToLower();
        }
    }
}
