using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Module.Data;
using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services;

/// <summary>
/// Production implementation of the escalation engine.
/// Manages escalation tasks, tier progression, and artifact generation.
/// Implements 6-tier escalation system per KoreNet Sentinel specification.
/// </summary>
public class EscalationEngine : IEscalationEngine
{
    private readonly SentinelDbContext _dbContext;
    private readonly IIncidentPackService _incidentPackService;
    private readonly ILogger<EscalationEngine> _logger;

    public EscalationEngine(
        SentinelDbContext dbContext,
        IIncidentPackService incidentPackService,
        ILogger<EscalationEngine> logger)
    {
        _dbContext = dbContext;
        _incidentPackService = incidentPackService;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task<EscalationTask> CreateEscalationTaskAsync(
        CreateEscalationTaskRequest request,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation(
            "Creating escalation task for transaction {TransactionId}, type {TaskType}, tier {Tier}",
            request.TransactionId, request.TaskType, request.EscalationTier);

        var task = new EscalationTask
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = request.TransactionId,
            TaskType = request.TaskType,
            Status = EscalationTaskStatus.PENDING,
            Severity = request.Severity,
            EscalationTier = request.EscalationTier,
            Description = request.Description,
            DueByUtc = request.DueByUtc,
            AssignedTo = request.AssignedTo,
            TargetEntity = request.TargetEntity,
            TargetContactEmail = request.TargetContactEmail,
            TriggerEvidenceId = request.TriggerEvidenceId,
            TriggerExpectedEvidenceId = request.TriggerExpectedEvidenceId,
            RequiresApproval = request.RequiresApproval,
            CorrelationId = request.CorrelationId,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.EscalationTasks.Add(task);
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation(
            "Created escalation task {TaskId} for transaction {TransactionId}",
            task.Id, request.TransactionId);

        return task;
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<EscalationTaskResult>> ProcessPendingTasksAsync(
        CancellationToken cancellationToken = default)
    {
        var results = new List<EscalationTaskResult>();

        var pendingTasks = await _dbContext.EscalationTasks
            .Include(t => t.Transaction)
            .Where(t => t.Status == EscalationTaskStatus.PENDING)
            .OrderBy(t => t.CreatedAt)
            .ToListAsync(cancellationToken);

        _logger.LogInformation("Processing {Count} pending escalation tasks", pendingTasks.Count);

        foreach (var task in pendingTasks)
        {
            try
            {
                var result = await ProcessTaskAsync(task, cancellationToken);
                results.Add(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing escalation task {TaskId}", task.Id);
                results.Add(new EscalationTaskResult
                {
                    TaskId = task.Id,
                    Success = false,
                    NewStatus = EscalationTaskStatus.FAILED,
                    ErrorMessage = ex.Message
                });
            }
        }

        return results;
    }

    private async Task<EscalationTaskResult> ProcessTaskAsync(
        EscalationTask task,
        CancellationToken cancellationToken)
    {
        // Check if task requires approval and hasn't been approved
        if (task.RequiresApproval && task.ApprovedBy == null)
        {
            task.Status = EscalationTaskStatus.AWAITING_APPROVAL;
            task.UpdatedAt = DateTime.UtcNow;
            await _dbContext.SaveChangesAsync(cancellationToken);

            return new EscalationTaskResult
            {
                TaskId = task.Id,
                Success = true,
                NewStatus = EscalationTaskStatus.AWAITING_APPROVAL
            };
        }

        task.Status = EscalationTaskStatus.IN_PROGRESS;
        task.StartedAt = DateTime.UtcNow;
        task.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync(cancellationToken);

        Guid? incidentPackId = null;

        // Process based on task type
        switch (task.TaskType)
        {
            case EscalationTaskType.GENERATE_INCIDENT_PACK:
                var pack = await _incidentPackService.GenerateIncidentPackAsync(
                    task.TransactionId,
                    task.EscalationTier,
                    cancellationToken);
                incidentPackId = pack.Id;
                task.IncidentPackId = pack.Id;
                break;

            case EscalationTaskType.TRACE_REQUEST:
                // Generate trace request pack
                await _incidentPackService.GenerateIncidentPackAsync(
                    task.TransactionId,
                    task.EscalationTier,
                    cancellationToken);
                break;

            case EscalationTaskType.BANK_ESCALATION:
            case EscalationTaskType.PROVIDER_ESCALATION:
                // Generate escalation pack (never auto-send, just prepare)
                var escalationPack = await _incidentPackService.GenerateIncidentPackAsync(
                    task.TransactionId,
                    task.EscalationTier,
                    cancellationToken);
                incidentPackId = escalationPack.Id;
                task.IncidentPackId = escalationPack.Id;
                break;

            case EscalationTaskType.OPS_REVIEW:
            case EscalationTaskType.COMPLIANCE_REVIEW:
            case EscalationTaskType.EXECUTIVE_ESCALATION:
            case EscalationTaskType.REGULATORY_PREP:
                // These require manual completion
                break;

            case EscalationTaskType.SEND_NOTIFICATION:
                // Notification handling would go here
                break;
        }

        task.Status = EscalationTaskStatus.COMPLETED;
        task.CompletedAt = DateTime.UtcNow;
        task.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation(
            "Completed escalation task {TaskId} for transaction {TransactionId}",
            task.Id, task.TransactionId);

        return new EscalationTaskResult
        {
            TaskId = task.Id,
            Success = true,
            NewStatus = EscalationTaskStatus.COMPLETED,
            IncidentPackId = incidentPackId
        };
    }

    /// <inheritdoc />
    public async Task<EscalationResult> EscalateToNextTierAsync(
        Guid transactionId,
        string reason,
        CancellationToken cancellationToken = default)
    {
        var transaction = await _dbContext.Transactions
            .FirstOrDefaultAsync(t => t.Id == transactionId, cancellationToken);

        if (transaction == null)
        {
            return new EscalationResult
            {
                Success = false,
                ErrorMessage = $"Transaction {transactionId} not found"
            };
        }

        var currentTier = transaction.EscalationTier;
        var nextTier = currentTier + 1;

        if (nextTier > 5)
        {
            return new EscalationResult
            {
                Success = false,
                PreviousTier = currentTier,
                NewTier = currentTier,
                ErrorMessage = "Already at maximum escalation tier (5)"
            };
        }

        var tierConfig = GetTierConfig(nextTier);

        // Check if human gate is required
        if (tierConfig.HumanGateRequired)
        {
            _logger.LogWarning(
                "Escalation to tier {Tier} requires human approval for transaction {TransactionId}",
                nextTier, transactionId);

            return new EscalationResult
            {
                Success = false,
                PreviousTier = currentTier,
                NewTier = currentTier,
                HumanGateRequired = true,
                ErrorMessage = $"Escalation to tier {nextTier} ({tierConfig.Name}) requires human approval from {tierConfig.RequiredActor}"
            };
        }

        _logger.LogInformation(
            "Escalating transaction {TransactionId} from tier {CurrentTier} to tier {NextTier}: {Reason}",
            transactionId, currentTier, nextTier, reason);

        // Update transaction tier
        transaction.EscalationTier = nextTier;
        transaction.UpdatedAt = DateTime.UtcNow;

        // Create escalation event
        var escalationEvent = new SentinelEvent
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transactionId,
            EventType = SentinelEventType.ESCALATION_TIER_CHANGED,
            Severity = nextTier >= 3 ? Severity.CRITICAL : Severity.HIGH,
            OccurredAt = DateTime.UtcNow,
            Description = $"Escalated from tier {currentTier} to tier {nextTier} ({tierConfig.Name}): {reason}",
            Actor = "SENTINEL_ESCALATION_ENGINE",
            CorrelationId = transaction.CorrelationId,
            KoreId = transaction.KoreId,
            EscalationTier = nextTier,
            EventDataJson = JsonSerializer.Serialize(new
            {
                previousTier = currentTier,
                newTier = nextTier,
                tierName = tierConfig.Name,
                reason = reason,
                actions = tierConfig.Actions
            }),
            EventHash = ComputeEventHash(transactionId, nextTier, DateTime.UtcNow),
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.SentinelEvents.Add(escalationEvent);

        // Create escalation task based on tier
        var taskType = GetTaskTypeForTier(nextTier);
        var task = new EscalationTask
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transactionId,
            TaskType = taskType,
            Status = EscalationTaskStatus.PENDING,
            Severity = nextTier >= 3 ? Severity.CRITICAL : Severity.HIGH,
            EscalationTier = nextTier,
            Description = $"Tier {nextTier} ({tierConfig.Name}) escalation: {reason}",
            DueByUtc = DateTime.UtcNow.AddHours(tierConfig.SlaHours),
            RequiresApproval = tierConfig.HumanGateRequired,
            CorrelationId = transaction.CorrelationId,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.EscalationTasks.Add(task);

        await _dbContext.SaveChangesAsync(cancellationToken);

        return new EscalationResult
        {
            Success = true,
            PreviousTier = currentTier,
            NewTier = nextTier,
            TaskId = task.Id,
            EventId = escalationEvent.Id,
            HumanGateRequired = false
        };
    }

    private EscalationTaskType GetTaskTypeForTier(int tier)
    {
        return tier switch
        {
            0 => EscalationTaskType.OPS_REVIEW,
            1 => EscalationTaskType.TRACE_REQUEST,
            2 => EscalationTaskType.GENERATE_INCIDENT_PACK,
            3 => EscalationTaskType.COMPLIANCE_REVIEW,
            4 => EscalationTaskType.EXECUTIVE_ESCALATION,
            5 => EscalationTaskType.REGULATORY_PREP,
            _ => EscalationTaskType.OPS_REVIEW
        };
    }

    /// <inheritdoc />
    public async Task<int> GetCurrentTierAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        var transaction = await _dbContext.Transactions
            .FirstOrDefaultAsync(t => t.Id == transactionId, cancellationToken);

        return transaction?.EscalationTier ?? 0;
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<EscalationTask>> GetTasksForTransactionAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        return await _dbContext.EscalationTasks
            .Where(t => t.TransactionId == transactionId)
            .OrderByDescending(t => t.CreatedAt)
            .ToListAsync(cancellationToken);
    }

    /// <inheritdoc />
    public async Task<EscalationTask> CompleteTaskAsync(
        Guid taskId,
        string completionNotes,
        CancellationToken cancellationToken = default)
    {
        var task = await _dbContext.EscalationTasks
            .FirstOrDefaultAsync(t => t.Id == taskId, cancellationToken);

        if (task == null)
        {
            throw new InvalidOperationException($"Escalation task {taskId} not found");
        }

        task.Status = EscalationTaskStatus.COMPLETED;
        task.CompletedAt = DateTime.UtcNow;
        task.CompletionNotes = completionNotes;
        task.UpdatedAt = DateTime.UtcNow;

        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation("Completed escalation task {TaskId}", taskId);

        return task;
    }

    /// <inheritdoc />
    public async Task<EscalationTask> ApproveTaskAsync(
        Guid taskId,
        string approvedBy,
        CancellationToken cancellationToken = default)
    {
        var task = await _dbContext.EscalationTasks
            .FirstOrDefaultAsync(t => t.Id == taskId, cancellationToken);

        if (task == null)
        {
            throw new InvalidOperationException($"Escalation task {taskId} not found");
        }

        if (task.Status != EscalationTaskStatus.AWAITING_APPROVAL)
        {
            throw new InvalidOperationException($"Task {taskId} is not awaiting approval");
        }

        task.ApprovedBy = approvedBy;
        task.ApprovedAt = DateTime.UtcNow;
        task.Status = EscalationTaskStatus.PENDING; // Back to pending for processing
        task.UpdatedAt = DateTime.UtcNow;

        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation("Approved escalation task {TaskId} by {ApprovedBy}", taskId, approvedBy);

        return task;
    }

    /// <inheritdoc />
    public EscalationTierConfig GetTierConfig(int tier)
    {
        return EscalationTierConfigs.GetConfig(tier);
    }

    private string ComputeEventHash(Guid transactionId, int tier, DateTime occurredAt)
    {
        var data = $"{transactionId}|ESCALATION|{tier}|{occurredAt:O}";
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }
}
