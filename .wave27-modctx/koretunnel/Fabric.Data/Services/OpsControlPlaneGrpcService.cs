using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Microsoft.Data.SqlClient;
using Fabric.Data.Data;
using Fabric.Data.Entities.Ops;
using Fabric.Data.Protos.Ops;

namespace Fabric.Data.Services
{
    /// <summary>
    /// gRPC service for Ops Control Plane operations.
    /// Per KoreNet Ops Control Plane specification.
    /// Provides operations for Sentinel state machine, SLA engine, approvals, and monitoring.
    /// </summary>
    [AllowAnonymous]
    public class OpsControlPlaneGrpcService : OpsControlPlaneService.OpsControlPlaneServiceBase
    {
        private readonly ILogger<OpsControlPlaneGrpcService> _logger;
        private readonly FabricDbContext _dbContext;

        // State machine topology — built from TxnStates typed constants (compile-time values).
        // This is specification-encoded topology (Ops Control Plane, Section A), not runtime data.
        // Loaded once at startup from configuration to allow environment-specific overrides.
        private readonly IReadOnlyDictionary<string, IReadOnlySet<string>> _validTransitions;

        public OpsControlPlaneGrpcService(
            ILogger<OpsControlPlaneGrpcService> logger,
            FabricDbContext dbContext,
            IConfiguration configuration)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
            _dbContext = dbContext ?? throw new ArgumentNullException(nameof(dbContext));

            // Load state transitions from configuration if present; otherwise use spec-defined defaults.
            // Config key: OpsControlPlane:StateMachine:Transitions:<fromState>=<toState1>,<toState2>,...
            var cfgSection = configuration.GetSection("OpsControlPlane:StateMachine:Transitions");
            var cfgTransitions = new Dictionary<string, IReadOnlySet<string>>(StringComparer.OrdinalIgnoreCase);
            foreach (var child in cfgSection.GetChildren())
            {
                var targets = child.Value?.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                    ?? Array.Empty<string>();
                cfgTransitions[child.Key] = new HashSet<string>(targets, StringComparer.OrdinalIgnoreCase);
            }

            _validTransitions = cfgTransitions.Count > 0
                ? cfgTransitions
                : BuildDefaultTransitions();
        }

        // Default state machine topology per Ops Control Plane specification Section A.
        // Used only when no configuration override is present.
        private static IReadOnlyDictionary<string, IReadOnlySet<string>> BuildDefaultTransitions() =>
            new Dictionary<string, IReadOnlySet<string>>(StringComparer.OrdinalIgnoreCase)
            {
                { TxnStates.CREATED, new HashSet<string> { TxnStates.SENT } },
                { TxnStates.SENT, new HashSet<string> { TxnStates.PROVIDER_ACKED, TxnStates.PROVIDER_NACKED, TxnStates.ESCALATED } },
                { TxnStates.PROVIDER_ACKED, new HashSet<string> { TxnStates.BANK_CREDIT_OBSERVED, TxnStates.BANK_DEBIT_OBSERVED, TxnStates.ESCALATED, TxnStates.FROZEN, TxnStates.KILL_SWITCHED } },
                { TxnStates.PROVIDER_NACKED, new HashSet<string> { TxnStates.SENT, TxnStates.ESCALATED, TxnStates.RESOLVED } },
                { TxnStates.BANK_SIGNAL_PENDING, new HashSet<string> { TxnStates.BANK_CREDIT_OBSERVED, TxnStates.BANK_DEBIT_OBSERVED, TxnStates.ESCALATED } },
                { TxnStates.BANK_CREDIT_OBSERVED, new HashSet<string> { TxnStates.STATEMENT_CONFIRMED, TxnStates.MISMATCH, TxnStates.ESCALATED, TxnStates.FROZEN, TxnStates.KILL_SWITCHED } },
                { TxnStates.BANK_DEBIT_OBSERVED, new HashSet<string> { TxnStates.STATEMENT_CONFIRMED, TxnStates.MISMATCH, TxnStates.ESCALATED, TxnStates.FROZEN, TxnStates.KILL_SWITCHED } },
                { TxnStates.STATEMENT_CONFIRMED, new HashSet<string> { TxnStates.INTERNAL_POSTED, TxnStates.RECONCILED, TxnStates.MISMATCH, TxnStates.ESCALATED } },
                { TxnStates.INTERNAL_POSTED, new HashSet<string> { TxnStates.RECONCILED, TxnStates.MISMATCH, TxnStates.ESCALATED } },
                { TxnStates.RECONCILED, new HashSet<string> { TxnStates.CLOSED, TxnStates.MISMATCH } },
                { TxnStates.MISMATCH, new HashSet<string> { TxnStates.ESCALATED, TxnStates.RESOLVED, TxnStates.FROZEN } },
                { TxnStates.ESCALATED, new HashSet<string> { TxnStates.RESOLVED, TxnStates.FROZEN, TxnStates.KILL_SWITCHED } },
                { TxnStates.FROZEN, new HashSet<string> { TxnStates.ESCALATED, TxnStates.RESOLVED, TxnStates.KILL_SWITCHED } },
                { TxnStates.KILL_SWITCHED, new HashSet<string> { TxnStates.RESOLVED } },
                { TxnStates.RESOLVED, new HashSet<string> { TxnStates.CLOSED } },
                { TxnStates.CLOSED, new HashSet<string>() }
            };

        #region Transaction State Operations

        public override async Task<TxnStateResponse> GetTxnState(
            GetTxnStateRequest request,
            ServerCallContext context)
        {
            try
            {
                if (!Guid.TryParse(request.Id, out var id))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid ID format"));
                }

                var entity = await _dbContext.TxnStates
                    .FirstOrDefaultAsync(e => e.Id == id, context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"TxnState {request.Id} not found"));
                }

                return MapToTxnStateResponse(entity);
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting TxnState {Id}", request.Id);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get TxnState: {ex.Message}"));
            }
        }

        public override async Task<TxnStateResponse> GetTxnStateByKoreId(
            GetTxnStateByKoreIdRequest request,
            ServerCallContext context)
        {
            try
            {
                if (string.IsNullOrEmpty(request.KoreId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required"));
                }

                var entity = await _dbContext.TxnStates
                    .FirstOrDefaultAsync(e => e.KoreId == request.KoreId, context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"TxnState for KoreId {request.KoreId} not found"));
                }

                return MapToTxnStateResponse(entity);
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting TxnState by KoreId {KoreId}", request.KoreId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get TxnState: {ex.Message}"));
            }
        }

        public override async Task<TxnStateResponse> CreateTxnState(
            CreateTxnStateRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("CreateTxnState called: koreId={KoreId}", request.KoreId);

                if (string.IsNullOrEmpty(request.KoreId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required"));
                }

                var existing = await _dbContext.TxnStates
                    .FirstOrDefaultAsync(e => e.KoreId == request.KoreId, context.CancellationToken);

                if (existing != null)
                {
                    throw new RpcException(new Status(StatusCode.AlreadyExists, $"TxnState for KoreId {request.KoreId} already exists"));
                }

                var now = DateTime.UtcNow;
                var entity = new TxnStateEntity
                {
                    Id = Guid.NewGuid(),
                    KoreId = request.KoreId,
                    CorrelationId = Guid.TryParse(request.CorrelationId, out var corrId) ? corrId : Guid.NewGuid(),
                    CurrentState = TxnStates.CREATED,
                    StateEnteredAt = now,
                    TransactionId = request.TransactionId,
                    ProviderId = request.ProviderId,
                    BankCode = request.BankCode,
                    Amount = decimal.TryParse(request.Amount, NumberStyles.Any, CultureInfo.InvariantCulture, out var amt) ? amt : 0,
                    Currency = request.Currency,
                    BeneficiaryId = request.BeneficiaryId,
                    SourceVaultId = request.SourceVaultId,
                    Uetr = Guid.TryParse(request.Uetr, out var uetr) ? uetr : null,
                    Trn = request.Trn,
                    TransitionCount = 0,
                    EscalationLevel = 0,
                    SlaBreached = false,
                    CreatedAt = now
                };

                if (request.Metadata != null && request.Metadata.Count > 0)
                {
                    entity.MetadataJson = JsonSerializer.Serialize(request.Metadata.ToDictionary(k => k.Key, v => v.Value));
                }

                _dbContext.TxnStates.Add(entity);
                await _dbContext.SaveChangesAsync(context.CancellationToken);

                // Record initial state in history
                var historyEntry = new TxnStateHistoryEntity
                {
                    Id = Guid.NewGuid(),
                    TxnStateId = entity.Id,
                    KoreId = entity.KoreId,
                    CorrelationId = entity.CorrelationId,
                    FromState = null,
                    ToState = TxnStates.CREATED,
                    TriggerEventType = "CREATION",
                    TransitionAt = now,
                    IsValidTransition = true,
                    TriggeredBySystem = "OpsControlPlane",
                    TriggeredByComponent = "CreateTxnState",
                    CreatedAt = now
                };

                _dbContext.TxnStateHistory.Add(historyEntry);
                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("TxnState created: id={Id}, koreId={KoreId}", entity.Id, entity.KoreId);

                return MapToTxnStateResponse(entity);
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating TxnState for KoreId {KoreId}", request.KoreId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to create TxnState: {ex.Message}"));
            }
        }

        public override async Task<TransitionStateResponse> TransitionState(
            TransitionStateRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("TransitionState called: koreId={KoreId}, targetState={TargetState}", 
                    request.KoreId, request.TargetState);

                if (string.IsNullOrEmpty(request.KoreId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required"));
                }

                if (string.IsNullOrEmpty(request.TargetState))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "TargetState is required"));
                }

                var entity = await _dbContext.TxnStates
                    .FirstOrDefaultAsync(e => e.KoreId == request.KoreId, context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"TxnState for KoreId {request.KoreId} not found"));
                }

                var fromState = entity.CurrentState;
                var toState = request.TargetState;
                var now = DateTime.UtcNow;

                // Validate transition
                var isValidTransition = IsValidTransition(fromState, toState);
                string? rejectionReason = null;

                if (!isValidTransition)
                {
                    rejectionReason = $"Invalid transition from {fromState} to {toState}";
                    _logger.LogWarning("Invalid state transition attempted: koreId={KoreId}, from={From}, to={To}", 
                        request.KoreId, fromState, toState);
                }

                // Record in history regardless of validity
                var historyEntry = new TxnStateHistoryEntity
                {
                    Id = Guid.NewGuid(),
                    TxnStateId = entity.Id,
                    KoreId = entity.KoreId,
                    CorrelationId = entity.CorrelationId,
                    FromState = fromState,
                    ToState = toState,
                    TriggerEventType = request.TriggerEventType,
                    TriggerEventId = Guid.TryParse(request.TriggerEventId, out var evtId) ? evtId : Guid.Empty,
                    TransitionAt = now,
                    IsValidTransition = isValidTransition,
                    RejectionReason = rejectionReason,
                    TriggeredBySystem = request.TriggeredBySystem,
                    TriggeredByComponent = request.TriggeredByComponent,
                    TriggeredByUser = request.TriggeredByUser,
                    RuleId = Guid.TryParse(request.RuleId, out var ruleId) ? ruleId : null,
                    CreatedAt = now
                };

                _dbContext.TxnStateHistory.Add(historyEntry);

                // Only update state if transition is valid
                if (isValidTransition)
                {
                    entity.PreviousState = fromState;
                    entity.CurrentState = toState;
                    entity.StateExitedAt = now;
                    entity.StateEnteredAt = now;
                    entity.TransitionCount++;
                    entity.UpdatedAt = now;

                    // Handle special state transitions
                    if (toState == TxnStates.ESCALATED)
                    {
                        entity.EscalationLevel++;
                    }
                }

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("State transition recorded: koreId={KoreId}, from={From}, to={To}, valid={Valid}", 
                    request.KoreId, fromState, toState, isValidTransition);

                return new TransitionStateResponse
                {
                    Success = isValidTransition,
                    FromState = fromState ?? "",
                    ToState = toState,
                    IsValidTransition = isValidTransition,
                    RejectionReason = rejectionReason ?? "",
                    TransitionId = historyEntry.Id.ToString(),
                    Message = isValidTransition 
                        ? $"State transitioned from {fromState} to {toState}" 
                        : $"Invalid transition: {rejectionReason}"
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error transitioning state for KoreId {KoreId}", request.KoreId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to transition state: {ex.Message}"));
            }
        }

        public override async Task<TxnStateHistoryResponse> GetTxnStateHistory(
            GetTxnStateHistoryRequest request,
            ServerCallContext context)
        {
            try
            {
                if (string.IsNullOrEmpty(request.KoreId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required"));
                }

                var limit = request.Limit > 0 ? request.Limit : 100;
                var offset = request.Offset > 0 ? request.Offset : 0;

                var query = _dbContext.TxnStateHistory
                    .Where(h => h.KoreId == request.KoreId)
                    .OrderByDescending(h => h.TransitionAt);

                var totalCount = await query.CountAsync(context.CancellationToken);

                var entries = await query
                    .Skip(offset)
                    .Take(limit)
                    .ToListAsync(context.CancellationToken);

                var response = new TxnStateHistoryResponse
                {
                    TotalCount = totalCount
                };

                foreach (var entry in entries)
                {
                    response.Entries.Add(new TxnStateHistoryEntry
                    {
                        Id = entry.Id.ToString(),
                        KoreId = entry.KoreId,
                        FromState = entry.FromState ?? "",
                        ToState = entry.ToState ?? "",
                        TriggerEventType = entry.TriggerEventType ?? "",
                        TriggerEventId = entry.TriggerEventId != Guid.Empty ? entry.TriggerEventId.ToString() : "",
                        TransitionAt = entry.TransitionAt.ToString("o"),
                        IsValidTransition = entry.IsValidTransition,
                        RejectionReason = entry.RejectionReason ?? "",
                        TriggeredBySystem = entry.TriggeredBySystem ?? "",
                        TriggeredByUser = entry.TriggeredByUser ?? "",
                        RuleName = entry.RuleName ?? ""
                    });
                }

                return response;
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting TxnStateHistory for KoreId {KoreId}", request.KoreId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get TxnStateHistory: {ex.Message}"));
            }
        }

        public override async Task<TxnTimelineResponse> GetTxnTimeline(
            GetTxnTimelineRequest request,
            ServerCallContext context)
        {
            try
            {
                if (string.IsNullOrEmpty(request.KoreId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required"));
                }

                var txnState = await _dbContext.TxnStates
                    .FirstOrDefaultAsync(e => e.KoreId == request.KoreId, context.CancellationToken);

                if (txnState == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"TxnState for KoreId {request.KoreId} not found"));
                }

                var history = await _dbContext.TxnStateHistory
                    .Where(h => h.KoreId == request.KoreId)
                    .OrderBy(h => h.TransitionAt)
                    .ToListAsync(context.CancellationToken);

                var events = await _dbContext.EventInbox
                    .Where(e => e.KoreId == request.KoreId)
                    .OrderBy(e => e.TimestampUtc)
                    .Take(100)
                    .ToListAsync(context.CancellationToken);

                var escalations = await _dbContext.EscalationRecords
                    .Where(e => e.KoreId == request.KoreId)
                    .OrderBy(e => e.EscalatedAt)
                    .ToListAsync(context.CancellationToken);

                var approvals = await _dbContext.ApprovalRequests
                    .Where(a => a.KoreId == request.KoreId)
                    .OrderBy(a => a.RequestedAt)
                    .ToListAsync(context.CancellationToken);

                var response = new TxnTimelineResponse
                {
                    KoreId = request.KoreId,
                    CurrentState = MapToTxnStateResponse(txnState)
                };

                foreach (var h in history)
                {
                    response.History.Add(new TxnStateHistoryEntry
                    {
                        Id = h.Id.ToString(),
                        KoreId = h.KoreId,
                        FromState = h.FromState ?? "",
                        ToState = h.ToState ?? "",
                        TriggerEventType = h.TriggerEventType ?? "",
                        TriggerEventId = h.TriggerEventId != Guid.Empty ? h.TriggerEventId.ToString() : "",
                        TransitionAt = h.TransitionAt.ToString("o"),
                        IsValidTransition = h.IsValidTransition,
                        RejectionReason = h.RejectionReason ?? "",
                        TriggeredBySystem = h.TriggeredBySystem ?? "",
                        TriggeredByUser = h.TriggeredByUser ?? "",
                        RuleName = h.RuleName ?? ""
                    });
                }

                foreach (var e in events)
                {
                    response.Events.Add(new EventSummary
                    {
                        EventId = e.EventId.ToString(),
                        EventType = e.EventType,
                        TimestampUtc = e.TimestampUtc.ToString("o"),
                        Source = e.SourceSystem ?? "",
                        Severity = e.Severity ?? ""
                    });
                }

                foreach (var esc in escalations)
                {
                    response.Escalations.Add(new EscalationSummary
                    {
                        EscalationId = esc.EscalationId,
                        EscalationType = esc.EscalationType,
                        Level = esc.NewLevel,
                        EscalatedAt = esc.EscalatedAt.ToString("o"),
                        Resolved = esc.Resolved
                    });
                }

                foreach (var apr in approvals)
                {
                    response.Approvals.Add(new ApprovalSummary
                    {
                        ApprovalRequestId = apr.ApprovalRequestId,
                        ApprovalType = apr.ApprovalType,
                        Status = apr.Status,
                        RequestedAt = apr.RequestedAt.ToString("o")
                    });
                }

                return response;
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting TxnTimeline for KoreId {KoreId}", request.KoreId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get TxnTimeline: {ex.Message}"));
            }
        }

        #endregion

        #region Event Operations

        public override async Task<IngestEventResponse> IngestEvent(
            IngestEventRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("IngestEvent called: eventId={EventId}, eventType={EventType}, koreId={KoreId}",
                    request.EventId, request.EventType, request.KoreId);

                if (string.IsNullOrEmpty(request.EventId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "EventId is required"));
                }

                if (string.IsNullOrEmpty(request.EventType))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "EventType is required"));
                }

                // Check for duplicate
                var eventId = Guid.Parse(request.EventId);
                var existing = await _dbContext.EventInbox
                    .FirstOrDefaultAsync(e => e.EventId == eventId, context.CancellationToken);

                if (existing != null)
                {
                    _logger.LogInformation("Duplicate event detected: eventId={EventId}", request.EventId);
                    return new IngestEventResponse
                    {
                        Success = true,
                        InboxId = existing.Id.ToString(),
                        IsDuplicate = true,
                        Message = "Event already exists in inbox"
                    };
                }

                // Check dedupe
                var dedupeKey = request.IdempotencyKey;
                if (string.IsNullOrEmpty(dedupeKey))
                {
                    dedupeKey = ComputeDedupeHash(request.EventType, request.KoreId, request.CorrelationId);
                }

                var dedupeEntry = await _dbContext.EventDedupe
                    .FirstOrDefaultAsync(d => d.IdempotencyKey == dedupeKey, context.CancellationToken);

                if (dedupeEntry != null)
                {
                    dedupeEntry.LastSeenAt = DateTime.UtcNow;
                    dedupeEntry.OccurrenceCount++;
                    await _dbContext.SaveChangesAsync(context.CancellationToken);

                    _logger.LogInformation("Dedupe hit: idempotencyKey={Key}", dedupeKey);
                    return new IngestEventResponse
                    {
                        Success = true,
                        InboxId = "",
                        IsDuplicate = true,
                        Message = "Event deduplicated"
                    };
                }

                var now = DateTime.UtcNow;

                // Create inbox entry
                var inboxEntry = new EventInboxEntity
                {
                    Id = Guid.NewGuid(),
                    EventId = eventId,
                    EventType = request.EventType,
                    EventVersion = request.EventVersion,
                    KoreId = request.KoreId,
                    CorrelationId = Guid.TryParse(request.CorrelationId, out var corrId) ? corrId : Guid.NewGuid(),
                    TimestampUtc = DateTime.TryParse(request.TimestampUtc, out var ts) ? ts : now,
                    SourceSystem = request.SourceSystem,
                    SourceComponent = request.SourceComponent,
                    Severity = request.Severity,
                    StateHint = request.StateHint,
                    PayloadJson = request.PayloadJson,
                    Status = EventInboxStatus.PENDING,
                    ReceivedAt = now,
                    ProcessingAttempts = 0,
                    IdempotencyKey = dedupeKey,
                    CausationId = Guid.TryParse(request.CausationId, out var causationId) ? causationId : null,
                    TraceId = request.TraceId,
                    CreatedAt = now
                };

                if (request.Metadata != null && request.Metadata.Count > 0)
                {
                    inboxEntry.MetadataJson = JsonSerializer.Serialize(request.Metadata.ToDictionary(k => k.Key, v => v.Value));
                }

                _dbContext.EventInbox.Add(inboxEntry);

                // Create dedupe entry
                var newDedupeEntry = new EventDedupeEntity
                {
                    Id = Guid.NewGuid(),
                    EventId = eventId,
                    EventType = request.EventType,
                    KoreId = request.KoreId,
                    CorrelationId = inboxEntry.CorrelationId,
                    IdempotencyKey = dedupeKey,
                    DedupeHash = ComputeDedupeHash(request.EventType, request.KoreId, request.CorrelationId),
                    FirstSeenAt = now,
                    LastSeenAt = now,
                    OccurrenceCount = 1,
                    ExpiresAt = now.AddDays(7),
                    CreatedAt = now
                };

                _dbContext.EventDedupe.Add(newDedupeEntry);
                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("Event ingested: inboxId={InboxId}, eventId={EventId}", inboxEntry.Id, request.EventId);

                return new IngestEventResponse
                {
                    Success = true,
                    InboxId = inboxEntry.Id.ToString(),
                    IsDuplicate = false,
                    Message = "Event ingested successfully"
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (DbUpdateException ex) when (IsUniqueViolation(ex))
            {
                // The check above and the insert are not atomic, so a concurrent delivery can pass
                // the check and lose the insert. The unique index is what makes that safe; this
                // turns the loser into the same answer the check path would have given, rather
                // than an error the caller would reasonably retry and duplicate again.
                _dbContext.ChangeTracker.Clear();

                var raced = await ResolveRacedDuplicateAsync(request, context.CancellationToken);
                if (raced != null)
                {
                    _logger.LogInformation(
                        "Concurrent duplicate resolved on unique violation: eventId={EventId}", request.EventId);
                    return raced;
                }

                _logger.LogError(ex, "Unique violation ingesting {EventId} did not resolve to an existing row",
                    request.EventId);
                throw new RpcException(new Status(StatusCode.Internal,
                    $"Failed to ingest event: {ex.Message}"));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error ingesting event {EventId}", request.EventId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to ingest event: {ex.Message}"));
            }
        }

        private static bool IsUniqueViolation(DbUpdateException ex)
            => ex.InnerException is Microsoft.Data.SqlClient.SqlException sql
               && (sql.Number == 2627 || sql.Number == 2601);

        /// <summary>Re-reads the row the losing insert collided with, so the caller gets the winner's result.</summary>
        private async Task<IngestEventResponse?> ResolveRacedDuplicateAsync(
            IngestEventRequest request,
            CancellationToken ct)
        {
            var dedupeKey = string.IsNullOrEmpty(request.IdempotencyKey)
                ? ComputeDedupeHash(request.EventType, request.KoreId, request.CorrelationId)
                : request.IdempotencyKey;

            var dedupe = await _dbContext.EventDedupe
                .AsNoTracking()
                .FirstOrDefaultAsync(d => d.IdempotencyKey == dedupeKey, ct);

            if (dedupe != null)
            {
                return new IngestEventResponse
                {
                    Success = true,
                    InboxId = "",
                    IsDuplicate = true,
                    Message = "Event deduplicated"
                };
            }

            if (Guid.TryParse(request.EventId, out var eventId))
            {
                var inbox = await _dbContext.EventInbox
                    .AsNoTracking()
                    .FirstOrDefaultAsync(e => e.EventId == eventId, ct);

                if (inbox != null)
                {
                    return new IngestEventResponse
                    {
                        Success = true,
                        InboxId = inbox.Id.ToString(),
                        IsDuplicate = true,
                        Message = "Event already exists in inbox"
                    };
                }
            }

            return null;
        }

        public override async Task<EventResponse> GetEventById(
            GetEventByIdRequest request,
            ServerCallContext context)
        {
            try
            {
                if (!Guid.TryParse(request.EventId, out var eventId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid EventId format"));
                }

                var entity = await _dbContext.EventInbox
                    .FirstOrDefaultAsync(e => e.EventId == eventId, context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Event {request.EventId} not found"));
                }

                return MapToEventResponse(entity);
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting event {EventId}", request.EventId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get event: {ex.Message}"));
            }
        }

        public override async Task<EventListResponse> GetEventsByKoreId(
            GetEventsByKoreIdRequest request,
            ServerCallContext context)
        {
            try
            {
                if (string.IsNullOrEmpty(request.KoreId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required"));
                }

                var limit = request.Limit > 0 ? request.Limit : 100;
                var offset = request.Offset > 0 ? request.Offset : 0;

                var query = _dbContext.EventInbox
                    .Where(e => e.KoreId == request.KoreId);

                if (!string.IsNullOrEmpty(request.EventTypeFilter))
                {
                    query = query.Where(e => e.EventType == request.EventTypeFilter);
                }

                var totalCount = await query.CountAsync(context.CancellationToken);

                var events = await query
                    .OrderByDescending(e => e.TimestampUtc)
                    .Skip(offset)
                    .Take(limit)
                    .ToListAsync(context.CancellationToken);

                var response = new EventListResponse
                {
                    TotalCount = totalCount
                };

                foreach (var evt in events)
                {
                    response.Events.Add(MapToEventResponse(evt));
                }

                return response;
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting events for KoreId {KoreId}", request.KoreId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get events: {ex.Message}"));
            }
        }

        public override async Task<CheckEventDedupeResponse> CheckEventDedupe(
            CheckEventDedupeRequest request,
            ServerCallContext context)
        {
            try
            {
                var dedupeKey = request.IdempotencyKey;
                if (string.IsNullOrEmpty(dedupeKey))
                {
                    dedupeKey = ComputeDedupeHash(request.EventType, request.KoreId, request.CorrelationId);
                }

                var entry = await _dbContext.EventDedupe
                    .FirstOrDefaultAsync(d => d.IdempotencyKey == dedupeKey || d.DedupeHash == dedupeKey, context.CancellationToken);

                if (entry == null)
                {
                    return new CheckEventDedupeResponse
                    {
                        IsDuplicate = false,
                        OccurrenceCount = 0,
                        AlreadyProcessed = false
                    };
                }

                return new CheckEventDedupeResponse
                {
                    IsDuplicate = true,
                    FirstSeenAt = entry.FirstSeenAt.ToString("o"),
                    OccurrenceCount = entry.OccurrenceCount,
                    AlreadyProcessed = entry.Processed,
                    ProcessingResult = entry.ProcessingResult ?? ""
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking event dedupe");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to check dedupe: {ex.Message}"));
            }
        }

        public override async Task<StatusResponse> MarkEventProcessed(
            MarkEventProcessedRequest request,
            ServerCallContext context)
        {
            try
            {
                if (!Guid.TryParse(request.EventId, out var eventId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid EventId format"));
                }

                var entity = await _dbContext.EventInbox
                    .FirstOrDefaultAsync(e => e.EventId == eventId, context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Event {request.EventId} not found"));
                }

                entity.Status = EventInboxStatus.PROCESSED;
                entity.ProcessedAt = DateTime.UtcNow;
                entity.UpdatedAt = DateTime.UtcNow;

                // Update dedupe entry
                var dedupeEntry = await _dbContext.EventDedupe
                    .FirstOrDefaultAsync(d => d.EventId == eventId, context.CancellationToken);

                if (dedupeEntry != null)
                {
                    dedupeEntry.Processed = true;
                    dedupeEntry.ProcessingResult = request.ProcessingResult;
                    dedupeEntry.ResultState = request.ResultState;
                }

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                return new StatusResponse
                {
                    Success = true,
                    Message = $"Event {request.EventId} marked as processed"
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error marking event {EventId} as processed", request.EventId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to mark event processed: {ex.Message}"));
            }
        }

        public override async Task<StatusResponse> DeadLetterEvent(
            DeadLetterEventRequest request,
            ServerCallContext context)
        {
            try
            {
                if (!Guid.TryParse(request.EventId, out var eventId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid EventId format"));
                }

                var entity = await _dbContext.EventInbox
                    .FirstOrDefaultAsync(e => e.EventId == eventId, context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"Event {request.EventId} not found"));
                }

                entity.Status = EventInboxStatus.DEAD_LETTERED;
                entity.DeadLettered = true;
                entity.DeadLetteredAt = DateTime.UtcNow;
                entity.DeadLetterReason = request.Reason;
                entity.UpdatedAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogWarning("Event {EventId} dead-lettered: {Reason}", request.EventId, request.Reason);

                return new StatusResponse
                {
                    Success = true,
                    Message = $"Event {request.EventId} dead-lettered"
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error dead-lettering event {EventId}", request.EventId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to dead-letter event: {ex.Message}"));
            }
        }

        #endregion

        #region Bank Profile Operations

        public override async Task<BankProfileResponse> GetBankProfile(
            GetBankProfileRequest request,
            ServerCallContext context)
        {
            try
            {
                if (string.IsNullOrEmpty(request.BankCode))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "BankCode is required"));
                }

                var entity = await _dbContext.BankProfiles
                    .FirstOrDefaultAsync(b => b.BankCode == request.BankCode, context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"BankProfile {request.BankCode} not found"));
                }

                return MapToBankProfileResponse(entity);
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting BankProfile {BankCode}", request.BankCode);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get BankProfile: {ex.Message}"));
            }
        }

        public override async Task<BankProfileListResponse> ListBankProfiles(
            ListBankProfilesRequest request,
            ServerCallContext context)
        {
            try
            {
                var query = _dbContext.BankProfiles.AsQueryable();

                if (request.ActiveOnly)
                {
                    query = query.Where(b => b.IsActive);
                }

                var profiles = await query
                    .OrderBy(b => b.BankCode)
                    .ToListAsync(context.CancellationToken);

                var response = new BankProfileListResponse
                {
                    TotalCount = profiles.Count
                };

                foreach (var profile in profiles)
                {
                    response.Profiles.Add(MapToBankProfileResponse(profile));
                }

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error listing BankProfiles");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to list BankProfiles: {ex.Message}"));
            }
        }

        public override async Task<BankProfileResponse> UpdateBankProfile(
            UpdateBankProfileRequest request,
            ServerCallContext context)
        {
            try
            {
                if (string.IsNullOrEmpty(request.BankCode))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "BankCode is required"));
                }

                var entity = await _dbContext.BankProfiles
                    .FirstOrDefaultAsync(b => b.BankCode == request.BankCode, context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"BankProfile {request.BankCode} not found"));
                }

                if (request.HasSlaProviderAckMinutes)
                    entity.SlaProviderAckMinutes = request.SlaProviderAckMinutes;
                if (request.HasSlaBankCreditMinutes)
                    entity.SlaBankCreditMinutes = request.SlaBankCreditMinutes;
                if (request.HasSlaStatementMinutes)
                    entity.SlaStatementMinutes = request.SlaStatementMinutes;
                if (request.HasSlaResolutionMinutes)
                    entity.SlaResolutionMinutes = request.SlaResolutionMinutes;
                if (request.HasEscalationMatrixJson)
                    entity.EscalationMatrixJson = request.EscalationMatrixJson;
                if (request.HasCircuitBreakerEnabled)
                    entity.CircuitBreakerEnabled = request.CircuitBreakerEnabled;
                if (request.HasIsActive)
                    entity.IsActive = request.IsActive;

                entity.UpdatedAt = DateTime.UtcNow;
                entity.UpdatedBy = request.UpdatedBy;

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("BankProfile {BankCode} updated by {UpdatedBy}", request.BankCode, request.UpdatedBy);

                return MapToBankProfileResponse(entity);
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating BankProfile {BankCode}", request.BankCode);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to update BankProfile: {ex.Message}"));
            }
        }

        public override async Task<BankFeedCursorResponse> GetBankFeedCursor(
            GetBankFeedCursorRequest request,
            ServerCallContext context)
        {
            try
            {
                if (string.IsNullOrEmpty(request.BankCode) || string.IsNullOrEmpty(request.AccountNumber))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "BankCode and AccountNumber are required"));
                }

                var entity = await _dbContext.BankFeedCursors
                    .FirstOrDefaultAsync(c => c.BankCode == request.BankCode && c.AccountNumber == request.AccountNumber, 
                        context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, 
                        $"BankFeedCursor for {request.BankCode}/{request.AccountNumber} not found"));
                }

                return MapToBankFeedCursorResponse(entity);
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting BankFeedCursor {BankCode}/{AccountNumber}", 
                    request.BankCode, request.AccountNumber);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get BankFeedCursor: {ex.Message}"));
            }
        }

        public override async Task<BankFeedCursorResponse> UpdateBankFeedCursor(
            UpdateBankFeedCursorRequest request,
            ServerCallContext context)
        {
            try
            {
                if (string.IsNullOrEmpty(request.BankCode) || string.IsNullOrEmpty(request.AccountNumber))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "BankCode and AccountNumber are required"));
                }

                var entity = await _dbContext.BankFeedCursors
                    .FirstOrDefaultAsync(c => c.BankCode == request.BankCode && c.AccountNumber == request.AccountNumber, 
                        context.CancellationToken);

                var now = DateTime.UtcNow;

                if (entity == null)
                {
                    // Create new cursor
                    var profile = await _dbContext.BankProfiles
                        .FirstOrDefaultAsync(b => b.BankCode == request.BankCode, context.CancellationToken);

                    entity = new BankFeedCursorEntity
                    {
                        Id = Guid.NewGuid(),
                        BankProfileId = profile?.Id ?? Guid.Empty,
                        BankCode = request.BankCode,
                        AccountNumber = request.AccountNumber,
                        FeedType = profile?.FeedType ?? "MT940",
                        LastPollAt = now,
                        CreatedAt = now
                    };
                    _dbContext.BankFeedCursors.Add(entity);
                }

                if (!string.IsNullOrEmpty(request.LastStatementDate) && DateTime.TryParse(request.LastStatementDate, out var stmtDate))
                    entity.LastStatementDate = stmtDate;
                if (!string.IsNullOrEmpty(request.LastStatementNumber))
                    entity.LastStatementNumber = request.LastStatementNumber;
                if (!string.IsNullOrEmpty(request.LastTransactionDate) && DateTime.TryParse(request.LastTransactionDate, out var txnDate))
                    entity.LastTransactionDate = txnDate;
                if (!string.IsNullOrEmpty(request.LastClosingBalance) && decimal.TryParse(request.LastClosingBalance, NumberStyles.Any, CultureInfo.InvariantCulture, out var balance))
                    entity.LastClosingBalance = balance;
                if (!string.IsNullOrEmpty(request.CursorPosition))
                    entity.CursorPosition = request.CursorPosition;

                entity.LastPollAt = now;
                entity.LastPollStatus = request.PollStatus;
                entity.LastPollError = request.PollError;

                if (request.PollStatus == "SUCCESS")
                {
                    entity.LastSuccessfulPollAt = now;
                    entity.ConsecutiveFailures = 0;
                }
                else if (request.PollStatus == "FAILED")
                {
                    entity.ConsecutiveFailures++;
                }

                entity.UpdatedAt = now;

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                return MapToBankFeedCursorResponse(entity);
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating BankFeedCursor {BankCode}/{AccountNumber}", 
                    request.BankCode, request.AccountNumber);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to update BankFeedCursor: {ex.Message}"));
            }
        }

        #endregion

        #region Sentinel Rule Operations

        public override async Task<SentinelRuleResponse> GetSentinelRule(
            GetSentinelRuleRequest request,
            ServerCallContext context)
        {
            try
            {
                SentinelRuleEntity? entity = null;

                if (!string.IsNullOrEmpty(request.RuleId) && Guid.TryParse(request.RuleId, out var ruleId))
                {
                    entity = await _dbContext.SentinelRules
                        .FirstOrDefaultAsync(r => r.Id == ruleId, context.CancellationToken);
                }
                else if (!string.IsNullOrEmpty(request.RuleCode))
                {
                    entity = await _dbContext.SentinelRules
                        .FirstOrDefaultAsync(r => r.RuleCode == request.RuleCode, context.CancellationToken);
                }
                else
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "RuleId or RuleCode is required"));
                }

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, "SentinelRule not found"));
                }

                return MapToSentinelRuleResponse(entity);
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting SentinelRule");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get SentinelRule: {ex.Message}"));
            }
        }

        public override async Task<SentinelRuleListResponse> ListSentinelRules(
            ListSentinelRulesRequest request,
            ServerCallContext context)
        {
            try
            {
                var query = _dbContext.SentinelRules.AsQueryable();

                if (request.EnabledOnly)
                {
                    query = query.Where(r => r.IsEnabled);
                }

                if (!string.IsNullOrEmpty(request.CategoryFilter))
                {
                    query = query.Where(r => r.RuleCategory == request.CategoryFilter);
                }

                if (!string.IsNullOrEmpty(request.TypeFilter))
                {
                    query = query.Where(r => r.RuleType == request.TypeFilter);
                }

                var rules = await query
                    .OrderBy(r => r.Priority)
                    .ThenBy(r => r.RuleCode)
                    .ToListAsync(context.CancellationToken);

                var response = new SentinelRuleListResponse
                {
                    TotalCount = rules.Count
                };

                foreach (var rule in rules)
                {
                    response.Rules.Add(MapToSentinelRuleResponse(rule));
                }

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error listing SentinelRules");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to list SentinelRules: {ex.Message}"));
            }
        }

        public override async Task<SentinelRuleResponse> CreateSentinelRule(
            CreateSentinelRuleRequest request,
            ServerCallContext context)
        {
            try
            {
                _logger.LogInformation("CreateSentinelRule called: ruleCode={RuleCode}", request.RuleCode);

                if (string.IsNullOrEmpty(request.RuleCode))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "RuleCode is required"));
                }

                var existing = await _dbContext.SentinelRules
                    .FirstOrDefaultAsync(r => r.RuleCode == request.RuleCode, context.CancellationToken);

                if (existing != null)
                {
                    throw new RpcException(new Status(StatusCode.AlreadyExists, $"SentinelRule {request.RuleCode} already exists"));
                }

                var now = DateTime.UtcNow;
                var entity = new SentinelRuleEntity
                {
                    Id = Guid.NewGuid(),
                    RuleCode = request.RuleCode,
                    RuleName = request.RuleName,
                    RuleDescription = request.RuleDescription,
                    RuleCategory = request.RuleCategory,
                    RuleType = request.RuleType,
                    TriggerEventTypesJson = request.TriggerEventTypesJson,
                    ConditionExpression = request.ConditionExpression,
                    ActionType = request.ActionType,
                    ActionParametersJson = request.ActionParametersJson,
                    TargetState = request.TargetState,
                    Priority = request.Priority,
                    Severity = request.Severity,
                    RequiresApproval = request.RequiresApproval,
                    IsEnabled = true,
                    EnabledAt = now,
                    ExecutionCount = 0,
                    CreatedAt = now,
                    CreatedBy = request.CreatedBy
                };

                _dbContext.SentinelRules.Add(entity);
                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("SentinelRule created: id={Id}, ruleCode={RuleCode}", entity.Id, entity.RuleCode);

                return MapToSentinelRuleResponse(entity);
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating SentinelRule {RuleCode}", request.RuleCode);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to create SentinelRule: {ex.Message}"));
            }
        }

        public override async Task<SentinelRuleResponse> UpdateSentinelRule(
            UpdateSentinelRuleRequest request,
            ServerCallContext context)
        {
            try
            {
                if (!Guid.TryParse(request.RuleId, out var ruleId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid RuleId format"));
                }

                var entity = await _dbContext.SentinelRules
                    .FirstOrDefaultAsync(r => r.Id == ruleId, context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"SentinelRule {request.RuleId} not found"));
                }

                if (request.HasRuleName)
                    entity.RuleName = request.RuleName;
                if (request.HasRuleDescription)
                    entity.RuleDescription = request.RuleDescription;
                if (request.HasConditionExpression)
                    entity.ConditionExpression = request.ConditionExpression;
                if (request.HasActionParametersJson)
                    entity.ActionParametersJson = request.ActionParametersJson;
                if (request.HasPriority)
                    entity.Priority = request.Priority;
                if (request.HasSeverity)
                    entity.Severity = request.Severity;
                if (request.HasRequiresApproval)
                    entity.RequiresApproval = request.RequiresApproval;

                entity.UpdatedAt = DateTime.UtcNow;
                entity.UpdatedBy = request.UpdatedBy;

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("SentinelRule {RuleId} updated by {UpdatedBy}", request.RuleId, request.UpdatedBy);

                return MapToSentinelRuleResponse(entity);
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating SentinelRule {RuleId}", request.RuleId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to update SentinelRule: {ex.Message}"));
            }
        }

        public override async Task<StatusResponse> EnableSentinelRule(
            EnableSentinelRuleRequest request,
            ServerCallContext context)
        {
            try
            {
                if (!Guid.TryParse(request.RuleId, out var ruleId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid RuleId format"));
                }

                var entity = await _dbContext.SentinelRules
                    .FirstOrDefaultAsync(r => r.Id == ruleId, context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"SentinelRule {request.RuleId} not found"));
                }

                entity.IsEnabled = true;
                entity.EnabledAt = DateTime.UtcNow;
                entity.DisabledAt = null;
                entity.DisabledReason = null;
                entity.UpdatedAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("SentinelRule {RuleId} enabled by {EnabledBy}", request.RuleId, request.EnabledBy);

                return new StatusResponse
                {
                    Success = true,
                    Message = $"SentinelRule {request.RuleId} enabled"
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error enabling SentinelRule {RuleId}", request.RuleId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to enable SentinelRule: {ex.Message}"));
            }
        }

        public override async Task<StatusResponse> DisableSentinelRule(
            DisableSentinelRuleRequest request,
            ServerCallContext context)
        {
            try
            {
                if (!Guid.TryParse(request.RuleId, out var ruleId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid RuleId format"));
                }

                var entity = await _dbContext.SentinelRules
                    .FirstOrDefaultAsync(r => r.Id == ruleId, context.CancellationToken);

                if (entity == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"SentinelRule {request.RuleId} not found"));
                }

                entity.IsEnabled = false;
                entity.DisabledAt = DateTime.UtcNow;
                entity.DisabledReason = request.Reason;
                entity.UpdatedAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                _logger.LogInformation("SentinelRule {RuleId} disabled by {DisabledBy}: {Reason}", 
                    request.RuleId, request.DisabledBy, request.Reason);

                return new StatusResponse
                {
                    Success = true,
                    Message = $"SentinelRule {request.RuleId} disabled"
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error disabling SentinelRule {RuleId}", request.RuleId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to disable SentinelRule: {ex.Message}"));
            }
        }

        public override async Task<StatusResponse> RecordRuleExecution(
            RecordRuleExecutionRequest request,
            ServerCallContext context)
        {
            try
            {
                if (!Guid.TryParse(request.RuleId, out var ruleId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "Invalid RuleId format"));
                }

                var rule = await _dbContext.SentinelRules
                    .FirstOrDefaultAsync(r => r.Id == ruleId, context.CancellationToken);

                if (rule == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"SentinelRule {request.RuleId} not found"));
                }

                var now = DateTime.UtcNow;

                var execution = new SentinelRuleExecutionEntity
                {
                    Id = Guid.NewGuid(),
                    RuleId = ruleId,
                    RuleCode = rule.RuleCode,
                    RuleName = rule.RuleName,
                    KoreId = request.KoreId,
                    CorrelationId = Guid.TryParse(request.CorrelationId, out var corrId) ? corrId : Guid.NewGuid(),
                    TxnStateId = Guid.TryParse(request.TxnStateId, out var txnId) ? txnId : null,
                    TriggerEventId = Guid.TryParse(request.TriggerEventId, out var evtId) ? evtId : Guid.NewGuid(),
                    TriggerEventType = request.TriggerEventType,
                    EvaluatedAt = now,
                    ConditionMet = request.ConditionMet,
                    ConditionEvaluationJson = request.ConditionEvaluationJson,
                    ActionExecuted = request.ActionExecuted,
                    ActionType = rule.ActionType,
                    ActionResult = request.ActionResult,
                    ActionOutputJson = request.ActionOutputJson,
                    ActionError = request.ActionError,
                    ActionExecutedAt = request.ActionExecuted ? now : null,
                    ActionDurationMs = request.ActionDurationMs,
                    Suppressed = request.Suppressed,
                    SuppressionReason = request.SuppressionReason,
                    CreatedAt = now
                };

                _dbContext.SentinelRuleExecutions.Add(execution);

                // Update rule execution count
                rule.ExecutionCount++;
                rule.LastExecutedAt = now;
                rule.LastExecutionResult = request.ActionResult;

                await _dbContext.SaveChangesAsync(context.CancellationToken);

                return new StatusResponse
                {
                    Success = true,
                    Message = $"Rule execution recorded for {rule.RuleCode}"
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error recording rule execution for {RuleId}", request.RuleId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to record rule execution: {ex.Message}"));
            }
        }

        #endregion

        #region SLA Operations

        public override async Task<SlaStatusResponse> GetSlaStatus(
            GetSlaStatusRequest request,
            ServerCallContext context)
        {
            try
            {
                if (string.IsNullOrEmpty(request.KoreId))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required"));
                }

                var txnState = await _dbContext.TxnStates
                    .FirstOrDefaultAsync(t => t.KoreId == request.KoreId, context.CancellationToken);

                if (txnState == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"TxnState for KoreId {request.KoreId} not found"));
                }

                var now = DateTime.UtcNow;
                var response = new SlaStatusResponse
                {
                    KoreId = request.KoreId,
                    CurrentState = txnState.CurrentState ?? "",
                    AnyBreached = txnState.SlaBreached
                };

                // Provider ACK SLA
                if (txnState.SlaDeadlineProviderAck.HasValue)
                {
                    var deadline = txnState.SlaDeadlineProviderAck.Value;
                    var breached = now > deadline;
                    response.ProviderAckSla = new SlaDeadline
                    {
                        Deadline = deadline.ToString("o"),
                        Breached = breached,
                        BreachedAt = breached && txnState.SlaBreachedAt.HasValue ? txnState.SlaBreachedAt.Value.ToString("o") : "",
                        RemainingMs = breached ? 0 : (long)(deadline - now).TotalMilliseconds,
                        BreachDurationMs = breached ? (long)(now - deadline).TotalMilliseconds : 0
                    };
                }

                // Bank Credit SLA
                if (txnState.SlaDeadlineBankCredit.HasValue)
                {
                    var deadline = txnState.SlaDeadlineBankCredit.Value;
                    var breached = now > deadline;
                    response.BankCreditSla = new SlaDeadline
                    {
                        Deadline = deadline.ToString("o"),
                        Breached = breached,
                        RemainingMs = breached ? 0 : (long)(deadline - now).TotalMilliseconds,
                        BreachDurationMs = breached ? (long)(now - deadline).TotalMilliseconds : 0
                    };
                }

                // Statement SLA
                if (txnState.SlaDeadlineStatement.HasValue)
                {
                    var deadline = txnState.SlaDeadlineStatement.Value;
                    var breached = now > deadline;
                    response.StatementSla = new SlaDeadline
                    {
                        Deadline = deadline.ToString("o"),
                        Breached = breached,
                        RemainingMs = breached ? 0 : (long)(deadline - now).TotalMilliseconds,
                        BreachDurationMs = breached ? (long)(now - deadline).TotalMilliseconds : 0
                    };
                }

                // Resolution SLA
                if (txnState.SlaDeadlineResolution.HasValue)
                {
                    var deadline = txnState.SlaDeadlineResolution.Value;
                    var breached = now > deadline;
                    response.ResolutionSla = new SlaDeadline
                    {
                        Deadline = deadline.ToString("o"),
                        Breached = breached,
                        RemainingMs = breached ? 0 : (long)(deadline - now).TotalMilliseconds,
                        BreachDurationMs = breached ? (long)(now - deadline).TotalMilliseconds : 0
                    };
                }

                // Find most urgent deadline
                var deadlines = new List<(string Name, DateTime? Deadline)>
                {
                    ("ProviderAck", txnState.SlaDeadlineProviderAck),
                    ("BankCredit", txnState.SlaDeadlineBankCredit),
                    ("Statement", txnState.SlaDeadlineStatement),
                    ("Resolution", txnState.SlaDeadlineResolution)
                };

                var mostUrgent = deadlines
                    .Where(d => d.Deadline.HasValue && d.Deadline.Value > now)
                    .OrderBy(d => d.Deadline)
                    .FirstOrDefault();

                response.MostUrgentDeadline = mostUrgent.Name ?? "";

                return response;
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting SLA status for KoreId {KoreId}", request.KoreId);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get SLA status: {ex.Message}"));
            }
        }

        public override async Task<SlaBreachListResponse> ListSlaBreaches(
            ListSlaBreachesRequest request,
            ServerCallContext context)
        {
            try
            {
                var query = _dbContext.TxnStates
                    .Where(t => t.SlaBreached);

                if (!string.IsNullOrEmpty(request.BankCodeFilter))
                {
                    query = query.Where(t => t.BankCode == request.BankCodeFilter);
                }

                if (!string.IsNullOrEmpty(request.ProviderIdFilter))
                {
                    query = query.Where(t => t.ProviderId == request.ProviderIdFilter);
                }

                if (!string.IsNullOrEmpty(request.BreachTypeFilter))
                {
                    query = query.Where(t => t.SlaBreachType == request.BreachTypeFilter);
                }

                if (!string.IsNullOrEmpty(request.DateFrom) && DateTime.TryParse(request.DateFrom, out var dateFrom))
                {
                    query = query.Where(t => t.SlaBreachedAt >= dateFrom);
                }

                if (!string.IsNullOrEmpty(request.DateTo) && DateTime.TryParse(request.DateTo, out var dateTo))
                {
                    query = query.Where(t => t.SlaBreachedAt <= dateTo);
                }

                var totalCount = await query.CountAsync(context.CancellationToken);

                var limit = request.Limit > 0 ? request.Limit : 100;
                var offset = request.Offset > 0 ? request.Offset : 0;

                var breaches = await query
                    .OrderByDescending(t => t.SlaBreachedAt)
                    .Skip(offset)
                    .Take(limit)
                    .ToListAsync(context.CancellationToken);

                var response = new SlaBreachListResponse
                {
                    TotalCount = totalCount
                };

                var now = DateTime.UtcNow;
                foreach (var breach in breaches)
                {
                    DateTime? deadline = breach.SlaBreachType switch
                    {
                        "PROVIDER_ACK" => breach.SlaDeadlineProviderAck,
                        "BANK_CREDIT" => breach.SlaDeadlineBankCredit,
                        "STATEMENT" => breach.SlaDeadlineStatement,
                        "RESOLUTION" => breach.SlaDeadlineResolution,
                        _ => null
                    };

                    response.Breaches.Add(new SlaBreachEntry
                    {
                        KoreId = breach.KoreId,
                        TransactionId = breach.TransactionId ?? "",
                        BreachType = breach.SlaBreachType ?? "",
                        Deadline = deadline?.ToString("o") ?? "",
                        BreachedAt = breach.SlaBreachedAt?.ToString("o") ?? "",
                        BreachDurationMs = deadline.HasValue && breach.SlaBreachedAt.HasValue 
                            ? (long)(now - deadline.Value).TotalMilliseconds : 0,
                        BankCode = breach.BankCode ?? "",
                        ProviderId = breach.ProviderId ?? "",
                        Amount = breach.Amount.HasValue ? breach.Amount.Value.ToString(CultureInfo.InvariantCulture) : "0",
                        Currency = breach.Currency ?? "",
                        EscalationLevel = breach.EscalationLevel
                    });
                }

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error listing SLA breaches");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to list SLA breaches: {ex.Message}"));
            }
        }

        public override async Task<SlaDeadlinesResponse> ComputeSlaDeadlines(
            ComputeSlaDeadlinesRequest request,
            ServerCallContext context)
        {
            try
            {
                if (string.IsNullOrEmpty(request.BankCode))
                {
                    throw new RpcException(new Status(StatusCode.InvalidArgument, "BankCode is required"));
                }

                var bankProfile = await _dbContext.BankProfiles
                    .FirstOrDefaultAsync(b => b.BankCode == request.BankCode, context.CancellationToken);

                if (bankProfile == null)
                {
                    throw new RpcException(new Status(StatusCode.NotFound, $"BankProfile {request.BankCode} not found"));
                }

                var stateEnteredAt = DateTime.TryParse(request.StateEnteredAt, out var entered) 
                    ? entered 
                    : DateTime.UtcNow;

                return new SlaDeadlinesResponse
                {
                    ProviderAckDeadline = stateEnteredAt.AddMinutes(bankProfile.SlaProviderAckMinutes).ToString("o"),
                    BankCreditDeadline = stateEnteredAt.AddMinutes(bankProfile.SlaBankCreditMinutes).ToString("o"),
                    StatementDeadline = stateEnteredAt.AddMinutes(bankProfile.SlaStatementMinutes).ToString("o"),
                    ResolutionDeadline = stateEnteredAt.AddMinutes(bankProfile.SlaResolutionMinutes).ToString("o")
                };
            }
            catch (RpcException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error computing SLA deadlines for BankCode {BankCode}", request.BankCode);
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to compute SLA deadlines: {ex.Message}"));
            }
        }

        #endregion

        #region Ops Dashboard Operations

        public override async Task<OpsExceptionsResponse> GetOpsExceptions(
            GetOpsExceptionsRequest request,
            ServerCallContext context)
        {
            try
            {
                var exceptionStates = new[] 
                { 
                    TxnStates.MISMATCH, 
                    TxnStates.ESCALATED, 
                    TxnStates.FROZEN, 
                    TxnStates.KILL_SWITCHED 
                };

                var query = _dbContext.TxnStates
                    .Where(t => exceptionStates.Contains(t.CurrentState) || t.SlaBreached);

                if (!string.IsNullOrEmpty(request.StateFilter))
                {
                    query = query.Where(t => t.CurrentState == request.StateFilter);
                }

                if (!string.IsNullOrEmpty(request.BankCodeFilter))
                {
                    query = query.Where(t => t.BankCode == request.BankCodeFilter);
                }

                if (!string.IsNullOrEmpty(request.ProviderIdFilter))
                {
                    query = query.Where(t => t.ProviderId == request.ProviderIdFilter);
                }

                if (request.SlaBreachedOnly)
                {
                    query = query.Where(t => t.SlaBreached);
                }

                var totalCount = await query.CountAsync(context.CancellationToken);

                var limit = request.Limit > 0 ? request.Limit : 100;
                var offset = request.Offset > 0 ? request.Offset : 0;

                var exceptions = await query
                    .OrderByDescending(t => t.StateEnteredAt)
                    .Skip(offset)
                    .Take(limit)
                    .ToListAsync(context.CancellationToken);

                var response = new OpsExceptionsResponse
                {
                    TotalCount = totalCount
                };

                foreach (var exc in exceptions)
                {
                    response.Exceptions.Add(new OpsExceptionEntry
                    {
                        KoreId = exc.KoreId,
                        TransactionId = exc.TransactionId ?? "",
                        CurrentState = exc.CurrentState ?? "",
                        BankCode = exc.BankCode ?? "",
                        ProviderId = exc.ProviderId ?? "",
                        Amount = exc.Amount.HasValue ? exc.Amount.Value.ToString(CultureInfo.InvariantCulture) : "0",
                        Currency = exc.Currency ?? "",
                        SlaBreached = exc.SlaBreached,
                        SlaBreachType = exc.SlaBreachType ?? "",
                        EscalationLevel = exc.EscalationLevel,
                        StateEnteredAt = exc.StateEnteredAt.ToString("o"),
                        CaseId = exc.CaseId?.ToString() ?? ""
                    });
                }

                // Compute summary
                var allExceptions = await _dbContext.TxnStates
                    .Where(t => exceptionStates.Contains(t.CurrentState) || t.SlaBreached)
                    .ToListAsync(context.CancellationToken);

                var summary = new OpsExceptionSummary
                {
                    TotalExceptions = allExceptions.Count,
                    SlaBreaches = allExceptions.Count(e => e.SlaBreached),
                    Escalated = allExceptions.Count(e => e.CurrentState == TxnStates.ESCALATED),
                    Frozen = allExceptions.Count(e => e.CurrentState == TxnStates.FROZEN),
                    Mismatches = allExceptions.Count(e => e.CurrentState == TxnStates.MISMATCH)
                };

                foreach (var group in allExceptions.GroupBy(e => e.CurrentState))
                {
                    summary.ByState.Add(group.Key ?? "UNKNOWN", group.Count());
                }

                foreach (var group in allExceptions.GroupBy(e => e.BankCode))
                {
                    if (!string.IsNullOrEmpty(group.Key))
                    {
                        summary.ByBank.Add(group.Key, group.Count());
                    }
                }

                response.Summary = summary;

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting ops exceptions");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get ops exceptions: {ex.Message}"));
            }
        }

        public override async Task<OpsMetricsResponse> GetOpsMetrics(
            GetOpsMetricsRequest request,
            ServerCallContext context)
        {
            try
            {
                var query = _dbContext.TxnStates.AsQueryable();

                if (!string.IsNullOrEmpty(request.DateFrom) && DateTime.TryParse(request.DateFrom, out var dateFrom))
                {
                    query = query.Where(t => t.CreatedAt >= dateFrom);
                }

                if (!string.IsNullOrEmpty(request.DateTo) && DateTime.TryParse(request.DateTo, out var dateTo))
                {
                    query = query.Where(t => t.CreatedAt <= dateTo);
                }

                if (!string.IsNullOrEmpty(request.BankCodeFilter))
                {
                    query = query.Where(t => t.BankCode == request.BankCodeFilter);
                }

                var transactions = await query.ToListAsync(context.CancellationToken);

                var response = new OpsMetricsResponse
                {
                    TotalTransactions = transactions.Count,
                    SuccessfulReconciliations = transactions.Count(t => t.CurrentState == TxnStates.RECONCILED || t.CurrentState == TxnStates.CLOSED),
                    Mismatches = transactions.Count(t => t.CurrentState == TxnStates.MISMATCH),
                    SlaBreaches = transactions.Count(t => t.SlaBreached),
                    Escalations = transactions.Count(t => t.EscalationLevel > 0)
                };

                // Approval metrics
                var approvalQuery = _dbContext.ApprovalRequests.AsQueryable();
                if (!string.IsNullOrEmpty(request.DateFrom) && DateTime.TryParse(request.DateFrom, out var aprDateFrom))
                {
                    approvalQuery = approvalQuery.Where(a => a.RequestedAt >= aprDateFrom);
                }
                if (!string.IsNullOrEmpty(request.DateTo) && DateTime.TryParse(request.DateTo, out var aprDateTo))
                {
                    approvalQuery = approvalQuery.Where(a => a.RequestedAt <= aprDateTo);
                }

                var approvals = await approvalQuery.ToListAsync(context.CancellationToken);
                response.ApprovalsRequested = approvals.Count;
                response.ApprovalsGranted = approvals.Count(a => a.Status == ApprovalRequestStatus.APPROVED);
                response.ApprovalsRejected = approvals.Count(a => a.Status == ApprovalRequestStatus.REJECTED);

                // State distribution
                foreach (var group in transactions.GroupBy(t => t.CurrentState))
                {
                    response.TransactionsByState.Add(group.Key ?? "UNKNOWN", group.Count());
                }

                // Bank distribution
                foreach (var group in transactions.GroupBy(t => t.BankCode))
                {
                    if (!string.IsNullOrEmpty(group.Key))
                    {
                        response.TransactionsByBank.Add(group.Key, group.Count());
                    }
                }

                // Calculate average resolution time for resolved transactions
                var resolvedTransactions = transactions
                    .Where(t => t.CurrentState == TxnStates.RESOLVED || t.CurrentState == TxnStates.CLOSED)
                    .Where(t => t.UpdatedAt.HasValue)
                    .ToList();

                if (resolvedTransactions.Any())
                {
                    response.AvgResolutionTimeMs = resolvedTransactions
                        .Average(t => (t.UpdatedAt!.Value - t.CreatedAt).TotalMilliseconds);
                }

                // SLA compliance rate
                if (transactions.Any())
                {
                    response.SlaComplianceRate = 1.0 - ((double)response.SlaBreaches / transactions.Count);
                }

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting ops metrics");
                throw new RpcException(new Status(StatusCode.Internal, $"Failed to get ops metrics: {ex.Message}"));
            }
        }

        #endregion

        #region Health Check

        public override async Task<HealthCheckResponse> HealthCheck(
            HealthCheckRequest request,
            ServerCallContext context)
        {
            try
            {
                var canConnect = await _dbContext.Database.CanConnectAsync(context.CancellationToken);

                var response = new HealthCheckResponse
                {
                    Status = canConnect ? "healthy" : "unhealthy",
                    Version = "1.0.0",
                    Timestamp = DateTime.UtcNow.ToString("o")
                };

                response.Dependencies.Add("database", canConnect ? "healthy" : "unhealthy");

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Health check failed");
                return new HealthCheckResponse
                {
                    Status = "unhealthy",
                    Version = "1.0.0",
                    Timestamp = DateTime.UtcNow.ToString("o")
                };
            }
        }

        #endregion

        #region Helper Methods

        private static bool IsValidTransition(string? fromState, string toState)
        {
            if (string.IsNullOrEmpty(fromState))
            {
                return toState == TxnStates.CREATED;
            }

            if (!_validTransitions.TryGetValue(fromState, out var validTargets))
            {
                return false;
            }

            return validTargets.Contains(toState);
        }

        private static string ComputeDedupeHash(string eventType, string koreId, string correlationId)
        {
            var input = $"{eventType}:{koreId}:{correlationId}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }

        private static TxnStateResponse MapToTxnStateResponse(TxnStateEntity entity)
        {
            return new TxnStateResponse
            {
                Id = entity.Id.ToString(),
                KoreId = entity.KoreId,
                CorrelationId = entity.CorrelationId.ToString(),
                CurrentState = entity.CurrentState ?? "",
                PreviousState = entity.PreviousState ?? "",
                StateEnteredAt = entity.StateEnteredAt.ToString("o"),
                TransactionId = entity.TransactionId ?? "",
                ProviderId = entity.ProviderId ?? "",
                ProviderReference = entity.ProviderReference ?? "",
                BankCode = entity.BankCode ?? "",
                BankReference = entity.BankReference ?? "",
                Uetr = entity.Uetr.HasValue ? entity.Uetr.Value.ToString() : "",
                Trn = entity.Trn ?? "",
                Amount = entity.Amount.HasValue ? entity.Amount.Value.ToString(CultureInfo.InvariantCulture) : "0",
                Currency = entity.Currency ?? "",
                BeneficiaryId = entity.BeneficiaryId ?? "",
                SourceVaultId = entity.SourceVaultId ?? "",
                EscalationLevel = entity.EscalationLevel,
                SlaDeadlineProviderAck = entity.SlaDeadlineProviderAck?.ToString("o") ?? "",
                SlaDeadlineBankCredit = entity.SlaDeadlineBankCredit?.ToString("o") ?? "",
                SlaDeadlineStatement = entity.SlaDeadlineStatement?.ToString("o") ?? "",
                SlaDeadlineResolution = entity.SlaDeadlineResolution?.ToString("o") ?? "",
                SlaBreached = entity.SlaBreached,
                SlaBreachType = entity.SlaBreachType ?? "",
                FreezeId = entity.FreezeId?.ToString() ?? "",
                KillSwitchId = entity.KillSwitchId?.ToString() ?? "",
                CaseId = entity.CaseId?.ToString() ?? "",
                TransitionCount = entity.TransitionCount,
                CreatedAt = entity.CreatedAt.ToString("o"),
                UpdatedAt = entity.UpdatedAt?.ToString("o") ?? ""
            };
        }

        private static EventResponse MapToEventResponse(EventInboxEntity entity)
        {
            return new EventResponse
            {
                Id = entity.Id.ToString(),
                EventId = entity.EventId.ToString(),
                EventType = entity.EventType,
                EventVersion = entity.EventVersion ?? "",
                KoreId = entity.KoreId ?? "",
                CorrelationId = entity.CorrelationId.ToString(),
                TimestampUtc = entity.TimestampUtc.ToString("o"),
                SourceSystem = entity.SourceSystem ?? "",
                SourceComponent = entity.SourceComponent ?? "",
                Severity = entity.Severity ?? "",
                StateHint = entity.StateHint ?? "",
                PayloadJson = entity.PayloadJson ?? "",
                Status = entity.Status ?? "",
                ProcessedAt = entity.ProcessedAt?.ToString("o") ?? "",
                ProcessingAttempts = entity.ProcessingAttempts,
                LastError = entity.LastError ?? "",
                DeadLettered = entity.DeadLettered
            };
        }

        private static BankProfileResponse MapToBankProfileResponse(BankProfileEntity entity)
        {
            return new BankProfileResponse
            {
                Id = entity.Id.ToString(),
                BankCode = entity.BankCode,
                BankName = entity.BankName,
                SwiftBic = entity.SwiftBic ?? "",
                CountryCode = entity.CountryCode ?? "",
                FeedType = entity.FeedType ?? "",
                FeedSource = entity.FeedSource ?? "",
                FeedPollingIntervalMinutes = entity.FeedPollingIntervalMinutes,
                SlaProviderAckMinutes = entity.SlaProviderAckMinutes,
                SlaBankCreditMinutes = entity.SlaBankCreditMinutes,
                SlaStatementMinutes = entity.SlaStatementMinutes,
                SlaResolutionMinutes = entity.SlaResolutionMinutes,
                CorrelationOrderJson = entity.CorrelationOrderJson ?? "",
                EscalationMatrixJson = entity.EscalationMatrixJson ?? "",
                CircuitBreakerEnabled = entity.CircuitBreakerEnabled,
                CircuitBreakerState = entity.CircuitBreakerState ?? "",
                CircuitBreakerFailureCount = entity.CircuitBreakerFailureCount,
                IsActive = entity.IsActive,
                CreatedAt = entity.CreatedAt.ToString("o"),
                UpdatedAt = entity.UpdatedAt?.ToString("o") ?? ""
            };
        }

        private static BankFeedCursorResponse MapToBankFeedCursorResponse(BankFeedCursorEntity entity)
        {
            return new BankFeedCursorResponse
            {
                Id = entity.Id.ToString(),
                BankCode = entity.BankCode ?? "",
                AccountNumber = entity.AccountNumber ?? "",
                FeedType = entity.FeedType ?? "",
                LastStatementDate = entity.LastStatementDate?.ToString("o") ?? "",
                LastStatementNumber = entity.LastStatementNumber ?? "",
                LastTransactionDate = entity.LastTransactionDate?.ToString("o") ?? "",
                LastClosingBalance = entity.LastClosingBalance?.ToString(CultureInfo.InvariantCulture) ?? "",
                CursorPosition = entity.CursorPosition ?? "",
                LastPollAt = entity.LastPollAt.ToString("o"),
                LastPollStatus = entity.LastPollStatus ?? "",
                ConsecutiveFailures = entity.ConsecutiveFailures,
                TotalStatementsProcessed = entity.TotalStatementsProcessed,
                TotalTransactionsProcessed = entity.TotalTransactionsProcessed,
                IsPaused = entity.IsPaused
            };
        }

        private static SentinelRuleResponse MapToSentinelRuleResponse(SentinelRuleEntity entity)
        {
            return new SentinelRuleResponse
            {
                Id = entity.Id.ToString(),
                RuleCode = entity.RuleCode,
                RuleName = entity.RuleName,
                RuleDescription = entity.RuleDescription ?? "",
                RuleCategory = entity.RuleCategory,
                RuleType = entity.RuleType,
                TriggerEventTypesJson = entity.TriggerEventTypesJson,
                ConditionExpression = entity.ConditionExpression,
                ActionType = entity.ActionType,
                ActionParametersJson = entity.ActionParametersJson ?? "",
                TargetState = entity.TargetState ?? "",
                Priority = entity.Priority,
                Severity = entity.Severity ?? "",
                RequiresApproval = entity.RequiresApproval,
                IsEnabled = entity.IsEnabled,
                ExecutionCount = entity.ExecutionCount,
                LastExecutedAt = entity.LastExecutedAt?.ToString("o") ?? "",
                CreatedAt = entity.CreatedAt.ToString("o"),
                UpdatedAt = entity.UpdatedAt?.ToString("o") ?? ""
            };
        }

        #endregion
    }
}
