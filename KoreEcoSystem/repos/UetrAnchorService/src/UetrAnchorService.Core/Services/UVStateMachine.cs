using UetrAnchorService.Core.Models;
using Microsoft.Extensions.Logging;

namespace UetrAnchorService.Core.Services;

public sealed class UVStateMachine
{
    private readonly ILogger<UVStateMachine> _logger;

    private static readonly Dictionary<UVState, UVState[]> ValidTransitions = new()
    {
        [UVState.NOT_VISIBLE] = new[] { UVState.VISIBLE },
        [UVState.VISIBLE] = new[] { UVState.DEPENDABLE },
        [UVState.DEPENDABLE] = new[] { UVState.AVAILABLE },
        [UVState.AVAILABLE] = new[] { UVState.SPENDABLE },
        [UVState.SPENDABLE] = new[] { UVState.SETTLED },
        [UVState.SETTLED] = new[] { UVState.AUDITED },
        [UVState.AUDITED] = new[] { UVState.ARCHIVED },
        [UVState.ARCHIVED] = Array.Empty<UVState>()
    };

    public UVStateMachine(ILogger<UVStateMachine> logger) => _logger = logger;

    public UetrRecord Transition(UetrRecord record, UVState targetState, string evidence, string auditEventId)
    {
        if (!ValidTransitions.TryGetValue(record.CurrentState, out var allowed) || !allowed.Contains(targetState))
        {
            _logger.LogCritical("Invalid UV transition: {Uetr} from {From} to {To}. FAIL CLOSED.",
                record.Uetr, record.CurrentState, targetState);
            throw new InvalidOperationException(
                $"Invalid UV transition from {record.CurrentState} to {targetState}. " +
                "No progression without confirmed evidence + audit append.");
        }

        if (string.IsNullOrEmpty(evidence))
        {
            throw new InvalidOperationException("UV transition requires confirmed evidence. Fail closed.");
        }

        if (string.IsNullOrEmpty(auditEventId))
        {
            throw new InvalidOperationException("UV transition requires audit append. Fail closed.");
        }

        var transition = new UVTransition
        {
            FromState = record.CurrentState,
            ToState = targetState,
            Evidence = evidence,
            AuditEventId = auditEventId
        };

        var history = new List<UVTransition>(record.TransitionHistory) { transition };

        _logger.LogInformation("UV transition: {Uetr} {From} -> {To}", record.Uetr, record.CurrentState, targetState);

        return record with
        {
            CurrentState = targetState,
            LastTransitionAt = DateTimeOffset.UtcNow,
            TransitionHistory = history
        };
    }
}
