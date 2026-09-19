using System.Text.Json;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Interface for processing Sentinel events.
/// </summary>
public interface IEventProcessor
{
    /// <summary>
    /// Processes an incoming event.
    /// </summary>
    /// <param name="eventEnvelope">The event envelope containing event data.</param>
    /// <returns>Processing result.</returns>
    Task<EventProcessingResult> ProcessEventAsync(EventEnvelope eventEnvelope);
}

/// <summary>
/// Event envelope structure matching the JSON schema.
/// </summary>
public class EventEnvelope
{
    public string EventId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public string EventVersion { get; set; } = "1.0";
    public DateTime TimestampUtc { get; set; }
    public string Source { get; set; } = string.Empty;
    public string Severity { get; set; } = "INFO";
    public string KoreId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string? StateHint { get; set; }
    public JsonElement? Payload { get; set; }
}

/// <summary>
/// Result of event processing.
/// </summary>
public class EventProcessingResult
{
    public bool Success { get; set; }
    public bool IsDuplicate { get; set; }
    public string? PreviousState { get; set; }
    public string? NewState { get; set; }
    public string? ErrorMessage { get; set; }
    public ActionResults? ActionResults { get; set; }
}

/// <summary>
/// Implementation of the event processor.
/// </summary>
public class EventProcessor : IEventProcessor
{
    private readonly IOpsControlPlaneClient _opsClient;
    private readonly IStateMachine _stateMachine;
    private readonly ISlaEngine _slaEngine;
    private readonly IActionMatrix _actionMatrix;
    private readonly ILogger<EventProcessor> _logger;

    public EventProcessor(
        IOpsControlPlaneClient opsClient,
        IStateMachine stateMachine,
        ISlaEngine slaEngine,
        IActionMatrix actionMatrix,
        ILogger<EventProcessor> logger)
    {
        _opsClient = opsClient;
        _stateMachine = stateMachine;
        _slaEngine = slaEngine;
        _actionMatrix = actionMatrix;
        _logger = logger;
    }

    public async Task<EventProcessingResult> ProcessEventAsync(EventEnvelope eventEnvelope)
    {
        _logger.LogInformation("Processing event {EventId} of type {EventType} for KoreId {KoreId}",
            eventEnvelope.EventId, eventEnvelope.EventType, eventEnvelope.KoreId);

        try
        {
            // Step 1: Check for duplicate event
            var dedupeResult = await _opsClient.CheckEventDedupeAsync(
                eventEnvelope.EventId,
                eventEnvelope.EventType,
                eventEnvelope.KoreId,
                eventEnvelope.CorrelationId);

            if (dedupeResult.IsDuplicate)
            {
                _logger.LogInformation("Event {EventId} is a duplicate, skipping", eventEnvelope.EventId);
                return new EventProcessingResult
                {
                    Success = true,
                    IsDuplicate = true
                };
            }

            // Step 2: Get current state
            var currentStateResponse = await _opsClient.GetTxnStateAsync(eventEnvelope.KoreId);
            var currentState = !string.IsNullOrEmpty(currentStateResponse.CurrentState) ? currentStateResponse.CurrentState : null;

            // Step 3: Determine target state
            var targetState = _stateMachine.GetTargetState(currentState ?? StateMachine.States.CREATED, eventEnvelope.EventType);

            if (targetState == null)
            {
                _logger.LogWarning("No valid transition from state {CurrentState} for event {EventType}",
                    currentState, eventEnvelope.EventType);

                // Record the event even if no transition
                await _opsClient.RecordEventAsync(
                    eventEnvelope.EventId,
                    eventEnvelope.EventType,
                    eventEnvelope.KoreId,
                    eventEnvelope.CorrelationId,
                    eventEnvelope.Payload?.ToString() ?? "{}");

                return new EventProcessingResult
                {
                    Success = true,
                    PreviousState = currentState,
                    NewState = currentState,
                    ErrorMessage = $"No valid transition from {currentState} for event {eventEnvelope.EventType}"
                };
            }

            // Step 4: Validate transition
            if (!_stateMachine.IsValidTransition(currentState, targetState))
            {
                _logger.LogError("Invalid transition from {CurrentState} to {TargetState} for event {EventType}",
                    currentState, targetState, eventEnvelope.EventType);

                return new EventProcessingResult
                {
                    Success = false,
                    PreviousState = currentState,
                    ErrorMessage = $"Invalid transition from {currentState} to {targetState}"
                };
            }

            // Step 5: Record the event
            await _opsClient.RecordEventAsync(
                eventEnvelope.EventId,
                eventEnvelope.EventType,
                eventEnvelope.KoreId,
                eventEnvelope.CorrelationId,
                eventEnvelope.Payload?.ToString() ?? "{}");

            // Step 6: Transition state
            var transitionResult = await _opsClient.TransitionStateAsync(
                eventEnvelope.KoreId,
                targetState,
                eventEnvelope.EventId,
                $"Event {eventEnvelope.EventType} received");

            if (!transitionResult.Success)
            {
                _logger.LogError("Failed to transition state for KoreId {KoreId}: {Error}",
                    eventEnvelope.KoreId, transitionResult.RejectionReason);

                return new EventProcessingResult
                {
                    Success = false,
                    PreviousState = currentState,
                    ErrorMessage = transitionResult.RejectionReason
                };
            }

            // Step 7: Execute action matrix
            var actionContext = new ActionContext
            {
                KoreId = eventEnvelope.KoreId,
                CorrelationId = eventEnvelope.CorrelationId,
                EventType = eventEnvelope.EventType,
                CurrentState = currentState ?? StateMachine.States.CREATED,
                NewState = targetState,
                EscalationLevel = 0
            };

            var actionResults = await _actionMatrix.ExecuteActionsAsync(actionContext);

            _logger.LogInformation("Event {EventId} processed successfully. State: {PreviousState} -> {NewState}",
                eventEnvelope.EventId, currentState, targetState);

            return new EventProcessingResult
            {
                Success = true,
                PreviousState = currentState,
                NewState = targetState,
                ActionResults = actionResults
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing event {EventId} for KoreId {KoreId}",
                eventEnvelope.EventId, eventEnvelope.KoreId);
            throw;
        }
    }
}
