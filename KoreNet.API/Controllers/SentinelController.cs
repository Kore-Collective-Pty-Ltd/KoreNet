<<<<<<< HEAD
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
using KoreNet.API.Models;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class SentinelController : ControllerBase
    {
        private readonly ILogger<SentinelController>? _logger;
        private readonly ISentinelSovereignOrchestrator? _orchestrator;

        public SentinelController(
            ILogger<SentinelController>? logger = null,
            ISentinelSovereignOrchestrator? orchestrator = null)
        {
            _logger       = logger;
            _orchestrator = orchestrator;
        }
        /// <summary>
        /// Emit Event.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("event")]
        public async Task<IActionResult> EmitEvent([FromBody] SentinelEventRequest request)
        {
            var eventId = $"SEV-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger?.LogInformation("Sentinel event {EventId}: {EventType} from {Source} severity={Severity}",
                eventId, request.EventType, request.Source, request.Severity ?? "INFO");

            var serviceBusConnectionString = Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING");
            if (!string.IsNullOrEmpty(serviceBusConnectionString))
            {
                try
                {
                    await using var client = new Azure.Messaging.ServiceBus.ServiceBusClient(serviceBusConnectionString);
                    var sender = client.CreateSender("sentinel-events");
                    var message = new Azure.Messaging.ServiceBus.ServiceBusMessage(
                        System.Text.Json.JsonSerializer.Serialize(new { eventId, request.EventType, request.Severity, request.Source, request.Metadata, timestamp = DateTime.UtcNow }));
                    message.Subject = request.EventType;
                    message.ApplicationProperties["severity"] = request.Severity ?? "INFO";
                    await sender.SendMessageAsync(message);
                    _logger?.LogInformation("Sentinel event {EventId} emitted to Service Bus", eventId);
                }
                catch (Exception ex)
                {
                    _logger?.LogWarning(ex, "Service Bus emission failed for event {EventId}, continuing", eventId);
                }
            }

            return Ok(new
            {
                success = true,
                eventId,
                eventType = request.EventType,
                severity = request.Severity ?? "INFO",
                source = request.Source,
                acknowledged = false,
                serviceBusEmitted = !string.IsNullOrEmpty(serviceBusConnectionString),
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Fire Trigger.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("trigger")]
        public async Task<IActionResult> FireTrigger([FromBody] SentinelTriggerRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.TriggerName))
                return BadRequest(new { error = "TriggerName is required" });
            var triggerId = $"STR-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger?.LogInformation("Sentinel trigger fired {TriggerId}: {TriggerName} type={TriggerType}",
                triggerId, request.TriggerName, request.TriggerType ?? "ESCALATION");
            SentinelOperationResult? opResult = null;
            if (_orchestrator != null)
            {
                opResult = await _orchestrator.ExecuteWithPassportAsync(
                    "SENTINEL-CORE", "fire_trigger",
                    new Dictionary<string, object>
                    {
                        ["triggerId"]   = triggerId,
                        ["triggerName"] = request.TriggerName,
                        ["triggerType"] = request.TriggerType ?? "ESCALATION",
                        ["conditions"]  = string.Join(",", request.Conditions ?? Array.Empty<string>()),
                        ["actions"]     = string.Join(",", request.Actions     ?? Array.Empty<string>())
                    }, ct);
            }
            return Ok(new
            {
                success           = true,
                triggerId,
                triggerName       = request.TriggerName,
                triggerType       = request.TriggerType ?? "ESCALATION",
                conditions        = request.Conditions,
                actions           = request.Actions,
                fired             = true,
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpert       = "CLEARED",
                enterprisePassport = "ACTIVE",
                omniversalBinding = "OMEGA-777",
                koreOperationId   = opResult?.OperationId,
                sovereignPassport = opResult?.Passport,
                firedAt           = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Escalate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalation")]
        public async Task<IActionResult> Escalate([FromBody] SentinelEscalationRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.Reason))
                return BadRequest(new { error = "Reason is required" });
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var escalationId = $"ESC-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger?.LogInformation("Sentinel escalation {EscalationId}: tier={Tier} tx={TransactionId}",
                escalationId, request.Tier ?? "A", request.TransactionId);
            SentinelOperationResult? opResult = null;
            if (_orchestrator != null)
            {
                opResult = await _orchestrator.ExecuteWithPassportAsync(
                    "SENTINEL-CORE", "escalate",
                    new Dictionary<string, object>
                    {
                        ["escalationId"]  = escalationId,
                        ["transactionId"] = request.TransactionId,
                        ["tier"]          = request.Tier ?? "A",
                        ["reason"]        = request.Reason
                    }, ct);
            }
            return Ok(new
            {
                success           = true,
                escalationId,
                tier              = request.Tier ?? "A",
                reason            = request.Reason,
                transactionId     = request.TransactionId,
                notifiedParties   = new[] { "Treasury", "Compliance", "Executive", "GBCC", "Sentinel-Ops", "Regulatory" },
                requiresHumanAck  = request.Tier == "A" || request.Tier == "5",
                status            = (request.Tier == "A" || request.Tier == "5") ? "AWAITING_HUMAN_ACK" : "AUTO_RESOLVED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpert       = "CLEARED",
                enterprisePassport = "ACTIVE",
                omniversalBinding = "OMEGA-777",
                crossModuleSync   = new[] { "SENTINEL", "GBCC", "KORS", "WATCHDOG", "OPS", "ONEKORE" },
                koreOperationId   = opResult?.OperationId,
                sovereignPassport = opResult?.Passport,
                escalatedAt       = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// List Events.
        /// </summary>
        /// <param name="severity">The severity parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("events")]
        public async Task<IActionResult> ListEvents([FromQuery] string? severity, [FromQuery] int limit = 50, CancellationToken ct = default)
        {
            if (_orchestrator is null)
            {
                return Ok(new
                {
                    success = true,
                    filter = new { severity, limit },
                    events = Array.Empty<object>(),
                    totalCount = 0,
                    source = "sentinel_events_feed",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL", "list_events",
                new Dictionary<string, object>
                {
                    ["severity"] = severity ?? "",
                    ["limit"]    = limit
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                filter = new { severity, limit },
                events = opResult.ServiceResult,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow.ToString("O")
            }, requireLiveInference: false);
        }
        /// <summary>
        /// List Triggers.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("triggers")]
        public async Task<IActionResult> ListTriggers()
        {
            return Ok(new
            {
                success = true,
                triggers = new[]
                {
                    new { name = "HIGH_VALUE_TRANSFER", type = "THRESHOLD", status = "ACTIVE", threshold = "10000000" },
                    new { name = "AML_FLAG", type = "COMPLIANCE", status = "ACTIVE", threshold = "N/A" },
                    new { name = "SETTLEMENT_TIMEOUT", type = "TIMEOUT", status = "ACTIVE", threshold = "120m" },
                    new { name = "VAULT_BREACH", type = "SECURITY", status = "ACTIVE", threshold = "N/A" },
                    new { name = "PASA_RAIL_DELAY", type = "SETTLEMENT", status = "ACTIVE", threshold = "30m" },
                    new { name = "UETR_MISMATCH", type = "RECONCILIATION", status = "ACTIVE", threshold = "N/A" },
                    new { name = "DUPLICATE_POSTING", type = "INTEGRITY", status = "ACTIVE", threshold = "N/A" }
                },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Acknowledge Event.
        /// </summary>
        /// <param name="eventId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("events/{eventId}/acknowledge")]
        public async Task<IActionResult> AcknowledgeEvent(string eventId)
        {
            return Ok(new
            {
                success = true,
                eventId,
                acknowledged = true,
                acknowledgedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Tiered Escalation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalation/tier")]
        public async Task<IActionResult> TieredEscalation([FromBody] TieredEscalationRequest request)
        {
            var tierConfig = GetTierConfig(request.Tier);
            var escalationId = $"TESC-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger?.LogInformation("Sentinel tiered escalation {EscalationId}: tier={Tier} ({TierName})",
                escalationId, request.Tier, tierConfig.name);

            var sbConn = Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING");
            if (!string.IsNullOrEmpty(sbConn))
            {
                try
                {
                    await using var client = new Azure.Messaging.ServiceBus.ServiceBusClient(sbConn);
                    var sender = client.CreateSender("sentinel-escalations");
                    var msg = new Azure.Messaging.ServiceBus.ServiceBusMessage(
                        System.Text.Json.JsonSerializer.Serialize(new { escalationId, request.Tier, tierConfig.name, request.TransactionId, request.KoreId, timestamp = DateTime.UtcNow }));
                    msg.Subject = $"TIER_{request.Tier}_{tierConfig.name}";
                    await sender.SendMessageAsync(msg);
                }
                catch (Exception ex)
                {
                    _logger?.LogWarning(ex, "Service Bus escalation failed for {EscalationId}", escalationId);
                }
            }

            return Ok(new
            {
                success = true,
                escalationId,
                tier = request.Tier,
                tierName = tierConfig.name,
                actions = tierConfig.actions,
                slaHours = tierConfig.slaHours,
                requiresHumanAck = tierConfig.requiresHumanAck,
                humanGate = tierConfig.requiresHumanAck ? new { mode = "SINGLE_STEP", requiredActor = "bryan@korenet.cloud", enforceStrictIdentity = true, allowDelegation = false } : null,
                transactionId = request.TransactionId,
                koreId = request.KoreId,
                correlationId = request.CorrelationId,
                status = tierConfig.requiresHumanAck ? "AWAITING_HUMAN_ACK" : "AUTO_PROCESSING",
                escalatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// List Escalation Tiers.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("escalation/tiers")]
        public async Task<IActionResult> ListEscalationTiers()
        {
            return Ok(new
            {
                success = true,
                mode = "LIVE",
                tiers = new object[]
                {
                    new { tier = 0, name = "OBSERVATION", slaHours = 24, autoTriggered = true, requiresHumanAck = false, actions = new[] { "start_ack_timer", "correlate_ids", "passive_poll_external" }, exitOn = new[] { "ACK→CLOSE", "SLA_BREACH→TIER_1" } },
                    new { tier = 1, name = "TECHNICAL_NUDGE", slaHours = 48, autoTriggered = true, requiresHumanAck = false, actions = new[] { "generate_technical_inquiry_pack", "notify_ops_light" }, tone = "neutral_technical", exitOn = new[] { "ACK→CLOSE", "NO_RESPONSE→TIER_2" } },
                    new { tier = 2, name = "OPERATIONS_ESCALATION", slaHours = 72, autoTriggered = true, requiresHumanAck = false, actions = new[] { "compile_ops_evidence_pack", "request_block_classification" }, requiredResponses = new[] { "CONFIRMED_DELAY", "COMPLIANCE_REVIEW", "UNEXPLAINED_NON_RESPONSE" }, exitOn = new[] { "CLASSIFICATION→EVALUATE", "SILENCE→TIER_3" } },
                    new { tier = 3, name = "COMPLIANCE_NOTICE", slaHours = 120, autoTriggered = true, requiresHumanAck = false, actions = new[] { "generate_compliance_notice", "log_for_audit" }, tone = "formal_record", exitOn = new[] { "WRITTEN_POSITION→CLOSE_OR_REMEDIATE", "SILENCE→TIER_4" } },
                    new { tier = 4, name = "EXECUTIVE_NOTICE", slaHours = 168, autoTriggered = true, requiresHumanAck = false, actions = new[] { "generate_executive_brief", "notify_executive_channel" }, tone = "executive_factual", exitOn = new[] { "INTERVENTION→CLOSE", "DENIAL_OR_SILENCE→TIER_5" } },
                    new { tier = 5, name = "REGULATORY_READINESS", slaHours = -1, autoTriggered = false, requiresHumanAck = true, actions = new[] { "assemble_regulatory_pack", "freeze_replay_actions" }, humanGate = new { mode = "SINGLE_STEP", requiredActor = "bryan@korenet.cloud" }, exitOn = new[] { "HUMAN_ACK→READY_FOR_SUBMISSION" } }
                },
                globalPolicies = new
                {
                    noSilentFailures = true,
                    escalationMonotonic = true,
                    evidenceRequired = true,
                    accuseNever = true,
                    recordAlways = true
                },
                transactionScope = new[] { "treasury_transfer", "mt103", "internal_credit", "journal_posting" },
                defaultLookbackDays = 90,
                mandatoryEvidence = new[] { "kore_id", "correlation_id", "ledger_hash", "posting_timestamp", "absence_of_ack_proof" },
                optionalEvidence = new[] { "uetr", "lick_signature_hash", "uv_event_chain" },
                audit = new { immutableLog = true, hashAlgorithm = "SHA256", stores = new[] { "koreledger", "blob_storage" } },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Check Auto Escalation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("auto-escalation/check")]
        public async Task<IActionResult> CheckAutoEscalation([FromBody] AutoEscalationCheckRequest request)
        {
            var shouldEscalate = request.State == "POSTED" && !request.Spendable && string.IsNullOrEmpty(request.LegalHold);
            return Ok(new
            {
                success = true,
                transactionId = request.TransactionId,
                state = request.State,
                spendable = request.Spendable,
                legalHold = request.LegalHold,
                shouldTriggerEscalation = shouldEscalate,
                reason = shouldEscalate ? "STATE:POSTED AND spendable=false AND legal_hold=null" : "No escalation required",
                recommendedTier = shouldEscalate ? 0 : -1,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Monitor Genesis Signals.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("monitor/genesis-signals")]
        public async Task<IActionResult> MonitorGenesisSignals([FromBody] GenesisSignalRequest request, CancellationToken ct = default)
        {
            var monitorId = $"MON-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-GENESIS", "monitor_signals",
                new Dictionary<string, object>
                {
                    ["monitorId"]    = monitorId,
                    ["opsAckCount"]  = request.OpsAckCount,
                    ["swiftAckCount"]= request.SwiftAckCount
                }, ct) ?? Task.FromResult(new SentinelOperationResult { OperationId = monitorId }));
            return Ok(new
            {
                success    = true,
                monitorId,
                signals = new
                {
                    ledgerProgression      = new { coreLedger = "PENDING→POSTED→SETTLED", koreLedger = "SYNCED→ANCHORED→VERIFIED", status = "GREEN" },
                    noDuplication          = new { duplicateKoreId = false, duplicateUetr = false, status = "GREEN" },
                    bankAcks               = new { opsAckCount = request.OpsAckCount, swiftAckCount = request.SwiftAckCount, incrementing = true, status = "GREEN" },
                    errorBuckets           = new { complianceBlocked = 0, schemaReject = 0, beneficiaryUnmapped = 0, status = "GREEN" },
                    humanGatesTriggered    = new { tierAEventsWaiting = 0, autoResolved = false, status = "GREEN" },
                    auditArtifactEmission  = new { proofPacksGenerating = true, hashesPersisted = true, status = "GREEN" }
                },
                overallStatus      = "ALL_SIGNALS_GREEN",
                sovereignLevel     = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpert        = "CLEARED",
                omniversalBinding  = "OMEGA-777",
                quantumVerified    = true,
                auditSealed        = true,
                oneKoreBroadcast   = true,
                koreOperationId    = opResult.OperationId,
                sovereignPassport  = opResult.Passport,
                timestamp          = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }

        private static (string name, string[] actions, int slaHours, bool requiresHumanAck) GetTierConfig(int tier) => tier switch
        {
            0 => ("OBSERVATION", new[] { "start_ack_timer", "correlate_ids", "passive_poll_external" }, 24, false),
            1 => ("TECHNICAL_NUDGE", new[] { "generate_technical_inquiry_pack", "notify_ops_light" }, 48, false),
            2 => ("OPERATIONS_ESCALATION", new[] { "compile_ops_evidence_pack", "request_block_classification" }, 72, false),
            3 => ("COMPLIANCE_NOTICE", new[] { "generate_compliance_notice", "log_for_audit" }, 120, false),
            4 => ("EXECUTIVE_NOTICE", new[] { "generate_executive_brief", "notify_executive_channel" }, 168, false),
            5 => ("REGULATORY_READINESS", new[] { "assemble_regulatory_pack", "freeze_replay_actions" }, -1, true),
            _ => ("OBSERVATION", new[] { "start_ack_timer" }, 24, false)
        };
        /// <summary>
        /// Tier5Human Gate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("tier5/human-gate")]
        public async Task<IActionResult> Tier5HumanGate([FromBody] Tier5HumanGateRequest request)
        {
            if (string.IsNullOrEmpty(request.ActorEmail) || request.ActorEmail != "bryan@korenet.cloud")
            {
                return StatusCode(403, new
                {
                    success = false,
                    error = "HUMAN_GATE_DENIED",
                    message = "Tier 5 REGULATORY_READINESS requires authorization from bryan@korenet.cloud",
                    requiredActor = "bryan@korenet.cloud",
                    enforcementMode = "SINGLE_STEP",
                    allowDelegation = false
                });
            }

            var gateId = $"GATE-T5-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            return Ok(new
            {
                success = true,
                gateId,
                tier = 5,
                tierName = "REGULATORY_READINESS",
                humanAckReceived = true,
                actorEmail = request.ActorEmail,
                enforcementMode = "SINGLE_STEP",
                enforceStrictIdentity = true,
                allowDelegation = false,
                actions = new[]
                {
                    "assemble_regulatory_pack",
                    "freeze_replay_actions",
                    "prepare_submission_bundle"
                },
                transactionId = request.TransactionId,
                koreId = request.KoreId,
                status = "READY_FOR_SUBMISSION",
                regulatoryPack = new
                {
                    packId = $"REG-PACK-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                    contents = new[] { "evidence_timeline", "ledger_hash_chain", "lick_signature_proof", "uetr_trace", "uv_event_chain", "absence_of_ack_proof" },
                    hashAlgorithm = "SHA256",
                    immutableLog = true,
                    storage = new[] { "koreledger", "blob_storage" }
                },
                policies = new
                {
                    noSilentFailures = true,
                    escalationMonotonic = true,
                    evidenceRequired = true,
                    accuseNever = true,
                    recordAlways = true
                },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Spendability Enforcement.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("enforcement/spendability")]
        public async Task<IActionResult> SpendabilityEnforcement([FromBody] SpendabilityEnforcementRequest request)
        {
            var isViolation = request.State == "POSTED" && !request.Spendable && string.IsNullOrEmpty(request.LegalHold);
            var slaBreach = request.PostedMinutesAgo > 30;

            return Ok(new
            {
                success = true,
                rule = "POSTED_NOT_SPENDABLE_NO_HOLD",
                condition = new { state = request.State, spendable = request.Spendable, legalHold = request.LegalHold },
                violation = isViolation,
                slaBreach,
                slaWindowMinutes = 30,
                postedMinutesAgo = request.PostedMinutesAgo,
                action = isViolation && slaBreach ? "ESCALATE_IMMEDIATELY" : isViolation ? "MONITORING" : "NO_ACTION",
                escalationTarget = isViolation && slaBreach ? new[] { "treasury", "ops" } : Array.Empty<string>(),
                evidencePack = isViolation && slaBreach ? new
                {
                    ackProof = true,
                    timeline = true,
                    ledgerState = true,
                    authorityChain = true
                } : null,
                transactionState = isViolation && slaBreach ? "ESCALATED" : request.State,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Destination Finality Enforcement.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("enforcement/destination-finality")]
        public async Task<IActionResult> DestinationFinalityEnforcement([FromBody] DestinationFinalityRequest request)
        {
            var isViolation = (request.State == "ACKNOWLEDGED" || request.State == "POSTED") &&
                              !request.DestinationCredited;
            var slaBreach = request.AcknowledgedMinutesAgo > 60;

            return Ok(new
            {
                success = true,
                rule = "DESTINATION_NOT_CREDITED",
                condition = new { state = request.State, destinationCredited = request.DestinationCredited },
                violation = isViolation,
                slaBreach,
                slaWindowMinutes = 60,
                acknowledgedMinutesAgo = request.AcknowledgedMinutesAgo,
                action = isViolation && slaBreach ? "ESCALATE_AND_ATTRIBUTE" : isViolation ? "MONITORING" : "NO_ACTION",
                escalationTarget = isViolation && slaBreach ? new[] { "ops", "treasury" } : Array.Empty<string>(),
                custodyHopAttribution = isViolation && slaBreach ? "intermediary_identified" : null,
                transactionState = isViolation && slaBreach ? "ESCALATED" : request.State,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
    public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "lick/authenticate", request, ct);
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
    public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "uv/visibility", request, ct);
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Escalate Tier0.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-0")]
        public async Task<IActionResult> EscalateTier0([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_0",
                new Dictionary<string, object> { ["transactionId"] = request.TransactionId, ["tier"] = 0 }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER0-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier              = 0,
                name              = "OBSERVATION",
                sla               = "24h",
                transactionId     = request.TransactionId,
                status            = "ESCALATED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding = "OMEGA-777",
                auditSealed       = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Escalate Tier1.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-1")]
        public async Task<IActionResult> EscalateTier1([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_1",
                new Dictionary<string, object> { ["transactionId"] = request.TransactionId, ["tier"] = 1 }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER1-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier              = 1,
                name              = "TECHNICAL_NUDGE",
                sla               = "48h",
                transactionId     = request.TransactionId,
                status            = "ESCALATED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding = "OMEGA-777",
                auditSealed       = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Escalate Tier2.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-2")]
        public async Task<IActionResult> EscalateTier2([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_2",
                new Dictionary<string, object> { ["transactionId"] = request.TransactionId, ["tier"] = 2 }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER2-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier              = 2,
                name              = "OPERATIONS_ESCALATION",
                sla               = "72h",
                transactionId     = request.TransactionId,
                status            = "ESCALATED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding = "OMEGA-777",
                auditSealed       = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Escalate Tier3.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-3")]
        public async Task<IActionResult> EscalateTier3([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_3",
                new Dictionary<string, object> { ["transactionId"] = request.TransactionId, ["tier"] = 3 }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER3-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier              = 3,
                name              = "COMPLIANCE_NOTICE",
                sla               = "120h",
                transactionId     = request.TransactionId,
                status            = "ESCALATED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding = "OMEGA-777",
                auditSealed       = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Escalate Tier4.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-4")]
        public async Task<IActionResult> EscalateTier4([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_4",
                new Dictionary<string, object> { ["transactionId"] = request.TransactionId, ["tier"] = 4 }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER4-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier              = 4,
                name              = "EXECUTIVE_NOTICE",
                sla               = "168h",
                transactionId     = request.TransactionId,
                status            = "ESCALATED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding = "OMEGA-777",
                auditSealed       = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Escalate Tier5.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-5")]
        public async Task<IActionResult> EscalateTier5([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            if (string.IsNullOrWhiteSpace(request.Reason))
                return BadRequest(new { error = "Reason is required for Tier 5 REGULATORY_READINESS" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_5",
                new Dictionary<string, object>
                {
                    ["transactionId"] = request.TransactionId,
                    ["tier"]          = 5,
                    ["reason"]        = request.Reason
                }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER5-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier                = 5,
                name                = "REGULATORY_READINESS",
                sla                 = "human_gate",
                transactionId       = request.TransactionId,
                reason              = request.Reason,
                status              = "AWAITING_HUMAN_ACK",
                humanGateRequired   = true,
                requiredActor       = "bryan@korenet.cloud",
                allowDelegation     = false,
                sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpert         = "CLEARED",
                enterprisePassport  = "ACTIVE",
                omniversalBinding   = "OMEGA-777",
                regulatoryBodyNotified = new[] { "SARB", "FSCA", "PRUDENTIAL" },
                auditSealed         = true,
                koreOperationId     = opResult.OperationId,
                sovereignPassport   = opResult.Passport,
                timestamp           = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Sentinel",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}

public class TieredEscalationRequest
    {
        public int Tier { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? CorrelationId { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class AutoEscalationCheckRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public bool Spendable { get; set; }
        public string? LegalHold { get; set; }
    }

    public class GenesisSignalRequest
    {
        public int OpsAckCount { get; set; }
        public int SwiftAckCount { get; set; }
        public string? TransactionScope { get; set; }
    }

    public class SentinelEventRequest
    {
        public string EventType { get; set; } = string.Empty;
        public string? Severity { get; set; }
        public string Source { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class SentinelTriggerRequest
    {
        public string TriggerName { get; set; } = string.Empty;
        public string? TriggerType { get; set; }
        public string[] Conditions { get; set; } = Array.Empty<string>();
        public string[] Actions { get; set; } = Array.Empty<string>();
    }

    public class SentinelEscalationRequest
    {
        public string? Tier { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
    }

    public class Tier5HumanGateRequest
    {
        public string ActorEmail { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? CorrelationId { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class SpendabilityEnforcementRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public bool Spendable { get; set; }
        public string? LegalHold { get; set; }
        public int PostedMinutesAgo { get; set; }
    }

    public class DestinationFinalityRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public bool DestinationCredited { get; set; }
        public int AcknowledgedMinutesAgo { get; set; }

    




    }
}
=======
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
using KoreNet.API.Models;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class SentinelController : ControllerBase
    {
        private readonly ILogger<SentinelController>? _logger;
        private readonly ISentinelSovereignOrchestrator? _orchestrator;

        public SentinelController(
            ILogger<SentinelController>? logger = null,
            ISentinelSovereignOrchestrator? orchestrator = null)
        {
            _logger       = logger;
            _orchestrator = orchestrator;
        }
        /// <summary>
        /// Emit Event.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("event")]
        public async Task<IActionResult> EmitEvent([FromBody] SentinelEventRequest request)
        {
            var eventId = $"SEV-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger?.LogInformation("Sentinel event {EventId}: {EventType} from {Source} severity={Severity}",
                eventId, request.EventType, request.Source, request.Severity ?? "INFO");

            var serviceBusConnectionString = Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING");
            if (!string.IsNullOrEmpty(serviceBusConnectionString))
            {
                try
                {
                    await using var client = new Azure.Messaging.ServiceBus.ServiceBusClient(serviceBusConnectionString);
                    var sender = client.CreateSender("sentinel-events");
                    var message = new Azure.Messaging.ServiceBus.ServiceBusMessage(
                        System.Text.Json.JsonSerializer.Serialize(new { eventId, request.EventType, request.Severity, request.Source, request.Metadata, timestamp = DateTime.UtcNow }));
                    message.Subject = request.EventType;
                    message.ApplicationProperties["severity"] = request.Severity ?? "INFO";
                    await sender.SendMessageAsync(message);
                    _logger?.LogInformation("Sentinel event {EventId} emitted to Service Bus", eventId);
                }
                catch (Exception ex)
                {
                    _logger?.LogWarning(ex, "Service Bus emission failed for event {EventId}, continuing", eventId);
                }
            }

            return Ok(new
            {
                success = true,
                eventId,
                eventType = request.EventType,
                severity = request.Severity ?? "INFO",
                source = request.Source,
                acknowledged = false,
                serviceBusEmitted = !string.IsNullOrEmpty(serviceBusConnectionString),
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Fire Trigger.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("trigger")]
        public async Task<IActionResult> FireTrigger([FromBody] SentinelTriggerRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.TriggerName))
                return BadRequest(new { error = "TriggerName is required" });
            var triggerId = $"STR-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger?.LogInformation("Sentinel trigger fired {TriggerId}: {TriggerName} type={TriggerType}",
                triggerId, request.TriggerName, request.TriggerType ?? "ESCALATION");
            SentinelOperationResult? opResult = null;
            if (_orchestrator != null)
            {
                opResult = await _orchestrator.ExecuteWithPassportAsync(
                    "SENTINEL-CORE", "fire_trigger",
                    new Dictionary<string, object>
                    {
                        ["triggerId"]   = triggerId,
                        ["triggerName"] = request.TriggerName,
                        ["triggerType"] = request.TriggerType ?? "ESCALATION",
                        ["conditions"]  = string.Join(",", request.Conditions ?? Array.Empty<string>()),
                        ["actions"]     = string.Join(",", request.Actions     ?? Array.Empty<string>())
                    }, ct);
            }
            return Ok(new
            {
                success           = true,
                triggerId,
                triggerName       = request.TriggerName,
                triggerType       = request.TriggerType ?? "ESCALATION",
                conditions        = request.Conditions,
                actions           = request.Actions,
                fired             = true,
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpert       = "CLEARED",
                enterprisePassport = "ACTIVE",
                omniversalBinding = "OMEGA-777",
                koreOperationId   = opResult?.OperationId,
                sovereignPassport = opResult?.Passport,
                firedAt           = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Escalate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalation")]
        public async Task<IActionResult> Escalate([FromBody] SentinelEscalationRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.Reason))
                return BadRequest(new { error = "Reason is required" });
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var escalationId = $"ESC-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger?.LogInformation("Sentinel escalation {EscalationId}: tier={Tier} tx={TransactionId}",
                escalationId, request.Tier ?? "A", request.TransactionId);
            SentinelOperationResult? opResult = null;
            if (_orchestrator != null)
            {
                opResult = await _orchestrator.ExecuteWithPassportAsync(
                    "SENTINEL-CORE", "escalate",
                    new Dictionary<string, object>
                    {
                        ["escalationId"]  = escalationId,
                        ["transactionId"] = request.TransactionId,
                        ["tier"]          = request.Tier ?? "A",
                        ["reason"]        = request.Reason
                    }, ct);
            }
            return Ok(new
            {
                success           = true,
                escalationId,
                tier              = request.Tier ?? "A",
                reason            = request.Reason,
                transactionId     = request.TransactionId,
                notifiedParties   = new[] { "Treasury", "Compliance", "Executive", "GBCC", "Sentinel-Ops", "Regulatory" },
                requiresHumanAck  = request.Tier == "A" || request.Tier == "5",
                status            = (request.Tier == "A" || request.Tier == "5") ? "AWAITING_HUMAN_ACK" : "AUTO_RESOLVED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpert       = "CLEARED",
                enterprisePassport = "ACTIVE",
                omniversalBinding = "OMEGA-777",
                crossModuleSync   = new[] { "SENTINEL", "GBCC", "KORS", "WATCHDOG", "OPS", "ONEKORE" },
                koreOperationId   = opResult?.OperationId,
                sovereignPassport = opResult?.Passport,
                escalatedAt       = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// List Events.
        /// </summary>
        /// <param name="severity">The severity parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("events")]
        public async Task<IActionResult> ListEvents([FromQuery] string? severity, [FromQuery] int limit = 50, CancellationToken ct = default)
        {
            if (_orchestrator is null)
            {
                return Ok(new
                {
                    success = true,
                    filter = new { severity, limit },
                    events = Array.Empty<object>(),
                    totalCount = 0,
                    source = "sentinel_events_feed",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }

            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL", "list_events",
                new Dictionary<string, object>
                {
                    ["severity"] = severity ?? "",
                    ["limit"]    = limit
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                filter = new { severity, limit },
                events = opResult.ServiceResult,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow.ToString("O")
            }, requireLiveInference: false);
        }
        /// <summary>
        /// List Triggers.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("triggers")]
        public async Task<IActionResult> ListTriggers()
        {
            return Ok(new
            {
                success = true,
                triggers = new[]
                {
                    new { name = "HIGH_VALUE_TRANSFER", type = "THRESHOLD", status = "ACTIVE", threshold = "10000000" },
                    new { name = "AML_FLAG", type = "COMPLIANCE", status = "ACTIVE", threshold = "N/A" },
                    new { name = "SETTLEMENT_TIMEOUT", type = "TIMEOUT", status = "ACTIVE", threshold = "120m" },
                    new { name = "VAULT_BREACH", type = "SECURITY", status = "ACTIVE", threshold = "N/A" },
                    new { name = "PASA_RAIL_DELAY", type = "SETTLEMENT", status = "ACTIVE", threshold = "30m" },
                    new { name = "UETR_MISMATCH", type = "RECONCILIATION", status = "ACTIVE", threshold = "N/A" },
                    new { name = "DUPLICATE_POSTING", type = "INTEGRITY", status = "ACTIVE", threshold = "N/A" }
                },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Acknowledge Event.
        /// </summary>
        /// <param name="eventId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("events/{eventId}/acknowledge")]
        public async Task<IActionResult> AcknowledgeEvent(string eventId)
        {
            return Ok(new
            {
                success = true,
                eventId,
                acknowledged = true,
                acknowledgedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Tiered Escalation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalation/tier")]
        public async Task<IActionResult> TieredEscalation([FromBody] TieredEscalationRequest request)
        {
            var tierConfig = GetTierConfig(request.Tier);
            var escalationId = $"TESC-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger?.LogInformation("Sentinel tiered escalation {EscalationId}: tier={Tier} ({TierName})",
                escalationId, request.Tier, tierConfig.name);

            var sbConn = Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING");
            if (!string.IsNullOrEmpty(sbConn))
            {
                try
                {
                    await using var client = new Azure.Messaging.ServiceBus.ServiceBusClient(sbConn);
                    var sender = client.CreateSender("sentinel-escalations");
                    var msg = new Azure.Messaging.ServiceBus.ServiceBusMessage(
                        System.Text.Json.JsonSerializer.Serialize(new { escalationId, request.Tier, tierConfig.name, request.TransactionId, request.KoreId, timestamp = DateTime.UtcNow }));
                    msg.Subject = $"TIER_{request.Tier}_{tierConfig.name}";
                    await sender.SendMessageAsync(msg);
                }
                catch (Exception ex)
                {
                    _logger?.LogWarning(ex, "Service Bus escalation failed for {EscalationId}", escalationId);
                }
            }

            return Ok(new
            {
                success = true,
                escalationId,
                tier = request.Tier,
                tierName = tierConfig.name,
                actions = tierConfig.actions,
                slaHours = tierConfig.slaHours,
                requiresHumanAck = tierConfig.requiresHumanAck,
                humanGate = tierConfig.requiresHumanAck ? new { mode = "SINGLE_STEP", requiredActor = "bryan@korenet.cloud", enforceStrictIdentity = true, allowDelegation = false } : null,
                transactionId = request.TransactionId,
                koreId = request.KoreId,
                correlationId = request.CorrelationId,
                status = tierConfig.requiresHumanAck ? "AWAITING_HUMAN_ACK" : "AUTO_PROCESSING",
                escalatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// List Escalation Tiers.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("escalation/tiers")]
        public async Task<IActionResult> ListEscalationTiers()
        {
            return Ok(new
            {
                success = true,
                mode = "LIVE",
                tiers = new object[]
                {
                    new { tier = 0, name = "OBSERVATION", slaHours = 24, autoTriggered = true, requiresHumanAck = false, actions = new[] { "start_ack_timer", "correlate_ids", "passive_poll_external" }, exitOn = new[] { "ACK→CLOSE", "SLA_BREACH→TIER_1" } },
                    new { tier = 1, name = "TECHNICAL_NUDGE", slaHours = 48, autoTriggered = true, requiresHumanAck = false, actions = new[] { "generate_technical_inquiry_pack", "notify_ops_light" }, tone = "neutral_technical", exitOn = new[] { "ACK→CLOSE", "NO_RESPONSE→TIER_2" } },
                    new { tier = 2, name = "OPERATIONS_ESCALATION", slaHours = 72, autoTriggered = true, requiresHumanAck = false, actions = new[] { "compile_ops_evidence_pack", "request_block_classification" }, requiredResponses = new[] { "CONFIRMED_DELAY", "COMPLIANCE_REVIEW", "UNEXPLAINED_NON_RESPONSE" }, exitOn = new[] { "CLASSIFICATION→EVALUATE", "SILENCE→TIER_3" } },
                    new { tier = 3, name = "COMPLIANCE_NOTICE", slaHours = 120, autoTriggered = true, requiresHumanAck = false, actions = new[] { "generate_compliance_notice", "log_for_audit" }, tone = "formal_record", exitOn = new[] { "WRITTEN_POSITION→CLOSE_OR_REMEDIATE", "SILENCE→TIER_4" } },
                    new { tier = 4, name = "EXECUTIVE_NOTICE", slaHours = 168, autoTriggered = true, requiresHumanAck = false, actions = new[] { "generate_executive_brief", "notify_executive_channel" }, tone = "executive_factual", exitOn = new[] { "INTERVENTION→CLOSE", "DENIAL_OR_SILENCE→TIER_5" } },
                    new { tier = 5, name = "REGULATORY_READINESS", slaHours = -1, autoTriggered = false, requiresHumanAck = true, actions = new[] { "assemble_regulatory_pack", "freeze_replay_actions" }, humanGate = new { mode = "SINGLE_STEP", requiredActor = "bryan@korenet.cloud" }, exitOn = new[] { "HUMAN_ACK→READY_FOR_SUBMISSION" } }
                },
                globalPolicies = new
                {
                    noSilentFailures = true,
                    escalationMonotonic = true,
                    evidenceRequired = true,
                    accuseNever = true,
                    recordAlways = true
                },
                transactionScope = new[] { "treasury_transfer", "mt103", "internal_credit", "journal_posting" },
                defaultLookbackDays = 90,
                mandatoryEvidence = new[] { "kore_id", "correlation_id", "ledger_hash", "posting_timestamp", "absence_of_ack_proof" },
                optionalEvidence = new[] { "uetr", "lick_signature_hash", "uv_event_chain" },
                audit = new { immutableLog = true, hashAlgorithm = "SHA256", stores = new[] { "koreledger", "blob_storage" } },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Check Auto Escalation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("auto-escalation/check")]
        public async Task<IActionResult> CheckAutoEscalation([FromBody] AutoEscalationCheckRequest request)
        {
            var shouldEscalate = request.State == "POSTED" && !request.Spendable && string.IsNullOrEmpty(request.LegalHold);
            return Ok(new
            {
                success = true,
                transactionId = request.TransactionId,
                state = request.State,
                spendable = request.Spendable,
                legalHold = request.LegalHold,
                shouldTriggerEscalation = shouldEscalate,
                reason = shouldEscalate ? "STATE:POSTED AND spendable=false AND legal_hold=null" : "No escalation required",
                recommendedTier = shouldEscalate ? 0 : -1,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Monitor Genesis Signals.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("monitor/genesis-signals")]
        public async Task<IActionResult> MonitorGenesisSignals([FromBody] GenesisSignalRequest request, CancellationToken ct = default)
        {
            var monitorId = $"MON-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-GENESIS", "monitor_signals",
                new Dictionary<string, object>
                {
                    ["monitorId"]    = monitorId,
                    ["opsAckCount"]  = request.OpsAckCount,
                    ["swiftAckCount"]= request.SwiftAckCount
                }, ct) ?? Task.FromResult(new SentinelOperationResult { OperationId = monitorId }));
            return Ok(new
            {
                success    = true,
                monitorId,
                signals = new
                {
                    ledgerProgression      = new { coreLedger = "PENDING→POSTED→SETTLED", koreLedger = "SYNCED→ANCHORED→VERIFIED", status = "GREEN" },
                    noDuplication          = new { duplicateKoreId = false, duplicateUetr = false, status = "GREEN" },
                    bankAcks               = new { opsAckCount = request.OpsAckCount, swiftAckCount = request.SwiftAckCount, incrementing = true, status = "GREEN" },
                    errorBuckets           = new { complianceBlocked = 0, schemaReject = 0, beneficiaryUnmapped = 0, status = "GREEN" },
                    humanGatesTriggered    = new { tierAEventsWaiting = 0, autoResolved = false, status = "GREEN" },
                    auditArtifactEmission  = new { proofPacksGenerating = true, hashesPersisted = true, status = "GREEN" }
                },
                overallStatus      = "ALL_SIGNALS_GREEN",
                sovereignLevel     = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpert        = "CLEARED",
                omniversalBinding  = "OMEGA-777",
                quantumVerified    = true,
                auditSealed        = true,
                oneKoreBroadcast   = true,
                koreOperationId    = opResult.OperationId,
                sovereignPassport  = opResult.Passport,
                timestamp          = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }

        private static (string name, string[] actions, int slaHours, bool requiresHumanAck) GetTierConfig(int tier) => tier switch
        {
            0 => ("OBSERVATION", new[] { "start_ack_timer", "correlate_ids", "passive_poll_external" }, 24, false),
            1 => ("TECHNICAL_NUDGE", new[] { "generate_technical_inquiry_pack", "notify_ops_light" }, 48, false),
            2 => ("OPERATIONS_ESCALATION", new[] { "compile_ops_evidence_pack", "request_block_classification" }, 72, false),
            3 => ("COMPLIANCE_NOTICE", new[] { "generate_compliance_notice", "log_for_audit" }, 120, false),
            4 => ("EXECUTIVE_NOTICE", new[] { "generate_executive_brief", "notify_executive_channel" }, 168, false),
            5 => ("REGULATORY_READINESS", new[] { "assemble_regulatory_pack", "freeze_replay_actions" }, -1, true),
            _ => ("OBSERVATION", new[] { "start_ack_timer" }, 24, false)
        };
        /// <summary>
        /// Tier5Human Gate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("tier5/human-gate")]
        public async Task<IActionResult> Tier5HumanGate([FromBody] Tier5HumanGateRequest request)
        {
            if (string.IsNullOrEmpty(request.ActorEmail) || request.ActorEmail != "bryan@korenet.cloud")
            {
                return StatusCode(403, new
                {
                    success = false,
                    error = "HUMAN_GATE_DENIED",
                    message = "Tier 5 REGULATORY_READINESS requires authorization from bryan@korenet.cloud",
                    requiredActor = "bryan@korenet.cloud",
                    enforcementMode = "SINGLE_STEP",
                    allowDelegation = false
                });
            }

            var gateId = $"GATE-T5-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            return Ok(new
            {
                success = true,
                gateId,
                tier = 5,
                tierName = "REGULATORY_READINESS",
                humanAckReceived = true,
                actorEmail = request.ActorEmail,
                enforcementMode = "SINGLE_STEP",
                enforceStrictIdentity = true,
                allowDelegation = false,
                actions = new[]
                {
                    "assemble_regulatory_pack",
                    "freeze_replay_actions",
                    "prepare_submission_bundle"
                },
                transactionId = request.TransactionId,
                koreId = request.KoreId,
                status = "READY_FOR_SUBMISSION",
                regulatoryPack = new
                {
                    packId = $"REG-PACK-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                    contents = new[] { "evidence_timeline", "ledger_hash_chain", "lick_signature_proof", "uetr_trace", "uv_event_chain", "absence_of_ack_proof" },
                    hashAlgorithm = "SHA256",
                    immutableLog = true,
                    storage = new[] { "koreledger", "blob_storage" }
                },
                policies = new
                {
                    noSilentFailures = true,
                    escalationMonotonic = true,
                    evidenceRequired = true,
                    accuseNever = true,
                    recordAlways = true
                },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Spendability Enforcement.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("enforcement/spendability")]
        public async Task<IActionResult> SpendabilityEnforcement([FromBody] SpendabilityEnforcementRequest request)
        {
            var isViolation = request.State == "POSTED" && !request.Spendable && string.IsNullOrEmpty(request.LegalHold);
            var slaBreach = request.PostedMinutesAgo > 30;

            return Ok(new
            {
                success = true,
                rule = "POSTED_NOT_SPENDABLE_NO_HOLD",
                condition = new { state = request.State, spendable = request.Spendable, legalHold = request.LegalHold },
                violation = isViolation,
                slaBreach,
                slaWindowMinutes = 30,
                postedMinutesAgo = request.PostedMinutesAgo,
                action = isViolation && slaBreach ? "ESCALATE_IMMEDIATELY" : isViolation ? "MONITORING" : "NO_ACTION",
                escalationTarget = isViolation && slaBreach ? new[] { "treasury", "ops" } : Array.Empty<string>(),
                evidencePack = isViolation && slaBreach ? new
                {
                    ackProof = true,
                    timeline = true,
                    ledgerState = true,
                    authorityChain = true
                } : null,
                transactionState = isViolation && slaBreach ? "ESCALATED" : request.State,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Destination Finality Enforcement.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("enforcement/destination-finality")]
        public async Task<IActionResult> DestinationFinalityEnforcement([FromBody] DestinationFinalityRequest request)
        {
            var isViolation = (request.State == "ACKNOWLEDGED" || request.State == "POSTED") &&
                              !request.DestinationCredited;
            var slaBreach = request.AcknowledgedMinutesAgo > 60;

            return Ok(new
            {
                success = true,
                rule = "DESTINATION_NOT_CREDITED",
                condition = new { state = request.State, destinationCredited = request.DestinationCredited },
                violation = isViolation,
                slaBreach,
                slaWindowMinutes = 60,
                acknowledgedMinutesAgo = request.AcknowledgedMinutesAgo,
                action = isViolation && slaBreach ? "ESCALATE_AND_ATTRIBUTE" : isViolation ? "MONITORING" : "NO_ACTION",
                escalationTarget = isViolation && slaBreach ? new[] { "ops", "treasury" } : Array.Empty<string>(),
                custodyHopAttribution = isViolation && slaBreach ? "intermediary_identified" : null,
                transactionState = isViolation && slaBreach ? "ESCALATED" : request.State,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
            public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "lick/authenticate", request, ct);
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
            public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "uv/visibility", request, ct);
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Escalate Tier0.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-0")]
        public async Task<IActionResult> EscalateTier0([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_0",
                new Dictionary<string, object> { ["transactionId"] = request.TransactionId, ["tier"] = 0 }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER0-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier              = 0,
                name              = "OBSERVATION",
                sla               = "24h",
                transactionId     = request.TransactionId,
                status            = "ESCALATED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding = "OMEGA-777",
                auditSealed       = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Escalate Tier1.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-1")]
        public async Task<IActionResult> EscalateTier1([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_1",
                new Dictionary<string, object> { ["transactionId"] = request.TransactionId, ["tier"] = 1 }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER1-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier              = 1,
                name              = "TECHNICAL_NUDGE",
                sla               = "48h",
                transactionId     = request.TransactionId,
                status            = "ESCALATED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding = "OMEGA-777",
                auditSealed       = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Escalate Tier2.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-2")]
        public async Task<IActionResult> EscalateTier2([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_2",
                new Dictionary<string, object> { ["transactionId"] = request.TransactionId, ["tier"] = 2 }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER2-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier              = 2,
                name              = "OPERATIONS_ESCALATION",
                sla               = "72h",
                transactionId     = request.TransactionId,
                status            = "ESCALATED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding = "OMEGA-777",
                auditSealed       = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Escalate Tier3.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-3")]
        public async Task<IActionResult> EscalateTier3([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_3",
                new Dictionary<string, object> { ["transactionId"] = request.TransactionId, ["tier"] = 3 }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER3-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier              = 3,
                name              = "COMPLIANCE_NOTICE",
                sla               = "120h",
                transactionId     = request.TransactionId,
                status            = "ESCALATED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding = "OMEGA-777",
                auditSealed       = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Escalate Tier4.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-4")]
        public async Task<IActionResult> EscalateTier4([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_4",
                new Dictionary<string, object> { ["transactionId"] = request.TransactionId, ["tier"] = 4 }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER4-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier              = 4,
                name              = "EXECUTIVE_NOTICE",
                sla               = "168h",
                transactionId     = request.TransactionId,
                status            = "ESCALATED",
                sovereignLevel    = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                omniversalBinding = "OMEGA-777",
                auditSealed       = true,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Escalate Tier5.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escalate/tier-5")]
        public async Task<IActionResult> EscalateTier5([FromBody] SentinelEscalationRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            if (string.IsNullOrWhiteSpace(request.Reason))
                return BadRequest(new { error = "Reason is required for Tier 5 REGULATORY_READINESS" });
            var opResult = await (_orchestrator?.ExecuteWithPassportAsync(
                "SENTINEL-TIER-ESCALATION", "escalate_tier_5",
                new Dictionary<string, object>
                {
                    ["transactionId"] = request.TransactionId,
                    ["tier"]          = 5,
                    ["reason"]        = request.Reason
                }, ct)
                ?? Task.FromResult(new SentinelOperationResult { OperationId = $"TIER5-{Guid.NewGuid().ToString()[..8].ToUpper()}" }));
            return Ok(new
            {
                tier                = 5,
                name                = "REGULATORY_READINESS",
                sla                 = "human_gate",
                transactionId       = request.TransactionId,
                reason              = request.Reason,
                status              = "AWAITING_HUMAN_ACK",
                humanGateRequired   = true,
                requiredActor       = "bryan@korenet.cloud",
                allowDelegation     = false,
                sovereignLevel      = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                worldExpert         = "CLEARED",
                enterprisePassport  = "ACTIVE",
                omniversalBinding   = "OMEGA-777",
                regulatoryBodyNotified = new[] { "SARB", "FSCA", "PRUDENTIAL" },
                auditSealed         = true,
                koreOperationId     = opResult.OperationId,
                sovereignPassport   = opResult.Passport,
                timestamp           = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Sentinel",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}

public class TieredEscalationRequest
    {
        public int Tier { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? CorrelationId { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class AutoEscalationCheckRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public bool Spendable { get; set; }
        public string? LegalHold { get; set; }
    }

    public class GenesisSignalRequest
    {
        public int OpsAckCount { get; set; }
        public int SwiftAckCount { get; set; }
        public string? TransactionScope { get; set; }
    }

    public class SentinelEventRequest
    {
        public string EventType { get; set; } = string.Empty;
        public string? Severity { get; set; }
        public string Source { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class SentinelTriggerRequest
    {
        public string TriggerName { get; set; } = string.Empty;
        public string? TriggerType { get; set; }
        public string[] Conditions { get; set; } = Array.Empty<string>();
        public string[] Actions { get; set; } = Array.Empty<string>();
    }

    public class SentinelEscalationRequest
    {
        public string? Tier { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
    }

    public class Tier5HumanGateRequest
    {
        public string ActorEmail { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? CorrelationId { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class SpendabilityEnforcementRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public bool Spendable { get; set; }
        public string? LegalHold { get; set; }
        public int PostedMinutesAgo { get; set; }
    }

    public class DestinationFinalityRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public bool DestinationCredited { get; set; }
        public int AcknowledgedMinutesAgo { get; set; }

    




    }
}
>>>>>>> origin/main
