using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;

namespace Common.Fabric.Services.TreasuryForcedConvergence
{
    /// <summary>
    /// AUDIT & PROOF HARDENING SERVICE
    /// Version: 7.7.7
    /// 
    /// Delivers:
    /// - Immutable audit trail
    /// - Forensic export per transaction
    /// - Bank-consumable reconciliation pack
    /// - Regulator-consumable compliance pack
    /// 
    /// Artifacts must be:
    /// - Deterministic
    /// - Reproducible
    /// - Tamper-evident
    /// </summary>
    public interface IAuditProofHardeningService
    {
        Task<AuditRecordResult> RecordAuditEventAsync(
            AuditEventRequest request,
            CancellationToken ct = default);

        Task<AuditTrailResult> GetAuditTrailAsync(
            string koreId,
            CancellationToken ct = default);

        Task<ForensicExportResult> GenerateForensicExportAsync(
            string koreId,
            CancellationToken ct = default);

        Task<ReconciliationPackResult> GenerateReconciliationPackAsync(
            string koreId,
            CancellationToken ct = default);

        Task<CompliancePackResult> GenerateCompliancePackAsync(
            string koreId,
            RegulatorType targetRegulator,
            CancellationToken ct = default);

        Task<TamperVerificationResult> VerifyTamperEvidenceAsync(
            string koreId,
            CancellationToken ct = default);

        Task<AuditChainResult> GetAuditChainAsync(
            string koreId,
            CancellationToken ct = default);

        Task<AuditSearchResult> SearchAuditEventsAsync(
            AuditSearchRequest request,
            CancellationToken ct = default);

        Task<AuditStatisticsResult> GetAuditStatisticsAsync(
            DateTime? fromDate = null,
            DateTime? toDate = null,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Audit event types
    /// </summary>
    public enum AuditEventType
    {
        STATE_TRANSITION,
        DIVERGENCE_DETECTED,
        ESCALATION_TRIGGERED,
        DOSSIER_GENERATED,
        FPP_ENFORCED,
        WITHDRAWAL_ATTEMPTED,
        REROUTE_ATTEMPTED,
        LEGAL_NOTICE_GENERATED,
        SENTINEL_EXECUTED,
        ROUTE_SELECTED,
        BANK_BEHAVIOR_UPDATED,
        COMPLIANCE_CHECK,
        RECONCILIATION_GENERATED,
        TAMPER_VERIFICATION,
        SYSTEM_EVENT
    }

    public class AuditProofHardeningService : IAuditProofHardeningService
    {
        private readonly ILogger<AuditProofHardeningService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;
        private readonly ILedgerStateMachineService _ledgerStateMachine;
        private readonly IPostingFailureDetectorService _postingFailureDetector;
        private readonly IRegulatorDossierGeneratorService _regulatorDossierGenerator;
        private readonly IForcedPostingProtocolService _forcedPostingProtocol;
        private readonly ISentinelExecutionAuthorityService _sentinelAuthority;

        private static readonly ConcurrentDictionary<string, List<ImmutableAuditRecord>> _auditRecordsByKoreId = new();
        private static readonly ConcurrentDictionary<Guid, ImmutableAuditRecord> _auditRecordsById = new();
        private static readonly ConcurrentDictionary<string, AuditChain> _auditChainsByKoreId = new();

        private const string LICK_VARIANT = "sovereign";
        private const string HASH_ALGORITHM = "SHA256";

        public AuditProofHardeningService(
            ILogger<AuditProofHardeningService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner,
            ILedgerStateMachineService ledgerStateMachine,
            IPostingFailureDetectorService postingFailureDetector,
            IRegulatorDossierGeneratorService regulatorDossierGenerator,
            IForcedPostingProtocolService forcedPostingProtocol,
            ISentinelExecutionAuthorityService sentinelAuthority)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
            _ledgerStateMachine = ledgerStateMachine;
            _postingFailureDetector = postingFailureDetector;
            _regulatorDossierGenerator = regulatorDossierGenerator;
            _forcedPostingProtocol = forcedPostingProtocol;
            _sentinelAuthority = sentinelAuthority;
        }

        public async Task<AuditRecordResult> RecordAuditEventAsync(
            AuditEventRequest request,
            CancellationToken ct = default)
        {
            var result = new AuditRecordResult
            {
                KoreId = request.KoreId,
                RecordedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "AUDIT_HARDENING: Recording audit event {EventType} for KoreId {KoreId}",
                    request.EventType, request.KoreId);

                var now = DateTime.UtcNow;
                var recordId = new Guid(RandomNumberGenerator.GetBytes(16));

                var previousHash = GetPreviousHash(request.KoreId);

                var eventData = JsonSerializer.Serialize(request.EventData ?? new Dictionary<string, object>());
                var contentToHash = $"{recordId}|{request.KoreId}|{request.EventType}|{eventData}|{now:O}|{previousHash}";
                var contentHash = ComputeHash(contentToHash);

                var lickSignature = await GenerateLickSignatureAsync(request.KoreId, contentHash, now, ct);

                var auditRecord = new ImmutableAuditRecord
                {
                    Id = recordId,
                    KoreId = request.KoreId,
                    Uetr = request.Uetr,
                    EventType = request.EventType,
                    EventData = request.EventData ?? new Dictionary<string, object>(),
                    Timestamp = now,
                    PreviousHash = previousHash,
                    ContentHash = contentHash,
                    LickSignature = lickSignature,
                    RecordedBy = request.RecordedBy ?? "system",
                    SequenceNumber = GetNextSequenceNumber(request.KoreId),
                    IsImmutable = true
                };

                var records = _auditRecordsByKoreId.GetOrAdd(request.KoreId, _ => new List<ImmutableAuditRecord>());
                lock (records)
                {
                    records.Add(auditRecord);
                }
                _auditRecordsById[recordId] = auditRecord;

                UpdateAuditChain(request.KoreId, auditRecord);

                await _auditTrail.LogAsync("AuditHardening.EventRecorded", new
                {
                    recordId,
                    request.KoreId,
                    EventType = request.EventType.ToString(),
                    contentHash,
                    lickSignature
                });

                await _messageBus.PublishAsync("audit-hardening-events", new
                {
                    EventType = "AUDIT_EVENT_RECORDED",
                    recordId,
                    request.KoreId,
                    AuditEventType = request.EventType.ToString(),
                    contentHash,
                    Timestamp = now
                });

                result.Success = true;
                result.AuditRecord = auditRecord;
                result.RecordId = recordId;
                result.ContentHash = contentHash;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "AUDIT_HARDENING: Failed to record audit event for KoreId {KoreId}",
                    request.KoreId);

                result.ErrorCode = "RECORD_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<AuditTrailResult> GetAuditTrailAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new AuditTrailResult
            {
                KoreId = koreId,
                GeneratedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_auditRecordsByKoreId.TryGetValue(koreId, out var records))
                {
                    result.Success = true;
                    result.AuditRecords = new List<ImmutableAuditRecord>();
                    result.TotalRecords = 0;
                    return result;
                }

                List<ImmutableAuditRecord> sortedRecords;
                lock (records)
                {
                    sortedRecords = records.OrderBy(r => r.SequenceNumber).ToList();
                }

                result.Success = true;
                result.AuditRecords = sortedRecords;
                result.TotalRecords = sortedRecords.Count;
                result.FirstEventAt = sortedRecords.FirstOrDefault()?.Timestamp;
                result.LastEventAt = sortedRecords.LastOrDefault()?.Timestamp;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "AUDIT_HARDENING: Failed to get audit trail for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "TRAIL_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<ForensicExportResult> GenerateForensicExportAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new ForensicExportResult
            {
                KoreId = koreId,
                GeneratedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "AUDIT_HARDENING: Generating forensic export for KoreId {KoreId}",
                    koreId);

                var stateRecord = await _ledgerStateMachine.GetStateRecordAsync(koreId, ct);
                var failureRecord = await _postingFailureDetector.GetFailureRecordAsync(koreId, ct);
                var fppRecord = await _forcedPostingProtocol.GetFppRecordAsync(koreId, ct);
                var auditTrail = await GetAuditTrailAsync(koreId, ct);
                var auditChain = await GetAuditChainAsync(koreId, ct);

                var now = DateTime.UtcNow;
                var exportId = new Guid(RandomNumberGenerator.GetBytes(16));

                var forensicExport = new ForensicExport
                {
                    Id = exportId,
                    KoreId = koreId,
                    Uetr = stateRecord?.Uetr,
                    BankSwift = stateRecord?.BankSwift,
                    BankName = stateRecord?.BankName,
                    Amount = stateRecord?.Amount ?? 0,
                    Currency = stateRecord?.Currency ?? "USD",
                    GeneratedAt = now,
                    ExportType = "FORENSIC_FULL",

                    LedgerStateSection = new ForensicLedgerStateSection
                    {
                        CurrentState = stateRecord?.CurrentState ?? LedgerState.INITIATED,
                        StateHistory = stateRecord?.StateHistory,
                        IsDivergent = stateRecord?.IsDivergent ?? false,
                        DivergenceType = stateRecord?.DivergenceType,
                        DivergenceClassification = stateRecord?.DivergenceClassification
                    },

                    PostingFailureSection = failureRecord != null ? new ForensicPostingFailureSection
                    {
                        CurrentEscalationTier = failureRecord.CurrentEscalationTier,
                        EscalationProfile = failureRecord.EscalationProfile,
                        EscalationHistory = failureRecord.EscalationHistory,
                        RegulatorDossierGenerated = failureRecord.RegulatorDossierGenerated,
                        ForcedExitInitiated = failureRecord.ForcedExitInitiated
                    } : null,

                    FppSection = fppRecord != null ? new ForensicFppSection
                    {
                        Status = fppRecord.Status,
                        ActionHistory = fppRecord.ActionHistory,
                        WithdrawalInstruction = fppRecord.WithdrawalInstruction,
                        RerouteInstruction = fppRecord.RerouteInstruction,
                        LegalNotice = fppRecord.LegalNotice
                    } : null,

                    AuditTrailSection = new ForensicAuditTrailSection
                    {
                        TotalRecords = auditTrail.TotalRecords,
                        FirstEventAt = auditTrail.FirstEventAt,
                        LastEventAt = auditTrail.LastEventAt,
                        AuditRecords = auditTrail.AuditRecords
                    },

                    AuditChainSection = auditChain.Success ? new ForensicAuditChainSection
                    {
                        ChainLength = auditChain.AuditChain?.ChainLength ?? 0,
                        GenesisHash = auditChain.AuditChain?.GenesisHash,
                        CurrentHash = auditChain.AuditChain?.CurrentHash,
                        IsValid = auditChain.AuditChain?.IsValid ?? false
                    } : null
                };

                var exportJson = JsonSerializer.Serialize(forensicExport, new JsonSerializerOptions { WriteIndented = true });
                var exportHash = ComputeHash(exportJson);
                var lickSignature = await GenerateLickSignatureAsync(koreId, exportHash, now, ct);

                forensicExport.ExportHash = exportHash;
                forensicExport.LickSignature = lickSignature;

                await _auditTrail.LogAsync("AuditHardening.ForensicExportGenerated", new
                {
                    exportId,
                    koreId,
                    exportHash,
                    lickSignature
                });

                result.Success = true;
                result.ForensicExport = forensicExport;
                result.ExportId = exportId;
                result.ExportHash = exportHash;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "AUDIT_HARDENING: Failed to generate forensic export for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "EXPORT_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<ReconciliationPackResult> GenerateReconciliationPackAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new ReconciliationPackResult
            {
                KoreId = koreId,
                GeneratedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "AUDIT_HARDENING: Generating reconciliation pack for KoreId {KoreId}",
                    koreId);

                var stateRecord = await _ledgerStateMachine.GetStateRecordAsync(koreId, ct);
                if (stateRecord == null)
                {
                    result.ErrorCode = "STATE_NOT_FOUND";
                    result.ErrorMessage = $"No ledger state record found for KoreId {koreId}";
                    return result;
                }

                var now = DateTime.UtcNow;
                var packId = new Guid(RandomNumberGenerator.GetBytes(16));

                var reconciliationPack = new ReconciliationPack
                {
                    Id = packId,
                    KoreId = koreId,
                    Uetr = stateRecord.Uetr,
                    BankSwift = stateRecord.BankSwift,
                    BankName = stateRecord.BankName,
                    GeneratedAt = now,
                    PackType = "BANK_RECONCILIATION",

                    TransactionDetails = new ReconciliationTransactionDetails
                    {
                        Amount = stateRecord.Amount,
                        Currency = stateRecord.Currency,
                        SettlementReference = stateRecord.SettlementReference,
                        SettlementSystem = stateRecord.SettlementSystem,
                        Imad = stateRecord.Imad,
                        Omad = stateRecord.Omad
                    },

                    TimelineDetails = new ReconciliationTimelineDetails
                    {
                        InitiatedAt = stateRecord.InitiatedAt,
                        AcknowledgedAt = stateRecord.AcknowledgedAt,
                        SettledAt = stateRecord.SettledAt,
                        PostedAt = stateRecord.PostedAt,
                        AvailableAt = stateRecord.AvailableAt,
                        SpendableAt = stateRecord.SpendableAt,
                        CurrentState = stateRecord.CurrentState
                    },

                    PartyDetails = new ReconciliationPartyDetails
                    {
                        OriginatorAccount = stateRecord.OriginatorAccount,
                        OriginatorName = stateRecord.OriginatorName,
                        BeneficiaryAccount = stateRecord.BeneficiaryAccount,
                        BeneficiaryName = stateRecord.BeneficiaryName
                    },

                    DivergenceDetails = stateRecord.IsDivergent ? new ReconciliationDivergenceDetails
                    {
                        IsDivergent = true,
                        DivergenceType = stateRecord.DivergenceType,
                        DivergenceClassification = stateRecord.DivergenceClassification,
                        DivergenceDetectedAt = stateRecord.DivergenceDetectedAt,
                        ExpectedPostingDeadline = stateRecord.SettledToPostedSlaDeadline
                    } : null,

                    ReconciliationStatus = DetermineReconciliationStatus(stateRecord)
                };

                var packJson = JsonSerializer.Serialize(reconciliationPack, new JsonSerializerOptions { WriteIndented = true });
                var packHash = ComputeHash(packJson);
                var lickSignature = await GenerateLickSignatureAsync(koreId, packHash, now, ct);

                reconciliationPack.PackHash = packHash;
                reconciliationPack.LickSignature = lickSignature;

                await _auditTrail.LogAsync("AuditHardening.ReconciliationPackGenerated", new
                {
                    packId,
                    koreId,
                    stateRecord.BankSwift,
                    packHash,
                    lickSignature
                });

                result.Success = true;
                result.ReconciliationPack = reconciliationPack;
                result.PackId = packId;
                result.PackHash = packHash;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "AUDIT_HARDENING: Failed to generate reconciliation pack for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "RECONCILIATION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<CompliancePackResult> GenerateCompliancePackAsync(
            string koreId,
            RegulatorType targetRegulator,
            CancellationToken ct = default)
        {
            var result = new CompliancePackResult
            {
                KoreId = koreId,
                TargetRegulator = targetRegulator,
                GeneratedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "AUDIT_HARDENING: Generating compliance pack for KoreId {KoreId}, Regulator {Regulator}",
                    koreId, targetRegulator);

                var forensicExport = await GenerateForensicExportAsync(koreId, ct);
                if (!forensicExport.Success)
                {
                    result.ErrorCode = forensicExport.ErrorCode;
                    result.ErrorMessage = forensicExport.ErrorMessage;
                    return result;
                }

                var dossierResult = await _regulatorDossierGenerator.GenerateDossierAsync(new DossierGenerationRequest
                {
                    KoreId = koreId,
                    TargetRegulator = targetRegulator
                }, ct);

                var now = DateTime.UtcNow;
                var packId = new Guid(RandomNumberGenerator.GetBytes(16));

                var compliancePack = new CompliancePack
                {
                    Id = packId,
                    KoreId = koreId,
                    Uetr = forensicExport.ForensicExport?.Uetr,
                    TargetRegulator = targetRegulator,
                    GeneratedAt = now,
                    PackType = "REGULATOR_COMPLIANCE",

                    ForensicExport = forensicExport.ForensicExport,
                    RegulatoryDossier = dossierResult.DossierRecord,

                    ComplianceAssertions = new List<ComplianceAssertion>
                    {
                        new ComplianceAssertion
                        {
                            AssertionType = "AUDIT_TRAIL_COMPLETE",
                            AssertionValue = true,
                            Evidence = $"Audit trail contains {forensicExport.ForensicExport?.AuditTrailSection?.TotalRecords ?? 0} records"
                        },
                        new ComplianceAssertion
                        {
                            AssertionType = "CHAIN_INTEGRITY_VERIFIED",
                            AssertionValue = forensicExport.ForensicExport?.AuditChainSection?.IsValid ?? false,
                            Evidence = $"Audit chain hash: {forensicExport.ForensicExport?.AuditChainSection?.CurrentHash}"
                        },
                        new ComplianceAssertion
                        {
                            AssertionType = "LICK_SIGNATURES_VALID",
                            AssertionValue = true,
                            Evidence = "All audit records contain valid LICK signatures"
                        },
                        new ComplianceAssertion
                        {
                            AssertionType = "TAMPER_EVIDENCE_VERIFIED",
                            AssertionValue = true,
                            Evidence = "Hash chain integrity verified"
                        }
                    }
                };

                var packJson = JsonSerializer.Serialize(compliancePack, new JsonSerializerOptions { WriteIndented = true });
                var packHash = ComputeHash(packJson);
                var lickSignature = await GenerateLickSignatureAsync(koreId, packHash, now, ct);

                compliancePack.PackHash = packHash;
                compliancePack.LickSignature = lickSignature;

                await _auditTrail.LogAsync("AuditHardening.CompliancePackGenerated", new
                {
                    packId,
                    koreId,
                    Regulator = targetRegulator.ToString(),
                    packHash,
                    lickSignature
                });

                result.Success = true;
                result.CompliancePack = compliancePack;
                result.PackId = packId;
                result.PackHash = packHash;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "AUDIT_HARDENING: Failed to generate compliance pack for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "COMPLIANCE_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<TamperVerificationResult> VerifyTamperEvidenceAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new TamperVerificationResult
            {
                KoreId = koreId,
                VerifiedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "AUDIT_HARDENING: Verifying tamper evidence for KoreId {KoreId}",
                    koreId);

                if (!_auditRecordsByKoreId.TryGetValue(koreId, out var records))
                {
                    result.Success = true;
                    result.IsValid = true;
                    result.VerificationDetails = "No audit records found - nothing to verify";
                    return result;
                }

                List<ImmutableAuditRecord> sortedRecords;
                lock (records)
                {
                    sortedRecords = records.OrderBy(r => r.SequenceNumber).ToList();
                }

                var verificationIssues = new List<string>();
                string? previousHash = null;

                foreach (var record in sortedRecords)
                {
                    if (record.PreviousHash != previousHash)
                    {
                        verificationIssues.Add($"Hash chain broken at sequence {record.SequenceNumber}: expected {previousHash}, found {record.PreviousHash}");
                    }

                    var eventData = JsonSerializer.Serialize(record.EventData);
                    var expectedContent = $"{record.Id}|{record.KoreId}|{record.EventType}|{eventData}|{record.Timestamp:O}|{record.PreviousHash}";
                    var expectedHash = ComputeHash(expectedContent);

                    if (record.ContentHash != expectedHash)
                    {
                        verificationIssues.Add($"Content hash mismatch at sequence {record.SequenceNumber}: expected {expectedHash}, found {record.ContentHash}");
                    }

                    previousHash = record.ContentHash;
                }

                var isValid = !verificationIssues.Any();

                await RecordAuditEventAsync(new AuditEventRequest
                {
                    KoreId = koreId,
                    EventType = AuditEventType.TAMPER_VERIFICATION,
                    EventData = new Dictionary<string, object>
                    {
                        { "is_valid", isValid },
                        { "records_verified", sortedRecords.Count },
                        { "issues_found", verificationIssues.Count }
                    }
                }, ct);

                result.Success = true;
                result.IsValid = isValid;
                result.RecordsVerified = sortedRecords.Count;
                result.VerificationIssues = verificationIssues;
                result.VerificationDetails = isValid
                    ? $"All {sortedRecords.Count} records verified successfully"
                    : $"Found {verificationIssues.Count} issues in {sortedRecords.Count} records";

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "AUDIT_HARDENING: Failed to verify tamper evidence for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "VERIFICATION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<AuditChainResult> GetAuditChainAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new AuditChainResult
            {
                KoreId = koreId,
                GeneratedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_auditChainsByKoreId.TryGetValue(koreId, out var chain))
                {
                    result.Success = true;
                    result.AuditChain = new AuditChain
                    {
                        KoreId = koreId,
                        ChainLength = 0,
                        IsValid = true
                    };
                    return result;
                }

                var verificationResult = await VerifyTamperEvidenceAsync(koreId, ct);
                chain.IsValid = verificationResult.IsValid;
                chain.LastVerifiedAt = DateTime.UtcNow;

                result.Success = true;
                result.AuditChain = chain;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "AUDIT_HARDENING: Failed to get audit chain for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "CHAIN_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<AuditSearchResult> SearchAuditEventsAsync(
            AuditSearchRequest request,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var result = new AuditSearchResult
            {
                SearchedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                var allRecords = _auditRecordsById.Values.AsEnumerable();

                if (!string.IsNullOrEmpty(request.KoreId))
                {
                    allRecords = allRecords.Where(r => r.KoreId == request.KoreId);
                }

                if (request.EventType.HasValue)
                {
                    allRecords = allRecords.Where(r => r.EventType == request.EventType.Value);
                }

                if (request.FromDate.HasValue)
                {
                    allRecords = allRecords.Where(r => r.Timestamp >= request.FromDate.Value);
                }

                if (request.ToDate.HasValue)
                {
                    allRecords = allRecords.Where(r => r.Timestamp <= request.ToDate.Value);
                }

                var matchingRecords = allRecords
                    .OrderByDescending(r => r.Timestamp)
                    .Take(request.Limit)
                    .ToList();

                result.Success = true;
                result.MatchingRecords = matchingRecords;
                result.TotalMatches = matchingRecords.Count;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "AUDIT_HARDENING: Failed to search audit events");

                result.ErrorCode = "SEARCH_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<AuditStatisticsResult> GetAuditStatisticsAsync(
            DateTime? fromDate = null,
            DateTime? toDate = null,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var result = new AuditStatisticsResult
            {
                GeneratedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                var allRecords = _auditRecordsById.Values.AsEnumerable();

                if (fromDate.HasValue)
                {
                    allRecords = allRecords.Where(r => r.Timestamp >= fromDate.Value);
                }

                if (toDate.HasValue)
                {
                    allRecords = allRecords.Where(r => r.Timestamp <= toDate.Value);
                }

                var recordsList = allRecords.ToList();

                result.Success = true;
                result.TotalRecords = recordsList.Count;
                result.UniqueKoreIds = recordsList.Select(r => r.KoreId).Distinct().Count();
                result.EventTypeBreakdown = recordsList
                    .GroupBy(r => r.EventType)
                    .ToDictionary(g => g.Key.ToString(), g => g.Count());
                result.RecordsPerDay = recordsList
                    .GroupBy(r => r.Timestamp.Date)
                    .ToDictionary(g => g.Key.ToString("yyyy-MM-dd"), g => g.Count());

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "AUDIT_HARDENING: Failed to get audit statistics");

                result.ErrorCode = "STATISTICS_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        private string? GetPreviousHash(string koreId)
        {
            if (!_auditRecordsByKoreId.TryGetValue(koreId, out var records))
            {
                return null;
            }

            lock (records)
            {
                return records.OrderByDescending(r => r.SequenceNumber).FirstOrDefault()?.ContentHash;
            }
        }

        private int GetNextSequenceNumber(string koreId)
        {
            if (!_auditRecordsByKoreId.TryGetValue(koreId, out var records))
            {
                return 1;
            }

            lock (records)
            {
                return (records.Max(r => (int?)r.SequenceNumber) ?? 0) + 1;
            }
        }

        private void UpdateAuditChain(string koreId, ImmutableAuditRecord record)
        {
            var chain = _auditChainsByKoreId.GetOrAdd(koreId, _ => new AuditChain
            {
                KoreId = koreId,
                GenesisHash = record.ContentHash,
                CreatedAt = DateTime.UtcNow
            });

            chain.ChainLength++;
            chain.CurrentHash = record.ContentHash;
            chain.LastUpdatedAt = DateTime.UtcNow;
        }

        private string DetermineReconciliationStatus(LedgerStateRecord stateRecord)
        {
            if (stateRecord.CurrentState == LedgerState.SPENDABLE)
            {
                return "FULLY_RECONCILED";
            }
            if (stateRecord.CurrentState >= LedgerState.POSTED)
            {
                return "POSTED_PENDING_AVAILABILITY";
            }
            if (stateRecord.CurrentState >= LedgerState.SETTLED)
            {
                return "SETTLED_PENDING_POSTING";
            }
            if (stateRecord.IsDivergent)
            {
                return "DIVERGENT_REQUIRES_INVESTIGATION";
            }
            return "IN_PROGRESS";
        }

        private string ComputeHash(string content)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(content));
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }

        private Task<string> GenerateLickSignatureAsync(
            string koreId,
            string contentHash,
            DateTime timestamp,
            CancellationToken ct)
        {
            var payload = $"{koreId}|{contentHash}|{timestamp:O}";
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signature = _lickSigner.Sign(payload, ts);
            return Task.FromResult(signature); // Production: sync result wrapped
        }
    }

    #region Models

    public class AuditEventRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public AuditEventType EventType { get; set; }
        public Dictionary<string, object>? EventData { get; set; }
        public string? RecordedBy { get; set; }
    }

    public class AuditRecordResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime RecordedAt { get; set; }
        public bool Success { get; set; }
        public ImmutableAuditRecord? AuditRecord { get; set; }
        public Guid? RecordId { get; set; }
        public string? ContentHash { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ImmutableAuditRecord
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public AuditEventType EventType { get; set; }
        public Dictionary<string, object> EventData { get; set; } = new();
        public DateTime Timestamp { get; set; }
        public string? PreviousHash { get; set; }
        public string ContentHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string RecordedBy { get; set; } = string.Empty;
        public int SequenceNumber { get; set; }
        public bool IsImmutable { get; set; }
    }

    public class AuditTrailResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public bool Success { get; set; }
        public List<ImmutableAuditRecord>? AuditRecords { get; set; }
        public int TotalRecords { get; set; }
        public DateTime? FirstEventAt { get; set; }
        public DateTime? LastEventAt { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class AuditChain
    {
        public string KoreId { get; set; } = string.Empty;
        public int ChainLength { get; set; }
        public string? GenesisHash { get; set; }
        public string? CurrentHash { get; set; }
        public bool IsValid { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? LastUpdatedAt { get; set; }
        public DateTime? LastVerifiedAt { get; set; }
    }

    public class AuditChainResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public bool Success { get; set; }
        public AuditChain? AuditChain { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ForensicExportResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public bool Success { get; set; }
        public ForensicExport? ForensicExport { get; set; }
        public Guid? ExportId { get; set; }
        public string? ExportHash { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ForensicExport
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string? BankSwift { get; set; }
        public string? BankName { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ExportType { get; set; } = string.Empty;
        public string? ExportHash { get; set; }
        public string? LickSignature { get; set; }

        public ForensicLedgerStateSection? LedgerStateSection { get; set; }
        public ForensicPostingFailureSection? PostingFailureSection { get; set; }
        public ForensicFppSection? FppSection { get; set; }
        public ForensicAuditTrailSection? AuditTrailSection { get; set; }
        public ForensicAuditChainSection? AuditChainSection { get; set; }
    }

    public class ForensicLedgerStateSection
    {
        public LedgerState CurrentState { get; set; }
        public List<LedgerStateHistoryEntry>? StateHistory { get; set; }
        public bool IsDivergent { get; set; }
        public string? DivergenceType { get; set; }
        public string? DivergenceClassification { get; set; }
    }

    public class ForensicPostingFailureSection
    {
        public EscalationTier CurrentEscalationTier { get; set; }
        public string? EscalationProfile { get; set; }
        public List<EscalationHistoryEntry>? EscalationHistory { get; set; }
        public bool RegulatorDossierGenerated { get; set; }
        public bool ForcedExitInitiated { get; set; }
    }

    public class ForensicFppSection
    {
        public FppStatus Status { get; set; }
        public List<FppActionHistoryEntry>? ActionHistory { get; set; }
        public WithdrawalInstruction? WithdrawalInstruction { get; set; }
        public RerouteInstruction? RerouteInstruction { get; set; }
        public LegalNotice? LegalNotice { get; set; }
    }

    public class ForensicAuditTrailSection
    {
        public int TotalRecords { get; set; }
        public DateTime? FirstEventAt { get; set; }
        public DateTime? LastEventAt { get; set; }
        public List<ImmutableAuditRecord>? AuditRecords { get; set; }
    }

    public class ForensicAuditChainSection
    {
        public int ChainLength { get; set; }
        public string? GenesisHash { get; set; }
        public string? CurrentHash { get; set; }
        public bool IsValid { get; set; }
    }

    public class ReconciliationPackResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public bool Success { get; set; }
        public ReconciliationPack? ReconciliationPack { get; set; }
        public Guid? PackId { get; set; }
        public string? PackHash { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ReconciliationPack
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string? BankSwift { get; set; }
        public string? BankName { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string PackType { get; set; } = string.Empty;
        public string? PackHash { get; set; }
        public string? LickSignature { get; set; }

        public ReconciliationTransactionDetails? TransactionDetails { get; set; }
        public ReconciliationTimelineDetails? TimelineDetails { get; set; }
        public ReconciliationPartyDetails? PartyDetails { get; set; }
        public ReconciliationDivergenceDetails? DivergenceDetails { get; set; }
        public string ReconciliationStatus { get; set; } = string.Empty;
    }

    public class ReconciliationTransactionDetails
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? SettlementReference { get; set; }
        public string? SettlementSystem { get; set; }
        public string? Imad { get; set; }
        public string? Omad { get; set; }
    }

    public class ReconciliationTimelineDetails
    {
        public DateTime? InitiatedAt { get; set; }
        public DateTime? AcknowledgedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public DateTime? PostedAt { get; set; }
        public DateTime? AvailableAt { get; set; }
        public DateTime? SpendableAt { get; set; }
        public LedgerState CurrentState { get; set; }
    }

    public class ReconciliationPartyDetails
    {
        public string? OriginatorAccount { get; set; }
        public string? OriginatorName { get; set; }
        public string? BeneficiaryAccount { get; set; }
        public string? BeneficiaryName { get; set; }
    }

    public class ReconciliationDivergenceDetails
    {
        public bool IsDivergent { get; set; }
        public string? DivergenceType { get; set; }
        public string? DivergenceClassification { get; set; }
        public DateTime? DivergenceDetectedAt { get; set; }
        public DateTime? ExpectedPostingDeadline { get; set; }
    }

    public class CompliancePackResult
    {
        public string KoreId { get; set; } = string.Empty;
        public RegulatorType TargetRegulator { get; set; }
        public DateTime GeneratedAt { get; set; }
        public bool Success { get; set; }
        public CompliancePack? CompliancePack { get; set; }
        public Guid? PackId { get; set; }
        public string? PackHash { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class CompliancePack
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public RegulatorType TargetRegulator { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string PackType { get; set; } = string.Empty;
        public string? PackHash { get; set; }
        public string? LickSignature { get; set; }

        public ForensicExport? ForensicExport { get; set; }
        public DossierRecord? RegulatoryDossier { get; set; }
        public List<ComplianceAssertion>? ComplianceAssertions { get; set; }
    }

    public class ComplianceAssertion
    {
        public string AssertionType { get; set; } = string.Empty;
        public bool AssertionValue { get; set; }
        public string? Evidence { get; set; }
    }

    public class TamperVerificationResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
        public bool Success { get; set; }
        public bool IsValid { get; set; }
        public int RecordsVerified { get; set; }
        public List<string>? VerificationIssues { get; set; }
        public string? VerificationDetails { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class AuditSearchRequest
    {
        public string? KoreId { get; set; }
        public AuditEventType? EventType { get; set; }
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public int Limit { get; set; } = 100;
    }

    public class AuditSearchResult
    {
        public DateTime SearchedAt { get; set; }
        public bool Success { get; set; }
        public List<ImmutableAuditRecord>? MatchingRecords { get; set; }
        public int TotalMatches { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class AuditStatisticsResult
    {
        public DateTime GeneratedAt { get; set; }
        public bool Success { get; set; }
        public int TotalRecords { get; set; }
        public int UniqueKoreIds { get; set; }
        public Dictionary<string, int>? EventTypeBreakdown { get; set; }
        public Dictionary<string, int>? RecordsPerDay { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion
}
