using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using System.Security.Cryptography;

namespace Common.Fabric.Services.TreasuryForcedConvergence
{
    /// <summary>
    /// FORCED POSTING PROTOCOL (FPP) SERVICE
    /// Version: 7.7.7
    /// 
    /// Deterministic enforcement:
    /// IF (SETTLED == true AND POSTED == false)
    /// THEN
    ///   escalate()
    ///   generate_dossier()
    ///   notify_bank_ops()
    ///   prepare_withdrawal_or_reroute()
    /// ENDIF
    /// 
    /// Actions:
    /// - Withdrawal attempts
    /// - Treasury-to-treasury rerouting
    /// - Legal notice draft (non-accusatory)
    /// - Compliance escalation trigger
    /// </summary>
    public interface IForcedPostingProtocolService
    {
        Task<FppEnforcementResult> EnforceAsync(
            string koreId,
            CancellationToken ct = default);

        Task<FppEnforcementResult> EnforceWithContextAsync(
            FppEnforcementRequest request,
            CancellationToken ct = default);

        Task<FppRecord> GetFppRecordAsync(
            string koreId,
            CancellationToken ct = default);

        Task<List<FppRecord>> GetActiveFppRecordsAsync(
            string? bankSwift = null,
            int limit = 100,
            CancellationToken ct = default);

        Task<FppMonitorResult> MonitorAndEnforceAsync(
            int limit = 100,
            CancellationToken ct = default);

        Task<WithdrawalAttemptResult> AttemptWithdrawalAsync(
            string koreId,
            WithdrawalAttemptRequest request,
            CancellationToken ct = default);

        Task<RerouteAttemptResult> AttemptRerouteAsync(
            string koreId,
            RerouteAttemptRequest request,
            CancellationToken ct = default);

        Task<LegalNoticeResult> GenerateLegalNoticeAsync(
            string koreId,
            CancellationToken ct = default);

        Task<FppBatchResult> ProcessBatchEnforcementsAsync(
            List<string> koreIds,
            CancellationToken ct = default);
    }

    /// <summary>
    /// FPP enforcement actions
    /// </summary>
    public enum FppAction
    {
        NONE,
        ESCALATE,
        GENERATE_DOSSIER,
        NOTIFY_BANK_OPS,
        PREPARE_WITHDRAWAL,
        EXECUTE_WITHDRAWAL,
        PREPARE_REROUTE,
        EXECUTE_REROUTE,
        GENERATE_LEGAL_NOTICE,
        COMPLIANCE_ESCALATION
    }

    /// <summary>
    /// FPP enforcement status
    /// </summary>
    public enum FppStatus
    {
        PENDING,
        ENFORCING,
        WITHDRAWAL_PENDING,
        WITHDRAWAL_EXECUTED,
        REROUTE_PENDING,
        REROUTE_EXECUTED,
        LEGAL_NOTICE_SENT,
        RESOLVED,
        FAILED
    }

    public class ForcedPostingProtocolService : IForcedPostingProtocolService
    {
        private readonly ILogger<ForcedPostingProtocolService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;
        private readonly ILedgerStateMachineService _ledgerStateMachine;
        private readonly IPostingFailureDetectorService _postingFailureDetector;
        private readonly IRegulatorDossierGeneratorService _regulatorDossierGenerator;

        private static readonly ConcurrentDictionary<string, FppRecord> _fppRecordsByKoreId = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();

        private const string LICK_VARIANT = "sovereign";

        public ForcedPostingProtocolService(
            ILogger<ForcedPostingProtocolService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner,
            ILedgerStateMachineService ledgerStateMachine,
            IPostingFailureDetectorService postingFailureDetector,
            IRegulatorDossierGeneratorService regulatorDossierGenerator)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
            _ledgerStateMachine = ledgerStateMachine;
            _postingFailureDetector = postingFailureDetector;
            _regulatorDossierGenerator = regulatorDossierGenerator;
        }

        public async Task<FppEnforcementResult> EnforceAsync(
            string koreId,
            CancellationToken ct = default)
        {
            return await EnforceWithContextAsync(new FppEnforcementRequest
            {
                KoreId = koreId,
                EnforcedBy = "system"
            }, ct);
        }

        public async Task<FppEnforcementResult> EnforceWithContextAsync(
            FppEnforcementRequest request,
            CancellationToken ct = default)
        {
            var result = new FppEnforcementResult
            {
                KoreId = request.KoreId,
                EnforcedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "FPP: Enforcing for KoreId {KoreId}",
                    request.KoreId);

                var processingLock = _processingLocks.GetOrAdd(request.KoreId, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(60), ct))
                {
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another FPP enforcement is in progress for this KoreId";
                    return result;
                }

                try
                {
                    var stateRecord = await _ledgerStateMachine.GetStateRecordAsync(request.KoreId, ct);
                    if (stateRecord == null)
                    {
                        result.ErrorCode = "STATE_NOT_FOUND";
                        result.ErrorMessage = $"No ledger state record found for KoreId {request.KoreId}";
                        return result;
                    }

                    var shouldEnforce = stateRecord.CurrentState >= LedgerState.POSTED &&
                                       stateRecord.CurrentState < LedgerState.AVAILABLE;

                    if (!shouldEnforce && !request.ForceEnforcement)
                    {
                        result.Success = true;
                        result.EnforcementRequired = false;
                        result.Reason = $"Transaction is in state {stateRecord.CurrentState}, no enforcement required";
                        return result;
                    }

                    var now = DateTime.UtcNow;
                    var lickSignature = await GenerateLickSignatureAsync(request.KoreId, FppAction.ESCALATE, now, ct);

                    var fppRecord = _fppRecordsByKoreId.GetOrAdd(request.KoreId, _ => new FppRecord
                    {
                        Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                        KoreId = request.KoreId,
                        Uetr = stateRecord.Uetr,
                        BankSwift = stateRecord.BankSwift,
                        BankName = stateRecord.BankName,
                        Amount = stateRecord.Amount,
                        Currency = stateRecord.Currency,
                        LedgerStateAtEnforcement = stateRecord.CurrentState,
                        Status = FppStatus.PENDING,
                        CreatedAt = now,
                        CreatedBy = request.EnforcedBy ?? "system",
                        ActionHistory = new List<FppActionHistoryEntry>()
                    });

                    fppRecord.Status = FppStatus.ENFORCING;
                    fppRecord.LastEnforcedAt = now;
                    fppRecord.UpdatedAt = now;

                    var actionsExecuted = new List<FppAction>();

                    var escalationResult = await _postingFailureDetector.EscalateAsync(request.KoreId, ct);
                    actionsExecuted.Add(FppAction.ESCALATE);
                    fppRecord.ActionHistory.Add(new FppActionHistoryEntry
                    {
                        Action = FppAction.ESCALATE,
                        Timestamp = now,
                        LickSignature = lickSignature,
                        Success = escalationResult.Success,
                        Details = $"Escalated to tier {escalationResult.NewTier}"
                    });

                    var failureRecord = await _postingFailureDetector.GetFailureRecordAsync(request.KoreId, ct);
                    if (failureRecord?.CurrentEscalationTier >= EscalationTier.REGULATOR_DOSSIER)
                    {
                        var dossierResult = await _regulatorDossierGenerator.GenerateDossierAsync(new DossierGenerationRequest
                        {
                            KoreId = request.KoreId,
                            TargetRegulator = DetermineTargetRegulator(stateRecord.BankSwift),
                            GeneratedBy = request.EnforcedBy
                        }, ct);

                        actionsExecuted.Add(FppAction.GENERATE_DOSSIER);
                        fppRecord.ActionHistory.Add(new FppActionHistoryEntry
                        {
                            Action = FppAction.GENERATE_DOSSIER,
                            Timestamp = DateTime.UtcNow,
                            Success = dossierResult.Success,
                            Details = $"Dossier generated: {dossierResult.DossierId}"
                        });

                        fppRecord.DossierId = dossierResult.DossierId;
                    }

                    await NotifyBankOpsAsync(fppRecord, ct);
                    actionsExecuted.Add(FppAction.NOTIFY_BANK_OPS);
                    fppRecord.ActionHistory.Add(new FppActionHistoryEntry
                    {
                        Action = FppAction.NOTIFY_BANK_OPS,
                        Timestamp = DateTime.UtcNow,
                        Success = true,
                        Details = "Bank ops notification sent"
                    });

                    if (failureRecord?.CurrentEscalationTier >= EscalationTier.FORCED_EXIT)
                    {
                        await PrepareWithdrawalOrRerouteAsync(fppRecord, stateRecord, ct);
                        actionsExecuted.Add(FppAction.PREPARE_WITHDRAWAL);
                        fppRecord.Status = FppStatus.WITHDRAWAL_PENDING;
                    }

                    await _auditTrail.LogAsync("FPP.Enforced", new
                    {
                        fppRecord.Id,
                        fppRecord.KoreId,
                        fppRecord.BankSwift,
                        fppRecord.Amount,
                        fppRecord.Currency,
                        fppRecord.Status,
                        ActionsExecuted = actionsExecuted.Select(a => a.ToString()).ToList(),
                        lickSignature
                    });

                    await _messageBus.PublishAsync("fpp-enforcement-events", new
                    {
                        EventType = "FPP_ENFORCED",
                        fppRecord.Id,
                        fppRecord.KoreId,
                        fppRecord.Uetr,
                        fppRecord.BankSwift,
                        fppRecord.Amount,
                        fppRecord.Currency,
                        Status = fppRecord.Status.ToString(),
                        ActionsExecuted = actionsExecuted.Select(a => a.ToString()).ToList(),
                        Timestamp = now
                    });

                    result.Success = true;
                    result.EnforcementRequired = true;
                    result.FppRecord = fppRecord;
                    result.ActionsExecuted = actionsExecuted;
                    result.LickSignature = lickSignature;

                    _logger.LogInformation(
                        "FPP: Enforcement complete for KoreId {KoreId}. Status: {Status}, Actions: {Actions}",
                        request.KoreId, fppRecord.Status, string.Join(", ", actionsExecuted));

                    return result;
                }
                finally
                {
                    processingLock.Release();
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FPP: Enforcement failed for KoreId {KoreId}",
                    request.KoreId);

                result.ErrorCode = "ENFORCEMENT_EXCEPTION";
                result.ErrorMessage = ex.Message;

                await _auditTrail.LogAsync("FPP.EnforcementFailed", new
                {
                    request.KoreId,
                    error = ex.Message
                });

                return result;
            }
        }

        public async Task<FppRecord> GetFppRecordAsync(
            string koreId,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            _fppRecordsByKoreId.TryGetValue(koreId, out var record);
            return record;
        }

        public async Task<List<FppRecord>> GetActiveFppRecordsAsync(
            string? bankSwift = null,
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var query = _fppRecordsByKoreId.Values
                .Where(r => r.Status != FppStatus.RESOLVED && r.Status != FppStatus.FAILED);

            if (!string.IsNullOrEmpty(bankSwift))
            {
                query = query.Where(r => r.BankSwift == bankSwift);
            }

            return query
                .OrderBy(r => r.CreatedAt)
                .Take(limit)
                .ToList();
        }

        public async Task<FppMonitorResult> MonitorAndEnforceAsync(
            int limit = 100,
            CancellationToken ct = default)
        {
            var result = new FppMonitorResult
            {
                MonitoredAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "FPP: Running monitor and enforce cycle");

                var slaBreachedRecords = await _ledgerStateMachine.GetSlaBreachedRecordsAsync(limit, ct);

                var enforcementResults = new List<FppEnforcementResult>();

                foreach (var stateRecord in slaBreachedRecords)
                {
                    if (stateRecord.CurrentState >= LedgerState.POSTED &&
                        stateRecord.CurrentState < LedgerState.AVAILABLE)
                    {
                        var enforcementResult = await EnforceAsync(stateRecord.KoreId, ct);
                        enforcementResults.Add(enforcementResult);
                    }
                }

                result.Success = true;
                result.TotalMonitored = slaBreachedRecords.Count;
                result.EnforcementsTriggered = enforcementResults.Count(r => r.EnforcementRequired);
                result.EnforcementResults = enforcementResults;

                _logger.LogInformation(
                    "FPP: Monitor complete. Monitored: {Monitored}, Enforced: {Enforced}",
                    result.TotalMonitored, result.EnforcementsTriggered);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FPP: Monitor and enforce failed");

                result.ErrorCode = "MONITOR_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<WithdrawalAttemptResult> AttemptWithdrawalAsync(
            string koreId,
            WithdrawalAttemptRequest request,
            CancellationToken ct = default)
        {
            var result = new WithdrawalAttemptResult
            {
                KoreId = koreId,
                AttemptedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "FPP: Attempting withdrawal for KoreId {KoreId} via route {Route}",
                    koreId, request.ExitRoute);

                if (!_fppRecordsByKoreId.TryGetValue(koreId, out var fppRecord))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"No FPP record found for KoreId {koreId}";
                    return result;
                }

                var now = DateTime.UtcNow;
                var lickSignature = await GenerateLickSignatureAsync(koreId, FppAction.EXECUTE_WITHDRAWAL, now, ct);

                var withdrawalInstruction = new WithdrawalInstruction
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    KoreId = koreId,
                    Amount = fppRecord.Amount,
                    Currency = fppRecord.Currency,
                    SourceBankSwift = fppRecord.BankSwift,
                    ExitRoute = request.ExitRoute,
                    TargetBankSwift = request.TargetBankSwift,
                    TargetAccount = request.TargetAccount,
                    Priority = "URGENT",
                    CreatedAt = now,
                    LickSignature = lickSignature
                };

                fppRecord.WithdrawalInstruction = withdrawalInstruction;
                fppRecord.Status = FppStatus.WITHDRAWAL_EXECUTED;
                fppRecord.UpdatedAt = now;

                fppRecord.ActionHistory.Add(new FppActionHistoryEntry
                {
                    Action = FppAction.EXECUTE_WITHDRAWAL,
                    Timestamp = now,
                    LickSignature = lickSignature,
                    Success = true,
                    Details = $"Withdrawal executed via {request.ExitRoute} to {request.TargetBankSwift}"
                });

                await _auditTrail.LogAsync("FPP.WithdrawalExecuted", new
                {
                    FppRecordId = fppRecord.Id,
                    KoreId = koreId,
                    WithdrawalInstructionId = withdrawalInstruction.Id,
                    ExitRoute = request.ExitRoute,
                    TargetBankSwift = request.TargetBankSwift,
                    Amount = fppRecord.Amount,
                    Currency = fppRecord.Currency,
                    LickSignature = lickSignature
                });

                await _messageBus.PublishAsync("fpp-withdrawal-events", new
                {
                    EventType = "FPP_WITHDRAWAL_EXECUTED",
                    FppRecordId = fppRecord.Id,
                    KoreId = koreId,
                    WithdrawalId = withdrawalInstruction.Id,
                    ExitRoute = request.ExitRoute,
                    TargetBankSwift = request.TargetBankSwift,
                    Amount = fppRecord.Amount,
                    Currency = fppRecord.Currency,
                    Timestamp = now
                });

                result.Success = true;
                result.WithdrawalInstruction = withdrawalInstruction;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FPP: Withdrawal attempt failed for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "WITHDRAWAL_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<RerouteAttemptResult> AttemptRerouteAsync(
            string koreId,
            RerouteAttemptRequest request,
            CancellationToken ct = default)
        {
            var result = new RerouteAttemptResult
            {
                KoreId = koreId,
                AttemptedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "FPP: Attempting reroute for KoreId {KoreId} to {TargetBank}",
                    koreId, request.TargetBankSwift);

                if (!_fppRecordsByKoreId.TryGetValue(koreId, out var fppRecord))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"No FPP record found for KoreId {koreId}";
                    return result;
                }

                var now = DateTime.UtcNow;
                var lickSignature = await GenerateLickSignatureAsync(koreId, FppAction.EXECUTE_REROUTE, now, ct);

                var rerouteInstruction = new RerouteInstruction
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    KoreId = koreId,
                    Amount = fppRecord.Amount,
                    Currency = fppRecord.Currency,
                    SourceBankSwift = fppRecord.BankSwift,
                    TargetBankSwift = request.TargetBankSwift,
                    TargetAccount = request.TargetAccount,
                    RerouteType = request.RerouteType,
                    Priority = "URGENT",
                    CreatedAt = now,
                    LickSignature = lickSignature
                };

                fppRecord.RerouteInstruction = rerouteInstruction;
                fppRecord.Status = FppStatus.REROUTE_EXECUTED;
                fppRecord.UpdatedAt = now;

                fppRecord.ActionHistory.Add(new FppActionHistoryEntry
                {
                    Action = FppAction.EXECUTE_REROUTE,
                    Timestamp = now,
                    LickSignature = lickSignature,
                    Success = true,
                    Details = $"Reroute executed to {request.TargetBankSwift} via {request.RerouteType}"
                });

                await _auditTrail.LogAsync("FPP.RerouteExecuted", new
                {
                    FppRecordId = fppRecord.Id,
                    KoreId = koreId,
                    RerouteInstructionId = rerouteInstruction.Id,
                    TargetBankSwift = request.TargetBankSwift,
                    RerouteType = request.RerouteType,
                    Amount = fppRecord.Amount,
                    Currency = fppRecord.Currency,
                    LickSignature = lickSignature
                });

                await _messageBus.PublishAsync("fpp-reroute-events", new
                {
                    EventType = "FPP_REROUTE_EXECUTED",
                    FppRecordId = fppRecord.Id,
                    KoreId = koreId,
                    RerouteId = rerouteInstruction.Id,
                    TargetBankSwift = request.TargetBankSwift,
                    RerouteType = request.RerouteType,
                    Amount = fppRecord.Amount,
                    Currency = fppRecord.Currency,
                    Timestamp = now
                });

                result.Success = true;
                result.RerouteInstruction = rerouteInstruction;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FPP: Reroute attempt failed for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "REROUTE_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<LegalNoticeResult> GenerateLegalNoticeAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new LegalNoticeResult
            {
                KoreId = koreId,
                GeneratedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "FPP: Generating legal notice for KoreId {KoreId}",
                    koreId);

                if (!_fppRecordsByKoreId.TryGetValue(koreId, out var fppRecord))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"No FPP record found for KoreId {koreId}";
                    return result;
                }

                var stateRecord = await _ledgerStateMachine.GetStateRecordAsync(koreId, ct);
                if (stateRecord == null)
                {
                    result.ErrorCode = "STATE_NOT_FOUND";
                    result.ErrorMessage = $"No ledger state record found for KoreId {koreId}";
                    return result;
                }

                var now = DateTime.UtcNow;
                var lickSignature = await GenerateLickSignatureAsync(koreId, FppAction.GENERATE_LEGAL_NOTICE, now, ct);

                var legalNotice = new LegalNotice
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    KoreId = koreId,
                    Uetr = stateRecord.Uetr,
                    BankSwift = stateRecord.BankSwift,
                    BankName = stateRecord.BankName,
                    Amount = stateRecord.Amount,
                    Currency = stateRecord.Currency,
                    NoticeType = "POSTING_DELAY_INQUIRY",
                    Tone = "NON_ACCUSATORY",
                    Subject = $"Inquiry Regarding Settlement Posting - Reference {koreId}",
                    Body = GenerateLegalNoticeBody(stateRecord, fppRecord),
                    GeneratedAt = now,
                    LickSignature = lickSignature
                };

                fppRecord.LegalNotice = legalNotice;
                fppRecord.Status = FppStatus.LEGAL_NOTICE_SENT;
                fppRecord.UpdatedAt = now;

                fppRecord.ActionHistory.Add(new FppActionHistoryEntry
                {
                    Action = FppAction.GENERATE_LEGAL_NOTICE,
                    Timestamp = now,
                    LickSignature = lickSignature,
                    Success = true,
                    Details = "Legal notice generated (non-accusatory)"
                });

                await _auditTrail.LogAsync("FPP.LegalNoticeGenerated", new
                {
                    FppRecordId = fppRecord.Id,
                    KoreId = koreId,
                    LegalNoticeId = legalNotice.Id,
                    NoticeType = legalNotice.NoticeType,
                    Tone = legalNotice.Tone,
                    LickSignature = lickSignature
                });

                await _messageBus.PublishAsync("fpp-legal-notice-events", new
                {
                    EventType = "FPP_LEGAL_NOTICE_GENERATED",
                    FppRecordId = fppRecord.Id,
                    KoreId = koreId,
                    NoticeId = legalNotice.Id,
                    NoticeType = legalNotice.NoticeType,
                    Tone = legalNotice.Tone,
                    Timestamp = now
                });

                result.Success = true;
                result.LegalNotice = legalNotice;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FPP: Legal notice generation failed for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "LEGAL_NOTICE_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<FppBatchResult> ProcessBatchEnforcementsAsync(
            List<string> koreIds,
            CancellationToken ct = default)
        {
            var result = new FppBatchResult
            {
                ProcessedAt = DateTime.UtcNow,
                TotalRequests = koreIds.Count
            };

            var results = new List<FppEnforcementResult>();

            foreach (var koreId in koreIds)
            {
                try
                {
                    var enforcementResult = await EnforceAsync(koreId, ct);
                    results.Add(enforcementResult);

                    if (enforcementResult.Success)
                    {
                        result.SuccessCount++;
                        if (enforcementResult.EnforcementRequired)
                        {
                            result.EnforcementsTriggered++;
                        }
                    }
                    else
                    {
                        result.FailureCount++;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex,
                        "FPP: Batch enforcement failed for KoreId {KoreId}",
                        koreId);
                    result.FailureCount++;
                }
            }

            result.Results = results;
            result.Success = result.FailureCount == 0;

            return result;
        }

        private RegulatorType DetermineTargetRegulator(string bankSwift)
        {
            if (string.IsNullOrEmpty(bankSwift))
            {
                return RegulatorType.BIS;
            }

            var countryCode = bankSwift.Length >= 6 ? bankSwift.Substring(4, 2) : "XX";

            return countryCode switch
            {
                "ZA" => RegulatorType.SARB_FSCA,
                "DE" => RegulatorType.BAFIN,
                "GB" => RegulatorType.FCA,
                "US" => RegulatorType.OCC_FED,
                "NL" or "FR" or "IT" or "ES" or "BE" or "AT" or "IE" or "PT" or "FI" or "GR" => RegulatorType.ECB_TARGET2,
                "CH" => RegulatorType.FINMA,
                "SG" => RegulatorType.MAS,
                "HK" => RegulatorType.HKMA,
                _ => RegulatorType.BIS
            };
        }

        private async Task NotifyBankOpsAsync(FppRecord fppRecord, CancellationToken ct)
        {
            await _messageBus.PublishAsync("bank-ops-notifications", new
            {
                NotificationType = "FPP_POSTING_DEMAND",
                fppRecord.KoreId,
                fppRecord.Uetr,
                fppRecord.BankSwift,
                fppRecord.BankName,
                fppRecord.Amount,
                fppRecord.Currency,
                Message = $"Immediate posting required for transaction {fppRecord.KoreId}. Settlement confirmed but posting not completed.",
                Priority = "URGENT",
                Timestamp = DateTime.UtcNow
            });
        }

        private async Task PrepareWithdrawalOrRerouteAsync(
            FppRecord fppRecord,
            LedgerStateRecord stateRecord,
            CancellationToken ct)
        {
            var bankConfig = await _postingFailureDetector.GetBankEscalationConfigurationAsync(stateRecord.BankSwift, ct);

            fppRecord.PreferredExitRoutes = bankConfig?.PreferredExitRoutes ?? new[] { "RTGS", "SWIFT" };
            fppRecord.WithdrawalPrepared = true;
            fppRecord.WithdrawalPreparedAt = DateTime.UtcNow;

            await _messageBus.PublishAsync("fpp-withdrawal-prep-events", new
            {
                EventType = "FPP_WITHDRAWAL_PREPARED",
                fppRecord.Id,
                fppRecord.KoreId,
                fppRecord.BankSwift,
                fppRecord.Amount,
                fppRecord.Currency,
                PreferredExitRoutes = fppRecord.PreferredExitRoutes,
                Timestamp = DateTime.UtcNow
            });
        }

        private string GenerateLegalNoticeBody(LedgerStateRecord stateRecord, FppRecord fppRecord)
        {
            return $@"
Dear Banking Operations Team,

We are writing to inquire about the status of a settlement that has been confirmed but for which posting has not yet been completed.

TRANSACTION DETAILS:
- Reference: {stateRecord.KoreId}
- UETR: {stateRecord.Uetr}
- Amount: {stateRecord.Amount} {stateRecord.Currency}
- Settlement Date: {stateRecord.SettledAt:yyyy-MM-dd HH:mm:ss UTC}
- Settlement Reference: {stateRecord.SettlementReference}
- Current Status: {stateRecord.CurrentState}

We have confirmed receipt of settlement through {stateRecord.SettlementSystem} and are seeking clarification on the posting timeline.

This inquiry is made in the ordinary course of business to ensure proper reconciliation of our records. We would appreciate your prompt attention to this matter.

Please provide:
1. Expected posting date/time
2. Any documentation requirements
3. Contact information for follow-up

Thank you for your cooperation.

Best regards,
Treasury Operations
KoreNet Financial Services

---
This notice is generated automatically by the KoreNet Treasury Forced Convergence System.
Reference ID: {fppRecord.Id}
Generated: {DateTime.UtcNow:O}
";
        }

        private Task<string> GenerateLickSignatureAsync(
            string koreId,
            FppAction action,
            DateTime timestamp,
            CancellationToken ct)
        {
            var payload = $"{koreId}|{action}|{timestamp:O}";
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signature = _lickSigner.Sign(payload, ts);
            return Task.FromResult(signature); // Production: sync result wrapped
        }
    }

    #region Models

    public class FppEnforcementRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string? EnforcedBy { get; set; }
        public bool ForceEnforcement { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class FppEnforcementResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime EnforcedAt { get; set; }
        public bool Success { get; set; }
        public bool EnforcementRequired { get; set; }
        public string? Reason { get; set; }
        public FppRecord? FppRecord { get; set; }
        public List<FppAction>? ActionsExecuted { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class FppRecord
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public string? BankName { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public LedgerState LedgerStateAtEnforcement { get; set; }
        public FppStatus Status { get; set; }
        public Guid? DossierId { get; set; }
        public string[]? PreferredExitRoutes { get; set; }
        public bool WithdrawalPrepared { get; set; }
        public DateTime? WithdrawalPreparedAt { get; set; }
        public WithdrawalInstruction? WithdrawalInstruction { get; set; }
        public RerouteInstruction? RerouteInstruction { get; set; }
        public LegalNotice? LegalNotice { get; set; }
        public DateTime CreatedAt { get; set; }
        public string? CreatedBy { get; set; }
        public DateTime? LastEnforcedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public List<FppActionHistoryEntry> ActionHistory { get; set; } = new();
    }

    public class FppActionHistoryEntry
    {
        public FppAction Action { get; set; }
        public DateTime Timestamp { get; set; }
        public string? LickSignature { get; set; }
        public bool Success { get; set; }
        public string? Details { get; set; }
    }

    public class WithdrawalAttemptRequest
    {
        public string ExitRoute { get; set; } = string.Empty;
        public string TargetBankSwift { get; set; } = string.Empty;
        public string TargetAccount { get; set; } = string.Empty;
        public string? RequestedBy { get; set; }
    }

    public class WithdrawalAttemptResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime AttemptedAt { get; set; }
        public bool Success { get; set; }
        public WithdrawalInstruction? WithdrawalInstruction { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class WithdrawalInstruction
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceBankSwift { get; set; } = string.Empty;
        public string ExitRoute { get; set; } = string.Empty;
        public string TargetBankSwift { get; set; } = string.Empty;
        public string TargetAccount { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string? LickSignature { get; set; }
    }

    public class RerouteAttemptRequest
    {
        public string TargetBankSwift { get; set; } = string.Empty;
        public string TargetAccount { get; set; } = string.Empty;
        public string RerouteType { get; set; } = string.Empty;
        public string? RequestedBy { get; set; }
    }

    public class RerouteAttemptResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime AttemptedAt { get; set; }
        public bool Success { get; set; }
        public RerouteInstruction? RerouteInstruction { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RerouteInstruction
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceBankSwift { get; set; } = string.Empty;
        public string TargetBankSwift { get; set; } = string.Empty;
        public string TargetAccount { get; set; } = string.Empty;
        public string RerouteType { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string? LickSignature { get; set; }
    }

    public class LegalNoticeResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public bool Success { get; set; }
        public LegalNotice? LegalNotice { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LegalNotice
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public string? BankName { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string NoticeType { get; set; } = string.Empty;
        public string Tone { get; set; } = string.Empty;
        public string Subject { get; set; } = string.Empty;
        public string Body { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string? LickSignature { get; set; }
    }

    public class FppMonitorResult
    {
        public DateTime MonitoredAt { get; set; }
        public bool Success { get; set; }
        public int TotalMonitored { get; set; }
        public int EnforcementsTriggered { get; set; }
        public List<FppEnforcementResult>? EnforcementResults { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class FppBatchResult
    {
        public DateTime ProcessedAt { get; set; }
        public bool Success { get; set; }
        public int TotalRequests { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public int EnforcementsTriggered { get; set; }
        public List<FppEnforcementResult>? Results { get; set; }
    }

    #endregion
}
