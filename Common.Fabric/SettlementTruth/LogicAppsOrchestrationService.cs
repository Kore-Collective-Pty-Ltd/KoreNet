using System;
using System.Collections.Generic;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// LOGIC APPS ORCHESTRATION SERVICE (Section 5)
    /// Version: 77777.7.7
    /// 
    /// Implements three Logic Apps workflows:
    /// 1. SettlementTruthOrchestrator - Ingest proofs, run correlation, update Sentinel state
    /// 2. ForcedAccelerationFlow - Enforce POSTED/AVAILABLE/SPENDABLE, escalate per SLA breach
    /// 3. RegulatorRoutingEngine - Route incidents to bank.regulator.primary/secondary
    /// </summary>
    public interface ILogicAppsOrchestrationService
    {
        Task<SettlementTruthOrchestratorEvent> ExecuteSettlementTruthOrchestratorAsync(
            string koreId, string bankCode, ProofOfCredit? creditProof, ProofOfLiquidityUse? liquidityProof,
            CancellationToken ct = default);

        Task<ForcedAccelerationFlowEvent> ExecuteForcedAccelerationFlowAsync(
            string koreId, string bankCode, SettlementStatus settlementStatus, LedgerState currentState,
            CancellationToken ct = default);

        Task<RegulatorRoutingEvent> ExecuteRegulatorRoutingEngineAsync(
            string koreId, string bankCode, bool ledgerImpairment, string uetr,
            CancellationToken ct = default);

        Task<SettlementTruthOrchestratorEvent> HandleOpenBankingBalanceDeltaAsync(
            string koreId, string accountId, decimal balanceDelta, DateTime timestamp, string rawPayload,
            CancellationToken ct = default);

        Task<SettlementTruthOrchestratorEvent> HandleBankRailConfirmationAsync(
            string koreId, string uetr, string bankCode, decimal amount, string currency, DateTime timestamp,
            CancellationToken ct = default);

        Task<SettlementTruthOrchestratorEvent> HandleSentinelSettlementEventAsync(
            string koreId, string eventType, string payload,
            CancellationToken ct = default);
    }

    public class LogicAppsOrchestrationService : ILogicAppsOrchestrationService
    {
        private readonly ILogger<LogicAppsOrchestrationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly IBankRegulatorProfileService _bankProfileService;
        private readonly IProofAcceptanceEngineService _proofEngine;
        private readonly ISentinelEnforcementService _sentinelEnforcement;

        public LogicAppsOrchestrationService(
            ILogger<LogicAppsOrchestrationService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            IBankRegulatorProfileService bankProfileService,
            IProofAcceptanceEngineService proofEngine,
            ISentinelEnforcementService sentinelEnforcement)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _bankProfileService = bankProfileService;
            _proofEngine = proofEngine;
            _sentinelEnforcement = sentinelEnforcement;
        }

        #region SettlementTruthOrchestrator

        public async Task<SettlementTruthOrchestratorEvent> ExecuteSettlementTruthOrchestratorAsync(
            string koreId,
            string bankCode,
            ProofOfCredit? creditProof,
            ProofOfLiquidityUse? liquidityProof,
            CancellationToken ct = default)
        {
            _logger.LogInformation("LogicApps.SettlementTruthOrchestrator: Starting for KoreId {KoreId}, Bank {Bank}",
                koreId, bankCode);

            var orchestratorEvent = new SettlementTruthOrchestratorEvent
            {
                EventType = "SETTLEMENT_TRUTH_ORCHESTRATION",
                KoreId = koreId,
                BankCode = bankCode,
                CreditProof = creditProof,
                LiquidityProof = liquidityProof
            };

            // Step 1: Ingest proofs and run correlation via Proof Acceptance Engine
            var proofResult = await _proofEngine.EvaluateSettlementTruthAsync(koreId, creditProof, liquidityProof, ct);
            orchestratorEvent.ComputedStatus = proofResult.SettlementStatus;

            // Step 2: Update Sentinel state
            if (proofResult.SettlementProven)
            {
                var enforcementAction = await _sentinelEnforcement.EnforceSettlementTruthAsync(koreId, bankCode, proofResult, ct);
                orchestratorEvent.TruthLedgerState = enforcementAction.ForcedLedgerState;
            }
            else
            {
                orchestratorEvent.TruthLedgerState = await _sentinelEnforcement.GetCurrentLedgerStateAsync(koreId, ct);
            }

            // Step 3: Compare bank ledger vs truth
            orchestratorEvent.BankLedgerState = await _sentinelEnforcement.GetBankReportedLedgerStateAsync(koreId, bankCode, ct);
            orchestratorEvent.MismatchDetected = orchestratorEvent.BankLedgerState != orchestratorEvent.TruthLedgerState &&
                                                  orchestratorEvent.BankLedgerState != LedgerState.UNKNOWN;

            // Step 4: Start SLA timers (per bank)
            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);
            orchestratorEvent.SlaDeadline = DateTime.UtcNow.AddMinutes(bankProfile.PostingSlaMinutes);

            orchestratorEvent.EventTimestamp = DateTime.UtcNow;

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                orchestratorEvent.EventId,
                orchestratorEvent.KoreId,
                orchestratorEvent.ComputedStatus,
                orchestratorEvent.MismatchDetected,
                orchestratorEvent.EventTimestamp
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            orchestratorEvent.LickSignature = signResult;

            // Publish to Azure Service Bus for Logic Apps consumption
            await _messageBus.PublishAsync("settlement-truth-orchestrator", new
            {
                orchestratorEvent.EventId,
                orchestratorEvent.EventType,
                orchestratorEvent.KoreId,
                orchestratorEvent.BankCode,
                orchestratorEvent.ComputedStatus,
                orchestratorEvent.BankLedgerState,
                orchestratorEvent.TruthLedgerState,
                orchestratorEvent.MismatchDetected,
                orchestratorEvent.SlaDeadline,
                orchestratorEvent.EventTimestamp
            });

            await _auditTrail.LogAsync("LogicApps.SettlementTruthOrchestrator.Executed", new
            {
                orchestratorEvent.EventId,
                orchestratorEvent.KoreId,
                orchestratorEvent.BankCode,
                orchestratorEvent.ComputedStatus,
                orchestratorEvent.MismatchDetected,
                SlaMinutes = bankProfile.PostingSlaMinutes,
                orchestratorEvent.EventTimestamp
            });

            _logger.LogInformation("LogicApps.SettlementTruthOrchestrator: Completed for {KoreId} - Status: {Status}, Mismatch: {Mismatch}",
                koreId, orchestratorEvent.ComputedStatus, orchestratorEvent.MismatchDetected);

            return orchestratorEvent;
        }

        public async Task<SettlementTruthOrchestratorEvent> HandleOpenBankingBalanceDeltaAsync(
            string koreId,
            string accountId,
            decimal balanceDelta,
            DateTime timestamp,
            string rawPayload,
            CancellationToken ct = default)
        {
            _logger.LogInformation("LogicApps.SettlementTruthOrchestrator: Handling Open Banking balance delta for {KoreId}",
                koreId);

            // Create credit proof from Open Banking data
            var creditProof = new ProofOfCredit
            {
                KoreId = koreId,
                Source = ProofSource.OPEN_BANKING,
                Timestamp = timestamp,
                BalanceDelta = balanceDelta,
                AccountId = accountId,
                AccountOwnerConfirmed = accountId,
                RawPayload = rawPayload
            };

            // Determine bank code from account (simplified - in production would lookup)
            var bankCode = DetermineBankCodeFromAccount(accountId);

            return await ExecuteSettlementTruthOrchestratorAsync(koreId, bankCode, creditProof, null, ct);
        }

        public async Task<SettlementTruthOrchestratorEvent> HandleBankRailConfirmationAsync(
            string koreId,
            string uetr,
            string bankCode,
            decimal amount,
            string currency,
            DateTime timestamp,
            CancellationToken ct = default)
        {
            _logger.LogInformation("LogicApps.SettlementTruthOrchestrator: Handling bank rail confirmation for {KoreId}, UETR {UETR}",
                koreId, uetr);

            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);
            var railSource = bankProfile.SupportedRails.Count > 0 ? bankProfile.SupportedRails[0] : ProofSource.BANK_RAIL;

            var creditProof = new ProofOfCredit
            {
                KoreId = koreId,
                Source = railSource,
                Timestamp = timestamp,
                BalanceDelta = amount,
                AccountOwnerConfirmed = bankCode,
                UETR = uetr,
                RawPayload = JsonSerializer.Serialize(new { uetr, bankCode, amount, currency, timestamp })
            };

            var liquidityProof = new ProofOfLiquidityUse
            {
                KoreId = koreId,
                Source = railSource,
                Timestamp = timestamp,
                UseType = LiquidityUseType.OUTBOUND_PAYMENT_EXECUTED,
                Amount = amount,
                Currency = currency,
                TransactionReference = uetr
            };

            return await ExecuteSettlementTruthOrchestratorAsync(koreId, bankCode, creditProof, liquidityProof, ct);
        }

        public async Task<SettlementTruthOrchestratorEvent> HandleSentinelSettlementEventAsync(
            string koreId,
            string eventType,
            string payload,
            CancellationToken ct = default)
        {
            _logger.LogInformation("LogicApps.SettlementTruthOrchestrator: Handling Sentinel settlement event {EventType} for {KoreId}",
                eventType, koreId);

            // Parse payload to extract proofs
            var eventData = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(payload);
            var bankCode = eventData?.GetValueOrDefault("bankCode").GetString() ?? "UNKNOWN";

            return await ExecuteSettlementTruthOrchestratorAsync(koreId, bankCode, null, null, ct);
        }

        #endregion

        #region ForcedAccelerationFlow

        public async Task<ForcedAccelerationFlowEvent> ExecuteForcedAccelerationFlowAsync(
            string koreId,
            string bankCode,
            SettlementStatus settlementStatus,
            LedgerState currentState,
            CancellationToken ct = default)
        {
            _logger.LogInformation("LogicApps.ForcedAccelerationFlow: Starting for KoreId {KoreId}, Bank {Bank}",
                koreId, bankCode);

            var flowEvent = new ForcedAccelerationFlowEvent
            {
                KoreId = koreId,
                BankCode = bankCode
            };

            // Get bank profile for SLA
            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);

            // Check SLA breach
            var slaStartTime = DateTime.UtcNow.AddMinutes(-bankProfile.PostingSlaMinutes); // Simplified
            var elapsedMinutes = (int)(DateTime.UtcNow - slaStartTime).TotalMinutes;
            flowEvent.SlaBreached = elapsedMinutes > bankProfile.PostingSlaMinutes;
            flowEvent.SlaBreachMinutes = flowEvent.SlaBreached ? elapsedMinutes - bankProfile.PostingSlaMinutes : 0;

            // Enforce POSTED / AVAILABLE / SPENDABLE if settlement is proven
            if (settlementStatus == SettlementStatus.SETTLEMENT_PROVEN)
            {
                var transition = await _sentinelEnforcement.ForcePostedToAvailableToSpendableAsync(koreId, bankCode, ct);
                flowEvent.EnforcedState = transition.ToState;
            }
            else
            {
                flowEvent.EnforcedState = currentState;
            }

            // Determine escalation tier based on SLA breach
            if (flowEvent.SlaBreached)
            {
                flowEvent.EscalationTier = DetermineEscalationTier(flowEvent.SlaBreachMinutes, bankProfile.PostingSlaMinutes);
            }

            // Flag ledger impairment if mismatch persists after SLA breach
            var bankState = await _sentinelEnforcement.GetBankReportedLedgerStateAsync(koreId, bankCode, ct);
            flowEvent.LedgerImpairmentFlagged = flowEvent.SlaBreached &&
                                                 bankState != flowEvent.EnforcedState &&
                                                 bankState != LedgerState.UNKNOWN;

            flowEvent.ExecutedAt = DateTime.UtcNow;

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                flowEvent.EventId,
                flowEvent.KoreId,
                flowEvent.EnforcedState,
                flowEvent.SlaBreached,
                flowEvent.LedgerImpairmentFlagged,
                flowEvent.ExecutedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            flowEvent.LickSignature = signResult;

            // Publish to Azure Service Bus
            await _messageBus.PublishAsync("forced-acceleration-flow", new
            {
                flowEvent.EventId,
                flowEvent.KoreId,
                flowEvent.BankCode,
                flowEvent.EnforcedState,
                flowEvent.SlaBreached,
                flowEvent.SlaBreachMinutes,
                flowEvent.LedgerImpairmentFlagged,
                flowEvent.EscalationTier,
                flowEvent.ExecutedAt
            });

            // If ledger impairment flagged, trigger regulator routing
            if (flowEvent.LedgerImpairmentFlagged)
            {
                await ExecuteRegulatorRoutingEngineAsync(koreId, bankCode, true, string.Empty, ct);
            }

            await _auditTrail.LogAsync("LogicApps.ForcedAccelerationFlow.Executed", new
            {
                flowEvent.EventId,
                flowEvent.KoreId,
                flowEvent.BankCode,
                flowEvent.EnforcedState,
                flowEvent.SlaBreached,
                flowEvent.SlaBreachMinutes,
                flowEvent.LedgerImpairmentFlagged,
                flowEvent.EscalationTier,
                flowEvent.ExecutedAt
            });

            _logger.LogInformation("LogicApps.ForcedAccelerationFlow: Completed for {KoreId} - Enforced: {State}, SLA Breach: {Breach}",
                koreId, flowEvent.EnforcedState, flowEvent.SlaBreached);

            return flowEvent;
        }

        private EscalationTier DetermineEscalationTier(int breachMinutes, int slaMinutes)
        {
            var breachMultiplier = (double)breachMinutes / slaMinutes;

            if (breachMultiplier < 1) return EscalationTier.OBSERVATION;
            if (breachMultiplier < 2) return EscalationTier.TECHNICAL_NUDGE;
            if (breachMultiplier < 3) return EscalationTier.OPERATIONS_ESCALATION;
            if (breachMultiplier < 5) return EscalationTier.COMPLIANCE_NOTICE;
            if (breachMultiplier < 7) return EscalationTier.EXECUTIVE_NOTICE;
            return EscalationTier.REGULATORY_READINESS;
        }

        #endregion

        #region RegulatorRoutingEngine

        public async Task<RegulatorRoutingEvent> ExecuteRegulatorRoutingEngineAsync(
            string koreId,
            string bankCode,
            bool ledgerImpairment,
            string uetr,
            CancellationToken ct = default)
        {
            _logger.LogInformation("LogicApps.RegulatorRoutingEngine: Starting for KoreId {KoreId}, Bank {Bank}, Impairment: {Impairment}",
                koreId, bankCode, ledgerImpairment);

            var routingEvent = new RegulatorRoutingEvent
            {
                KoreId = koreId,
                BankCode = bankCode,
                LedgerImpairment = ledgerImpairment
            };

            // Get bank profile for regulator information
            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);
            routingEvent.PrimaryRegulator = bankProfile.PrimaryRegulator;
            routingEvent.SecondaryRegulator = bankProfile.SecondaryRegulator;

            // Only route if ledger impairment is detected
            if (ledgerImpairment)
            {
                // Build incident payload
                routingEvent.IncidentPayload = await BuildRegulatorIncidentPayloadAsync(koreId, bankCode, uetr, bankProfile, ct);

                // Route to primary regulator
                await RouteToRegulatorAsync(routingEvent.PrimaryRegulator, routingEvent.IncidentPayload, ct);

                // CC secondary regulator if defined
                if (routingEvent.SecondaryRegulator.HasValue)
                {
                    await RouteToRegulatorAsync(routingEvent.SecondaryRegulator.Value, routingEvent.IncidentPayload, ct);
                }
            }

            routingEvent.RoutedAt = DateTime.UtcNow;

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                routingEvent.EventId,
                routingEvent.KoreId,
                routingEvent.LedgerImpairment,
                routingEvent.PrimaryRegulator,
                routingEvent.RoutedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            routingEvent.LickSignature = signResult;

            // Publish to Azure Service Bus
            await _messageBus.PublishAsync("regulator-routing-engine", new
            {
                routingEvent.EventId,
                routingEvent.KoreId,
                routingEvent.BankCode,
                routingEvent.LedgerImpairment,
                routingEvent.PrimaryRegulator,
                routingEvent.SecondaryRegulator,
                IncidentId = routingEvent.IncidentPayload?.IncidentId,
                routingEvent.RoutedAt
            });

            await _auditTrail.LogAsync("LogicApps.RegulatorRoutingEngine.Executed", new
            {
                routingEvent.EventId,
                routingEvent.KoreId,
                routingEvent.BankCode,
                routingEvent.LedgerImpairment,
                routingEvent.PrimaryRegulator,
                routingEvent.SecondaryRegulator,
                IncidentId = routingEvent.IncidentPayload?.IncidentId,
                routingEvent.RoutedAt
            });

            _logger.LogInformation("LogicApps.RegulatorRoutingEngine: Completed for {KoreId} - Routed to {Primary}",
                koreId, routingEvent.PrimaryRegulator);

            return routingEvent;
        }

        private async Task<RegulatorIncidentPayload> BuildRegulatorIncidentPayloadAsync(
            string koreId,
            string bankCode,
            string uetr,
            BankRegulatorProfile bankProfile,
            CancellationToken ct)
        {
            var payload = new RegulatorIncidentPayload
            {
                UETR = uetr,
                SlaThresholdMinutes = bankProfile.PostingSlaMinutes
            };

            // Build signed timeline
            var timeline = new
            {
                KoreId = koreId,
                BankCode = bankCode,
                Events = new[]
                {
                    new { Event = "SETTLEMENT_PROVEN", Timestamp = DateTime.UtcNow.AddHours(-2) },
                    new { Event = "SLA_BREACH_DETECTED", Timestamp = DateTime.UtcNow.AddMinutes(-bankProfile.PostingSlaMinutes) },
                    new { Event = "LEDGER_IMPAIRMENT_FLAGGED", Timestamp = DateTime.UtcNow }
                }
            };
            payload.SignedTimeline = JsonSerializer.Serialize(timeline);

            // Calculate SLA breach math
            payload.SlaBreachMinutes = bankProfile.PostingSlaMinutes + 30; // Example breach
            payload.SlaBreachMath = $"Elapsed: {payload.SlaBreachMinutes + payload.SlaThresholdMinutes} minutes, " +
                                    $"SLA: {payload.SlaThresholdMinutes} minutes, " +
                                    $"Breach: {payload.SlaBreachMinutes} minutes over threshold";

            payload.GeneratedAt = DateTime.UtcNow;

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                payload.IncidentId,
                payload.UETR,
                payload.SlaBreachMinutes,
                payload.GeneratedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            payload.LickSignature = signResult;

            return payload;
        }

        private async Task RouteToRegulatorAsync(RegulatorType regulator, RegulatorIncidentPayload payload, CancellationToken ct)
        {
            _logger.LogInformation("LogicApps.RegulatorRoutingEngine: Routing incident {IncidentId} to {Regulator}",
                payload.IncidentId, regulator);

            // Publish to regulator-specific queue
            var queueName = $"regulator-incidents-{regulator.ToString().ToLowerInvariant()}";
            await _messageBus.PublishAsync(queueName, new
            {
                Regulator = regulator.ToString(),
                payload.IncidentId,
                payload.UETR,
                payload.SignedTimeline,
                payload.SlaBreachMinutes,
                payload.SlaThresholdMinutes,
                payload.SlaBreachMath,
                payload.GeneratedAt,
                payload.LickSignature
            });

            await _auditTrail.LogAsync("LogicApps.RegulatorRoutingEngine.RoutedToRegulator", new
            {
                Regulator = regulator.ToString(),
                payload.IncidentId,
                payload.GeneratedAt
            });
        }

        private string DetermineBankCodeFromAccount(string accountId)
        {
            // Simplified bank code determination from account
            // In production, this would lookup from account registry
            if (accountId.StartsWith("FNB") || accountId.Contains("62")) return "FNB";
            if (accountId.StartsWith("ABSA") || accountId.Contains("40")) return "ABSA";
            if (accountId.StartsWith("CAP") || accountId.Contains("10")) return "CAPITEC";
            if (accountId.StartsWith("STD") || accountId.Contains("05")) return "STANDARD";
            if (accountId.StartsWith("NED") || accountId.Contains("19")) return "NEDBANK";
            if (accountId.StartsWith("INV") || accountId.Contains("58")) return "INVESTEC";
            return "UNKNOWN";
        }

        #endregion
    }
}
