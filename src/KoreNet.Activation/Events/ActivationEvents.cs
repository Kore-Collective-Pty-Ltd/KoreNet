using KoreNet.Activation.Models;
using System.Security.Cryptography;

namespace KoreNet.Activation.Events;

/// <summary>
/// Base class for all activation events emitted to Service Bus
/// </summary>
public abstract class ActivationEventBase
{
    public string EventId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N");
    public string EventType { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public DateTime EmittedAtUtc { get; set; } = DateTime.UtcNow;
    public string Source { get; set; } = "KoreNet.Activation";
    public string Version { get; set; } = "7.7.7";
    public string? CorrelationId { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    public string AuditHash { get; set; } = string.Empty;
}

/// <summary>
/// Event emitted when activation starts (GENESIS_LOCKED -> ACTIVATION_PENDING)
/// </summary>
public class ActivationStartedEvent : ActivationEventBase
{
    public ActivationStartedEvent()
    {
        EventType = "Activation.Started";
    }

    public string ActivationId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public ActivationState PreviousState { get; set; } = ActivationState.GENESIS_LOCKED;
    public ActivationState CurrentState { get; set; } = ActivationState.ACTIVATION_PENDING;
    public string InitiatedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public bool RequiresHumanAck { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
}

/// <summary>
/// Event emitted when activation completes (ACTIVATION_PENDING -> ACTIVE)
/// </summary>
public class ActivationCompletedEvent : ActivationEventBase
{
    public ActivationCompletedEvent()
    {
        EventType = "Activation.Completed";
    }

    public string ActivationId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public ActivationState PreviousState { get; set; } = ActivationState.ACTIVATION_PENDING;
    public ActivationState CurrentState { get; set; } = ActivationState.ACTIVE;
    public string CompletedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
    public DateTime ActivatedAtUtc { get; set; }
    public bool PostingEnabled { get; set; } = true;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

/// <summary>
/// Event emitted when activation state changes
/// </summary>
public class ActivationStateChangedEvent : ActivationEventBase
{
    public ActivationStateChangedEvent()
    {
        EventType = "Activation.StateChanged";
    }

    public string ActivationId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public ActivationState PreviousState { get; set; }
    public ActivationState CurrentState { get; set; }
    public string TransitionedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public bool PostingEnabled { get; set; }
}

/// <summary>
/// Event emitted when activation fails
/// </summary>
public class ActivationFailedEvent : ActivationEventBase
{
    public ActivationFailedEvent()
    {
        EventType = "Activation.Failed";
    }

    public string EpochId { get; set; } = string.Empty;
    public ActivationState AttemptedFromState { get; set; }
    public ActivationState AttemptedToState { get; set; }
    public string ErrorCode { get; set; } = string.Empty;
    public string ErrorMessage { get; set; } = string.Empty;
    public string AttemptedBy { get; set; } = string.Empty;
}

/// <summary>
/// Event emitted when activation is suspended
/// </summary>
public class ActivationSuspendedEvent : ActivationEventBase
{
    public ActivationSuspendedEvent()
    {
        EventType = "Activation.Suspended";
    }

    public string ActivationId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public string SuspendedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public bool PostingDisabled { get; set; } = true;
}

/// <summary>
/// Event emitted when activation is deactivated
/// </summary>
public class ActivationDeactivatedEvent : ActivationEventBase
{
    public ActivationDeactivatedEvent()
    {
        EventType = "Activation.Deactivated";
    }

    public string ActivationId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public string DeactivatedBy { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public DateTime DeactivatedAtUtc { get; set; }
}
