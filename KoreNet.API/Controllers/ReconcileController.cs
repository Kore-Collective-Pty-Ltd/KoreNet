using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using System.Text.Json;
using KoreReconcile.Core.Domain;
using KoreReconcile.Core.Models;
using KoreReconcile.Core.StateMachine;
using KoreReconcile.Core.Validation;
using KoreReconcile.Data.Entities;
using KoreReconcile.Data.Repositories;
using KoreReconcile.Services.Connectors;
using global::Common.Fabric.Audit;
using System.Security.Cryptography;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// REST API controller for reconciliation operations.
    /// Provides endpoints for transaction management, incident handling, and escalation.
    /// </summary>
    [ApiController]
    [Route("api/reconcile")]
    [Authorize]
    public partial class ReconcileController : ControllerBase
    {
        private readonly IReconcileTransactionRepository _transactionRepo;
        private readonly IReconcileLegRepository _legRepo;
        private readonly IReconcileEvidenceRepository _evidenceRepo;
        private readonly IReconcileIncidentRepository _incidentRepo;
        private readonly ICorridorConfigurationRepository _corridorConfigRepo;
        private readonly IDuplicateGuardRepository _duplicateGuardRepo;
        private readonly IReconcileStateMachine _stateMachine;
        private readonly IUetrValidator _uetrValidator;
        private readonly IDuplicateGuard _duplicateGuardService;
        private readonly IEscalationInstructionGenerator _escalationGenerator;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<ReconcileController> _logger;

        public ReconcileController(
            IReconcileTransactionRepository transactionRepo,
            IReconcileLegRepository legRepo,
            IReconcileEvidenceRepository evidenceRepo,
            IReconcileIncidentRepository incidentRepo,
            ICorridorConfigurationRepository corridorConfigRepo,
            IDuplicateGuardRepository duplicateGuardRepo,
            IReconcileStateMachine stateMachine,
            IUetrValidator uetrValidator,
            IDuplicateGuard duplicateGuardService,
            IEscalationInstructionGenerator escalationGenerator,
            IAuditTrail auditTrail,
            ILogger<ReconcileController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _transactionRepo = transactionRepo;
            _legRepo = legRepo;
            _evidenceRepo = evidenceRepo;
            _incidentRepo = incidentRepo;
            _corridorConfigRepo = corridorConfigRepo;
            _duplicateGuardRepo = duplicateGuardRepo;
            _stateMachine = stateMachine;
            _uetrValidator = uetrValidator;
            _duplicateGuardService = duplicateGuardService;
            _escalationGenerator = escalationGenerator;
            _auditTrail = auditTrail;
            _logger = logger;
        }
        /// <summary>
        /// Creates or ingests a new reconciliation transaction.
        /// </summary>
        [HttpPost("transactions")]
        public async Task<IActionResult> CreateTransaction([FromBody] CreateReconcileTransactionRequest request)
        {
            var correlationId = Guid.NewGuid();
            using var logScope = _logger.BeginScope(new Dictionary<string, object>
            {
                ["CorrelationId"] = correlationId,
                ["Uetr"] = request.Uetr ?? "GENERATING"
            });

            try
            {
                await _auditTrail.LogAsync("ReconcileTransactionCreateRequested", new
                {
                    uetr = request.Uetr,
                    amount = request.Amount,
                    currency = request.Currency,
                    senderBankCode = request.SenderBankCode,
                    beneficiaryBankCode = request.BeneficiaryBankCode,
                    correlationId
                });

                var uetr = request.Uetr;
                if (string.IsNullOrEmpty(uetr))
                {
                    uetr = _uetrValidator.GenerateUetr();
                }

                var validationResult = _uetrValidator.Validate(uetr);
                if (!validationResult.IsValid)
                {
                    return BadRequest(new
                    {
                        success = false,
                        error = "Invalid UETR format",
                        validationErrors = validationResult.Errors
                    });
                }

                var normalizedUetr = _uetrValidator.Normalize(uetr);

                var duplicateCheckRequest = new DuplicateCheckRequest
                {
                    Uetr = normalizedUetr,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    ValueDate = request.ValueDate,
                    BeneficiaryKey = request.BeneficiaryKey,
                    IsReplacement = request.IsReplacement,
                    ReplacementReason = request.ReplacementReason,
                    PriorUetrReference = request.PriorUetrReference
                };
                var idempotencyKey = _duplicateGuardService.GenerateIdempotencyKey(duplicateCheckRequest);

                var existingGuard = await _duplicateGuardRepo.GetByIdempotencyKeyAsync(idempotencyKey);
                if (existingGuard != null && existingGuard.Status == DuplicateGuardStatuses.ACTIVE)
                {
                    if (!request.IsReplacement)
                    {
                        return Conflict(new
                        {
                            success = false,
                            error = "Duplicate transaction detected",
                            existingTransactionId = existingGuard.TransactionId,
                            existingUetr = existingGuard.Uetr,
                            idempotencyKey
                        });
                    }
                }

                var corridorConfig = await _corridorConfigRepo.GetBestMatchAsync(
                    request.SenderBankCode, request.BeneficiaryBankCode, request.Currency);
                corridorConfig ??= await _corridorConfigRepo.GetDefaultAsync();

                var transaction = new ReconcileTransactionEntity
                {
                    Uetr = normalizedUetr,
                    IdempotencyKey = idempotencyKey,
                    KoreId = request.KoreId ?? $"KORE-RECON-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                    CorrelationId = correlationId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    ValueDate = request.ValueDate,
                    SenderBankCode = request.SenderBankCode,
                    SenderBankName = request.SenderBankName,
                    CorrespondentBankCode = request.CorrespondentBankCode,
                    CorrespondentBankName = request.CorrespondentBankName,
                    BeneficiaryBankCode = request.BeneficiaryBankCode,
                    BeneficiaryBankName = request.BeneficiaryBankName,
                    BeneficiaryKey = request.BeneficiaryKey,
                    BeneficiaryAccountNumber = request.BeneficiaryAccountNumber,
                    BeneficiaryName = request.BeneficiaryName,
                    State = ReconcileStates.NEW,
                    CorridorCode = corridorConfig?.CorridorCode ?? "DEFAULT",
                    SlaAckToDebitDeadline = DateTime.UtcNow.AddMinutes(corridorConfig?.SlaAckToDebitMinutes ?? 120),
                    SlaDebitToInboundDeadline = DateTime.UtcNow.AddMinutes((corridorConfig?.SlaAckToDebitMinutes ?? 120) + (corridorConfig?.SlaDebitToInboundMinutes ?? 360)),
                    SlaInboundToCreditDeadline = DateTime.UtcNow.AddMinutes((corridorConfig?.SlaAckToDebitMinutes ?? 120) + (corridorConfig?.SlaDebitToInboundMinutes ?? 360) + (corridorConfig?.SlaInboundToCreditMinutes ?? 120)),
                    SlaTotalMaxDeadline = DateTime.UtcNow.AddMinutes(corridorConfig?.SlaTotalMaxMinutes ?? 1440),
                    NextPollAt = DateTime.UtcNow.AddSeconds(corridorConfig?.PollIntervalSeconds ?? 300),
                    OriginatedByUs = string.IsNullOrEmpty(request.Uetr),
                    ExternalReference = request.ExternalReference,
                    PaymentReference = request.PaymentReference,
                    CreatedBy = User.Identity?.Name ?? "SYSTEM"
                };

                transaction = await _transactionRepo.CreateAsync(transaction);

                var senderLeg = new ReconcileLegEntity
                {
                    TransactionId = transaction.Id,
                    LegType = "SENDER",
                    BankCode = request.SenderBankCode,
                    BankName = request.SenderBankName,
                    Status = "PENDING",
                    Amount = request.Amount,
                    Currency = request.Currency
                };
                await _legRepo.CreateAsync(senderLeg);

                if (!string.IsNullOrEmpty(request.CorrespondentBankCode))
                {
                    var correspondentLeg = new ReconcileLegEntity
                    {
                        TransactionId = transaction.Id,
                        LegType = "CORRESPONDENT",
                        BankCode = request.CorrespondentBankCode,
                        BankName = request.CorrespondentBankName,
                        Status = "PENDING",
                        Amount = request.Amount,
                        Currency = request.Currency
                    };
                    await _legRepo.CreateAsync(correspondentLeg);
                }

                var beneficiaryLeg = new ReconcileLegEntity
                {
                    TransactionId = transaction.Id,
                    LegType = "BENEFICIARY",
                    BankCode = request.BeneficiaryBankCode,
                    BankName = request.BeneficiaryBankName,
                    Status = "PENDING",
                    Amount = request.Amount,
                    Currency = request.Currency
                };
                await _legRepo.CreateAsync(beneficiaryLeg);

                var duplicateGuard = new DuplicateGuardEntity
                {
                    IdempotencyKey = idempotencyKey,
                    Uetr = normalizedUetr,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    ValueDate = request.ValueDate,
                    BeneficiaryKey = request.BeneficiaryKey,
                    SenderBankCode = request.SenderBankCode,
                    BeneficiaryBankCode = request.BeneficiaryBankCode,
                    TransactionId = transaction.Id,
                    Status = DuplicateGuardStatuses.ACTIVE,
                    ExpiresAt = DateTime.UtcNow.AddHours(corridorConfig?.DuplicateGuardExpiryHours ?? 168),
                    IsReplacement = request.IsReplacement,
                    ReplacementReason = request.ReplacementReason,
                    PriorUetrReference = request.PriorUetrReference
                };
                await _duplicateGuardRepo.CreateAsync(duplicateGuard);

                _logger.LogInformation("Created reconcile transaction {TransactionId} with UETR {Uetr}", transaction.Id, normalizedUetr);

                return Ok(new
                {
                    success = true,
                    transactionId = transaction.Id,
                    uetr = normalizedUetr,
                    koreId = transaction.KoreId,
                    correlationId,
                    state = transaction.State,
                    idempotencyKey,
                    slaDeadlines = new
                    {
                        ackDeadline = transaction.SlaAckDeadline,
                        debitDeadline = transaction.SlaDebitDeadline,
                        inboundDeadline = transaction.SlaInboundDeadline,
                        totalDeadline = transaction.SlaTotalDeadline
                    },
                    nextPollAt = transaction.NextPollAt,
                    createdAt = transaction.CreatedAt,
                    message = "Transaction created successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating reconcile transaction");
                throw;
            }
        }
        /// <summary>
        /// Gets a reconciliation transaction by ID.
        /// </summary>
        [HttpGet("transactions/{id}")]
        public async Task<IActionResult> GetTransaction(long id)
        {
            try
            {
                var transaction = await _transactionRepo.GetFullAsync(id);
                if (transaction == null)
                {
                    return NotFound(new { success = false, error = "Transaction not found" });
                }

                return Ok(new
                {
                    success = true,
                    transaction = MapTransactionToResponse(transaction)
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting transaction {TransactionId}", id);
                throw;
            }
        }
        /// <summary>
        /// Gets a reconciliation transaction by UETR.
        /// </summary>
        [HttpGet("transactions/by-uetr/{uetr}")]
        public async Task<IActionResult> GetTransactionByUetr(string uetr)
        {
            try
            {
                var normalizedUetr = _uetrValidator.Normalize(uetr);
                var transaction = await _transactionRepo.GetByUetrAsync(normalizedUetr);
                if (transaction == null)
                {
                    return NotFound(new { success = false, error = "Transaction not found" });
                }

                var fullTransaction = await _transactionRepo.GetFullAsync(transaction.Id);
                return Ok(new
                {
                    success = true,
                    transaction = MapTransactionToResponse(fullTransaction!)
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting transaction by UETR {Uetr}", uetr);
                throw;
            }
        }
        /// <summary>
        /// Forces a poll for a specific transaction.
        /// </summary>
        [HttpPost("transactions/{id}/poll")]
        public async Task<IActionResult> ForcePoll(long id)
        {
            try
            {
                var transaction = await _transactionRepo.GetByIdAsync(id);
                if (transaction == null)
                {
                    return NotFound(new { success = false, error = "Transaction not found" });
                }

                await _auditTrail.LogAsync("ReconcileForcePollRequested", new
                {
                    transactionId = id,
                    uetr = transaction.Uetr,
                    currentState = transaction.State
                });

                await _transactionRepo.UpdateNextPollTimeAsync(id, DateTime.UtcNow);

                _logger.LogInformation("Force poll scheduled for transaction {TransactionId}", id);

                return Ok(new
                {
                    success = true,
                    transactionId = id,
                    uetr = transaction.Uetr,
                    nextPollAt = DateTime.UtcNow,
                    message = "Poll scheduled for immediate execution"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error forcing poll for transaction {TransactionId}", id);
                throw;
            }
        }
        /// <summary>
        /// Gets open incidents with optional filtering.
        /// </summary>
        [HttpGet("incidents")]
        public async Task<IActionResult> GetIncidents(
            [FromQuery] string? status = null,
            [FromQuery] string? severity = null,
            [FromQuery] string? category = null,
            [FromQuery] string? escalationTarget = null,
            [FromQuery] int limit = 100)
        {
            try
            {
                IEnumerable<ReconcileIncidentEntity> incidents;

                if (!string.IsNullOrEmpty(status))
                {
                    incidents = await _incidentRepo.GetByStatusAsync(status);
                }
                else if (!string.IsNullOrEmpty(severity))
                {
                    incidents = await _incidentRepo.GetOpenBySeverityAsync(severity);
                }
                else if (!string.IsNullOrEmpty(category))
                {
                    incidents = await _incidentRepo.GetByCategoryAsync(category);
                }
                else if (!string.IsNullOrEmpty(escalationTarget))
                {
                    incidents = await _incidentRepo.GetByEscalationTargetAsync(escalationTarget);
                }
                else
                {
                    incidents = await _incidentRepo.GetOpenAsync();
                }

                var incidentList = incidents.Take(limit).ToList();

                return Ok(new
                {
                    success = true,
                    count = incidentList.Count,
                    incidents = incidentList.Select(i => new
                    {
                        id = i.Id,
                        incidentId = i.IncidentId,
                        transactionId = i.TransactionId,
                        severity = i.Severity,
                        category = i.Category,
                        status = i.Status,
                        escalationTarget = i.EscalationTarget,
                        title = i.Title,
                        description = i.Description,
                        slaDeadline = i.SlaDeadline,
                        slaBreached = i.SlaBreached,
                        escalationSent = i.EscalationSent,
                        escalationSentAt = i.EscalationSentAt,
                        acknowledged = i.Acknowledged,
                        acknowledgedAt = i.AcknowledgedAt,
                        acknowledgedBy = i.AcknowledgedBy,
                        automationPaused = i.AutomationPaused,
                        createdAt = i.CreatedAt
                    })
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting incidents");
                throw;
            }
        }
        /// <summary>
        /// Acknowledges an incident.
        /// </summary>
        [HttpPost("incidents/{id}/ack")]
        public async Task<IActionResult> AcknowledgeIncident(long id, [FromBody] AcknowledgeIncidentRequest request)
        {
            try
            {
                var incident = await _incidentRepo.GetByIdAsync(id);
                if (incident == null)
                {
                    return NotFound(new { success = false, error = "Incident not found" });
                }

                var acknowledgedBy = User.Identity?.Name ?? request.AcknowledgedBy ?? "OPERATOR";

                await _auditTrail.LogAsync("ReconcileIncidentAcknowledged", new
                {
                    incidentId = incident.IncidentId,
                    transactionId = incident.TransactionId,
                    acknowledgedBy,
                    notes = request.Notes
                });

                await _incidentRepo.AcknowledgeAsync(id, acknowledgedBy, request.Notes);

                _logger.LogInformation("Incident {IncidentId} acknowledged by {AcknowledgedBy}", incident.IncidentId, acknowledgedBy);

                return Ok(new
                {
                    success = true,
                    incidentId = incident.IncidentId,
                    acknowledgedBy,
                    acknowledgedAt = DateTime.UtcNow,
                    message = "Incident acknowledged successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error acknowledging incident {IncidentId}", id);
                throw;
            }
        }
        /// <summary>
        /// Gets the instruction payload for an incident.
        /// </summary>
        [HttpGet("incidents/{id}/instruction-payload")]
        public async Task<IActionResult> GetInstructionPayload(long id)
        {
            try
            {
                var incident = await _incidentRepo.GetByIdAsync(id);
                if (incident == null)
                {
                    return NotFound(new { success = false, error = "Incident not found" });
                }

                if (!string.IsNullOrEmpty(incident.InstructionPayloadJson))
                {
                    var payload = JsonSerializer.Deserialize<EscalationInstructionPayload>(incident.InstructionPayloadJson);
                    return Ok(new
                    {
                        success = true,
                        incidentId = incident.IncidentId,
                        payloadVersion = incident.InstructionPayloadVersion,
                        generatedAt = incident.InstructionPayloadGeneratedAt,
                        instructionPayload = payload
                    });
                }

                var transaction = await _transactionRepo.GetFullAsync(incident.TransactionId);
                if (transaction == null)
                {
                    return NotFound(new { success = false, error = "Transaction not found" });
                }

                var legs = await _legRepo.GetByTransactionIdAsync(incident.TransactionId);
                var evidence = await _evidenceRepo.GetByTransactionIdAsync(incident.TransactionId);

                var context = BuildEscalationContext(transaction, legs, evidence, incident);
                var generatedPayload = _escalationGenerator.GeneratePayload(context);

                var payloadJson = JsonSerializer.Serialize(generatedPayload, new JsonSerializerOptions { WriteIndented = true });
                await _incidentRepo.UpdateInstructionPayloadAsync(id, payloadJson, generatedPayload.PayloadVersion);

                return Ok(new
                {
                    success = true,
                    incidentId = incident.IncidentId,
                    payloadVersion = generatedPayload.PayloadVersion,
                    generatedAt = DateTime.UtcNow,
                    instructionPayload = generatedPayload
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting instruction payload for incident {IncidentId}", id);
                throw;
            }
        }
        /// <summary>
        /// Resumes automation for an incident (after duplicate confirmation or manual review).
        /// </summary>
        [HttpPost("incidents/{id}/resume-automation")]
        public async Task<IActionResult> ResumeAutomation(long id, [FromBody] ResumeAutomationRequest request)
        {
            try
            {
                var incident = await _incidentRepo.GetByIdAsync(id);
                if (incident == null)
                {
                    return NotFound(new { success = false, error = "Incident not found" });
                }

                if (!incident.AutomationPaused)
                {
                    return BadRequest(new { success = false, error = "Automation is not paused for this incident" });
                }

                var resumedBy = User.Identity?.Name ?? request.ResumedBy ?? "OPERATOR";

                await _auditTrail.LogAsync("ReconcileAutomationResumed", new
                {
                    incidentId = incident.IncidentId,
                    transactionId = incident.TransactionId,
                    resumedBy,
                    reason = request.Reason
                });

                await _incidentRepo.ResumeAutomationAsync(id);

                _logger.LogInformation("Automation resumed for incident {IncidentId} by {ResumedBy}", incident.IncidentId, resumedBy);

                return Ok(new
                {
                    success = true,
                    incidentId = incident.IncidentId,
                    resumedBy,
                    resumedAt = DateTime.UtcNow,
                    message = "Automation resumed successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error resuming automation for incident {IncidentId}", id);
                throw;
            }
        }
        /// <summary>
        /// Closes an incident with resolution details.
        /// </summary>
        [HttpPost("incidents/{id}/close")]
        public async Task<IActionResult> CloseIncident(long id, [FromBody] CloseIncidentRequest request)
        {
            try
            {
                var incident = await _incidentRepo.GetByIdAsync(id);
                if (incident == null)
                {
                    return NotFound(new { success = false, error = "Incident not found" });
                }

                var closedBy = User.Identity?.Name ?? request.ClosedBy ?? "OPERATOR";

                await _auditTrail.LogAsync("ReconcileIncidentClosed", new
                {
                    incidentId = incident.IncidentId,
                    transactionId = incident.TransactionId,
                    closedBy,
                    resolutionNotes = request.ResolutionNotes,
                    resolutionAction = request.ResolutionAction
                });

                await _incidentRepo.CloseAsync(id, request.ResolutionNotes, request.ResolutionAction, closedBy);

                _logger.LogInformation("Incident {IncidentId} closed by {ClosedBy}", incident.IncidentId, closedBy);

                return Ok(new
                {
                    success = true,
                    incidentId = incident.IncidentId,
                    closedBy,
                    closedAt = DateTime.UtcNow,
                    message = "Incident closed successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error closing incident {IncidentId}", id);
                throw;
            }
        }
        /// <summary>
        /// Gets evidence for a transaction.
        /// </summary>
        [HttpGet("transactions/{id}/evidence")]
        public async Task<IActionResult> GetTransactionEvidence(long id)
        {
            try
            {
                var transaction = await _transactionRepo.GetByIdAsync(id);
                if (transaction == null)
                {
                    return NotFound(new { success = false, error = "Transaction not found" });
                }

                var evidence = await _evidenceRepo.GetByTransactionIdAsync(id);

                return Ok(new
                {
                    success = true,
                    transactionId = id,
                    uetr = transaction.Uetr,
                    count = evidence.Count(),
                    evidence = evidence.Select(e => new
                    {
                        id = e.Id,
                        evidenceType = e.EvidenceType,
                        sourceType = e.SourceType,
                        sourceBank = e.SourceBank,
                        externalRef = e.ExternalRef,
                        parsedUetr = e.ParsedUetr,
                        parsedAmount = e.ParsedAmount,
                        parsedCurrency = e.ParsedCurrency,
                        parsedStatus = e.ParsedStatus,
                        triggeredEvent = e.TriggeredEvent,
                        triggeredStateChange = e.TriggeredStateChange,
                        observedAt = e.ObservedAt,
                        processedAt = e.ProcessedAt
                    })
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting evidence for transaction {TransactionId}", id);
                throw;
            }
        }
        /// <summary>
        /// Gets corridor configurations.
        /// </summary>
        [HttpGet("corridors")]
        public async Task<IActionResult> GetCorridorConfigurations()
        {
            try
            {
                var corridors = await _corridorConfigRepo.GetAllActiveAsync();

                return Ok(new
                {
                    success = true,
                    count = corridors.Count(),
                    corridors = corridors.Select(c => new
                    {
                        id = c.Id,
                        corridorCode = c.CorridorCode,
                        corridorName = c.CorridorName,
                        senderBankCode = c.SenderBankCode,
                        beneficiaryBankCode = c.BeneficiaryBankCode,
                        currency = c.Currency,
                        region = c.Region,
                        slaAckToDebitMinutes = c.SlaAckToDebitMinutes,
                        slaDebitToInboundMinutes = c.SlaDebitToInboundMinutes,
                        slaInboundToCreditMinutes = c.SlaInboundToCreditMinutes,
                        slaTotalMaxMinutes = c.SlaTotalMaxMinutes,
                        pollIntervalSeconds = c.PollIntervalSeconds,
                        isActive = c.IsActive,
                        priority = c.Priority
                    })
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting corridor configurations");
                throw;
            }
        }
        /// <summary>
        /// Gets reconciliation statistics.
        /// </summary>
        [HttpGet("stats")]
        public async Task<IActionResult> GetStats()
        {
            try
            {
                var newCount = await _transactionRepo.CountByStateAsync(ReconcileStates.NEW);
                var ackReceivedCount = await _transactionRepo.CountByStateAsync(ReconcileStates.ACK_RECEIVED);
                var debitConfirmedCount = await _transactionRepo.CountByStateAsync(ReconcileStates.DEBIT_CONFIRMED);
                var settledCount = await _transactionRepo.CountByStateAsync(ReconcileStates.SETTLED_FINAL);
                var holdStates = new[] 
                { 
                    ReconcileStates.HOLD_SENDER_NOSTRO_NOT_DEBITED,
                    ReconcileStates.HOLD_CORRESPONDENT_RECON,
                    ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED,
                    ReconcileStates.HOLD_POSSIBLE_DUPLICATE
                };
                var holdCount = await _transactionRepo.CountByStatesAsync(holdStates);
                var slaBreachedCount = await _transactionRepo.CountSlaBreachedAsync();
                var openIncidentsCount = await _incidentRepo.CountOpenAsync();
                var highSeverityCount = await _incidentRepo.CountBySeverityAsync(IncidentSeverities.HIGH);
                var criticalSeverityCount = await _incidentRepo.CountBySeverityAsync(IncidentSeverities.CRITICAL);

                return Ok(new
                {
                    success = true,
                    timestamp = DateTime.UtcNow,
                    transactions = new
                    {
                        newCount,
                        ackReceivedCount,
                        debitConfirmedCount,
                        settledCount,
                        holdCount,
                        slaBreachedCount
                    },
                    incidents = new
                    {
                        openCount = openIncidentsCount,
                        highSeverityCount,
                        criticalSeverityCount
                    }
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting reconciliation stats");
                throw;
            }
        }

        private static object MapTransactionToResponse(ReconcileTransactionEntity transaction)
        {
            return new
            {
                id = transaction.Id,
                uetr = transaction.Uetr,
                koreId = transaction.KoreId,
                correlationId = transaction.CorrelationId,
                amount = transaction.Amount,
                currency = transaction.Currency,
                valueDate = transaction.ValueDate,
                senderBankCode = transaction.SenderBankCode,
                senderBankName = transaction.SenderBankName,
                correspondentBankCode = transaction.CorrespondentBankCode,
                correspondentBankName = transaction.CorrespondentBankName,
                beneficiaryBankCode = transaction.BeneficiaryBankCode,
                beneficiaryBankName = transaction.BeneficiaryBankName,
                beneficiaryKey = transaction.BeneficiaryKey,
                beneficiaryAccountNumber = transaction.BeneficiaryAccountNumber,
                beneficiaryName = transaction.BeneficiaryName,
                state = transaction.State,
                previousState = transaction.PreviousState,
                stateEnteredAt = transaction.StateEnteredAt,
                corridorCode = transaction.CorridorCode,
                slaDeadlines = new
                {
                    ackDeadline = transaction.SlaAckDeadline,
                    debitDeadline = transaction.SlaDebitDeadline,
                    inboundDeadline = transaction.SlaInboundDeadline,
                    totalDeadline = transaction.SlaTotalDeadline
                },
                slaBreached = transaction.SlaBreached,
                slaBreachType = transaction.SlaBreachType,
                slaBreachedAt = transaction.SlaBreachedAt,
                pollCount = transaction.PollCount,
                lastPollAt = transaction.LastPollAt,
                nextPollAt = transaction.NextPollAt,
                transitionCount = transaction.TransitionCount,
                originatedByUs = transaction.OriginatedByUs,
                createdAt = transaction.CreatedAt,
                updatedAt = transaction.UpdatedAt,
                legs = transaction.Legs?.Select(l => new
                {
                    id = l.Id,
                    legType = l.LegType,
                    bankCode = l.BankCode,
                    bankName = l.BankName,
                    status = l.Status,
                    externalRef = l.ExternalRef,
                    nostroRef = l.NostroRef,
                    gpiStatus = l.GpiStatus,
                    gpiUetr = l.GpiUetr,
                    observedUetr = l.ObservedUetr,
                    uetrMismatch = l.UetrMismatch,
                    uetrTruncated = l.UetrTruncated,
                    debitConfirmed = l.DebitConfirmed,
                    debitConfirmedAt = l.DebitConfirmedAt,
                    creditConfirmed = l.CreditConfirmed,
                    creditConfirmedAt = l.CreditConfirmedAt,
                    inboundVisible = l.InboundVisible,
                    inboundVisibleAt = l.InboundVisibleAt,
                    holdReason = l.HoldReason
                }),
                incidents = transaction.Incidents?.Select(i => new
                {
                    id = i.Id,
                    incidentId = i.IncidentId,
                    severity = i.Severity,
                    category = i.Category,
                    status = i.Status,
                    title = i.Title,
                    createdAt = i.CreatedAt
                })
            };
        }

        private static EscalationContext BuildEscalationContext(
            ReconcileTransactionEntity transaction,
            IEnumerable<ReconcileLegEntity> legs,
            IEnumerable<ReconcileEvidenceEntity> evidence,
            ReconcileIncidentEntity incident)
        {
            var legList = legs.ToList();
            var evidenceList = evidence.ToList();

            var senderLeg = legList.FirstOrDefault(l => l.LegType == "SENDER");
            var correspondentLeg = legList.FirstOrDefault(l => l.LegType == "CORRESPONDENT");
            var beneficiaryLeg = legList.FirstOrDefault(l => l.LegType == "BENEFICIARY");

            return new EscalationContext
            {
                TransactionId = transaction.Id,
                CanonicalUetr = transaction.Uetr,
                ObservedUetrVariants = GetObservedUetrVariants(legList),
                Amount = transaction.Amount,
                Currency = transaction.Currency,
                ValueDate = transaction.ValueDate,
                SenderBankCode = transaction.SenderBankCode,
                SenderBankName = transaction.SenderBankName,
                CorrespondentBankCode = correspondentLeg?.BankCode,
                CorrespondentBankName = correspondentLeg?.BankName,
                BeneficiaryBankCode = transaction.BeneficiaryBankCode,
                BeneficiaryBankName = transaction.BeneficiaryBankName,
                BeneficiaryKey = transaction.BeneficiaryKey,
                Category = incident.Category,
                CurrentState = transaction.State,
                IncidentId = incident.IncidentId,
                IncidentCreatedAt = incident.CreatedAt,
                SlaDeadline = incident.SlaDeadline,
                SlaBreached = incident.SlaBreached,
                AckReceived = senderLeg?.Status == "ACK_RECEIVED" || evidenceList.Any(e => e.EvidenceType == KoreReconcile.Core.Domain.EvidenceTypes.ACK),
                AckTimestamp = evidenceList.FirstOrDefault(e => e.EvidenceType == KoreReconcile.Core.Domain.EvidenceTypes.ACK)?.ObservedAt,
                DebitConfirmed = senderLeg?.DebitConfirmed ?? false,
                DebitTimestamp = senderLeg?.DebitConfirmedAt,
                NostroReference = senderLeg?.NostroRef,
                Mt900Reference = senderLeg?.Mt900Ref,
                GpiStatus = correspondentLeg?.GpiStatus,
                GpiLastUpdate = correspondentLeg?.GpiLastUpdate,
                CorrespondentHold = correspondentLeg?.HoldReason != null,
                HoldReason = correspondentLeg?.HoldReason,
                InboundVisible = beneficiaryLeg?.InboundVisible ?? false,
                InboundTimestamp = beneficiaryLeg?.InboundVisibleAt,
                CreditPosted = beneficiaryLeg?.CreditConfirmed ?? false,
                CreditTimestamp = beneficiaryLeg?.CreditConfirmedAt,
                CreditReference = beneficiaryLeg?.ExternalRef,
                EvidenceItems = evidenceList.Select(e => new EvidenceItem
                {
                    EvidenceType = e.EvidenceType ?? string.Empty,
                    SourceType = e.SourceType ?? string.Empty,
                    SourceBank = e.SourceBank ?? string.Empty,
                    ObservedAt = e.ObservedAt,
                    Reference = e.ExternalRef,
                    ParsedUetr = e.ParsedUetr,
                    ParsedAmount = e.ParsedAmount,
                    ParsedCurrency = e.ParsedCurrency
                }).ToList()
            };
        }

        private static List<string> GetObservedUetrVariants(List<ReconcileLegEntity> legs)
        {
            var variants = new List<string>();
            foreach (var leg in legs)
            {
                if (!string.IsNullOrEmpty(leg.ObservedUetr) && leg.UetrMismatch)
                {
                    variants.Add(leg.ObservedUetr);
                }
                if (!string.IsNullOrEmpty(leg.GpiUetr))
                {
                    variants.Add(leg.GpiUetr);
                }
            }
            return variants.Distinct().ToList();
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
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Reconcile-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Reconcile", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Reconcile",
                timestamp = DateTime.UtcNow
            });
        }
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
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Reconcile",
                timestamp = DateTime.UtcNow
            });
        }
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
<<<<<<< HEAD
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
<<<<<<< HEAD
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
<<<<<<< HEAD
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "Reconcile", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    #region Request/Response Models

    public class CreateReconcileTransactionRequest
    {
        public string? Uetr { get; set; }
        public string? KoreId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }
        public string SenderBankCode { get; set; } = string.Empty;
        public string? SenderBankName { get; set; }
        public string? CorrespondentBankCode { get; set; }
        public string? CorrespondentBankName { get; set; }
        public string BeneficiaryBankCode { get; set; } = string.Empty;
        public string? BeneficiaryBankName { get; set; }
        public string BeneficiaryKey { get; set; } = string.Empty;
        public string? BeneficiaryAccountNumber { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? ExternalReference { get; set; }
        public string? PaymentReference { get; set; }
        public bool IsReplacement { get; set; }
        public string? ReplacementReason { get; set; }
        public string? PriorUetrReference { get; set; }
    }

    public class AcknowledgeIncidentRequest
    {
        public string? AcknowledgedBy { get; set; }
        public string? Notes { get; set; }
    }

    public class ResumeAutomationRequest
    {
        public string? ResumedBy { get; set; }
        public string? Reason { get; set; }
    }

    public class CloseIncidentRequest
    {
        public string? ClosedBy { get; set; }
        public string? ResolutionNotes { get; set; }
        public string? ResolutionAction { get; set; }
    }
#endregion
}
