using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text.Json;
using KoreNet.Common.Constants;
using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.API.Services;

public static class GbccTeamsEventMapper
{
    public static KoreNetEventDto? BuildTeamsEvent(string sourceQueue, JsonElement payload)
    {
        return sourceQueue switch
        {
            "gbcc-decision-events" => BuildDecisionEvent(payload),
            "gbcc-sentinel-commands" => BuildSentinelCommandEvent(payload),
            "gbcc-withdrawal-events" => BuildWithdrawalEvent(payload),
            "gbcc-regulator-dispatch-events" => BuildRegulatorDispatchEvent(payload),
            "gbcc-emergency-events" => BuildEmergencyEvent(payload),
            _ => null
        };
    }

    private static KoreNetEventDto BuildDecisionEvent(JsonElement payload)
    {
        var decisionId = GetString(payload, "DecisionId") ?? "GBCC-DECISION";
        var scope = GetString(payload, "Scope") ?? "SYSTEM";
        var triggerCondition = GetString(payload, "TriggerCondition") ?? "n/a";

        return BuildBaseEvent(
            eventType: TeamsConstants.EventTypes.GbccDecisionRegistered,
            severity: TeamsConstants.Severity.Info,
            correlationId: null,
            koreId: null,
            trn: decisionId,
            bank: "GBCC",
            amount: 0m,
            currency: string.Empty,
            timestamp: GetDateTimeOffset(payload, "Timestamp"),
            humanSummary: $"GBCC decision {decisionId} registered for scope {scope}.",
            nextAction: $"Review trigger condition '{triggerCondition}' and confirm downstream automation path.",
            milestone: "GBCC_DECISION_REGISTERED",
            tags: new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["scope"] = scope,
                ["triggerCondition"] = triggerCondition
            },
            sourceQueue: "gbcc-decision-events");
    }

    private static KoreNetEventDto BuildSentinelCommandEvent(JsonElement payload)
    {
        var commandId = GetString(payload, "CommandId") ?? "GBCC-COMMAND";
        var commandType = GetString(payload, "CommandType") ?? "UNKNOWN";
        var success = GetBoolean(payload, "Success");
        var koreIdText = GetString(payload, "KoreId");

        return BuildBaseEvent(
            eventType: TeamsConstants.EventTypes.GbccSentinelCommandIssued,
            severity: success == false ? TeamsConstants.Severity.Critical : TeamsConstants.Severity.Warn,
            correlationId: null,
            koreId: TryParseGuid(koreIdText),
            trn: commandId,
            bank: "GBCC",
            amount: 0m,
            currency: string.Empty,
            timestamp: GetDateTimeOffset(payload, "Timestamp"),
            humanSummary: $"GBCC issued Sentinel command {commandType} ({commandId}).",
            nextAction: success == false
                ? "Investigate failed GBCC command issuance and confirm Sentinel fallback handling."
                : "Confirm Sentinel executed the issued GBCC command and review the resulting state.",
            milestone: "GBCC_SENTINEL_COMMAND_ISSUED",
            tags: new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["commandType"] = commandType,
                ["success"] = (success ?? false).ToString()
            },
            sourceQueue: "gbcc-sentinel-commands");
    }

    private static KoreNetEventDto BuildWithdrawalEvent(JsonElement payload)
    {
        var withdrawalId = GetString(payload, "WithdrawalId") ?? "GBCC-WITHDRAWAL";
        var koreIdText = GetString(payload, "KoreId");
        var amount = GetDecimal(payload, "Amount") ?? 0m;
        var currency = GetString(payload, "Currency") ?? string.Empty;

        return BuildBaseEvent(
            eventType: TeamsConstants.EventTypes.GbccLiveWithdrawalExecuted,
            severity: TeamsConstants.Severity.Critical,
            correlationId: null,
            koreId: TryParseGuid(koreIdText),
            trn: withdrawalId,
            bank: "GBCC",
            amount: amount,
            currency: currency,
            timestamp: GetDateTimeOffset(payload, "Timestamp"),
            humanSummary: $"GBCC executed live withdrawal {withdrawalId} for {amount} {currency}.",
            nextAction: "Confirm destination funds movement and verify accountability records for the forced withdrawal.",
            milestone: "GBCC_LIVE_WITHDRAWAL_EXECUTED",
            tags: new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase),
            sourceQueue: "gbcc-withdrawal-events");
    }

    private static KoreNetEventDto BuildRegulatorDispatchEvent(JsonElement payload)
    {
        var dispatchId = GetString(payload, "DispatchId") ?? "GBCC-DISPATCH";
        var regulator = GetString(payload, "Regulator") ?? "UNKNOWN";
        var bankSwift = GetString(payload, "BankSwift") ?? "GBCC";

        return BuildBaseEvent(
            eventType: TeamsConstants.EventTypes.GbccRegulatorPackDispatched,
            severity: TeamsConstants.Severity.Critical,
            correlationId: null,
            koreId: null,
            trn: dispatchId,
            bank: bankSwift,
            amount: 0m,
            currency: string.Empty,
            timestamp: GetDateTimeOffset(payload, "Timestamp"),
            humanSummary: $"GBCC dispatched regulator pack {dispatchId} to {regulator} for bank {bankSwift}.",
            nextAction: "Verify regulator receipt path and attach the evidence bundle to the GBCC thread.",
            milestone: "GBCC_REGULATOR_PACK_DISPATCHED",
            tags: new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["regulator"] = regulator,
                ["bankSwift"] = bankSwift
            },
            sourceQueue: "gbcc-regulator-dispatch-events");
    }

    private static KoreNetEventDto BuildEmergencyEvent(JsonElement payload)
    {
        var holdId = GetString(payload, "HoldId") ?? "GBCC-HOLD";
        var reason = GetString(payload, "Reason") ?? "n/a";
        var scope = GetString(payload, "Scope") ?? "SYSTEM";

        return BuildBaseEvent(
            eventType: TeamsConstants.EventTypes.GbccEmergencyHoldActivated,
            severity: TeamsConstants.Severity.Critical,
            correlationId: null,
            koreId: null,
            trn: holdId,
            bank: "GBCC",
            amount: 0m,
            currency: string.Empty,
            timestamp: GetDateTimeOffset(payload, "Timestamp"),
            humanSummary: $"GBCC emergency hold {holdId} activated for scope {scope}.",
            nextAction: $"Acknowledge the emergency hold and validate that protection scope '{scope}' remains enforced until cleared. Reason: {reason}.",
            milestone: "GBCC_EMERGENCY_HOLD_ACTIVATED",
            tags: new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["scope"] = scope,
                ["reason"] = reason,
                ["expiresAt"] = GetString(payload, "ExpiresAt") ?? string.Empty
            },
            sourceQueue: "gbcc-emergency-events");
    }

    private static KoreNetEventDto BuildBaseEvent(
        string eventType,
        string severity,
        Guid? correlationId,
        Guid? koreId,
        string trn,
        string bank,
        decimal amount,
        string currency,
        DateTimeOffset timestamp,
        string humanSummary,
        string nextAction,
        string milestone,
        Dictionary<string, string> tags,
        string sourceQueue)
    {
        tags["domain"] = TeamsConstants.ChannelCategories.Gbcc;
        tags["channel"] = TeamsConstants.ChannelCategories.Gbcc;
        tags["sourceQueue"] = sourceQueue;
        tags["sourceSystem"] = "Common.Fabric.GBCC";

        return new KoreNetEventDto
        {
            EventType = eventType,
            Severity = severity,
            CorrelationId = correlationId ?? Guid.NewGuid(),
            KoreId = koreId,
            Trn = trn,
            Bank = bank,
            Amount = amount,
            Currency = currency,
            Timestamp = timestamp,
            Tags = tags,
            HumanSummary = humanSummary,
            NextAction = nextAction,
            CurrentMilestone = milestone,
            SourceSystem = "Common.Fabric.GBCC"
        };
    }

    private static string? GetString(JsonElement payload, string propertyName)
    {
        if (!payload.TryGetProperty(propertyName, out var property))
        {
            return null;
        }

        return property.ValueKind switch
        {
            JsonValueKind.String => property.GetString(),
            JsonValueKind.Number => property.GetRawText(),
            JsonValueKind.True => bool.TrueString,
            JsonValueKind.False => bool.FalseString,
            _ => property.GetRawText()
        };
    }

    private static bool? GetBoolean(JsonElement payload, string propertyName)
    {
        if (!payload.TryGetProperty(propertyName, out var property))
        {
            return null;
        }

        return property.ValueKind switch
        {
            JsonValueKind.True => true,
            JsonValueKind.False => false,
            JsonValueKind.String when bool.TryParse(property.GetString(), out var parsed) => parsed,
            _ => null
        };
    }

    private static decimal? GetDecimal(JsonElement payload, string propertyName)
    {
        if (!payload.TryGetProperty(propertyName, out var property))
        {
            return null;
        }

        if (property.ValueKind == JsonValueKind.Number && property.TryGetDecimal(out var decimalValue))
        {
            return decimalValue;
        }

        if (property.ValueKind == JsonValueKind.String &&
            decimal.TryParse(property.GetString(), NumberStyles.Any, CultureInfo.InvariantCulture, out var parsed))
        {
            return parsed;
        }

        return null;
    }

    private static DateTimeOffset GetDateTimeOffset(JsonElement payload, string propertyName)
    {
        if (!payload.TryGetProperty(propertyName, out var property))
        {
            return DateTimeOffset.UtcNow;
        }

        if (property.ValueKind == JsonValueKind.String &&
            DateTimeOffset.TryParse(property.GetString(), CultureInfo.InvariantCulture, DateTimeStyles.RoundtripKind, out var parsed))
        {
            return parsed;
        }

        return DateTimeOffset.UtcNow;
    }

    private static Guid? TryParseGuid(string? value)
        => Guid.TryParse(value, out var parsed) ? parsed : null;
}