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
    /// SENTINEL EXECUTION AUTHORITY SERVICE
    /// Version: 7.7.7
    /// 
    /// Upgrades Sentinel from observer to executor:
    /// - Subscribes to divergence events
    /// - Executes pre-approved actions (withdraw, reroute, legal/compliance prep)
    /// - Maintains Bank Behavior Index:
    ///   * Posting latency
    ///   * Soft-lock frequency
    ///   * Repeat offender weighting
    /// 
    /// Routing engine MUST prefer banks with better index.
    /// </summary>
    public interface ISentinelExecutionAuthorityService
    {
        Task<SentinelExecutionResult> ExecuteAuthorityAsync(
            string koreId,
            SentinelExecutionRequest request,
            CancellationToken ct = default);

        Task<SentinelSubscriptionResult> SubscribeToDivergenceEventsAsync(
            CancellationToken ct = default);

        Task<BankBehaviorIndex> GetBankBehaviorIndexAsync(
            string bankSwift,
            CancellationToken ct = default);

        Task<List<BankBehaviorIndex>> GetAllBankBehaviorIndicesAsync(
            CancellationToken ct = default);

        Task<BankBehaviorUpdateResult> UpdateBankBehaviorIndexAsync(
            string bankSwift,
            BankBehaviorUpdateRequest request,
            CancellationToken ct = default);

        Task<BankRankingResult> GetBankRankingsAsync(
            string? currency = null,
            string? region = null,
            CancellationToken ct = default);

        Task<PreApprovedActionResult> ExecutePreApprovedActionAsync(
            string koreId,
            PreApprovedAction action,
            CancellationToken ct = default);

        Task<SentinelMonitorResult> MonitorAndExecuteAsync(
            int limit = 100,
            CancellationToken ct = default);

        Task<SentinelStatusResult> GetSentinelStatusAsync(
            CancellationToken ct = default);
    }

    /// <summary>
    /// Pre-approved actions that Sentinel can execute
    /// </summary>
    public enum PreApprovedAction
    {
        NONE,
        WITHDRAW,
        REROUTE,
        LEGAL_PREP,
        COMPLIANCE_PREP,
        DOSSIER_GENERATION,
        BANK_OPS_NOTIFICATION,
        TREASURY_ALERT,
        EXECUTIVE_ESCALATION,
        REGULATORY_SUBMISSION_PREP
    }

    /// <summary>
    /// Sentinel execution mode
    /// </summary>
    public enum SentinelMode
    {
        OBSERVER,
        EXECUTOR,
        HYBRID
    }

    public class SentinelExecutionAuthorityService : ISentinelExecutionAuthorityService
    {
        private readonly ILogger<SentinelExecutionAuthorityService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;
        private readonly ILedgerStateMachineService _ledgerStateMachine;
        private readonly IPostingFailureDetectorService _postingFailureDetector;
        private readonly IRegulatorDossierGeneratorService _regulatorDossierGenerator;
        private readonly IForcedPostingProtocolService _forcedPostingProtocol;

        private static readonly ConcurrentDictionary<string, BankBehaviorIndex> _bankBehaviorIndices = new();
        private static readonly ConcurrentDictionary<string, SentinelExecutionRecord> _executionRecords = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();

        private const string LICK_VARIANT = "sovereign";
        private static SentinelMode _currentMode = SentinelMode.EXECUTOR;
        private static bool _isSubscribed = false;

        private static readonly Dictionary<string, BankBehaviorIndex> _initialBankBehaviorIndices = new()
        {
            { "FIABORNJXXX", new BankBehaviorIndex
            {
                BankSwift = "FIABORNJXXX",
                BankName = "First National Bank (FNB)",
                Country = "ZA",
                Region = "AFRICA",
                OverallScore = 65.0,
                PostingLatencyScore = 60.0,
                SoftLockFrequencyScore = 55.0,
                RepeatOffenderScore = 70.0,
                AveragePostingLatencyHours = 8.5,
                SoftLockIncidents = 12,
                TotalTransactions = 1500,
                DivergentTransactions = 45,
                DivergenceRate = 0.03,
                LastUpdated = DateTime.UtcNow,
                RiskTier = "ELEVATED",
                PreferredForRouting = false
            }},
            { "ABSABORNJXXX", new BankBehaviorIndex
            {
                BankSwift = "ABSABORNJXXX",
                BankName = "ABSA Bank",
                Country = "ZA",
                Region = "AFRICA",
                OverallScore = 72.0,
                PostingLatencyScore = 70.0,
                SoftLockFrequencyScore = 75.0,
                RepeatOffenderScore = 72.0,
                AveragePostingLatencyHours = 6.2,
                SoftLockIncidents = 8,
                TotalTransactions = 2000,
                DivergentTransactions = 35,
                DivergenceRate = 0.0175,
                LastUpdated = DateTime.UtcNow,
                RiskTier = "MODERATE",
                PreferredForRouting = true
            }},
            { "CABORNJXXX", new BankBehaviorIndex
            {
                BankSwift = "CABORNJXXX",
                BankName = "Capitec Bank",
                Country = "ZA",
                Region = "AFRICA",
                OverallScore = 58.0,
                PostingLatencyScore = 50.0,
                SoftLockFrequencyScore = 60.0,
                RepeatOffenderScore = 65.0,
                AveragePostingLatencyHours = 12.0,
                SoftLockIncidents = 18,
                TotalTransactions = 800,
                DivergentTransactions = 40,
                DivergenceRate = 0.05,
                LastUpdated = DateTime.UtcNow,
                RiskTier = "HIGH",
                PreferredForRouting = false
            }},
            { "DEUTDEFFXXX", new BankBehaviorIndex
            {
                BankSwift = "DEUTDEFFXXX",
                BankName = "Deutsche Bank",
                Country = "DE",
                Region = "EUROPE",
                OverallScore = 82.0,
                PostingLatencyScore = 85.0,
                SoftLockFrequencyScore = 80.0,
                RepeatOffenderScore = 82.0,
                AveragePostingLatencyHours = 3.5,
                SoftLockIncidents = 3,
                TotalTransactions = 5000,
                DivergentTransactions = 25,
                DivergenceRate = 0.005,
                LastUpdated = DateTime.UtcNow,
                RiskTier = "LOW",
                PreferredForRouting = true
            }},
            { "ABNANL2AXXX", new BankBehaviorIndex
            {
                BankSwift = "ABNANL2AXXX",
                BankName = "ABN AMRO Bank",
                Country = "NL",
                Region = "EUROPE",
                OverallScore = 78.0,
                PostingLatencyScore = 75.0,
                SoftLockFrequencyScore = 80.0,
                RepeatOffenderScore = 78.0,
                AveragePostingLatencyHours = 4.8,
                SoftLockIncidents = 5,
                TotalTransactions = 3500,
                DivergentTransactions = 30,
                DivergenceRate = 0.0086,
                LastUpdated = DateTime.UtcNow,
                RiskTier = "LOW",
                PreferredForRouting = true
            }},
            { "CHABORNJXXX", new BankBehaviorIndex
            {
                BankSwift = "CHABORNJXXX",
                BankName = "JPMorgan Chase",
                Country = "US",
                Region = "AMERICAS",
                OverallScore = 88.0,
                PostingLatencyScore = 90.0,
                SoftLockFrequencyScore = 85.0,
                RepeatOffenderScore = 88.0,
                AveragePostingLatencyHours = 2.5,
                SoftLockIncidents = 2,
                TotalTransactions = 8000,
                DivergentTransactions = 20,
                DivergenceRate = 0.0025,
                LastUpdated = DateTime.UtcNow,
                RiskTier = "MINIMAL",
                PreferredForRouting = true
            }},
            { "CITIUS33XXX", new BankBehaviorIndex
            {
                BankSwift = "CITIUS33XXX",
                BankName = "Citibank",
                Country = "US",
                Region = "AMERICAS",
                OverallScore = 85.0,
                PostingLatencyScore = 88.0,
                SoftLockFrequencyScore = 82.0,
                RepeatOffenderScore = 85.0,
                AveragePostingLatencyHours = 3.0,
                SoftLockIncidents = 4,
                TotalTransactions = 7000,
                DivergentTransactions = 28,
                DivergenceRate = 0.004,
                LastUpdated = DateTime.UtcNow,
                RiskTier = "MINIMAL",
                PreferredForRouting = true
            }}
        };

        static SentinelExecutionAuthorityService()
        {
            foreach (var kvp in _initialBankBehaviorIndices)
            {
                _bankBehaviorIndices[kvp.Key] = kvp.Value;
            }
        }

        public SentinelExecutionAuthorityService(
            ILogger<SentinelExecutionAuthorityService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner,
            ILedgerStateMachineService ledgerStateMachine,
            IPostingFailureDetectorService postingFailureDetector,
            IRegulatorDossierGeneratorService regulatorDossierGenerator,
            IForcedPostingProtocolService forcedPostingProtocol)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
            _ledgerStateMachine = ledgerStateMachine;
            _postingFailureDetector = postingFailureDetector;
            _regulatorDossierGenerator = regulatorDossierGenerator;
            _forcedPostingProtocol = forcedPostingProtocol;
        }

        public async Task<SentinelExecutionResult> ExecuteAuthorityAsync(
            string koreId,
            SentinelExecutionRequest request,
            CancellationToken ct = default)
        {
            var result = new SentinelExecutionResult
            {
                KoreId = koreId,
                ExecutedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_AUTHORITY: Executing authority for KoreId {KoreId}",
                    koreId);

                if (_currentMode == SentinelMode.OBSERVER)
                {
                    result.ErrorCode = "OBSERVER_MODE";
                    result.ErrorMessage = "Sentinel is in observer mode and cannot execute actions";
                    return result;
                }

                var processingLock = _processingLocks.GetOrAdd(koreId, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(60), ct))
                {
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another Sentinel execution is in progress for this KoreId";
                    return result;
                }

                try
                {
                    var stateRecord = await _ledgerStateMachine.GetStateRecordAsync(koreId, ct);
                    if (stateRecord == null)
                    {
                        result.ErrorCode = "STATE_NOT_FOUND";
                        result.ErrorMessage = $"No ledger state record found for KoreId {koreId}";
                        return result;
                    }

                    var now = DateTime.UtcNow;
                    var lickSignature = await GenerateLickSignatureAsync(koreId, "EXECUTE_AUTHORITY", now, ct);

                    var executionRecord = _executionRecords.GetOrAdd(koreId, _ => new SentinelExecutionRecord
                    {
                        Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                        KoreId = koreId,
                        Uetr = stateRecord.Uetr,
                        BankSwift = stateRecord.BankSwift,
                        Amount = stateRecord.Amount,
                        Currency = stateRecord.Currency,
                        CreatedAt = now,
                        ActionHistory = new List<SentinelActionHistoryEntry>()
                    });

                    var actionsExecuted = new List<PreApprovedAction>();

                    foreach (var action in request.RequestedActions)
                    {
                        var actionResult = await ExecutePreApprovedActionAsync(koreId, action, ct);
                        if (actionResult.Success)
                        {
                            actionsExecuted.Add(action);
                            executionRecord.ActionHistory.Add(new SentinelActionHistoryEntry
                            {
                                Action = action,
                                Timestamp = DateTime.UtcNow,
                                LickSignature = actionResult.LickSignature,
                                Success = true,
                                Details = actionResult.Details
                            });
                        }
                    }

                    await UpdateBankBehaviorFromExecutionAsync(stateRecord.BankSwift, stateRecord, ct);

                    executionRecord.LastExecutedAt = now;
                    executionRecord.UpdatedAt = now;

                    await _auditTrail.LogAsync("SentinelAuthority.Executed", new
                    {
                        executionRecord.Id,
                        koreId,
                        stateRecord.BankSwift,
                        ActionsExecuted = actionsExecuted.Select(a => a.ToString()).ToList(),
                        lickSignature
                    });

                    await _messageBus.PublishAsync("sentinel-execution-events", new
                    {
                        EventType = "SENTINEL_AUTHORITY_EXECUTED",
                        executionRecord.Id,
                        koreId,
                        stateRecord.Uetr,
                        stateRecord.BankSwift,
                        ActionsExecuted = actionsExecuted.Select(a => a.ToString()).ToList(),
                        Timestamp = now
                    });

                    result.Success = true;
                    result.ExecutionRecord = executionRecord;
                    result.ActionsExecuted = actionsExecuted;
                    result.LickSignature = lickSignature;

                    _logger.LogInformation(
                        "SENTINEL_AUTHORITY: Execution complete for KoreId {KoreId}. Actions: {Actions}",
                        koreId, string.Join(", ", actionsExecuted));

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
                    "SENTINEL_AUTHORITY: Execution failed for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "EXECUTION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SentinelSubscriptionResult> SubscribeToDivergenceEventsAsync(
            CancellationToken ct = default)
        {
            var result = new SentinelSubscriptionResult
            {
                SubscribedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_AUTHORITY: Subscribing to divergence events");

                await _messageBus.SubscribeAsync<string>("ledger-divergence-events", async (message) =>
                {
                    try
                    {
                        var eventData = JsonSerializer.Deserialize<Dictionary<string, object>>(message);
                        if (eventData != null && eventData.TryGetValue("KoreId", out var koreIdObj))
                        {
                            var koreId = koreIdObj?.ToString() ?? string.Empty;
                            await ExecuteAuthorityAsync(koreId, new SentinelExecutionRequest
                            {
                                RequestedActions = new List<PreApprovedAction>
                                {
                                    PreApprovedAction.BANK_OPS_NOTIFICATION,
                                    PreApprovedAction.TREASURY_ALERT
                                }
                            }, ct);
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "SENTINEL_AUTHORITY: Failed to process divergence event");
                    }
                });

                await _messageBus.SubscribeAsync<string>("posting-failure-events", async (message) =>
                {
                    try
                    {
                        var eventData = JsonSerializer.Deserialize<Dictionary<string, object>>(message);
                        if (eventData != null && eventData.TryGetValue("KoreId", out var koreIdObj))
                        {
                            var koreId = koreIdObj?.ToString() ?? string.Empty;
                            await ExecuteAuthorityAsync(koreId, new SentinelExecutionRequest
                            {
                                RequestedActions = new List<PreApprovedAction>
                                {
                                    PreApprovedAction.COMPLIANCE_PREP,
                                    PreApprovedAction.DOSSIER_GENERATION
                                }
                            }, ct);
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "SENTINEL_AUTHORITY: Failed to process posting failure event");
                    }
                });

                _isSubscribed = true;

                await _auditTrail.LogAsync("SentinelAuthority.Subscribed", new
                {
                    Channels = new[] { "ledger-divergence-events", "posting-failure-events" },
                    Mode = _currentMode.ToString()
                });

                result.Success = true;
                result.SubscribedChannels = new[] { "ledger-divergence-events", "posting-failure-events" };

                _logger.LogInformation(
                    "SENTINEL_AUTHORITY: Successfully subscribed to divergence events");

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_AUTHORITY: Failed to subscribe to divergence events");

                result.ErrorCode = "SUBSCRIPTION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<BankBehaviorIndex> GetBankBehaviorIndexAsync(
            string bankSwift,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            if (_bankBehaviorIndices.TryGetValue(bankSwift, out var index))
            {
                return index;
            }

            return new BankBehaviorIndex
            {
                BankSwift = bankSwift,
                BankName = "Unknown Bank",
                Country = "XX",
                Region = "UNKNOWN",
                OverallScore = 50.0,
                PostingLatencyScore = 50.0,
                SoftLockFrequencyScore = 50.0,
                RepeatOffenderScore = 50.0,
                AveragePostingLatencyHours = 24.0,
                SoftLockIncidents = 0,
                TotalTransactions = 0,
                DivergentTransactions = 0,
                DivergenceRate = 0.0,
                LastUpdated = DateTime.UtcNow,
                RiskTier = "UNKNOWN",
                PreferredForRouting = false
            };
        }

        public async Task<List<BankBehaviorIndex>> GetAllBankBehaviorIndicesAsync(
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            return _bankBehaviorIndices.Values.OrderByDescending(b => b.OverallScore).ToList();
        }

        public async Task<BankBehaviorUpdateResult> UpdateBankBehaviorIndexAsync(
            string bankSwift,
            BankBehaviorUpdateRequest request,
            CancellationToken ct = default)
        {
            var result = new BankBehaviorUpdateResult
            {
                BankSwift = bankSwift,
                UpdatedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                var index = await GetBankBehaviorIndexAsync(bankSwift, ct);
                var now = DateTime.UtcNow;

                if (request.PostingLatencyHours.HasValue)
                {
                    var newAvg = (index.AveragePostingLatencyHours * index.TotalTransactions + request.PostingLatencyHours.Value) /
                                 (index.TotalTransactions + 1);
                    index.AveragePostingLatencyHours = newAvg;
                    index.PostingLatencyScore = CalculateLatencyScore(newAvg);
                }

                if (request.SoftLockOccurred)
                {
                    index.SoftLockIncidents++;
                    index.SoftLockFrequencyScore = CalculateSoftLockScore(index.SoftLockIncidents, index.TotalTransactions);
                }

                if (request.DivergenceOccurred)
                {
                    index.DivergentTransactions++;
                    index.DivergenceRate = (double)index.DivergentTransactions / Math.Max(1, index.TotalTransactions);
                    index.RepeatOffenderScore = CalculateRepeatOffenderScore(index.DivergenceRate);
                }

                if (request.TransactionCompleted)
                {
                    index.TotalTransactions++;
                }

                index.OverallScore = (index.PostingLatencyScore + index.SoftLockFrequencyScore + index.RepeatOffenderScore) / 3.0;
                index.RiskTier = DetermineRiskTier(index.OverallScore);
                index.PreferredForRouting = index.OverallScore >= 70.0;
                index.LastUpdated = now;

                _bankBehaviorIndices[bankSwift] = index;

                await _auditTrail.LogAsync("SentinelAuthority.BankBehaviorUpdated", new
                {
                    bankSwift,
                    index.OverallScore,
                    index.RiskTier,
                    index.PreferredForRouting
                });

                result.Success = true;
                result.UpdatedIndex = index;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_AUTHORITY: Failed to update bank behavior index for {BankSwift}",
                    bankSwift);

                result.ErrorCode = "UPDATE_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<BankRankingResult> GetBankRankingsAsync(
            string? currency = null,
            string? region = null,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            var query = _bankBehaviorIndices.Values.AsEnumerable();

            if (!string.IsNullOrEmpty(region))
            {
                query = query.Where(b => b.Region == region);
            }

            var rankings = query
                .OrderByDescending(b => b.OverallScore)
                .Select((b, i) => new BankRanking
                {
                    Rank = i + 1,
                    BankSwift = b.BankSwift,
                    BankName = b.BankName,
                    Country = b.Country,
                    Region = b.Region,
                    OverallScore = b.OverallScore,
                    RiskTier = b.RiskTier,
                    PreferredForRouting = b.PreferredForRouting
                })
                .ToList();

            return new BankRankingResult
            {
                GeneratedAt = DateTime.UtcNow,
                Success = true,
                Rankings = rankings,
                TotalBanks = rankings.Count,
                PreferredBanks = rankings.Count(r => r.PreferredForRouting)
            };
        }

        public async Task<PreApprovedActionResult> ExecutePreApprovedActionAsync(
            string koreId,
            PreApprovedAction action,
            CancellationToken ct = default)
        {
            var result = new PreApprovedActionResult
            {
                KoreId = koreId,
                Action = action,
                ExecutedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                var lickSignature = await GenerateLickSignatureAsync(koreId, action.ToString(), DateTime.UtcNow, ct);

                switch (action)
                {
                    case PreApprovedAction.WITHDRAW:
                        var fppRecord = await _forcedPostingProtocol.GetFppRecordAsync(koreId, ct);
                        if (fppRecord?.PreferredExitRoutes?.Length > 0)
                        {
                            var withdrawResult = await _forcedPostingProtocol.AttemptWithdrawalAsync(koreId, new WithdrawalAttemptRequest
                            {
                                ExitRoute = fppRecord.PreferredExitRoutes[0],
                                TargetBankSwift = GetPreferredTargetBank(fppRecord.BankSwift),
                                TargetAccount = "TREASURY_ACCOUNT"
                            }, ct);
                            result.Success = withdrawResult.Success;
                            result.Details = $"Withdrawal attempted via {fppRecord.PreferredExitRoutes[0]}";
                        }
                        break;

                    case PreApprovedAction.REROUTE:
                        var rerouteResult = await _forcedPostingProtocol.AttemptRerouteAsync(koreId, new RerouteAttemptRequest
                        {
                            TargetBankSwift = GetPreferredTargetBank(""),
                            TargetAccount = "TREASURY_ACCOUNT",
                            RerouteType = "TREASURY_TO_TREASURY"
                        }, ct);
                        result.Success = rerouteResult.Success;
                        result.Details = "Reroute attempted to preferred bank";
                        break;

                    case PreApprovedAction.LEGAL_PREP:
                        var legalResult = await _forcedPostingProtocol.GenerateLegalNoticeAsync(koreId, ct);
                        result.Success = legalResult.Success;
                        result.Details = "Legal notice generated";
                        break;

                    case PreApprovedAction.COMPLIANCE_PREP:
                        await _messageBus.PublishAsync("compliance-prep-events", new
                        {
                            EventType = "COMPLIANCE_PREP_INITIATED",
                            koreId,
                            Timestamp = DateTime.UtcNow
                        });
                        result.Success = true;
                        result.Details = "Compliance preparation initiated";
                        break;

                    case PreApprovedAction.DOSSIER_GENERATION:
                        var stateRecord = await _ledgerStateMachine.GetStateRecordAsync(koreId, ct);
                        if (stateRecord != null)
                        {
                            var dossierResult = await _regulatorDossierGenerator.GenerateDossierAsync(new DossierGenerationRequest
                            {
                                KoreId = koreId,
                                TargetRegulator = DetermineTargetRegulator(stateRecord.BankSwift)
                            }, ct);
                            result.Success = dossierResult.Success;
                            result.Details = $"Dossier generated: {dossierResult.DossierId}";
                        }
                        break;

                    case PreApprovedAction.BANK_OPS_NOTIFICATION:
                        await _messageBus.PublishAsync("bank-ops-notifications", new
                        {
                            NotificationType = "SENTINEL_ALERT",
                            koreId,
                            Priority = "HIGH",
                            Timestamp = DateTime.UtcNow
                        });
                        result.Success = true;
                        result.Details = "Bank ops notification sent";
                        break;

                    case PreApprovedAction.TREASURY_ALERT:
                        await _messageBus.PublishAsync("treasury-alerts", new
                        {
                            AlertType = "SENTINEL_DIVERGENCE_ALERT",
                            koreId,
                            Priority = "HIGH",
                            Timestamp = DateTime.UtcNow
                        });
                        result.Success = true;
                        result.Details = "Treasury alert sent";
                        break;

                    case PreApprovedAction.EXECUTIVE_ESCALATION:
                        await _messageBus.PublishAsync("executive-escalations", new
                        {
                            EscalationType = "SENTINEL_EXECUTIVE_ESCALATION",
                            koreId,
                            Priority = "CRITICAL",
                            Timestamp = DateTime.UtcNow
                        });
                        result.Success = true;
                        result.Details = "Executive escalation triggered";
                        break;

                    case PreApprovedAction.REGULATORY_SUBMISSION_PREP:
                        await _messageBus.PublishAsync("regulatory-submission-prep", new
                        {
                            PrepType = "SENTINEL_REGULATORY_PREP",
                            koreId,
                            Timestamp = DateTime.UtcNow
                        });
                        result.Success = true;
                        result.Details = "Regulatory submission preparation initiated";
                        break;

                    default:
                        result.Success = true;
                        result.Details = "No action required";
                        break;
                }

                result.LickSignature = lickSignature;

                await _auditTrail.LogAsync("SentinelAuthority.PreApprovedActionExecuted", new
                {
                    koreId,
                    Action = action.ToString(),
                    result.Success,
                    result.Details,
                    lickSignature
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_AUTHORITY: Pre-approved action {Action} failed for KoreId {KoreId}",
                    action, koreId);

                result.ErrorCode = "ACTION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SentinelMonitorResult> MonitorAndExecuteAsync(
            int limit = 100,
            CancellationToken ct = default)
        {
            var result = new SentinelMonitorResult
            {
                MonitoredAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL_AUTHORITY: Running monitor and execute cycle");

                var monitorResult = await _postingFailureDetector.MonitorSlaComplianceAsync(ct);

                var executionResults = new List<SentinelExecutionResult>();

                var activeFailures = await _postingFailureDetector.GetActiveFailuresAsync(null, limit, ct);

                foreach (var failure in activeFailures)
                {
                    var actions = DetermineActionsForFailure(failure);
                    if (actions.Any())
                    {
                        var executionResult = await ExecuteAuthorityAsync(failure.KoreId, new SentinelExecutionRequest
                        {
                            RequestedActions = actions
                        }, ct);
                        executionResults.Add(executionResult);
                    }
                }

                result.Success = true;
                result.TotalMonitored = activeFailures.Count;
                result.ExecutionsTriggered = executionResults.Count(r => r.Success);
                result.ExecutionResults = executionResults;

                _logger.LogInformation(
                    "SENTINEL_AUTHORITY: Monitor complete. Monitored: {Monitored}, Executed: {Executed}",
                    result.TotalMonitored, result.ExecutionsTriggered);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL_AUTHORITY: Monitor and execute failed");

                result.ErrorCode = "MONITOR_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SentinelStatusResult> GetSentinelStatusAsync(
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            return new SentinelStatusResult
            {
                GeneratedAt = DateTime.UtcNow,
                Success = true,
                Mode = _currentMode,
                IsSubscribed = _isSubscribed,
                TotalExecutionRecords = _executionRecords.Count,
                TotalBankIndices = _bankBehaviorIndices.Count,
                PreferredBanks = _bankBehaviorIndices.Values.Count(b => b.PreferredForRouting),
                HighRiskBanks = _bankBehaviorIndices.Values.Count(b => b.RiskTier == "HIGH" || b.RiskTier == "ELEVATED")
            };
        }

        private List<PreApprovedAction> DetermineActionsForFailure(PostingFailureRecord failure)
        {
            var actions = new List<PreApprovedAction>();

            switch (failure.CurrentEscalationTier)
            {
                case EscalationTier.OPS_ALERT:
                    actions.Add(PreApprovedAction.BANK_OPS_NOTIFICATION);
                    break;

                case EscalationTier.TREASURY_NOTICE:
                    actions.Add(PreApprovedAction.TREASURY_ALERT);
                    actions.Add(PreApprovedAction.BANK_OPS_NOTIFICATION);
                    break;

                case EscalationTier.COMPLIANCE_MEMO:
                    actions.Add(PreApprovedAction.COMPLIANCE_PREP);
                    actions.Add(PreApprovedAction.TREASURY_ALERT);
                    break;

                case EscalationTier.REGULATOR_DOSSIER:
                    actions.Add(PreApprovedAction.DOSSIER_GENERATION);
                    actions.Add(PreApprovedAction.COMPLIANCE_PREP);
                    actions.Add(PreApprovedAction.EXECUTIVE_ESCALATION);
                    break;

                case EscalationTier.FORCED_EXIT:
                    actions.Add(PreApprovedAction.WITHDRAW);
                    actions.Add(PreApprovedAction.LEGAL_PREP);
                    actions.Add(PreApprovedAction.REGULATORY_SUBMISSION_PREP);
                    break;
            }

            return actions;
        }

        private async Task UpdateBankBehaviorFromExecutionAsync(
            string bankSwift,
            LedgerStateRecord stateRecord,
            CancellationToken ct)
        {
            var postingLatencyHours = stateRecord.SettledAt.HasValue && stateRecord.PostedAt.HasValue
                ? (stateRecord.PostedAt.Value - stateRecord.SettledAt.Value).TotalHours
                : (DateTime.UtcNow - (stateRecord.SettledAt ?? DateTime.UtcNow)).TotalHours;

            await UpdateBankBehaviorIndexAsync(bankSwift, new BankBehaviorUpdateRequest
            {
                PostingLatencyHours = postingLatencyHours,
                DivergenceOccurred = stateRecord.IsDivergent,
                SoftLockOccurred = stateRecord.DivergenceType?.Contains("SOFT_LOCK") == true,
                TransactionCompleted = true
            }, ct);
        }

        private double CalculateLatencyScore(double averageLatencyHours)
        {
            if (averageLatencyHours <= 2) return 100;
            if (averageLatencyHours <= 4) return 90;
            if (averageLatencyHours <= 6) return 80;
            if (averageLatencyHours <= 12) return 70;
            if (averageLatencyHours <= 24) return 50;
            if (averageLatencyHours <= 48) return 30;
            return 10;
        }

        private double CalculateSoftLockScore(int incidents, int totalTransactions)
        {
            if (totalTransactions == 0) return 50;
            var rate = (double)incidents / totalTransactions;
            if (rate <= 0.001) return 100;
            if (rate <= 0.005) return 90;
            if (rate <= 0.01) return 80;
            if (rate <= 0.02) return 70;
            if (rate <= 0.05) return 50;
            return 30;
        }

        private double CalculateRepeatOffenderScore(double divergenceRate)
        {
            if (divergenceRate <= 0.001) return 100;
            if (divergenceRate <= 0.005) return 90;
            if (divergenceRate <= 0.01) return 80;
            if (divergenceRate <= 0.02) return 70;
            if (divergenceRate <= 0.05) return 50;
            return 30;
        }

        private string DetermineRiskTier(double overallScore)
        {
            if (overallScore >= 85) return "MINIMAL";
            if (overallScore >= 75) return "LOW";
            if (overallScore >= 65) return "MODERATE";
            if (overallScore >= 55) return "ELEVATED";
            return "HIGH";
        }

        private string GetPreferredTargetBank(string sourceBankSwift)
        {
            var preferredBanks = _bankBehaviorIndices.Values
                .Where(b => b.PreferredForRouting && b.BankSwift != sourceBankSwift)
                .OrderByDescending(b => b.OverallScore)
                .ToList();

            return preferredBanks.FirstOrDefault()?.BankSwift ?? "CHABORNJXXX";
        }

        private RegulatorType DetermineTargetRegulator(string bankSwift)
        {
            if (string.IsNullOrEmpty(bankSwift)) return RegulatorType.BIS;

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

        private Task<string> GenerateLickSignatureAsync(
            string koreId,
            string action,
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

    public class SentinelExecutionRequest
    {
        public List<PreApprovedAction> RequestedActions { get; set; } = new();
        public string? RequestedBy { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class SentinelExecutionResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public bool Success { get; set; }
        public SentinelExecutionRecord? ExecutionRecord { get; set; }
        public List<PreApprovedAction>? ActionsExecuted { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class SentinelExecutionRecord
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? LastExecutedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public List<SentinelActionHistoryEntry> ActionHistory { get; set; } = new();
    }

    public class SentinelActionHistoryEntry
    {
        public PreApprovedAction Action { get; set; }
        public DateTime Timestamp { get; set; }
        public string? LickSignature { get; set; }
        public bool Success { get; set; }
        public string? Details { get; set; }
    }

    public class SentinelSubscriptionResult
    {
        public DateTime SubscribedAt { get; set; }
        public bool Success { get; set; }
        public string[]? SubscribedChannels { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class BankBehaviorIndex
    {
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public double OverallScore { get; set; }
        public double PostingLatencyScore { get; set; }
        public double SoftLockFrequencyScore { get; set; }
        public double RepeatOffenderScore { get; set; }
        public double AveragePostingLatencyHours { get; set; }
        public int SoftLockIncidents { get; set; }
        public int TotalTransactions { get; set; }
        public int DivergentTransactions { get; set; }
        public double DivergenceRate { get; set; }
        public DateTime LastUpdated { get; set; }
        public string RiskTier { get; set; } = string.Empty;
        public bool PreferredForRouting { get; set; }
    }

    public class BankBehaviorUpdateRequest
    {
        public double? PostingLatencyHours { get; set; }
        public bool SoftLockOccurred { get; set; }
        public bool DivergenceOccurred { get; set; }
        public bool TransactionCompleted { get; set; }
    }

    public class BankBehaviorUpdateResult
    {
        public string BankSwift { get; set; } = string.Empty;
        public DateTime UpdatedAt { get; set; }
        public bool Success { get; set; }
        public BankBehaviorIndex? UpdatedIndex { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class BankRankingResult
    {
        public DateTime GeneratedAt { get; set; }
        public bool Success { get; set; }
        public List<BankRanking>? Rankings { get; set; }
        public int TotalBanks { get; set; }
        public int PreferredBanks { get; set; }
    }

    public class BankRanking
    {
        public int Rank { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public double OverallScore { get; set; }
        public string RiskTier { get; set; } = string.Empty;
        public bool PreferredForRouting { get; set; }
    }

    public class PreApprovedActionResult
    {
        public string KoreId { get; set; } = string.Empty;
        public PreApprovedAction Action { get; set; }
        public DateTime ExecutedAt { get; set; }
        public bool Success { get; set; }
        public string? Details { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class SentinelMonitorResult
    {
        public DateTime MonitoredAt { get; set; }
        public bool Success { get; set; }
        public int TotalMonitored { get; set; }
        public int ExecutionsTriggered { get; set; }
        public List<SentinelExecutionResult>? ExecutionResults { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class SentinelStatusResult
    {
        public DateTime GeneratedAt { get; set; }
        public bool Success { get; set; }
        public SentinelMode Mode { get; set; }
        public bool IsSubscribed { get; set; }
        public int TotalExecutionRecords { get; set; }
        public int TotalBankIndices { get; set; }
        public int PreferredBanks { get; set; }
        public int HighRiskBanks { get; set; }
    }

    #endregion
}
