using Microsoft.Extensions.Logging;

namespace Common.Fabric.Gating;

/// <summary>
/// Mode Enforcer for .NET services.
/// Enforces GENESIS_MODE, KRPT_MODE, and LICK_MODE across all execution paths.
/// </summary>
public interface IModeEnforcer
{
    bool ExecutionEnabled { get; }
    GenesisMode CurrentGenesisMode { get; }
    KrptMode CurrentKrptMode { get; }
    LickMode CurrentLickMode { get; }
    
    Task<ExecutionResult> ExecuteActionAsync(
        string actionType,
        object payload,
        Func<Task<object?>> actionFn,
        GateContext? context = null,
        string? tierHint = null);
    
    Task<ExecutionResult> AcknowledgeActionAsync(
        string actionId,
        string? approver = null,
        string? ackMethod = null,
        string? signature = null);
    
    Dictionary<string, GateAuthorizeResponse> GetPendingAcks();
}

public class ModeEnforcer : IModeEnforcer
{
    private readonly IGateClient _gateClient;
    private readonly IKeyVaultLickKeyProvider _keyProvider;
    private readonly ILogger<ModeEnforcer> _logger;
    
    private readonly GenesisMode _genesisMode;
    private readonly KrptMode _krptMode;
    private readonly LickMode _lickMode;
    private readonly bool _gateRequired;
    private readonly bool _humanAckRequired;
    private readonly string _requiredApprover;
    private readonly string _ackChannel;
    
    private bool _executionDisabled;
    private readonly Dictionary<string, GateAuthorizeResponse> _pendingAcks = new();

    public ModeEnforcer(
        IGateClient gateClient,
        IKeyVaultLickKeyProvider keyProvider,
        ILogger<ModeEnforcer> logger)
    {
        _gateClient = gateClient;
        _keyProvider = keyProvider;
        _logger = logger;
        
        // Read modes from environment
        _genesisMode = ParseGenesisMode(Environment.GetEnvironmentVariable("GENESIS_MODE") ?? "VALIDATE_ONLY");
        _krptMode = ParseKrptMode(Environment.GetEnvironmentVariable("KRPT_MODE") ?? "LISTEN_ONLY");
        _lickMode = ParseLickMode(Environment.GetEnvironmentVariable("LICK_MODE") ?? "VALIDATION_ONLY");
        
        _gateRequired = bool.TryParse(Environment.GetEnvironmentVariable("SENTINEL_GATE_REQUIRED"), out var gr) ? gr : true;
        _humanAckRequired = bool.TryParse(Environment.GetEnvironmentVariable("HUMAN_ACK_REQUIRED"), out var har) ? har : true;
        _requiredApprover = Environment.GetEnvironmentVariable("REQUIRED_HUMAN_APPROVER") ?? "Bryan Maiden";
        _ackChannel = Environment.GetEnvironmentVariable("HUMAN_ACK_CHANNEL") ?? "MANUAL_UI";
        
        // Check Key Vault availability
        CheckKeyVaultAvailability();
        
        _logger.LogInformation(
            "ModeEnforcer initialized: GENESIS_MODE={GenesisMode}, KRPT_MODE={KrptMode}, LICK_MODE={LickMode}, EXECUTION_DISABLED={ExecutionDisabled}",
            _genesisMode, _krptMode, _lickMode, _executionDisabled);
    }

    public bool ExecutionEnabled => !_executionDisabled;
    public GenesisMode CurrentGenesisMode => _genesisMode;
    public KrptMode CurrentKrptMode => _krptMode;
    public LickMode CurrentLickMode => _lickMode;

    private void CheckKeyVaultAvailability()
    {
        if (_genesisMode == GenesisMode.ExecuteWithHumanGate)
        {
            if (!_keyProvider.ExecutionEnabled)
            {
                _logger.LogCritical(
                    "EXECUTION DISABLED: Key Vault LICK key retrieval failed. All execution actions will be blocked.");
                _executionDisabled = true;
            }
        }
    }

    public async Task<ExecutionResult> ExecuteActionAsync(
        string actionType,
        object payload,
        Func<Task<object?>> actionFn,
        GateContext? context = null,
        string? tierHint = null)
    {
        _logger.LogInformation("ExecuteActionAsync called for {ActionType}", actionType);
        
        // Check if execution is disabled (Key Vault failure)
        if (_executionDisabled)
        {
            _logger.LogError("Execution blocked for {ActionType}: EXECUTION_DISABLED", actionType);
            return new ExecutionResult
            {
                Success = false,
                Error = "Execution disabled due to Key Vault failure (fail-closed)"
            };
        }
        
        // Check GENESIS_MODE
        if (_genesisMode == GenesisMode.DryRun)
        {
            _logger.LogInformation("DRY_RUN mode: {ActionType} would execute but is skipped", actionType);
            return new ExecutionResult
            {
                Success = true,
                SuppressedByPolicy = true,
                Error = "Action skipped (DRY_RUN mode)"
            };
        }
        
        if (_genesisMode == GenesisMode.ValidateOnly)
        {
            _logger.LogInformation("VALIDATE_ONLY mode: {ActionType} validated but not executed", actionType);
            return new ExecutionResult
            {
                Success = true,
                SuppressedByPolicy = true,
                Error = "Action validated only (VALIDATE_ONLY mode)"
            };
        }
        
        // Check KRPT_MODE for KRPT-fireable actions
        if (ActionTypes.IsKrptFireable(actionType))
        {
            if (_krptMode == KrptMode.ListenOnly)
            {
                _logger.LogInformation("KRPT LISTEN_ONLY: {ActionType} suppressed", actionType);
                return new ExecutionResult
                {
                    Success = true,
                    SuppressedByPolicy = true,
                    Error = "KRPT action suppressed (LISTEN_ONLY mode)"
                };
            }
        }
        
        // Check LICK_MODE for destructive actions
        if (ActionTypes.IsDestructive(actionType))
        {
            if (_lickMode == LickMode.ValidationOnly)
            {
                _logger.LogError("LICK VALIDATION_ONLY: {ActionType} blocked (destructive)", actionType);
                return new ExecutionResult
                {
                    Success = false,
                    Error = $"Destructive action {actionType} blocked (LICK_MODE=VALIDATION_ONLY)"
                };
            }
            
            // For FULL mode, verify Key Vault key is available
            var keyResult = await _keyProvider.GetLickKeyAsync(forExecution: true);
            if (!keyResult.Success)
            {
                _logger.LogError("LICK key unavailable for destructive action {ActionType}", actionType);
                return new ExecutionResult
                {
                    Success = false,
                    Error = $"LICK key unavailable for destructive action: {keyResult.Error}"
                };
            }
        }
        
        // Request gate authorization
        GateAuthorizeResponse? decision = null;
        if (_gateRequired)
        {
            try
            {
                decision = await _gateClient.AuthorizeAsync(actionType, payload, context, tierHint);
            }
            catch (GateAuthorizationException ex)
            {
                _logger.LogError(ex, "Gate authorization failed for {ActionType}", actionType);
                return new ExecutionResult
                {
                    Success = false,
                    Error = $"Gate authorization failed: {ex.Message}"
                };
            }
            
            // Handle decision
            if (decision.IsDenied)
            {
                _logger.LogWarning("Gate DENIED for {ActionType}: {Reason}", actionType, decision.Reason);
                return new ExecutionResult
                {
                    Success = false,
                    ActionId = decision.ActionId,
                    Decision = decision,
                    Error = $"Gate denied: {decision.Reason}"
                };
            }
            
            if (decision.RequiresAck)
            {
                _logger.LogInformation(
                    "Gate REQUIRE_ACK for {ActionType} (Tier {Tier}). ActionId: {ActionId}",
                    actionType, decision.Tier, decision.ActionId);
                
                _pendingAcks[decision.ActionId] = decision;
                
                if (_humanAckRequired)
                {
                    return new ExecutionResult
                    {
                        Success = false,
                        ActionId = decision.ActionId,
                        Decision = decision,
                        WaitingForAck = true,
                        Error = $"Tier {decision.Tier} action requires human ACK"
                    };
                }
            }
            
            _logger.LogInformation("Gate ALLOW for {ActionType}: executing", actionType);
        }
        
        // Execute the action
        try
        {
            var result = await actionFn();
            _logger.LogInformation("Action {ActionType} executed successfully", actionType);
            return new ExecutionResult
            {
                Success = true,
                ActionId = decision?.ActionId,
                Decision = decision,
                Result = result
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Action {ActionType} execution failed", actionType);
            return new ExecutionResult
            {
                Success = false,
                ActionId = decision?.ActionId,
                Decision = decision,
                Error = ex.Message
            };
        }
    }

    public async Task<ExecutionResult> AcknowledgeActionAsync(
        string actionId,
        string? approver = null,
        string? ackMethod = null,
        string? signature = null)
    {
        if (!_pendingAcks.TryGetValue(actionId, out var decision))
        {
            return new ExecutionResult
            {
                Success = false,
                Error = $"No pending ACK for action {actionId}"
            };
        }
        
        try
        {
            var ack = await _gateClient.AcknowledgeAsync(
                actionId,
                decision.DecisionToken,
                approver ?? _requiredApprover,
                ackMethod ?? _ackChannel,
                signature);
            
            if (ack.IsAllowed)
            {
                _pendingAcks.Remove(actionId);
                return new ExecutionResult
                {
                    Success = true,
                    ActionId = actionId,
                    Decision = decision,
                    Ack = ack
                };
            }
            
            return new ExecutionResult
            {
                Success = false,
                ActionId = actionId,
                Decision = decision,
                Error = "ACK denied"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ACK failed for {ActionId}", actionId);
            return new ExecutionResult
            {
                Success = false,
                ActionId = actionId,
                Decision = decision,
                Error = ex.Message
            };
        }
    }

    public Dictionary<string, GateAuthorizeResponse> GetPendingAcks() => new(_pendingAcks);

    private static GenesisMode ParseGenesisMode(string value) => value.ToUpperInvariant() switch
    {
        "EXECUTE_WITH_HUMAN_GATE" => GenesisMode.ExecuteWithHumanGate,
        "DRY_RUN" => GenesisMode.DryRun,
        _ => GenesisMode.ValidateOnly
    };

    private static KrptMode ParseKrptMode(string value) => value.ToUpperInvariant() switch
    {
        "ARMED" => KrptMode.Armed,
        _ => KrptMode.ListenOnly
    };

    private static LickMode ParseLickMode(string value) => value.ToUpperInvariant() switch
    {
        "FULL" => LickMode.Full,
        _ => LickMode.ValidationOnly
    };
}

public class ExecutionResult
{
    public bool Success { get; set; }
    public string? ActionId { get; set; }
    public GateAuthorizeResponse? Decision { get; set; }
    public GateAckResponse? Ack { get; set; }
    public object? Result { get; set; }
    public string? Error { get; set; }
    public bool SuppressedByPolicy { get; set; }
    public bool WaitingForAck { get; set; }
}
