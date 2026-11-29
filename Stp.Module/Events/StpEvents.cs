using System.Text.Json.Serialization;
using KoreNet.Messaging.Models;
using Stp.Module.Models;

namespace Stp.Module.Events;

public static class StpTopics
{
    public const string StateTransitions = "stp-state-transitions";
    public const string SettlementResults = "stp-settlement-results";
    public const string ReconciliationResults = "stp-reconciliation-results";
    public const string OperationalErrors = "stp-operational-errors";
    public const string DeadLetter = "stp-dead-letter";
}

/// <summary>Published on every transfer state transition.</summary>
public sealed class StpStateTransitionEvent : KoreNetEvent
{
    public StpStateTransitionEvent()
    {
        Topic = StpTopics.StateTransitions;
        EventType = "StpStateTransition";
    }

    [JsonPropertyName("paymentId")] public string PaymentId { get; set; } = string.Empty;
    [JsonPropertyName("fromState")] public string FromState { get; set; } = string.Empty;
    [JsonPropertyName("toState")] public string ToState { get; set; } = string.Empty;
    [JsonPropertyName("rail")] public string? Rail { get; set; }
    [JsonPropertyName("provider")] public string? Provider { get; set; }
}

/// <summary>Published when USETTLE produces a settlement receipt.</summary>
public sealed class StpSettlementResultEvent : KoreNetEvent
{
    public StpSettlementResultEvent()
    {
        Topic = StpTopics.SettlementResults;
        EventType = "StpSettlementResult";
    }

    [JsonPropertyName("paymentId")] public string PaymentId { get; set; } = string.Empty;
    [JsonPropertyName("receiptId")] public string ReceiptId { get; set; } = string.Empty;
    [JsonPropertyName("rail")] public string Rail { get; set; } = string.Empty;
    [JsonPropertyName("provider")] public string Provider { get; set; } = string.Empty;
    [JsonPropertyName("externalReference")] public string ExternalReference { get; set; } = string.Empty;
    [JsonPropertyName("koreLedgerEntryId")] public string KoreLedgerEntryId { get; set; } = string.Empty;
    [JsonPropertyName("finalityLevel")] public string FinalityLevel { get; set; } = string.Empty;
    [JsonPropertyName("dltAnchor")] public string? DltAnchor { get; set; }
}

/// <summary>Published after each reconciliation run.</summary>
public sealed class StpReconciliationResultEvent : KoreNetEvent
{
    public StpReconciliationResultEvent()
    {
        Topic = StpTopics.ReconciliationResults;
        EventType = "StpReconciliationResult";
    }

    [JsonPropertyName("paymentId")] public string PaymentId { get; set; } = string.Empty;
    [JsonPropertyName("passed")] public bool Passed { get; set; }
    [JsonPropertyName("unexplainedVariance")] public decimal UnexplainedVariance { get; set; }
    [JsonPropertyName("mismatches")] public List<string> Mismatches { get; set; } = new();
}

/// <summary>Published for deterministic exceptions and operational errors.</summary>
public sealed class StpOperationalErrorEvent : KoreNetEvent
{
    public StpOperationalErrorEvent()
    {
        Topic = StpTopics.OperationalErrors;
        EventType = "StpOperationalError";
    }

    [JsonPropertyName("paymentId")] public string? PaymentId { get; set; }
    [JsonPropertyName("code")] public string Code { get; set; } = string.Empty;
    [JsonPropertyName("detail")] public string Detail { get; set; } = string.Empty;
    [JsonPropertyName("rail")] public string? Rail { get; set; }
    [JsonPropertyName("provider")] public string? Provider { get; set; }
}
