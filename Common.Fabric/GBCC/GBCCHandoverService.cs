using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Persistence;
using KoreNet.Common.Persistence;

namespace Common.Fabric.GBCC
{
    public interface IGBCCHandoverService
    {
        Task<GBCCHandoverResult> ExecuteHandoverAsync(GBCCHandoverRequest request, CancellationToken ct = default);
        Task<GBCCRevokeResult> RevokeHandoverAsync(GBCCRevokeRequest request, CancellationToken ct = default);
        Task<GBCCVerificationSummary> GetVerificationSummaryAsync(CancellationToken ct = default);
        Task<GBCCSystemControlConfig> GetSystemControlConfigAsync(CancellationToken ct = default);
        Task<List<SentinelRuleBinding>> GetActiveSentinelRulesAsync(CancellationToken ct = default);
        Task<BankACKMessage> ProcessBankACKAsync(string rawMessage, string senderDomain, bool spfPass, bool dkimPass, bool dmarcPass, CancellationToken ct = default);
        Task<ExecutionDemand> IssueExecutionDemandAsync(ExecutionDemand demand, CancellationToken ct = default);
        Task<GBCCDailyReport> GenerateDailyReportAsync(DateTime reportDate, CancellationToken ct = default);
        Task<bool> CheckSLABreachAsync(string demandId, CancellationToken ct = default);
        Task<bool> ExecuteFallbackAsync(string demandId, CancellationToken ct = default);
    }

    public class GBCCHandoverService : IGBCCHandoverService
    {
        private readonly ILogger<GBCCHandoverService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly PostgresJsonStateStore? _stateStore;

        private GBCCSystemControlConfig _systemControlConfig = new();
        private readonly List<SentinelRuleBinding> _activeSentinelRules = new();
        private AutoManualCreditFallbackRule _fallbackRule = new();
        private OpsMailboxConfig _opsMailboxConfig = new();
        private BankACKIngressConfig _ackIngressConfig = new();
        private LICKIntegrationConfig _lickConfig = new();
        private readonly List<WhitelistedBankDomain> _whitelistedDomains = new();
        private readonly List<ExecutionDemand> _executionDemands = new();
        private readonly List<BankACKMessage> _receivedACKs = new();
        private readonly List<SLABreachItem> _slaBreaches = new();
        private readonly object _stateLock = new();
        private readonly SemaphoreSlim _stateLoadGate = new(1, 1);
        private bool _stateLoaded;

        private const string StateKey = "gbcc:handover:state";
        private static readonly JsonSerializerOptions StateJsonOptions = new(JsonSerializerDefaults.Web);

        public GBCCHandoverService(
            ILogger<GBCCHandoverService> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _configuration = configuration;
            _stateStore = PostgresJsonStateStore.TryCreate(configuration);
            InitializeDefaultWhitelistedDomains();
        }

        private void InitializeDefaultWhitelistedDomains()
        {
            var defaultDomains = new List<WhitelistedBankDomain>
            {
                new() { Domain = "jpmorgan.com", BankName = "JPMorgan Chase", BankCode = "JPMCUS", SwiftCode = "CHASUS33" },
                new() { Domain = "chase.com", BankName = "JPMorgan Chase", BankCode = "JPMCUS", SwiftCode = "CHASUS33" },
                new() { Domain = "citi.com", BankName = "Citibank", BankCode = "CITI", SwiftCode = "CITIUS33" },
                new() { Domain = "citibank.com", BankName = "Citibank", BankCode = "CITI", SwiftCode = "CITIUS33" },
                new() { Domain = "hsbc.com", BankName = "HSBC", BankCode = "HSBC", SwiftCode = "HSBCHKHH" },
                new() { Domain = "standardbank.co.za", BankName = "Standard Bank", BankCode = "SBSA", SwiftCode = "SBZAZAJJ" },
                new() { Domain = "absa.co.za", BankName = "ABSA Bank", BankCode = "ABSA", SwiftCode = "ABSAZAJJ" },
                                new() { Domain = "fnb.co.za", BankName = "First National Bank", BankCode = "FNB", SwiftCode = "FIRNZAJJ" },
                                new() { Domain = "nedbank.co.za", BankName = "Nedbank", BankCode = "NEDBANK", SwiftCode = "NEDSZAJJ" },
                                new() { Domain = "capitecbank.co.za", BankName = "Capitec Bank", BankCode = "CAPITEC", SwiftCode = "CABLZAJJ" },
                                new() { Domain = "barclays.com", BankName = "Barclays", BankCode = "BARCLAYS", SwiftCode = "BARCGB22" },
                new() { Domain = "db.com", BankName = "Deutsche Bank", BankCode = "DEUTSCHE", SwiftCode = "DEUTDEFF" },
                new() { Domain = "ubs.com", BankName = "UBS", BankCode = "UBS", SwiftCode = "UBSWCHZH" },
                new() { Domain = "credit-suisse.com", BankName = "Credit Suisse", BankCode = "CS", SwiftCode = "CRESCHZZ" },
                new() { Domain = "wise.com", BankName = "Wise", BankCode = "WISE", SwiftCode = "TRWIBEB1" },
                new() { Domain = "emiratesnbd.com", BankName = "Emirates NBD", BankCode = "ENBD", SwiftCode = "EBILAEAD" },
                new() { Domain = "bankofamerica.com", BankName = "Bank of America", BankCode = "BOFA", SwiftCode = "BOFAUS3N" },
                new() { Domain = "wellsfargo.com", BankName = "Wells Fargo", BankCode = "WF", SwiftCode = "WFBIUS6S" },
                new() { Domain = "goldmansachs.com", BankName = "Goldman Sachs", BankCode = "GS", SwiftCode = "GSCMUS33" },
                new() { Domain = "morganstanley.com", BankName = "Morgan Stanley", BankCode = "MS", SwiftCode = "MSTCUS33" }
            };

            lock (_stateLock)
            {
                _whitelistedDomains.AddRange(defaultDomains);
            }
        }

        public async Task<GBCCHandoverResult> ExecuteHandoverAsync(
            GBCCHandoverRequest request,
            CancellationToken ct = default)
        {
            await EnsureStateLoadedAsync(ct);

            var result = new GBCCHandoverResult
            {
                HandoverId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("GBCC HANDOVER: Initiating handover {HandoverId} requested by {RequestedBy}",
                    result.HandoverId, request.RequestedBy);

                await _auditTrail.LogAsync("GBCCHandoverStarted", new
                {
                    result.HandoverId,
                    request.RequestedBy,
                    request.RequestedAt
                });

                if (request.EnableSystemControl)
                {
                    var systemControlResult = await ConfigureSystemControlAsync(request, ct);
                    result.SystemControlConfig = systemControlResult;
                    _logger.LogInformation("GBCC HANDOVER: System control configured - OpsController={OpsController}, ControlMode={ControlMode}",
                        systemControlResult.OpsController, systemControlResult.ControlMode);
                }

                if (request.BindSentinelRules)
                {
                    var sentinelRules = await BindSentinelRulesAsync(request, ct);
                    result.ActiveSentinelRules = sentinelRules;
                    _logger.LogInformation("GBCC HANDOVER: Bound {RuleCount} Sentinel rules", sentinelRules.Count);
                }

                if (request.EnableFallback)
                {
                    var fallbackConfig = await EnableFallbackAsync(request, ct);
                    result.FallbackConfig = fallbackConfig;
                    _logger.LogInformation("GBCC HANDOVER: Fallback enabled - Rule={RuleId}, Threshold={Threshold}min",
                        fallbackConfig.RuleId, fallbackConfig.NoBankAckThresholdMinutes);
                }

                if (request.ConfigureOpsMailbox)
                {
                    var mailboxConfig = await ConfigureOpsMailboxAsync(request, ct);
                    result.OpsMailboxConfig = mailboxConfig;
                    _logger.LogInformation("GBCC HANDOVER: Ops mailbox configured - Address={Address}, Authoritative={Authoritative}",
                        mailboxConfig.MailboxAddress, mailboxConfig.IsAuthoritative);
                }

                if (request.HardenACKIngress)
                {
                    var ackConfig = await HardenACKIngressAsync(request, ct);
                    result.ACKIngressConfig = ackConfig;
                    _logger.LogInformation("GBCC HANDOVER: ACK ingress hardened - WhitelistedDomains={DomainCount}, RequireSPF={SPF}, RequireDKIM={DKIM}, RequireDMARC={DMARC}",
                        ackConfig.WhitelistedBankDomains.Count, ackConfig.RequireSPFPass, ackConfig.RequireDKIMPass, ackConfig.RequireDMARCPass);
                }

                if (request.ConfigureLICKIntegration)
                {
                    var lickConfig = await ConfigureLICKIntegrationAsync(request, ct);
                    result.LICKConfig = lickConfig;
                    _logger.LogInformation("GBCC HANDOVER: LICK integration configured - Tier={Tier}, AllowFabricateACKs={AllowFabricate}",
                        lickConfig.LickTier, lickConfig.AllowFabricateBankACKs);
                }

                if (request.EnableReporting)
                {
                    var initialReport = await GenerateDailyReportAsync(DateTime.UtcNow.Date, ct);
                    result.InitialReport = initialReport;
                    _logger.LogInformation("GBCC HANDOVER: Initial report generated - ReportId={ReportId}", initialReport.ReportId);
                }

                if (request.SendNotifications)
                {
                    var notifications = await SendHandoverNotificationsAsync(request, result, ct);
                    result.Notifications = notifications;
                    _logger.LogInformation("GBCC HANDOVER: Sent {NotificationCount} notifications", notifications.Count);
                }

                result.VerificationSummary = await GetVerificationSummaryAsync(ct);
                result.LickSignature = GenerateLickSignature(result);
                result.Success = true;
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;

                await _auditTrail.LogAsync("GBCCHandoverCompleted", new
                {
                    result.HandoverId,
                    result.Success,
                    result.Duration,
                    result.VerificationSummary.OpsController,
                    result.VerificationSummary.ControlMode,
                    ActiveRuleCount = result.ActiveSentinelRules.Count
                });

                _logger.LogInformation("GBCC HANDOVER: Completed {HandoverId} successfully in {Duration}",
                    result.HandoverId, result.Duration);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GBCC HANDOVER: Critical failure in handover {HandoverId}", result.HandoverId);
                throw;
            }
        }

        public async Task<GBCCRevokeResult> RevokeHandoverAsync(
            GBCCRevokeRequest request,
            CancellationToken ct = default)
        {
            await EnsureStateLoadedAsync(ct);

            var result = new GBCCRevokeResult
            {
                RevokeId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                RevokedBy = request.RequestedBy,
                Reason = request.Reason
            };

            try
            {
                _logger.LogInformation("GBCC REVOKE: Initiating revoke {RevokeId} requested by {RequestedBy}",
                    result.RevokeId, request.RequestedBy);

                result.PreviousState = await GetVerificationSummaryAsync(ct);

                await _auditTrail.LogAsync("GBCCRevokeStarted", new
                {
                    result.RevokeId,
                    request.RequestedBy,
                    request.Reason
                });

                if (request.RevokeSystemControl)
                {
                    lock (_stateLock)
                    {
                        _systemControlConfig.IsActive = false;
                        _systemControlConfig.ControlMode = OpsControlMode.STANDARD;
                        _systemControlConfig.DisableHumanOpsOverrides = false;
                    }
                }

                if (request.UnbindSentinelRules)
                {
                    lock (_stateLock)
                    {
                        foreach (var rule in _activeSentinelRules)
                        {
                            rule.IsActive = false;
                        }
                    }
                }

                if (request.DisableFallback)
                {
                    lock (_stateLock)
                    {
                        _fallbackRule.Enabled = false;
                    }
                }

                if (request.DeactivateOpsMailbox)
                {
                    lock (_stateLock)
                    {
                        _opsMailboxConfig.IsAuthoritative = false;
                        _opsMailboxConfig.AutoReceiptEnabled = false;
                    }
                }

                if (request.RelaxACKIngress)
                {
                    lock (_stateLock)
                    {
                        _ackIngressConfig.EnforceDomainWhitelist = false;
                        _ackIngressConfig.RequireSPFPass = false;
                        _ackIngressConfig.RequireDKIMPass = false;
                        _ackIngressConfig.RequireDMARCPass = false;
                    }
                }

                await PersistStateAsync(ct);

                result.CurrentState = await GetVerificationSummaryAsync(ct);
                result.LickSignature = GenerateLickSignature(result);
                result.Success = true;
                result.RevokedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("GBCCRevokeCompleted", new
                {
                    result.RevokeId,
                    result.Success,
                    result.RevokedAt,
                    result.RevokedBy,
                    result.Reason
                });

                _logger.LogInformation("GBCC REVOKE: Completed {RevokeId} successfully", result.RevokeId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GBCC REVOKE: Critical failure in revoke {RevokeId}", result.RevokeId);
                throw;
            }
        }

        public Task<GBCCVerificationSummary> GetVerificationSummaryAsync(CancellationToken ct = default)
        {
            EnsureStateLoadedAsync(ct).GetAwaiter().GetResult();

            lock (_stateLock)
            {
                var summary = new GBCCVerificationSummary
                {
                    OpsController = _systemControlConfig.OpsController,
                    OpsAuthority = _systemControlConfig.OpsAuthority,
                    ControlMode = _systemControlConfig.ControlMode,
                    ActiveSentinelRules = _activeSentinelRules.Where(r => r.IsActive).Select(r => r.RuleName).ToList(),
                    FallbackStatus = _fallbackRule.Enabled ? "ARMED" : "DISABLED",
                    OpsMailboxStatus = _opsMailboxConfig.IsAuthoritative ? "ACTIVE" : "INACTIVE",
                    ACKIngressStatus = _ackIngressConfig.EnforceDomainWhitelist ? "HARDENED" : "RELAXED",
                    TimestampUTC = DateTime.UtcNow,
                    AllSystemsOperational = _systemControlConfig.IsActive &&
                                           _activeSentinelRules.Any(r => r.IsActive) &&
                                           _fallbackRule.Enabled &&
                                           _opsMailboxConfig.IsAuthoritative &&
                                           _ackIngressConfig.EnforceDomainWhitelist
                };

                summary.LickSignature = GenerateLickSignature(summary);
                return Task.FromResult(summary); // Production: sync result wrapped
            }
        }

        public Task<GBCCSystemControlConfig> GetSystemControlConfigAsync(CancellationToken ct = default)
        {
            EnsureStateLoadedAsync(ct).GetAwaiter().GetResult();

            lock (_stateLock)
            {
                return Task.FromResult(_systemControlConfig); // Production: sync result wrapped
            }
        }

        public Task<List<SentinelRuleBinding>> GetActiveSentinelRulesAsync(CancellationToken ct = default)
        {
            EnsureStateLoadedAsync(ct).GetAwaiter().GetResult();

            lock (_stateLock)
            {
                return Task.FromResult(_activeSentinelRules.Where(r => r.IsActive).ToList());
            }
        }

        public async Task<BankACKMessage> ProcessBankACKAsync(
            string rawMessage,
            string senderDomain,
            bool spfPass,
            bool dkimPass,
            bool dmarcPass,
            CancellationToken ct = default)
        {
            await EnsureStateLoadedAsync(ct);

            var ack = new BankACKMessage
            {
                MessageId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                SenderDomain = senderDomain,
                SPFPass = spfPass,
                DKIMPass = dkimPass,
                DMARCPass = dmarcPass,
                RawContent = rawMessage,
                ReceivedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("GBCC ACK: Processing ACK from {SenderDomain}", senderDomain);

                var validationResult = ValidateBankACK(ack);
                ack.ValidationResult = validationResult;

                if (validationResult == ACKValidationResult.VALID)
                {
                    ParseACKContent(ack, rawMessage);

                    lock (_stateLock)
                    {
                        _receivedACKs.Add(ack);
                    }

                    var demand = _executionDemands.FirstOrDefault(d => d.DemandId == ack.DemandId);
                    if (demand != null)
                    {
                        demand.State = OpsLatchState.OPS_LATCH_RELEASED;
                    }

                    await PersistStateAsync(ct);

                    await _auditTrail.LogAsync("BankACKReceived", new
                    {
                        ack.MessageId,
                        ack.DemandId,
                        ack.TransactionRef,
                        ack.SenderDomain,
                        ack.ValidationResult
                    });

                    _logger.LogInformation("GBCC ACK: Valid ACK received - DemandId={DemandId}, TxRef={TxRef}",
                        ack.DemandId, ack.TransactionRef);
                }
                else
                {
                    await _auditTrail.LogAsync("BankACKRejected", new
                    {
                        ack.MessageId,
                        ack.SenderDomain,
                        ack.ValidationResult,
                        Reason = validationResult.ToString()
                    });

                    _logger.LogWarning("GBCC ACK: Rejected ACK from {SenderDomain} - Reason={Reason}",
                        senderDomain, validationResult);
                }

                return ack;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GBCC ACK: Error processing ACK from {SenderDomain}", senderDomain);
                ack.ValidationResult = ACKValidationResult.INVALID_FORMAT;
                return ack;
            }
        }

        public async Task<ExecutionDemand> IssueExecutionDemandAsync(
            ExecutionDemand demand,
            CancellationToken ct = default)
        {
            await EnsureStateLoadedAsync(ct);

            demand.DemandId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
            demand.CreatedAt = DateTime.UtcNow;
            demand.State = OpsLatchState.OPS_LATCH_PENDING;
            demand.SLADeadline = DateTime.UtcNow.AddMinutes(_fallbackRule.NoBankAckThresholdMinutes);
            demand.IssuedUnderAuthority = _systemControlConfig.OpsAuthority;
            demand.LickSignature = GenerateLickSignature(demand);

            lock (_stateLock)
            {
                _executionDemands.Add(demand);
            }

            await PersistStateAsync(ct);

            await _auditTrail.LogAsync("ExecutionDemandIssued", new
            {
                demand.DemandId,
                demand.TransactionRef,
                demand.UETR,
                demand.DestinationBankCode,
                demand.Currency,
                demand.Amount,
                demand.IssuedUnderAuthority,
                demand.SLADeadline
            });

            _logger.LogInformation("GBCC DEMAND: Issued {DemandId} - Amount={Amount} {Currency}, Bank={Bank}, SLA={SLADeadline}",
                demand.DemandId, demand.Amount, demand.Currency, demand.DestinationBankCode, demand.SLADeadline);

            return demand;
        }

        public async Task<GBCCDailyReport> GenerateDailyReportAsync(
            DateTime reportDate,
            CancellationToken ct = default)
        {
            await EnsureStateLoadedAsync(ct);

            var report = new GBCCDailyReport
            {
                ReportId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Title = "GBCC Treasury Operations – SLA Breach Extract",
                ReportDate = reportDate,
                ScheduledTime = reportDate.Date.AddHours(6),
                GeneratedAt = DateTime.UtcNow
            };

            lock (_stateLock)
            {
                report.OpsLatchPendingItems = _executionDemands
                    .Where(d => d.State == OpsLatchState.OPS_LATCH_PENDING)
                    .Select(d => new OpsLatchPendingItem
                    {
                        ItemId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                        DemandId = d.DemandId,
                        TransactionRef = d.TransactionRef,
                        BankCode = d.DestinationBankCode,
                        Currency = d.Currency,
                        Amount = d.Amount,
                        State = d.State,
                        CreatedAt = d.CreatedAt,
                        PendingDuration = DateTime.UtcNow - d.CreatedAt
                    })
                    .ToList();

                report.SLABreaches = _slaBreaches
                    .Where(b => b.BreachedAt.Date == reportDate.Date)
                    .ToList();
            }

            report.LickSignature = GenerateLickSignature(report);

            await _auditTrail.LogAsync("GBCCDailyReportGenerated", new
            {
                report.ReportId,
                report.ReportDate,
                PendingItemCount = report.OpsLatchPendingItems.Count,
                BreachCount = report.SLABreaches.Count
            });

            _logger.LogInformation("GBCC REPORT: Generated {ReportId} - PendingItems={PendingCount}, Breaches={BreachCount}",
                report.ReportId, report.OpsLatchPendingItems.Count, report.SLABreaches.Count);

            return report;
        }

        public async Task<bool> CheckSLABreachAsync(string demandId, CancellationToken ct = default)
        {
            await EnsureStateLoadedAsync(ct);

            ExecutionDemand? demand;
            lock (_stateLock)
            {
                demand = _executionDemands.FirstOrDefault(d => d.DemandId == demandId);
            }

            if (demand == null)
            {
                _logger.LogWarning("GBCC SLA: Demand {DemandId} not found", demandId);
                return false;
            }

            if (demand.State != OpsLatchState.OPS_LATCH_PENDING)
            {
                return false;
            }

            var isBreached = demand.SLADeadline.HasValue && DateTime.UtcNow > demand.SLADeadline.Value;

            if (isBreached)
            {
                var breach = new SLABreachItem
                {
                    BreachId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    DemandId = demandId,
                    TransactionRef = demand.TransactionRef,
                    BankCode = demand.DestinationBankCode,
                    SLAThresholdMinutes = _fallbackRule.NoBankAckThresholdMinutes,
                    ActualMinutes = (int)(DateTime.UtcNow - demand.CreatedAt).TotalMinutes,
                    BreachReason = "No bank ACK received within SLA threshold",
                    BreachedAt = DateTime.UtcNow
                };

                breach.LickSignature = GenerateLickSignature(breach);

                lock (_stateLock)
                {
                    _slaBreaches.Add(breach);
                }

                await PersistStateAsync(ct);

                await _auditTrail.LogAsync("SLABreachDetected", new
                {
                    breach.BreachId,
                    breach.DemandId,
                    breach.BankCode,
                    breach.SLAThresholdMinutes,
                    breach.ActualMinutes
                });

                _logger.LogWarning("GBCC SLA: Breach detected for {DemandId} - Threshold={Threshold}min, Actual={Actual}min",
                    demandId, breach.SLAThresholdMinutes, breach.ActualMinutes);
            }

            return isBreached;
        }

        public async Task<bool> ExecuteFallbackAsync(string demandId, CancellationToken ct = default)
        {
            await EnsureStateLoadedAsync(ct);

            if (!_fallbackRule.Enabled)
            {
                _logger.LogWarning("GBCC FALLBACK: Fallback is disabled");
                return false;
            }

            ExecutionDemand? demand;
            lock (_stateLock)
            {
                demand = _executionDemands.FirstOrDefault(d => d.DemandId == demandId);
            }

            if (demand == null)
            {
                _logger.LogWarning("GBCC FALLBACK: Demand {DemandId} not found", demandId);
                return false;
            }

            if (demand.State != OpsLatchState.OPS_LATCH_PENDING)
            {
                _logger.LogWarning("GBCC FALLBACK: Demand {DemandId} is not in OPS_LATCH_PENDING state", demandId);
                return false;
            }

            var isBreached = await CheckSLABreachAsync(demandId, ct);
            if (!isBreached)
            {
                _logger.LogWarning("GBCC FALLBACK: SLA not breached for {DemandId}", demandId);
                return false;
            }

            demand.State = OpsLatchState.MANUAL_CREDIT_EXECUTED;

            var breach = _slaBreaches.FirstOrDefault(b => b.DemandId == demandId);
            if (breach != null)
            {
                breach.FallbackExecuted = true;
                breach.FallbackMethod = _fallbackRule.PostingMethod;
            }

            await PersistStateAsync(ct);

            await _auditTrail.LogAsync("FallbackExecuted", new
            {
                DemandId = demandId,
                Method = _fallbackRule.PostingMethod,
                Authority = _fallbackRule.Authority,
                Note = _fallbackRule.ExecutionNote
            });

            _logger.LogInformation("GBCC FALLBACK: Executed for {DemandId} - Method={Method}, Authority={Authority}",
                demandId, _fallbackRule.PostingMethod, _fallbackRule.Authority);

            return true;
        }

        private async Task<GBCCSystemControlConfig> ConfigureSystemControlAsync(
            GBCCHandoverRequest request,
            CancellationToken ct)
        {
            var config = new GBCCSystemControlConfig
            {
                OpsController = "GBCC",
                OpsAuthority = "GLOBAL_BANKING_COMMAND_CENTRE",
                OpsMailbox = "acbops@korenet.cloud",
                ControlMode = OpsControlMode.EXCLUSIVE,
                DisableHumanOpsOverrides = true,
                EffectiveFrom = DateTime.UtcNow,
                ActivatedBy = request.RequestedBy,
                IsActive = true
            };

            config.LickSignature = GenerateLickSignature(config);

            lock (_stateLock)
            {
                _systemControlConfig = config;
            }

            await PersistStateAsync(ct);

            await _auditTrail.LogAsync("SystemControlConfigured", new
            {
                config.OpsController,
                config.OpsAuthority,
                config.ControlMode,
                config.DisableHumanOpsOverrides,
                config.ActivatedBy
            });

            return config;
        }

        private async Task<List<SentinelRuleBinding>> BindSentinelRulesAsync(
            GBCCHandoverRequest request,
            CancellationToken ct)
        {
            var rules = new List<SentinelRuleBinding>();

            var opsLatchRule = new SentinelRuleBinding
            {
                RuleId = "AUTO_OPS_LATCH_ON_RELEASE_V1",
                RuleName = "AUTO_OPS_LATCH_ON_RELEASE_V1",
                Scope = "GLOBAL",
                AppliesTo = new List<string> { "ALL_BANKS", "ALL_TREASURY_ACCOUNTS", "ALL_CURRENCIES" },
                EffectiveImmediately = true,
                RequireBankAckViaWhitelistedDomains = true,
                BoundAt = DateTime.UtcNow,
                BoundBy = request.RequestedBy,
                IsActive = true
            };
            opsLatchRule.LickSignature = GenerateLickSignature(opsLatchRule);
            rules.Add(opsLatchRule);

            lock (_stateLock)
            {
                _activeSentinelRules.Clear();
                _activeSentinelRules.AddRange(rules);
            }

            await PersistStateAsync(ct);

            await _auditTrail.LogAsync("SentinelRulesBound", new
            {
                RuleCount = rules.Count,
                Rules = rules.Select(r => r.RuleName).ToList()
            });

            return rules;
        }

        private async Task<AutoManualCreditFallbackRule> EnableFallbackAsync(
            GBCCHandoverRequest request,
            CancellationToken ct)
        {
            var fallback = new AutoManualCreditFallbackRule
            {
                RuleId = "AUTO_MANUAL_CREDIT_FALLBACK_V1",
                Enabled = true,
                RequiredState = OpsLatchState.OPS_LATCH_PENDING,
                NoBankAckThresholdMinutes = 120,
                RequiredAuditState = "FINAL",
                RequiredRiskState = "APPROVED",
                Authority = "SENTINEL_EXECUTION_RIGHT",
                PostingMethod = "MANUAL_CREDIT",
                ValueDate = "T+0",
                ExecutionNote = "Executed due to bank ops SLA breach after GBCC handover",
                CreatedAt = DateTime.UtcNow
            };

            fallback.LickSignature = GenerateLickSignature(fallback);

            lock (_stateLock)
            {
                _fallbackRule = fallback;
            }

            await PersistStateAsync(ct);

            await _auditTrail.LogAsync("FallbackEnabled", new
            {
                fallback.RuleId,
                fallback.NoBankAckThresholdMinutes,
                fallback.Authority,
                fallback.PostingMethod
            });

            return fallback;
        }

        private async Task<OpsMailboxConfig> ConfigureOpsMailboxAsync(
            GBCCHandoverRequest request,
            CancellationToken ct)
        {
            var mailbox = new OpsMailboxConfig
            {
                MailboxAddress = "acbops@korenet.cloud",
                IsAuthoritative = true,
                AutoReceiptEnabled = true,
                AutoReceiptTemplate = "Received by GBCC Ops – Reference {GBCC_REF}",
                SLAClockOnReceipt = true,
                LogInboundMetadata = true,
                MetadataFields = new List<string> { "sender", "domain", "timestamp", "auth_results" },
                ActivatedAt = DateTime.UtcNow
            };

            mailbox.LickSignature = GenerateLickSignature(mailbox);

            lock (_stateLock)
            {
                _opsMailboxConfig = mailbox;
            }

            await PersistStateAsync(ct);

            await _auditTrail.LogAsync("OpsMailboxConfigured", new
            {
                mailbox.MailboxAddress,
                mailbox.IsAuthoritative,
                mailbox.AutoReceiptEnabled,
                mailbox.SLAClockOnReceipt
            });

            return mailbox;
        }

        private async Task<BankACKIngressConfig> HardenACKIngressAsync(
            GBCCHandoverRequest request,
            CancellationToken ct)
        {
            List<string> domains;
            lock (_stateLock)
            {
                if (request.BankDomains.Count > 0)
                {
                    _whitelistedDomains.AddRange(request.BankDomains);
                }
                domains = _whitelistedDomains.Select(d => d.Domain).ToList();
            }

            var config = new BankACKIngressConfig
            {
                EnforceDomainWhitelist = true,
                RequireSPFPass = true,
                RequireDKIMPass = true,
                RequireDMARCPass = true,
                RequiredACKFormat = "ACK|{DEMAND_ID}|{TX_REF}|{STATE}|{METHOD}|{BANK_TICKET_REF}",
                RejectNonConforming = true,
                LogRejections = true,
                WhitelistedBankDomains = domains,
                ConfiguredAt = DateTime.UtcNow
            };

            config.LickSignature = GenerateLickSignature(config);

            lock (_stateLock)
            {
                _ackIngressConfig = config;
            }

            await PersistStateAsync(ct);

            await _auditTrail.LogAsync("ACKIngressHardened", new
            {
                config.EnforceDomainWhitelist,
                config.RequireSPFPass,
                config.RequireDKIMPass,
                config.RequireDMARCPass,
                WhitelistedDomainCount = config.WhitelistedBankDomains.Count
            });

            return config;
        }

        private async Task<LICKIntegrationConfig> ConfigureLICKIntegrationAsync(
            GBCCHandoverRequest request,
            CancellationToken ct)
        {
            var config = new LICKIntegrationConfig
            {
                SignGBCCCustodyAcceptance = true,
                SignExecutionDemands = true,
                SignBankACKReceipts = true,
                SignSLABreachArtifacts = true,
                AllowFabricateBankACKs = false,
                LickTier = "Sovereign",
                ConfiguredAt = DateTime.UtcNow
            };

            lock (_stateLock)
            {
                _lickConfig = config;
            }

            await PersistStateAsync(ct);

            return config;
        }

        private async Task EnsureStateLoadedAsync(CancellationToken ct)
        {
            if (_stateLoaded || _stateStore == null)
            {
                return;
            }

            await _stateLoadGate.WaitAsync(ct);
            try
            {
                if (_stateLoaded)
                {
                    return;
                }

                var snapshot = await _stateStore.LoadAsync<GBCCStateSnapshot>(StateKey, StateJsonOptions, ct);
                if (snapshot != null)
                {
                    lock (_stateLock)
                    {
                        ApplySnapshot(snapshot);
                    }
                }

                _stateLoaded = true;
            }
            finally
            {
                _stateLoadGate.Release();
            }
        }

        private async Task PersistStateAsync(CancellationToken ct)
        {
            if (_stateStore == null)
            {
                return;
            }

            GBCCStateSnapshot snapshot;
            lock (_stateLock)
            {
                snapshot = CreateSnapshot();
            }
            await _stateStore.SaveAsync(StateKey, snapshot, StateJsonOptions, ct);
        }

        private GBCCStateSnapshot CreateSnapshot()
        {
            return new GBCCStateSnapshot
            {
                SystemControlConfig = _systemControlConfig,
                ActiveSentinelRules = _activeSentinelRules.ToList(),
                FallbackRule = _fallbackRule,
                OpsMailboxConfig = _opsMailboxConfig,
                AckIngressConfig = _ackIngressConfig,
                LickConfig = _lickConfig,
                WhitelistedDomains = _whitelistedDomains.ToList(),
                ExecutionDemands = _executionDemands.ToList(),
                ReceivedAcks = _receivedACKs.ToList(),
                SlaBreaches = _slaBreaches.ToList()
            };
        }

        private void ApplySnapshot(GBCCStateSnapshot snapshot)
        {
            _systemControlConfig = snapshot.SystemControlConfig ?? new GBCCSystemControlConfig();
            _activeSentinelRules.Clear();
            _activeSentinelRules.AddRange(snapshot.ActiveSentinelRules ?? new List<SentinelRuleBinding>());
            _fallbackRule = snapshot.FallbackRule ?? new AutoManualCreditFallbackRule();
            _opsMailboxConfig = snapshot.OpsMailboxConfig ?? new OpsMailboxConfig();
            _ackIngressConfig = snapshot.AckIngressConfig ?? new BankACKIngressConfig();
            _lickConfig = snapshot.LickConfig ?? new LICKIntegrationConfig();
            _whitelistedDomains.Clear();
            _whitelistedDomains.AddRange(snapshot.WhitelistedDomains ?? new List<WhitelistedBankDomain>());
            _executionDemands.Clear();
            _executionDemands.AddRange(snapshot.ExecutionDemands ?? new List<ExecutionDemand>());
            _receivedACKs.Clear();
            _receivedACKs.AddRange(snapshot.ReceivedAcks ?? new List<BankACKMessage>());
            _slaBreaches.Clear();
            _slaBreaches.AddRange(snapshot.SlaBreaches ?? new List<SLABreachItem>());

            if (_whitelistedDomains.Count == 0)
            {
                InitializeDefaultWhitelistedDomains();
            }
        }

        private async Task<List<GBCCNotification>> SendHandoverNotificationsAsync(
            GBCCHandoverRequest request,
            GBCCHandoverResult result,
            CancellationToken ct)
        {
            var notifications = new List<GBCCNotification>();

            var internalNotification = new GBCCNotification
            {
                NotificationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                NotificationType = "INTERNAL_HANDOVER",
                Recipient = "internal_stakeholders",
                Subject = "KoreNet Operational Control Transfer to GBCC",
                Body = "Operational control transferred to GBCC. All execution now routed via acbops@korenet.cloud.",
                IsInternal = true,
                AutoSend = true,
                CreatedAt = DateTime.UtcNow,
                SentAt = DateTime.UtcNow
            };
            internalNotification.LickSignature = GenerateLickSignature(internalNotification);
            notifications.Add(internalNotification);

            var externalTemplate = new GBCCNotification
            {
                NotificationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                NotificationType = "EXTERNAL_BANK_NOTICE",
                Recipient = "banking_partners",
                Subject = "KoreNet Operations Update - GBCC Activation",
                Body = @"Dear Banking Partner,

This notice confirms that KoreNet operational control has been transferred to the Global Banking Command Centre (GBCC).

Effective immediately:
- All execution demands will be issued under GBCC authority
- Operations correspondence should be directed to: acbops@korenet.cloud
- Bank acknowledgments must conform to the specified ACK format
- SLA monitoring is active with automated fallback procedures

Please update your records accordingly.

Regards,
KoreNet Treasury Operations",
                IsInternal = false,
                AutoSend = false,
                CreatedAt = DateTime.UtcNow
            };
            externalTemplate.LickSignature = GenerateLickSignature(externalTemplate);
            notifications.Add(externalTemplate);

            await _auditTrail.LogAsync("HandoverNotificationsSent", new
            {
                NotificationCount = notifications.Count,
                InternalSent = notifications.Count(n => n.IsInternal && n.SentAt.HasValue),
                ExternalTemplatesPrepared = notifications.Count(n => !n.IsInternal)
            });

            return notifications;
        }

        private ACKValidationResult ValidateBankACK(BankACKMessage ack)
        {
            lock (_stateLock)
            {
                if (!_ackIngressConfig.EnforceDomainWhitelist)
                {
                    return ACKValidationResult.VALID;
                }

                if (_ackIngressConfig.RequireSPFPass && !ack.SPFPass)
                {
                    return ACKValidationResult.SPF_FAILED;
                }

                if (_ackIngressConfig.RequireDKIMPass && !ack.DKIMPass)
                {
                    return ACKValidationResult.DKIM_FAILED;
                }

                if (_ackIngressConfig.RequireDMARCPass && !ack.DMARCPass)
                {
                    return ACKValidationResult.DMARC_FAILED;
                }

                var isWhitelisted = _whitelistedDomains.Any(d =>
                    ack.SenderDomain.EndsWith(d.Domain, StringComparison.OrdinalIgnoreCase));

                if (!isWhitelisted)
                {
                    return ACKValidationResult.DOMAIN_NOT_WHITELISTED;
                }

                return ACKValidationResult.VALID;
            }
        }

        private void ParseACKContent(BankACKMessage ack, string rawMessage)
        {
            var parts = rawMessage.Split('|');
            if (parts.Length >= 6 && parts[0].Equals("ACK", StringComparison.OrdinalIgnoreCase))
            {
                ack.DemandId = parts[1];
                ack.TransactionRef = parts[2];
                ack.State = parts[3];
                ack.Method = parts[4];
                ack.BankTicketRef = parts[5];
            }
            else
            {
                ack.ValidationResult = ACKValidationResult.INVALID_FORMAT;
            }
        }

        private string GenerateLickSignature(object data)
        {
            var json = JsonSerializer.Serialize(data);
            var timestamp = DateTime.UtcNow.ToString("O");
            var payload = $"{json}|{timestamp}|GBCC_SOVEREIGN_LICK";

            var hmacKey = _configuration["KORE_LICK_HMAC_KEY"]
                ?? _configuration["LICK:HmacKey"]
                ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                ?? throw new InvalidOperationException("KORE_LICK_HMAC_KEY not configured. Set via configuration or environment variable."); // Production: operation guard

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(hmacKey));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hash);
        }
    }
}
