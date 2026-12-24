using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;
using System.Security.Cryptography;
using Microsoft.Extensions.Configuration;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// REAL-TIME EXECUTIVE DASHBOARD SERVICE (Section 8)
    /// Version: 7.7.7
    /// 
    /// Dashboard: Settlement Truth Control Panel
    /// 
    /// Live Tiles:
    /// - Settlement State (per transaction)
    /// - Bank vs Truth mismatch count
    /// - Time-in-state heatmap
    /// - SLA breach countdown
    /// - Regulator escalations issued
    /// - Legal notices sent
    /// - Treasury bypass activations
    /// 
    /// Views:
    /// - Board (high-level risk &amp; exposure)
    /// - Treasury (liquidity &amp; availability)
    /// - Legal/Compliance (incidents &amp; notices)
    /// 
    /// Updates are event-driven, not batch.
    /// </summary>
    public interface ISettlementTruthDashboardService
    {
        Task<SettlementTruthDashboardData> GetDashboardDataAsync(DashboardView view, CancellationToken ct = default);
        Task<List<TransactionSettlementState>> GetTransactionStatesAsync(string? bankCode = null, CancellationToken ct = default);
        Task<int> GetMismatchCountAsync(CancellationToken ct = default);
        Task<Dictionary<string, int>> GetTimeInStateHeatmapAsync(CancellationToken ct = default);
        Task<List<SlaBreachCountdown>> GetSlaBreachCountdownsAsync(CancellationToken ct = default);
        Task<DashboardMetrics> GetMetricsAsync(CancellationToken ct = default);
        Task UpdateTransactionStateAsync(string koreId, string bankCode, SettlementStatus status, LedgerState bankState, LedgerState truthState, CancellationToken ct = default);
        Task RecordRegulatorEscalationAsync(string koreId, RegulatorType regulator, CancellationToken ct = default);
        Task RecordLegalNoticeAsync(string koreId, LegalNoticeType noticeType, CancellationToken ct = default);
        Task RecordTreasuryBypassAsync(string koreId, decimal amount, string currency, CancellationToken ct = default);
        Task<BoardViewData> GetBoardViewAsync(CancellationToken ct = default);
        Task<TreasuryViewData> GetTreasuryViewAsync(CancellationToken ct = default);
        Task<LegalComplianceViewData> GetLegalComplianceViewAsync(CancellationToken ct = default);
    }

    public class DashboardMetrics
    {
        public int TotalTransactions { get; set; }
        public int SettlementProvenCount { get; set; }
        public int PendingProofCount { get; set; }
        public int LedgerImpairedCount { get; set; }
        public int MismatchCount { get; set; }
        public int SlaBreachCount { get; set; }
        public int RegulatorEscalationsIssued { get; set; }
        public int LegalNoticesSent { get; set; }
        public int TreasuryBypassActivations { get; set; }
        public decimal TotalValueAtRisk { get; set; }
        public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
    }

    public class BoardViewData
    {
        public string ViewId { get; set; } = $"BOARD-{DateTime.UtcNow:yyyyMMddHHmmss}";
        public int HighRiskTransactions { get; set; }
        public int MediumRiskTransactions { get; set; }
        public int LowRiskTransactions { get; set; }
        public decimal TotalExposure { get; set; }
        public Dictionary<string, int> RiskByBank { get; set; } = new();
        public Dictionary<string, int> RiskByRegulator { get; set; } = new();
        public List<string> CriticalAlerts { get; set; } = new();
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    }

    public class TreasuryViewData
    {
        public string ViewId { get; set; } = $"TREASURY-{DateTime.UtcNow:yyyyMMddHHmmss}";
        public decimal TotalLiquidityAvailable { get; set; }
        public decimal TotalLiquidityPending { get; set; }
        public decimal TotalLiquidityBlocked { get; set; }
        public Dictionary<string, decimal> LiquidityByBank { get; set; } = new();
        public Dictionary<string, decimal> LiquidityByCurrency { get; set; } = new();
        public int TreasuryBypassesActive { get; set; }
        public decimal TreasuryBypassTotalAmount { get; set; }
        public List<TreasuryBypassSummary> RecentBypasses { get; set; } = new();
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    }

    public class TreasuryBypassSummary
    {
        public string KoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ActivatedAt { get; set; }
    }

    public class LegalComplianceViewData
    {
        public string ViewId { get; set; } = $"LEGAL-{DateTime.UtcNow:yyyyMMddHHmmss}";
        public int TotalIncidents { get; set; }
        public int OpenIncidents { get; set; }
        public int ResolvedIncidents { get; set; }
        public int LegalNoticesPending { get; set; }
        public int LegalNoticesDelivered { get; set; }
        public int RegulatorEscalationsPending { get; set; }
        public int RegulatorEscalationsSubmitted { get; set; }
        public Dictionary<string, int> IncidentsByBank { get; set; } = new();
        public Dictionary<string, int> NoticesByJurisdiction { get; set; } = new();
        public List<LegalIncidentSummary> RecentIncidents { get; set; } = new();
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    }

    public class LegalIncidentSummary
    {
        public string IncidentId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string IncidentType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class SettlementTruthDashboardService : ISettlementTruthDashboardService
    {
        private readonly ILogger<SettlementTruthDashboardService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly IBankRegulatorProfileService _bankProfileService;
        private readonly ISettlementTruthStateRepository _stateRepository;
        private readonly IConfiguration _configuration;

        public SettlementTruthDashboardService(
            ILogger<SettlementTruthDashboardService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            IBankRegulatorProfileService bankProfileService,
            ISettlementTruthStateRepository stateRepository,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _bankProfileService = bankProfileService;
            _stateRepository = stateRepository;
            _configuration = configuration;

            SettlementTruthProductionGuard.EnsurePersistentStoreConfigured(
                _configuration,
                nameof(SettlementTruthDashboardService));
        }

        public async Task<SettlementTruthDashboardData> GetDashboardDataAsync(DashboardView view, CancellationToken ct = default)
        {
            _logger.LogInformation("SettlementTruthDashboard: Getting dashboard data for view {View}", view);
            var counters = await _stateRepository.GetDashboardCountersAsync(ct);

            var dashboardData = new SettlementTruthDashboardData
            {
                CurrentView = view,
                TransactionStates = await GetTransactionStatesAsync(null, ct),
                BankVsTruthMismatchCount = await GetMismatchCountAsync(ct),
                TimeInStateHeatmap = await GetTimeInStateHeatmapAsync(ct),
                SlaBreachCountdowns = await GetSlaBreachCountdownsAsync(ct),
                RegulatorEscalationsIssued = counters.RegulatorEscalationsIssued,
                LegalNoticesSent = counters.LegalNoticesSent,
                TreasuryBypassActivations = counters.TreasuryBypassActivations,
                GeneratedAt = DateTime.UtcNow
            };

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                dashboardData.DashboardId,
                dashboardData.CurrentView,
                dashboardData.BankVsTruthMismatchCount,
                dashboardData.GeneratedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            dashboardData.LickSignature = signResult;

            // Publish dashboard refresh event
            await _messageBus.PublishAsync("dashboard-events", new
            {
                EventType = "DASHBOARD_REFRESHED",
                dashboardData.DashboardId,
                View = view.ToString(),
                dashboardData.GeneratedAt
            });

            return dashboardData;
        }

        public async Task<List<TransactionSettlementState>> GetTransactionStatesAsync(string? bankCode = null, CancellationToken ct = default)
        {
            var states = await _stateRepository.GetTransactionStatesAsync(ct);

            if (!string.IsNullOrEmpty(bankCode))
            {
                states = states.Where(s => s.BankCode.Equals(bankCode, StringComparison.OrdinalIgnoreCase)).ToList();
            }

            return states;
        }

        public async Task<int> GetMismatchCountAsync(CancellationToken ct = default)
        {
            var states = await _stateRepository.GetTransactionStatesAsync(ct);
            return states.Count(s => s.Mismatch);
        }

        public async Task<Dictionary<string, int>> GetTimeInStateHeatmapAsync(CancellationToken ct = default)
        {
            var heatmap = new Dictionary<string, int>
            {
                { "0-15min", 0 },
                { "15-30min", 0 },
                { "30-60min", 0 },
                { "1-2hr", 0 },
                { "2-4hr", 0 },
                { "4-8hr", 0 },
                { "8-24hr", 0 },
                { ">24hr", 0 }
            };

            var states = await _stateRepository.GetTransactionStatesAsync(ct);
            foreach (var state in states)
            {
                var minutes = state.TimeInCurrentState.TotalMinutes;

                if (minutes < 15) heatmap["0-15min"]++;
                else if (minutes < 30) heatmap["15-30min"]++;
                else if (minutes < 60) heatmap["30-60min"]++;
                else if (minutes < 120) heatmap["1-2hr"]++;
                else if (minutes < 240) heatmap["2-4hr"]++;
                else if (minutes < 480) heatmap["4-8hr"]++;
                else if (minutes < 1440) heatmap["8-24hr"]++;
                else heatmap[">24hr"]++;
            }

            return heatmap;
        }

        public async Task<List<SlaBreachCountdown>> GetSlaBreachCountdownsAsync(CancellationToken ct = default)
        {
            var countdowns = new List<SlaBreachCountdown>();

            var states = await _stateRepository.GetTransactionStatesAsync(ct);
            foreach (var state in states)
            {
                if (state.SettlementStatus != SettlementStatus.SETTLEMENT_PROVEN) continue;

                var bankProfile = await _bankProfileService.GetBankProfileAsync(state.BankCode, ct);

                var startTime = await _stateRepository.GetSlaStartTimeAsync(state.KoreId, ct);
                if (startTime.HasValue)
                {
                    var elapsed = (int)(DateTime.UtcNow - startTime.Value).TotalMinutes;
                    var remaining = bankProfile.PostingSlaMinutes - elapsed;

                    countdowns.Add(new SlaBreachCountdown
                    {
                        KoreId = state.KoreId,
                        BankCode = state.BankCode,
                        SlaThresholdMinutes = bankProfile.PostingSlaMinutes,
                        ElapsedMinutes = elapsed,
                        RemainingMinutes = Math.Max(0, remaining),
                        Breached = remaining < 0,
                        DeadlineUtc = startTime.Value.AddMinutes(bankProfile.PostingSlaMinutes)
                    });
                }
            }

            return countdowns.OrderBy(c => c.RemainingMinutes).ToList();
        }

        public async Task<DashboardMetrics> GetMetricsAsync(CancellationToken ct = default)
        {
            var states = await _stateRepository.GetTransactionStatesAsync(ct);
            var counters = await _stateRepository.GetDashboardCountersAsync(ct);

            var metrics = new DashboardMetrics
            {
                TotalTransactions = states.Count,
                SettlementProvenCount = states.Count(s => s.SettlementStatus == SettlementStatus.SETTLEMENT_PROVEN),
                PendingProofCount = states.Count(s => s.SettlementStatus == SettlementStatus.PENDING_PROOF),
                LedgerImpairedCount = states.Count(s => s.SettlementStatus == SettlementStatus.LEDGER_IMPAIRED),
                MismatchCount = states.Count(s => s.Mismatch),
                SlaBreachCount = states.Count(s => s.SettlementStatus == SettlementStatus.ESCALATED),
                RegulatorEscalationsIssued = counters.RegulatorEscalationsIssued,
                LegalNoticesSent = counters.LegalNoticesSent,
                TreasuryBypassActivations = counters.TreasuryBypassActivations,
                LastUpdated = DateTime.UtcNow
            };

            return metrics;
        }

        public async Task UpdateTransactionStateAsync(
            string koreId,
            string bankCode,
            SettlementStatus status,
            LedgerState bankState,
            LedgerState truthState,
            CancellationToken ct = default)
        {
            _logger.LogInformation("SettlementTruthDashboard: Updating transaction state for {KoreId}", koreId);

            var now = DateTime.UtcNow;
            var existingState = await _stateRepository.GetTransactionStateAsync(koreId, ct);
            var timeInState = existingState != null
                ? now - existingState.LastUpdated
                : TimeSpan.Zero;

            var newState = new TransactionSettlementState
            {
                KoreId = koreId,
                BankCode = bankCode,
                SettlementStatus = status,
                BankLedgerState = bankState,
                TruthLedgerState = truthState,
                Mismatch = bankState != truthState && bankState != LedgerState.UNKNOWN,
                TimeInCurrentState = timeInState,
                LastUpdated = now
            };

            await _stateRepository.UpsertTransactionStateAsync(newState, ct);

            // Track SLA start time when settlement is proven
            if (status == SettlementStatus.SETTLEMENT_PROVEN)
            {
                await _stateRepository.EnsureSlaStartTimeAsync(koreId, now, ct);
            }

            // Publish state update event (event-driven, not batch)
            await _messageBus.PublishAsync("dashboard-events", new
            {
                EventType = "TRANSACTION_STATE_UPDATED",
                KoreId = koreId,
                BankCode = bankCode,
                Status = status.ToString(),
                BankState = bankState.ToString(),
                TruthState = truthState.ToString(),
                Mismatch = newState.Mismatch,
                Timestamp = now
            });

            await _auditTrail.LogAsync("SettlementTruthDashboard.TransactionStateUpdated", new
            {
                KoreId = koreId,
                BankCode = bankCode,
                Status = status.ToString(),
                Mismatch = newState.Mismatch,
                Timestamp = now
            });
        }

        public async Task RecordRegulatorEscalationAsync(string koreId, RegulatorType regulator, CancellationToken ct = default)
        {
            _logger.LogInformation("SettlementTruthDashboard: Recording regulator escalation for {KoreId} to {Regulator}",
                koreId, regulator);

            await _stateRepository.IncrementRegulatorEscalationsAsync(ct);
            var counters = await _stateRepository.GetDashboardCountersAsync(ct);

            await _messageBus.PublishAsync("dashboard-events", new
            {
                EventType = "REGULATOR_ESCALATION_RECORDED",
                KoreId = koreId,
                Regulator = regulator.ToString(),
                TotalEscalations = counters.RegulatorEscalationsIssued,
                Timestamp = DateTime.UtcNow
            });
        }

        public async Task RecordLegalNoticeAsync(string koreId, LegalNoticeType noticeType, CancellationToken ct = default)
        {
            _logger.LogInformation("SettlementTruthDashboard: Recording legal notice for {KoreId}, Type: {Type}",
                koreId, noticeType);

            await _stateRepository.IncrementLegalNoticesAsync(ct);
            var state = await _stateRepository.GetTransactionStateAsync(koreId, ct);
            var incident = new LegalIncidentSummary
            {
                IncidentId = $"INC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40),
                KoreId = koreId,
                BankCode = state?.BankCode ?? string.Empty,
                IncidentType = noticeType.ToString(),
                Status = "ISSUED",
                CreatedAt = DateTime.UtcNow
            };
            await _stateRepository.AppendLegalIncidentAsync(incident, ct);
            var counters = await _stateRepository.GetDashboardCountersAsync(ct);

            await _messageBus.PublishAsync("dashboard-events", new
            {
                EventType = "LEGAL_NOTICE_RECORDED",
                KoreId = koreId,
                NoticeType = noticeType.ToString(),
                TotalNotices = counters.LegalNoticesSent,
                Timestamp = DateTime.UtcNow
            });
        }

        public async Task RecordTreasuryBypassAsync(string koreId, decimal amount, string currency, CancellationToken ct = default)
        {
            _logger.LogInformation("SettlementTruthDashboard: Recording treasury bypass for {KoreId}, Amount: {Amount} {Currency}",
                koreId, amount, currency);

            await _stateRepository.IncrementTreasuryBypassActivationsAsync(ct);
            await _stateRepository.AppendTreasuryBypassAsync(new TreasuryBypassSummary
            {
                KoreId = koreId,
                Amount = amount,
                Currency = currency,
                ActivatedAt = DateTime.UtcNow
            }, ct);
            var counters = await _stateRepository.GetDashboardCountersAsync(ct);

            await _messageBus.PublishAsync("dashboard-events", new
            {
                EventType = "TREASURY_BYPASS_RECORDED",
                KoreId = koreId,
                Amount = amount,
                Currency = currency,
                TotalBypasses = counters.TreasuryBypassActivations,
                Timestamp = DateTime.UtcNow
            });
        }

        public async Task<BoardViewData> GetBoardViewAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SettlementTruthDashboard: Getting Board view data");

            var states = await _stateRepository.GetTransactionStatesAsync(ct);
            var counters = await _stateRepository.GetDashboardCountersAsync(ct);
            var boardView = new BoardViewData();

            // Calculate risk levels based on SLA breach and mismatch status
            foreach (var state in states)
            {
                var bankProfile = await _bankProfileService.GetBankProfileAsync(state.BankCode, ct);

                var startTime = await _stateRepository.GetSlaStartTimeAsync(state.KoreId, ct);
                if (startTime.HasValue)
                {
                    var elapsed = (DateTime.UtcNow - startTime.Value).TotalMinutes;
                    var breachRatio = elapsed / bankProfile.PostingSlaMinutes;

                    if (breachRatio > 2 || state.SettlementStatus == SettlementStatus.LEDGER_IMPAIRED)
                    {
                        boardView.HighRiskTransactions++;
                    }
                    else if (breachRatio > 1 || state.Mismatch)
                    {
                        boardView.MediumRiskTransactions++;
                    }
                    else
                    {
                        boardView.LowRiskTransactions++;
                    }
                }
                else
                {
                    boardView.LowRiskTransactions++;
                }

                // Aggregate by bank
                if (!boardView.RiskByBank.ContainsKey(state.BankCode))
                    boardView.RiskByBank[state.BankCode] = 0;
                if (state.Mismatch || state.SettlementStatus == SettlementStatus.LEDGER_IMPAIRED)
                    boardView.RiskByBank[state.BankCode]++;
            }

            // Generate critical alerts
            if (boardView.HighRiskTransactions > 0)
            {
                boardView.CriticalAlerts.Add($"{boardView.HighRiskTransactions} transactions at HIGH RISK");
            }
            if (counters.RegulatorEscalationsIssued > 0)
            {
                boardView.CriticalAlerts.Add($"{counters.RegulatorEscalationsIssued} regulator escalations issued");
            }

            return boardView;
        }

        public async Task<TreasuryViewData> GetTreasuryViewAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SettlementTruthDashboard: Getting Treasury view data");

            var counters = await _stateRepository.GetDashboardCountersAsync(ct);
            var bypasses = await _stateRepository.GetTreasuryBypassesAsync(ct);
            var states = await _stateRepository.GetTransactionStatesAsync(ct);

            var treasuryView = new TreasuryViewData
            {
                TreasuryBypassesActive = counters.TreasuryBypassActivations
            };

            treasuryView.RecentBypasses = bypasses.TakeLast(10).ToList();
            treasuryView.TreasuryBypassTotalAmount = bypasses.Sum(b => b.Amount);

            // Aggregate liquidity by bank
            foreach (var state in states)
            {
                if (!treasuryView.LiquidityByBank.ContainsKey(state.BankCode))
                    treasuryView.LiquidityByBank[state.BankCode] = 0;

                if (state.TruthLedgerState == LedgerState.SPENDABLE)
                    treasuryView.TotalLiquidityAvailable++;
                else if (state.TruthLedgerState == LedgerState.AVAILABLE)
                    treasuryView.TotalLiquidityPending++;
                else
                    treasuryView.TotalLiquidityBlocked++;
            }

            return treasuryView;
        }

        public async Task<LegalComplianceViewData> GetLegalComplianceViewAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("SettlementTruthDashboard: Getting Legal/Compliance view data");

            var counters = await _stateRepository.GetDashboardCountersAsync(ct);
            var incidents = await _stateRepository.GetLegalIncidentsAsync(ct);

            var legalView = new LegalComplianceViewData
            {
                LegalNoticesDelivered = counters.LegalNoticesSent,
                RegulatorEscalationsSubmitted = counters.RegulatorEscalationsIssued
            };

            legalView.TotalIncidents = incidents.Count;
            legalView.RecentIncidents = incidents.TakeLast(10).ToList();

            foreach (var incident in incidents)
            {
                if (!string.IsNullOrWhiteSpace(incident.BankCode))
                {
                    if (!legalView.IncidentsByBank.ContainsKey(incident.BankCode))
                        legalView.IncidentsByBank[incident.BankCode] = 0;
                    legalView.IncidentsByBank[incident.BankCode]++;
                }
            }

            return legalView;
        }
    }
}
