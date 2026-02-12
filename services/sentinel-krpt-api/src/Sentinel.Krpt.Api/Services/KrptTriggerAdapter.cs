using System.Text.Json;
using Sentinel.Krpt.Api.Config;
using Sentinel.Krpt.Api.Models;
using System.Security.Cryptography;

namespace Sentinel.Krpt.Api.Services;

public interface IKrptTriggerAdapter
{
    Task<CaseActionResponse> ProcessTriggerAsync(KrptTriggerEvent triggerEvent, CancellationToken ct = default);
    KrptTriggerConfig? FindMatchingTrigger(KrptTriggerEvent triggerEvent);
}

public sealed class KrptTriggerEvent
{
    public string Event { get; set; } = string.Empty;
    public string Source { get; set; } = string.Empty;
    public string? KoreId { get; set; }
    public int? CurrentTier { get; set; }
    public string? LastResponseClassification { get; set; }
    public string? TimerEvent { get; set; }
    public string? RequestedAction { get; set; }
    public string? Actor { get; set; }
    public decimal? Amount { get; set; }
    public string? AckStatus { get; set; }
    public Dictionary<string, object>? Metadata { get; set; }
}

public sealed class KrptTriggerAdapter : IKrptTriggerAdapter
{
    private readonly ILogger<KrptTriggerAdapter> _logger;
    private readonly MergedSentinelConfig _config;
    private readonly IEscalationCaseStore _caseStore;
    private readonly IEscalationStateMachine _stateMachine;

    public KrptTriggerAdapter(
        ILogger<KrptTriggerAdapter> logger,
        MergedSentinelConfig config,
        IEscalationCaseStore caseStore,
        IEscalationStateMachine stateMachine)
    {
        _logger = logger;
        _config = config;
        _caseStore = caseStore;
        _stateMachine = stateMachine;
    }

    public async Task<CaseActionResponse> ProcessTriggerAsync(KrptTriggerEvent triggerEvent, CancellationToken ct = default)
    {
        _logger.LogInformation("Processing KRPT trigger: {Event} from {Source} for KoreId {KoreId}",
            triggerEvent.Event, triggerEvent.Source, triggerEvent.KoreId);

        var matchingTrigger = FindMatchingTrigger(triggerEvent);
        if (matchingTrigger == null)
        {
            _logger.LogWarning("No matching trigger found for event {Event} from {Source}",
                triggerEvent.Event, triggerEvent.Source);

            return new CaseActionResponse
            {
                Success = false,
                KoreId = triggerEvent.KoreId ?? string.Empty,
                Error = $"No matching trigger found for event {triggerEvent.Event} from {triggerEvent.Source}"
            };
        }

        _logger.LogInformation("Matched trigger: {TriggerName}", matchingTrigger.Name);

        var escalationCase = await GetOrCreateCaseAsync(triggerEvent, ct);
        if (escalationCase == null)
        {
            return new CaseActionResponse
            {
                Success = false,
                KoreId = triggerEvent.KoreId ?? string.Empty,
                Error = "Failed to get or create escalation case"
            };
        }

        var action = matchingTrigger.Then.Input.Action;
        var request = new CaseActionRequest
        {
            KoreId = escalationCase.KoreId,
            Action = action,
            TargetTier = matchingTrigger.Then.Input.Tier,
            Actor = triggerEvent.Actor,
            ResponseClassification = triggerEvent.LastResponseClassification,
            Metadata = triggerEvent.Metadata
        };

        CaseActionResponse response;

        if (action == "MARK_READY_FOR_SUBMISSION" && triggerEvent.Actor != null)
        {
            var humanAckRequest = new HumanAckRequest
            {
                KoreId = escalationCase.KoreId,
                Actor = triggerEvent.Actor,
                RequestedAction = triggerEvent.RequestedAction ?? "AUTHORIZE_REGULATORY_SUBMISSION",
                Timestamp = DateTime.UtcNow
            };

            var humanAckResponse = _stateMachine.ProcessHumanAck(escalationCase, humanAckRequest);

            response = new CaseActionResponse
            {
                Success = humanAckResponse.Success,
                KoreId = humanAckResponse.KoreId,
                NewState = humanAckResponse.NewState ?? escalationCase.State,
                NewTier = escalationCase.Tier,
                Error = humanAckResponse.Error,
                EventId = humanAckResponse.EventId
            };
        }
        else
        {
            response = _stateMachine.ProcessAction(escalationCase, request);
        }

        if (response.Success)
        {
            await _caseStore.SaveAsync(escalationCase, ct);
            _logger.LogInformation("Successfully processed trigger {TriggerName} for case {KoreId}. New state: {State}",
                matchingTrigger.Name, escalationCase.KoreId, response.NewState);
        }
        else
        {
            _logger.LogWarning("Failed to process trigger {TriggerName} for case {KoreId}: {Error}",
                matchingTrigger.Name, escalationCase.KoreId, response.Error);
        }

        return response;
    }

    public KrptTriggerConfig? FindMatchingTrigger(KrptTriggerEvent triggerEvent)
    {
        foreach (var trigger in _config.KrptTriggers.Krpt.Triggers)
        {
            if (!string.Equals(trigger.When.Event, triggerEvent.Event, StringComparison.OrdinalIgnoreCase))
                continue;

            if (!string.Equals(trigger.When.Source, triggerEvent.Source, StringComparison.OrdinalIgnoreCase))
                continue;

            if (EvaluateConditions(trigger.When.Conditions, triggerEvent))
                return trigger;
        }

        return null;
    }

    private bool EvaluateConditions(List<KrptConditionConfig> conditions, KrptTriggerEvent triggerEvent)
    {
        foreach (var condition in conditions)
        {
            if (condition.Any != null && condition.Any.Count > 0)
            {
                var anyMatch = condition.Any.Any(c => EvaluateSingleCondition(c, triggerEvent));
                if (!anyMatch)
                    return false;
            }
            else
            {
                if (!EvaluateSingleCondition(condition, triggerEvent))
                    return false;
            }
        }

        return true;
    }

    private bool EvaluateSingleCondition(KrptConditionConfig condition, KrptTriggerEvent triggerEvent)
    {
        if (string.IsNullOrEmpty(condition.Field) || string.IsNullOrEmpty(condition.Op))
            return true;

        var fieldValue = GetFieldValue(condition.Field, triggerEvent);

        return condition.Op switch
        {
            "==" => CompareEqual(fieldValue, condition.Value),
            "!=" => !CompareEqual(fieldValue, condition.Value),
            ">" => CompareGreaterThan(fieldValue, condition.Value),
            "<" => CompareLessThan(fieldValue, condition.Value),
            ">=" => CompareGreaterThan(fieldValue, condition.Value) || CompareEqual(fieldValue, condition.Value),
            "<=" => CompareLessThan(fieldValue, condition.Value) || CompareEqual(fieldValue, condition.Value),
            "exists" => fieldValue != null,
            "not_exists" => fieldValue == null,
            _ => true
        };
    }

    private object? GetFieldValue(string field, KrptTriggerEvent triggerEvent)
    {
        return field.ToLowerInvariant() switch
        {
            "kore_id" => triggerEvent.KoreId,
            "current_tier" => triggerEvent.CurrentTier,
            "last_response_classification" => triggerEvent.LastResponseClassification,
            "timer_event" => triggerEvent.TimerEvent,
            "requested_action" => triggerEvent.RequestedAction,
            "actor" => triggerEvent.Actor,
            "amount" => triggerEvent.Amount,
            "ack_status" => triggerEvent.AckStatus,
            _ => triggerEvent.Metadata?.GetValueOrDefault(field)
        };
    }

    private static bool CompareEqual(object? fieldValue, object? conditionValue)
    {
        if (fieldValue == null && conditionValue == null)
            return true;
        if (fieldValue == null || conditionValue == null)
            return false;

        if (fieldValue is JsonElement jsonElement)
        {
            fieldValue = jsonElement.ValueKind switch
            {
                JsonValueKind.String => jsonElement.GetString(),
                JsonValueKind.Number => jsonElement.GetDecimal(),
                JsonValueKind.True => true,
                JsonValueKind.False => false,
                _ => jsonElement.ToString()
            };
        }

        if (conditionValue is JsonElement condJsonElement)
        {
            conditionValue = condJsonElement.ValueKind switch
            {
                JsonValueKind.String => condJsonElement.GetString(),
                JsonValueKind.Number => condJsonElement.GetDecimal(),
                JsonValueKind.True => true,
                JsonValueKind.False => false,
                _ => condJsonElement.ToString()
            };
        }

        var fieldStr = fieldValue?.ToString();
        var condStr = conditionValue?.ToString();
        if (fieldStr == null || condStr == null)
            return false;
        return fieldStr.Equals(condStr, StringComparison.OrdinalIgnoreCase);
    }

    private static bool CompareGreaterThan(object? fieldValue, object? conditionValue)
    {
        if (fieldValue == null || conditionValue == null)
            return false;

        if (decimal.TryParse(fieldValue.ToString(), out var fieldDecimal) &&
            decimal.TryParse(conditionValue.ToString(), out var condDecimal))
        {
            return fieldDecimal > condDecimal;
        }

        return false;
    }

    private static bool CompareLessThan(object? fieldValue, object? conditionValue)
    {
        if (fieldValue == null || conditionValue == null)
            return false;

        if (decimal.TryParse(fieldValue.ToString(), out var fieldDecimal) &&
            decimal.TryParse(conditionValue.ToString(), out var condDecimal))
        {
            return fieldDecimal < condDecimal;
        }

        return false;
    }

    private async Task<EscalationCase?> GetOrCreateCaseAsync(KrptTriggerEvent triggerEvent, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(triggerEvent.KoreId))
        {
            _logger.LogWarning("Cannot create case without KoreId");
            return null;
        }

        var existingCase = await _caseStore.GetByKoreIdAsync(triggerEvent.KoreId, ct);
        if (existingCase != null)
        {
            if (triggerEvent.CurrentTier.HasValue)
                existingCase.Tier = triggerEvent.CurrentTier.Value;

            return existingCase;
        }

        var newCase = new EscalationCase
        {
            KoreId = triggerEvent.KoreId,
            CorrelationId = triggerEvent.Metadata?.GetValueOrDefault("correlation_id")?.ToString() ?? triggerEvent.KoreId,
            Bank = triggerEvent.Metadata?.GetValueOrDefault("bank")?.ToString() ?? "Unknown",
            Channel = triggerEvent.Metadata?.GetValueOrDefault("channel")?.ToString() ?? "Unknown",
            Amount = triggerEvent.Amount ?? 0,
            Currency = triggerEvent.Metadata?.GetValueOrDefault("currency")?.ToString() ?? "USD",
            ValueDate = DateTime.UtcNow,
            PostedAt = DateTime.UtcNow,
            LedgerHash = triggerEvent.Metadata?.GetValueOrDefault("ledger_hash")?.ToString() ?? GenerateLedgerHash(),
            AckStatus = Enum.TryParse<AckStatus>(triggerEvent.AckStatus, true, out var ackStatus) ? ackStatus : AckStatus.ACK_MISSING,
            Tier = triggerEvent.CurrentTier ?? 0,
            State = CaseState.TIER_0_OBSERVATION,
            TierEnteredAt = DateTime.UtcNow,
            Materiality = DetermineMateriality(triggerEvent.Amount ?? 0),
            Owner = "sentinel-system",
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };

        newCase.SlaDeadlineAt = _stateMachine.CalculateSlaDeadline(newCase, newCase.Tier);

        await _caseStore.SaveAsync(newCase, ct);
        _logger.LogInformation("Created new escalation case {KoreId}", newCase.KoreId);

        return newCase;
    }

    private static Materiality DetermineMateriality(decimal amount)
    {
        return amount switch
        {
            >= 1000000 => Materiality.HIGH,
            >= 100000 => Materiality.MEDIUM,
            _ => Materiality.LOW
        };
    }

    private static string GenerateLedgerHash()
    {
        using var sha256 = System.Security.Cryptography.SHA256.Create();
        var bytes = System.Text.Encoding.UTF8.GetBytes($"{DateTime.UtcNow:O}-{new Guid(RandomNumberGenerator.GetBytes(16))}");
        var hash = sha256.ComputeHash(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}
