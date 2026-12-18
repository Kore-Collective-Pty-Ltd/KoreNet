using Microsoft.Extensions.Logging;

namespace LogicApps.Core.Services;

/// <summary>SLA tracking, chase logic, and escalation for bank artifact requests.</summary>
public sealed class ArtifactChaseService
{
    private readonly ILogger<ArtifactChaseService> _logger;
    public ArtifactChaseService(ILogger<ArtifactChaseService> logger) => _logger = logger;

    public ChaseResult Chase(BankArtifactRequest request)
    {
        var now = DateTimeOffset.UtcNow;
        var timeRemaining = request.SlaDeadline - now;
        var isOverdue = timeRemaining.TotalHours <= 0;
        var isUrgent = !isOverdue && timeRemaining.TotalHours <= 24;

        string action;
        if (isOverdue)
        {
            action = "Escalate";
            _logger.LogWarning("Artifact request {RequestId} is OVERDUE for {Institution}. Escalating.",
                request.RequestId, request.InstitutionId);
        }
        else if (isUrgent)
        {
            action = "UrgentReminder";
            _logger.LogInformation("Artifact request {RequestId} due in {Hours:F1}h. Sending urgent reminder.",
                request.RequestId, timeRemaining.TotalHours);
        }
        else
        {
            action = "StandardReminder";
            _logger.LogInformation("Artifact request {RequestId} due in {Days:F1} days. Standard reminder.",
                request.RequestId, timeRemaining.TotalDays);
        }

        return new ChaseResult
        {
            RequestId = request.RequestId,
            Action = action,
            IsOverdue = isOverdue,
            TimeRemaining = timeRemaining,
            NextChaseAt = isOverdue ? now.AddHours(4) : isUrgent ? now.AddHours(8) : now.AddDays(1)
        };
    }
}

public sealed record ChaseResult
{
    public required string RequestId { get; init; }
    public required string Action { get; init; }
    public bool IsOverdue { get; init; }
    public TimeSpan TimeRemaining { get; init; }
    public DateTimeOffset NextChaseAt { get; init; }
}
