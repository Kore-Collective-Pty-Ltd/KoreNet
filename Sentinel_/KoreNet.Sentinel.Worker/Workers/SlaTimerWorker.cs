using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Services;
using System.Security.Cryptography;

namespace KoreNet.Sentinel.Worker;

/// <summary>
/// Background worker that runs the SLA timer loop to detect breaches.
/// </summary>
public class SlaTimerWorker : BackgroundService
{
    private readonly IOpsControlPlaneClient _opsClient;
    private readonly IStateMachine _stateMachine;
    private readonly IActionMatrix _actionMatrix;
    private readonly SentinelOptions _options;
    private readonly ILogger<SlaTimerWorker> _logger;

    public SlaTimerWorker(
        IOpsControlPlaneClient opsClient,
        IStateMachine stateMachine,
        IActionMatrix actionMatrix,
        IOptions<SentinelOptions> options,
        ILogger<SlaTimerWorker> logger)
    {
        _opsClient = opsClient;
        _stateMachine = stateMachine;
        _actionMatrix = actionMatrix;
        _options = options.Value;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("SlaTimerWorker starting with interval {Interval}s", _options.SlaTimerIntervalSeconds);

        if (!_options.EnableSlaTimer)
        {
            _logger.LogWarning("SLA timer is disabled. Worker will not check for breaches.");
            return;
        }

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await CheckForSlaBreachesAsync(stoppingToken);
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in SLA timer loop");
            }

            await Task.Delay(TimeSpan.FromSeconds(_options.SlaTimerIntervalSeconds), stoppingToken);
        }

        _logger.LogInformation("SlaTimerWorker stopped");
    }

    private async Task CheckForSlaBreachesAsync(CancellationToken cancellationToken)
    {
        _logger.LogDebug("Checking for SLA breaches...");

        try
        {
            var breachesResponse = await _opsClient.GetPendingSlaBreachesAsync(_options.MaxEventsPerBatch);

            if (breachesResponse.Breaches.Count == 0)
            {
                _logger.LogDebug("No pending SLA breaches found");
                return;
            }

            _logger.LogInformation("Found {Count} pending SLA breaches", breachesResponse.Breaches.Count);

            foreach (var breach in breachesResponse.Breaches)
            {
                if (cancellationToken.IsCancellationRequested)
                    break;

                await ProcessSlaBreachAsync(breach);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking for SLA breaches");
        }
    }

    private async Task ProcessSlaBreachAsync(Fabric.Data.Protos.Ops.SlaBreachEntry breach)
    {
        _logger.LogInformation("Processing SLA breach for KoreId {KoreId}, type {BreachType}",
            breach.KoreId, breach.BreachType);

        try
        {
            // Get current state
            var stateResponse = await _opsClient.GetTxnStateAsync(breach.KoreId);
            if (string.IsNullOrEmpty(stateResponse.CurrentState))
            {
                _logger.LogWarning("Transaction state not found for KoreId {KoreId}", breach.KoreId);
                return;
            }

            var currentState = stateResponse.CurrentState;

            // Check if transition to ESCALATED is valid
            var targetState = StateMachine.States.ESCALATED;
            if (!_stateMachine.IsValidTransition(currentState, targetState))
            {
                _logger.LogDebug("Cannot escalate KoreId {KoreId} from state {CurrentState}", breach.KoreId, currentState);
                return;
            }

            // Generate event ID for the SLA breach
            var eventId = Guid.NewGuid().ToString();

            // Transition to ESCALATED state
            var transitionResult = await _opsClient.TransitionStateAsync(
                breach.KoreId,
                targetState,
                eventId,
                $"SLA breach: {breach.BreachType}");

            if (!transitionResult.Success)
            {
                _logger.LogError("Failed to escalate KoreId {KoreId}: {Error}",
                    breach.KoreId, transitionResult.RejectionReason);
                return;
            }

            // Record escalation
            await _opsClient.RecordEscalationAsync(
                breach.KoreId,
                breach.EscalationLevel,
                $"SLA breach: {breach.BreachType}",
                "SlaTimerWorker");

            // Execute action matrix for escalation
            var actionContext = new ActionContext
            {
                KoreId = breach.KoreId,
                CorrelationId = stateResponse.CorrelationId,
                EventType = StateMachine.Events.SlaBreach,
                CurrentState = currentState,
                NewState = targetState,
                EscalationLevel = breach.EscalationLevel,
                SlaBreachInfo = new SlaBreachInfo
                {
                    BreachType = breach.BreachType,
                    Deadline = DateTime.TryParse(breach.Deadline, out var deadline) ? deadline : DateTime.UtcNow,
                    BreachedAt = DateTime.UtcNow
                }
            };

            await _actionMatrix.ExecuteActionsAsync(actionContext);

            _logger.LogInformation("SLA breach processed for KoreId {KoreId}. State: {PreviousState} -> {NewState}",
                breach.KoreId, currentState, targetState);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing SLA breach for KoreId {KoreId}", breach.KoreId);
        }
    }
}
