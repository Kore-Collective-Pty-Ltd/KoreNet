using Grpc.Core;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text.Json;
using Google.Protobuf.WellKnownTypes;
using KoreReconcile.Core.Domain;
using KoreReconcile.Core.Models;
using KoreReconcile.Core.StateMachine;
using KoreReconcile.Core.Validation;
using KoreReconcile.Data.Entities;
using KoreReconcile.Data.Repositories;
using KoreReconcile.Services.Protos;
using CoreIncidentCategory = KoreReconcile.Core.Domain.IncidentCategory;
using EvidenceTypesDb = KoreReconcile.Data.Entities.EvidenceTypes;
using ProtoSlaDeadlines = KoreReconcile.Services.Protos.SlaDeadlines;

namespace KoreReconcile.Services.Grpc
{
    /// <summary>
    /// gRPC service implementation for reconciliation operations.
    /// Provides internal fabric communication endpoints for transaction management,
    /// incident handling, and escalation.
    /// </summary>
    public class ReconcileGrpcService : ReconcileService.ReconcileServiceBase
    {
        private readonly IReconcileTransactionRepository _transactionRepo;
        private readonly IReconcileLegRepository _legRepo;
        private readonly IReconcileEvidenceRepository _evidenceRepo;
        private readonly IReconcileIncidentRepository _incidentRepo;
        private readonly ICorridorConfigurationRepository _corridorConfigRepo;
        private readonly IDuplicateGuardRepository _duplicateGuardRepo;
        private readonly IReconcileStateMachine _stateMachine;
        private readonly IUetrValidator _uetrValidator;
        private readonly IDuplicateGuard _duplicateGuard;
        private readonly IEscalationInstructionGenerator _escalationGenerator;
        private readonly ILogger<ReconcileGrpcService> _logger;

        public ReconcileGrpcService(
            IReconcileTransactionRepository transactionRepo,
            IReconcileLegRepository legRepo,
            IReconcileEvidenceRepository evidenceRepo,
            IReconcileIncidentRepository incidentRepo,
            ICorridorConfigurationRepository corridorConfigRepo,
            IDuplicateGuardRepository duplicateGuardRepo,
            IReconcileStateMachine stateMachine,
            IUetrValidator uetrValidator,
            IDuplicateGuard duplicateGuard,
            IEscalationInstructionGenerator escalationGenerator,
            ILogger<ReconcileGrpcService> logger)
        {
            _transactionRepo = transactionRepo;
            _legRepo = legRepo;
            _evidenceRepo = evidenceRepo;
            _incidentRepo = incidentRepo;
            _corridorConfigRepo = corridorConfigRepo;
            _duplicateGuardRepo = duplicateGuardRepo;
            _stateMachine = stateMachine;
            _uetrValidator = uetrValidator;
            _duplicateGuard = duplicateGuard;
            _escalationGenerator = escalationGenerator;
            _logger = logger;
        }

        private static string GenerateSecureCorrelationId()
        {
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[16];
            rng.GetBytes(bytes);
            return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
        }

        private static string GenerateSecureKoreId(string prefix)
        {
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[8];
            rng.GetBytes(bytes);
            var hex = BitConverter.ToString(bytes).Replace("-", "").ToUpperInvariant();
            return $"KORE-{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{hex[..8]}";
        }

        public override async Task<GetTransactionResponse> GetTransaction(
            GetTransactionRequest request, ServerCallContext context)
        {
            try
            {
                var transaction = await _transactionRepo.GetFullAsync(request.TransactionId, context.CancellationToken);
                if (transaction == null)
                {
                    return new GetTransactionResponse
                    {
                        Success = false,
                        Error = "Transaction not found"
                    };
                }

                return new GetTransactionResponse
                {
                    Success = true,
                    Transaction = MapToProtoTransaction(transaction)
                };
            }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting transaction {TransactionId}", request.TransactionId);
                throw;
                throw new RpcException(new Status(StatusCode.Internal, $"gRPC call failed: {ex.Message}"));
            }
        }

        public override async Task<GetTransactionResponse> GetTransactionByUetr(
            GetTransactionByUetrRequest request, ServerCallContext context)
        {
            try
            {
                var normalizedUetr = _uetrValidator.Normalize(request.Uetr);
                var transaction = await _transactionRepo.GetByUetrAsync(normalizedUetr, context.CancellationToken);
                if (transaction == null)
                {
                    return new GetTransactionResponse
                    {
                        Success = false,
                        Error = "Transaction not found"
                    };
                }

                var fullTransaction = await _transactionRepo.GetFullAsync(transaction.Id, context.CancellationToken);
                return new GetTransactionResponse
                {
                    Success = true,
                    Transaction = MapToProtoTransaction(fullTransaction!)
                };
            }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting transaction by UETR {Uetr}", request.Uetr);
                throw;
                throw new RpcException(new Status(StatusCode.Internal, $"gRPC call failed: {ex.Message}"));
            }
        }

        public override async Task<ForcePollResponse> ForcePoll(
            ForcePollRequest request, ServerCallContext context)
        {
            try
            {
                var transaction = await _transactionRepo.GetByIdAsync(request.TransactionId, context.CancellationToken);
                if (transaction == null)
                {
                    return new ForcePollResponse
                    {
                        Success = false,
                        Error = "Transaction not found"
                    };
                }

                await _transactionRepo.UpdateNextPollTimeAsync(request.TransactionId, DateTime.UtcNow, context.CancellationToken);

                _logger.LogInformation("Force poll scheduled for transaction {TransactionId} via gRPC", request.TransactionId);

                return new ForcePollResponse
                {
                    Success = true,
                    TransactionId = request.TransactionId,
                    Uetr = transaction.Uetr,
                    NextPollAt = Timestamp.FromDateTime(DateTime.UtcNow.ToUniversalTime()),
                    Message = "Poll scheduled for immediate execution"
                };
            }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error forcing poll for transaction {TransactionId}", request.TransactionId);
                throw;
                throw new RpcException(new Status(StatusCode.Internal, $"gRPC call failed: {ex.Message}"));
            }
        }

        public override async Task<ListOpenIncidentsResponse> ListOpenIncidents(
            ListOpenIncidentsRequest request, ServerCallContext context)
        {
            try
            {
                IEnumerable<ReconcileIncidentEntity> incidents;

                if (!string.IsNullOrEmpty(request.StatusFilter))
                {
                    incidents = await _incidentRepo.GetByStatusAsync(request.StatusFilter, context.CancellationToken);
                }
                else if (!string.IsNullOrEmpty(request.SeverityFilter))
                {
                    incidents = await _incidentRepo.GetOpenBySeverityAsync(request.SeverityFilter, context.CancellationToken);
                }
                else if (!string.IsNullOrEmpty(request.CategoryFilter))
                {
                    incidents = await _incidentRepo.GetByCategoryAsync(request.CategoryFilter, context.CancellationToken);
                }
                else if (!string.IsNullOrEmpty(request.EscalationTargetFilter))
                {
                    incidents = await _incidentRepo.GetByEscalationTargetAsync(request.EscalationTargetFilter, context.CancellationToken);
                }
                else
                {
                    incidents = await _incidentRepo.GetOpenAsync(context.CancellationToken);
                }

                var limit = request.Limit > 0 ? request.Limit : 100;
                var incidentList = incidents.Take(limit).ToList();

                var response = new ListOpenIncidentsResponse
                {
                    Success = true,
                    Count = incidentList.Count
                };

                foreach (var incident in incidentList)
                {
                    response.Incidents.Add(MapToProtoIncident(incident));
                }

                return response;
            }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error listing open incidents");
                throw;
                throw new RpcException(new Status(StatusCode.Internal, $"gRPC call failed: {ex.Message}"));
            }
        }

        public override async Task<GetIncidentResponse> GetIncident(
            GetIncidentRequest request, ServerCallContext context)
        {
            try
            {
                var incident = await _incidentRepo.GetByIdAsync(request.IncidentId, context.CancellationToken);
                if (incident == null)
                {
                    return new GetIncidentResponse
                    {
                        Success = false,
                        Error = "Incident not found"
                    };
                }

                return new GetIncidentResponse
                {
                    Success = true,
                    Incident = MapToProtoIncident(incident)
                };
            }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting incident {IncidentId}", request.IncidentId);
                throw;
                throw new RpcException(new Status(StatusCode.Internal, $"gRPC call failed: {ex.Message}"));
            }
        }

        public override async Task<AcknowledgeIncidentResponse> AcknowledgeIncident(
            AcknowledgeIncidentRequest request, ServerCallContext context)
        {
            try
            {
                var incident = await _incidentRepo.GetByIdAsync(request.IncidentId, context.CancellationToken);
                if (incident == null)
                {
                    return new AcknowledgeIncidentResponse
                    {
                        Success = false,
                        Error = "Incident not found"
                    };
                }

                var acknowledgedBy = string.IsNullOrEmpty(request.AcknowledgedBy) ? "GRPC_OPERATOR" : request.AcknowledgedBy;
                await _incidentRepo.AcknowledgeAsync(request.IncidentId, acknowledgedBy, request.Notes, context.CancellationToken);

                _logger.LogInformation("Incident {IncidentId} acknowledged by {AcknowledgedBy} via gRPC", 
                    incident.IncidentId, acknowledgedBy);

                return new AcknowledgeIncidentResponse
                {
                    Success = true,
                    IncidentId = incident.IncidentId,
                    AcknowledgedBy = acknowledgedBy,
                    AcknowledgedAt = Timestamp.FromDateTime(DateTime.UtcNow.ToUniversalTime()),
                    Message = "Incident acknowledged successfully"
                };
            }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error acknowledging incident {IncidentId}", request.IncidentId);
                throw;
                throw new RpcException(new Status(StatusCode.Internal, $"gRPC call failed: {ex.Message}"));
            }
        }

        public override async Task<GetInstructionPayloadResponse> GetInstructionPayload(
            GetInstructionPayloadRequest request, ServerCallContext context)
        {
            try
            {
                var incident = await _incidentRepo.GetByIdAsync(request.IncidentId, context.CancellationToken);
                if (incident == null)
                {
                    return new GetInstructionPayloadResponse
                    {
                        Success = false,
                        Error = "Incident not found"
                    };
                }

                if (!string.IsNullOrEmpty(incident.InstructionPayloadJson))
                {
                    return new GetInstructionPayloadResponse
                    {
                        Success = true,
                        IncidentId = incident.IncidentId,
                        PayloadVersion = incident.InstructionPayloadVersion ?? "1.0",
                        GeneratedAt = incident.InstructionPayloadGeneratedAt.HasValue 
                            ? Timestamp.FromDateTime(incident.InstructionPayloadGeneratedAt.Value.ToUniversalTime())
                            : Timestamp.FromDateTime(DateTime.UtcNow.ToUniversalTime()),
                        InstructionPayloadJson = incident.InstructionPayloadJson
                    };
                }

                var transaction = await _transactionRepo.GetFullAsync(incident.TransactionId, context.CancellationToken);
                if (transaction == null)
                {
                    return new GetInstructionPayloadResponse
                    {
                        Success = false,
                        Error = "Transaction not found"
                    };
                }

                var legs = await _legRepo.GetByTransactionIdAsync(incident.TransactionId, context.CancellationToken);
                var evidence = await _evidenceRepo.GetByTransactionIdAsync(incident.TransactionId, context.CancellationToken);

                var escalationContext = BuildEscalationContext(transaction, legs, evidence, incident);
                var generatedPayload = _escalationGenerator.GeneratePayload(escalationContext);

                // W7 truth wiring: the payload asserts observed debit/credit
                // facts for external recipients — embed the canonical
                // settlement-evidence projection (existing JSON string field,
                // no proto change) so consumers see what the truth store
                // actually holds. Fail-closed: unresolved store → UNVERIFIED.
                var truthReport = await PaymentTruthReporting.ForPaymentsAsync(
                    new[]
                    {
                        KoreReconcileTruthGuards.PaymentIdentityFor(transaction),
                        transaction.Uetr,
                        transaction.KoreId
                    },
                    context.CancellationToken);
                generatedPayload.SettlementTruth = SettlementTruthPayloadMapper.ToSection(truthReport);

                var payloadJson = JsonSerializer.Serialize(generatedPayload, new JsonSerializerOptions { WriteIndented = true });
                await _incidentRepo.UpdateInstructionPayloadAsync(request.IncidentId, payloadJson, generatedPayload.PayloadVersion, context.CancellationToken);

                return new GetInstructionPayloadResponse
                {
                    Success = true,
                    IncidentId = incident.IncidentId,
                    PayloadVersion = generatedPayload.PayloadVersion,
                    GeneratedAt = Timestamp.FromDateTime(DateTime.UtcNow.ToUniversalTime()),
                    InstructionPayloadJson = payloadJson
                };
            }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting instruction payload for incident {IncidentId}", request.IncidentId);
                throw;
                throw new RpcException(new Status(StatusCode.Internal, $"gRPC call failed: {ex.Message}"));
            }
        }

        public override async Task<CreateTransactionResponse> CreateTransaction(
            CreateTransactionRequest request, ServerCallContext context)
        {
            var correlationId = GenerateSecureCorrelationId();

            try
            {
                var uetr = request.Uetr;
                if (string.IsNullOrEmpty(uetr))
                {
                    uetr = _uetrValidator.GenerateUetr();
                }

                var validationResult = _uetrValidator.Validate(uetr);
                if (!validationResult.IsValid)
                {
                    return new CreateTransactionResponse
                    {
                        Success = false,
                        Error = $"Invalid UETR format: {string.Join(", ", validationResult.Errors)}"
                    };
                }

                var normalizedUetr = _uetrValidator.Normalize(uetr);

                var duplicateCheckRequest = new DuplicateCheckRequest
                {
                    Uetr = normalizedUetr,
                    Amount = (decimal)request.Amount,
                    Currency = request.Currency,
                    ValueDate = request.ValueDate?.ToDateTime() ?? DateTime.UtcNow,
                    BeneficiaryKey = request.BeneficiaryKey,
                    IsReplacement = request.IsReplacement,
                    ReplacementReason = request.ReplacementReason,
                    PriorUetrReference = request.PriorUetrReference
                };
                var idempotencyKey = _duplicateGuard.GenerateIdempotencyKey(duplicateCheckRequest);

                var existingGuard = await _duplicateGuardRepo.GetByIdempotencyKeyAsync(idempotencyKey, context.CancellationToken);
                if (existingGuard != null && existingGuard.Status == DuplicateGuardStatuses.ACTIVE && !request.IsReplacement)
                {
                    return new CreateTransactionResponse
                    {
                        Success = false,
                        Error = $"Duplicate transaction detected. Existing transaction ID: {existingGuard.TransactionId}"
                    };
                }

                var corridorConfig = await _corridorConfigRepo.GetBestMatchAsync(
                    request.SenderBankCode, request.BeneficiaryBankCode, request.Currency, context.CancellationToken);
                corridorConfig ??= await _corridorConfigRepo.GetDefaultAsync(context.CancellationToken);

                var valueDate = request.ValueDate?.ToDateTime() ?? DateTime.UtcNow;

                var transaction = new ReconcileTransactionEntity
                {
                    Uetr = normalizedUetr,
                    IdempotencyKey = idempotencyKey,
                    KoreId = request.KoreId ?? GenerateSecureKoreId("RECON"),
                    CorrelationId = Guid.Parse(correlationId.PadRight(32, '0').Insert(8, "-").Insert(13, "-").Insert(18, "-").Insert(23, "-")),
                    Amount = (decimal)request.Amount,
                    Currency = request.Currency,
                    ValueDate = valueDate,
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
                    CreatedBy = "GRPC_CLIENT"
                };

                transaction = await _transactionRepo.CreateAsync(transaction, context.CancellationToken);

                var senderLeg = new ReconcileLegEntity
                {
                    TransactionId = transaction.Id,
                    LegType = "SENDER",
                    BankCode = request.SenderBankCode,
                    BankName = request.SenderBankName,
                    Status = "PENDING",
                    Amount = (decimal)request.Amount,
                    Currency = request.Currency
                };
                await _legRepo.CreateAsync(senderLeg, context.CancellationToken);

                if (!string.IsNullOrEmpty(request.CorrespondentBankCode))
                {
                    var correspondentLeg = new ReconcileLegEntity
                    {
                        TransactionId = transaction.Id,
                        LegType = "CORRESPONDENT",
                        BankCode = request.CorrespondentBankCode,
                        BankName = request.CorrespondentBankName,
                        Status = "PENDING",
                        Amount = (decimal)request.Amount,
                        Currency = request.Currency
                    };
                    await _legRepo.CreateAsync(correspondentLeg, context.CancellationToken);
                }

                var beneficiaryLeg = new ReconcileLegEntity
                {
                    TransactionId = transaction.Id,
                    LegType = "BENEFICIARY",
                    BankCode = request.BeneficiaryBankCode,
                    BankName = request.BeneficiaryBankName,
                    Status = "PENDING",
                    Amount = (decimal)request.Amount,
                    Currency = request.Currency
                };
                await _legRepo.CreateAsync(beneficiaryLeg, context.CancellationToken);

                var duplicateGuard = new DuplicateGuardEntity
                {
                    IdempotencyKey = idempotencyKey,
                    Uetr = normalizedUetr,
                    Amount = (decimal)request.Amount,
                    Currency = request.Currency,
                    ValueDate = valueDate,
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
                await _duplicateGuardRepo.CreateAsync(duplicateGuard, context.CancellationToken);

                _logger.LogInformation("Created reconcile transaction {TransactionId} with UETR {Uetr} via gRPC", 
                    transaction.Id, normalizedUetr);

                return new CreateTransactionResponse
                {
                    Success = true,
                    TransactionId = transaction.Id,
                    Uetr = normalizedUetr,
                    KoreId = transaction.KoreId,
                    CorrelationId = correlationId.ToString(),
                    State = transaction.State,
                    IdempotencyKey = idempotencyKey,
                    SlaDeadlines = new ProtoSlaDeadlines
                    {
                        AckDeadline = transaction.SlaAckDeadline.HasValue ? Timestamp.FromDateTime(transaction.SlaAckDeadline.Value.ToUniversalTime()) : null,
                        DebitDeadline = transaction.SlaDebitDeadline.HasValue ? Timestamp.FromDateTime(transaction.SlaDebitDeadline.Value.ToUniversalTime()) : null,
                        InboundDeadline = transaction.SlaInboundDeadline.HasValue ? Timestamp.FromDateTime(transaction.SlaInboundDeadline.Value.ToUniversalTime()) : null,
                        TotalDeadline = transaction.SlaTotalDeadline.HasValue ? Timestamp.FromDateTime(transaction.SlaTotalDeadline.Value.ToUniversalTime()) : null
                    },
                    NextPollAt = transaction.NextPollAt.HasValue ? Timestamp.FromDateTime(transaction.NextPollAt.Value.ToUniversalTime()) : null,
                    CreatedAt = Timestamp.FromDateTime(transaction.CreatedAt.ToUniversalTime()),
                    Message = "Transaction created successfully"
                };
            }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating reconcile transaction via gRPC");
                throw;
                throw new RpcException(new Status(StatusCode.Internal, $"gRPC call failed: {ex.Message}"));
            }
        }

        public override async Task<GetStatsResponse> GetStats(
            GetStatsRequest request, ServerCallContext context)
        {
            try
            {
                var newCount = await _transactionRepo.CountByStateAsync(ReconcileStates.NEW, context.CancellationToken);
                var ackReceivedCount = await _transactionRepo.CountByStateAsync(ReconcileStates.ACK_RECEIVED, context.CancellationToken);
                var debitConfirmedCount = await _transactionRepo.CountByStateAsync(ReconcileStates.DEBIT_CONFIRMED, context.CancellationToken);
                var settledCount = await _transactionRepo.CountByStateAsync(ReconcileStates.SETTLED_FINAL, context.CancellationToken);
                var holdStates = new[]
                {
                    ReconcileStates.HOLD_SENDER_NOSTRO_NOT_DEBITED,
                    ReconcileStates.HOLD_CORRESPONDENT_RECON,
                    ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED,
                    ReconcileStates.HOLD_POSSIBLE_DUPLICATE
                };
                var holdCount = await _transactionRepo.CountByStatesAsync(holdStates, context.CancellationToken);
                var slaBreachedCount = await _transactionRepo.CountSlaBreachedAsync(context.CancellationToken);
                var openIncidentsCount = await _incidentRepo.CountOpenAsync(context.CancellationToken);
                var highSeverityCount = await _incidentRepo.CountBySeverityAsync(IncidentSeverities.HIGH, context.CancellationToken);
                var criticalSeverityCount = await _incidentRepo.CountBySeverityAsync(IncidentSeverities.CRITICAL, context.CancellationToken);

                return new GetStatsResponse
                {
                    Success = true,
                    Timestamp = Timestamp.FromDateTime(DateTime.UtcNow.ToUniversalTime()),
                    Transactions = new TransactionStats
                    {
                        NewCount = newCount,
                        AckReceivedCount = ackReceivedCount,
                        DebitConfirmedCount = debitConfirmedCount,
                        SettledCount = settledCount,
                        HoldCount = holdCount,
                        SlaBreachedCount = slaBreachedCount
                    },
                    Incidents = new IncidentStats
                    {
                        OpenCount = openIncidentsCount,
                        HighSeverityCount = highSeverityCount,
                        CriticalSeverityCount = criticalSeverityCount
                    }
                };
            }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting reconciliation stats via gRPC");
                throw;
                throw new RpcException(new Status(StatusCode.Internal, $"gRPC call failed: {ex.Message}"));
            }
        }

        public override async Task<TriggerStateTransitionResponse> TriggerStateTransition(
            TriggerStateTransitionRequest request, ServerCallContext context)
        {
            try
            {
                var transaction = await _transactionRepo.GetByIdAsync(request.TransactionId, context.CancellationToken);
                if (transaction == null)
                {
                    return new TriggerStateTransitionResponse
                    {
                        Success = false,
                        Error = "Transaction not found"
                    };
                }

                var transitionRequest = new StateTransitionRequest
                {
                    TransactionId = request.TransactionId,
                    CurrentState = transaction.State,
                    EventType = request.EventType,
                    CorrelationId = GenerateSecureCorrelationId(),
                    OperatorId = string.IsNullOrEmpty(request.OperatorId) ? "GRPC_OPERATOR" : request.OperatorId,
                    Timestamp = DateTime.UtcNow,
                    Notes = request.Notes
                };

                var transitionResult = _stateMachine.ProcessEvent(transitionRequest);

                if (transitionResult.Success)
                {
                    await _transactionRepo.UpdateStateAsync(
                        request.TransactionId, transitionResult.NewState, transaction.State, context.CancellationToken);

                    _logger.LogInformation("Transaction {TransactionId} transitioned from {OldState} to {NewState} via {Event} (gRPC)",
                        request.TransactionId, transaction.State, transitionResult.NewState, request.EventType);

                    return new TriggerStateTransitionResponse
                    {
                        Success = true,
                        TransactionId = request.TransactionId,
                        PreviousState = transaction.State,
                        NewState = transitionResult.NewState,
                        EventType = request.EventType,
                        EscalationRequired = transitionResult.EscalationRequired,
                        EscalationTarget = transitionResult.EscalationTarget?.ToString() ?? "",
                        TransitionedAt = Timestamp.FromDateTime(DateTime.UtcNow.ToUniversalTime()),
                        Message = "State transition completed successfully"
                    };
                }
                else
                {
                    return new TriggerStateTransitionResponse
                    {
                        Success = false,
                        Error = string.Join(", ", transitionResult.Errors),
                        TransactionId = request.TransactionId,
                        PreviousState = transaction.State,
                        NewState = transaction.State,
                        EventType = request.EventType
                    };
                }
            }
            catch (RpcException) { throw; }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error triggering state transition for transaction {TransactionId}", request.TransactionId);
                throw;
                throw new RpcException(new Status(StatusCode.Internal, $"gRPC call failed: {ex.Message}"));
            }
        }

        private static ReconcileTransaction MapToProtoTransaction(ReconcileTransactionEntity entity)
        {
            var proto = new ReconcileTransaction
            {
                Id = entity.Id,
                Uetr = entity.Uetr,
                KoreId = entity.KoreId ?? "",
                CorrelationId = entity.CorrelationId.ToString(),
                Amount = (double)entity.Amount,
                Currency = entity.Currency,
                ValueDate = Timestamp.FromDateTime(entity.ValueDate.ToUniversalTime()),
                SenderBankCode = entity.SenderBankCode,
                SenderBankName = entity.SenderBankName ?? "",
                CorrespondentBankCode = entity.CorrespondentBankCode ?? "",
                CorrespondentBankName = entity.CorrespondentBankName ?? "",
                BeneficiaryBankCode = entity.BeneficiaryBankCode,
                BeneficiaryBankName = entity.BeneficiaryBankName ?? "",
                BeneficiaryKey = entity.BeneficiaryKey,
                BeneficiaryAccountNumber = entity.BeneficiaryAccountNumber ?? "",
                BeneficiaryName = entity.BeneficiaryName ?? "",
                State = entity.State,
                PreviousState = entity.PreviousState ?? "",
                StateEnteredAt = Timestamp.FromDateTime(entity.StateEnteredAt.ToUniversalTime()),
                CorridorCode = entity.CorridorCode ?? "",
                SlaAckDeadline = entity.SlaAckDeadline.HasValue ? Timestamp.FromDateTime(entity.SlaAckDeadline.Value.ToUniversalTime()) : null,
                SlaDebitDeadline = entity.SlaDebitDeadline.HasValue ? Timestamp.FromDateTime(entity.SlaDebitDeadline.Value.ToUniversalTime()) : null,
                SlaInboundDeadline = entity.SlaInboundDeadline.HasValue ? Timestamp.FromDateTime(entity.SlaInboundDeadline.Value.ToUniversalTime()) : null,
                SlaTotalDeadline = entity.SlaTotalDeadline.HasValue ? Timestamp.FromDateTime(entity.SlaTotalDeadline.Value.ToUniversalTime()) : null,
                SlaBreached = entity.SlaBreached,
                SlaBreachType = entity.SlaBreachType ?? "",
                PollCount = entity.PollCount,
                TransitionCount = entity.TransitionCount,
                OriginatedByUs = entity.OriginatedByUs,
                CreatedAt = Timestamp.FromDateTime(entity.CreatedAt.ToUniversalTime())
            };

            if (entity.SlaBreachedAt.HasValue)
            {
                proto.SlaBreachedAt = Timestamp.FromDateTime(entity.SlaBreachedAt.Value.ToUniversalTime());
            }

            if (entity.LastPollAt.HasValue)
            {
                proto.LastPollAt = Timestamp.FromDateTime(entity.LastPollAt.Value.ToUniversalTime());
            }

            if (entity.NextPollAt.HasValue)
            {
                proto.NextPollAt = Timestamp.FromDateTime(entity.NextPollAt.Value.ToUniversalTime());
            }

            if (entity.UpdatedAt.HasValue)
            {
                proto.UpdatedAt = Timestamp.FromDateTime(entity.UpdatedAt.Value.ToUniversalTime());
            }

            if (entity.Legs != null)
            {
                foreach (var leg in entity.Legs)
                {
                    proto.Legs.Add(MapToProtoLeg(leg));
                }
            }

            if (entity.Incidents != null)
            {
                foreach (var incident in entity.Incidents)
                {
                    proto.Incidents.Add(new ReconcileIncidentSummary
                    {
                        Id = incident.Id,
                        IncidentId = incident.IncidentId,
                        Severity = incident.Severity,
                        Category = incident.Category,
                        Status = incident.Status,
                        Title = incident.Title ?? "",
                        CreatedAt = Timestamp.FromDateTime(incident.CreatedAt.ToUniversalTime())
                    });
                }
            }

            return proto;
        }

        private static ReconcileLeg MapToProtoLeg(ReconcileLegEntity entity)
        {
            var proto = new ReconcileLeg
            {
                Id = entity.Id,
                LegType = entity.LegType,
                BankCode = entity.BankCode,
                BankName = entity.BankName ?? "",
                Status = entity.Status,
                ExternalRef = entity.ExternalRef ?? "",
                NostroRef = entity.NostroRef ?? "",
                GpiStatus = entity.GpiStatus ?? "",
                GpiUetr = entity.GpiUetr ?? "",
                ObservedUetr = entity.ObservedUetr ?? "",
                UetrMismatch = entity.UetrMismatch,
                UetrTruncated = entity.UetrTruncated,
                DebitConfirmed = entity.DebitConfirmed,
                CreditConfirmed = entity.CreditConfirmed,
                InboundVisible = entity.InboundVisible,
                HoldReason = entity.HoldReason ?? ""
            };

            if (entity.DebitConfirmedAt.HasValue)
            {
                proto.DebitConfirmedAt = Timestamp.FromDateTime(entity.DebitConfirmedAt.Value.ToUniversalTime());
            }

            if (entity.CreditConfirmedAt.HasValue)
            {
                proto.CreditConfirmedAt = Timestamp.FromDateTime(entity.CreditConfirmedAt.Value.ToUniversalTime());
            }

            if (entity.InboundVisibleAt.HasValue)
            {
                proto.InboundVisibleAt = Timestamp.FromDateTime(entity.InboundVisibleAt.Value.ToUniversalTime());
            }

            return proto;
        }

        private static ReconcileIncident MapToProtoIncident(ReconcileIncidentEntity entity)
        {
            var proto = new ReconcileIncident
            {
                Id = entity.Id,
                IncidentId = entity.IncidentId,
                TransactionId = entity.TransactionId,
                Severity = entity.Severity,
                Category = entity.Category,
                Status = entity.Status,
                EscalationTarget = entity.EscalationTarget ?? "",
                Title = entity.Title ?? "",
                Description = entity.Description ?? "",
                SlaBreached = entity.SlaBreached,
                EscalationSent = entity.EscalationSent,
                Acknowledged = entity.Acknowledged,
                AcknowledgedBy = entity.AcknowledgedBy ?? "",
                AutomationPaused = entity.AutomationPaused,
                CreatedAt = Timestamp.FromDateTime(entity.CreatedAt.ToUniversalTime())
            };

            if (entity.SlaDeadline.HasValue)
            {
                proto.SlaDeadline = Timestamp.FromDateTime(entity.SlaDeadline.Value.ToUniversalTime());
            }

            if (entity.EscalationSentAt.HasValue)
            {
                proto.EscalationSentAt = Timestamp.FromDateTime(entity.EscalationSentAt.Value.ToUniversalTime());
            }

            if (entity.AcknowledgedAt.HasValue)
            {
                proto.AcknowledgedAt = Timestamp.FromDateTime(entity.AcknowledgedAt.Value.ToUniversalTime());
            }

            return proto;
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

            var category = incident.Category switch
            {
                IncidentCategoriesDb.NOSTRO_NOT_RELEASED => CoreIncidentCategory.NostroNotReleased,
                IncidentCategoriesDb.UETR_MISMATCH => CoreIncidentCategory.UetrMismatch,
                IncidentCategoriesDb.UETR_TRUNCATED => CoreIncidentCategory.UetrTruncated,
                IncidentCategoriesDb.POSSIBLE_DUPLICATE => CoreIncidentCategory.PossibleDuplicate,
                IncidentCategoriesDb.CORRESPONDENT_HOLD => CoreIncidentCategory.CorrespondentHold,
                IncidentCategoriesDb.BENEFICIARY_NOT_CREDITED => CoreIncidentCategory.BeneficiaryNotCredited,
                IncidentCategoriesDb.SLA_BREACH => CoreIncidentCategory.SlaBreached,
                _ => CoreIncidentCategory.ManualInterventionRequired
            };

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
                Category = category.ToString(),
                CurrentState = transaction.State,
                IncidentId = incident.IncidentId,
                IncidentCreatedAt = incident.CreatedAt,
                SlaDeadline = incident.SlaDeadline,
                SlaBreached = incident.SlaBreached,
                AckReceived = senderLeg?.Status == "ACK_RECEIVED" || evidenceList.Any(e => e.EvidenceType == EvidenceTypesDb.ACK),
                AckTimestamp = evidenceList.FirstOrDefault(e => e.EvidenceType == EvidenceTypesDb.ACK)?.ObservedAt,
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
                    EvidenceType = e.EvidenceType,
                    SourceType = e.SourceType,
                    SourceBank = e.SourceBank,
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
    }
}
