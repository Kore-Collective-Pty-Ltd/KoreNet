using Microsoft.Extensions.Configuration;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Configuration for <see cref="PnrErrorBusConsumerService"/>. Bound from the
/// <c>PnrControlPlane:ErrorConsumer</c> section of <c>IConfiguration</c>.
///
/// Defaults are conservative on purpose: <c>AutoArmKillSwitchOnFlood</c> is
/// FALSE so that a misclassified flood does not auto-halt production without
/// an operator explicitly opting in.
/// </summary>
public sealed class PnrErrorBusConsumerOptions
{
    public const string ConfigSection = "PnrControlPlane:ErrorConsumer";

    /// <summary>Master switch for the consumer. When false the BackgroundService no-ops.</summary>
    public bool Enabled { get; init; } = true;

    /// <summary>
    /// Fully-qualified Service Bus namespace (preferred, used with Workload
    /// Identity / <see cref="Azure.Identity.DefaultAzureCredential"/>).
    /// </summary>
    public string? ServiceBusNamespaceFqdn { get; init; }

    /// <summary>
    /// Service Bus connection string fallback. Used only if FQDN is empty.
    /// Never log this value.
    /// </summary>
    public string? ServiceBusConnectionString { get; init; }

    public string PaymentErrorsTopic { get; init; } = "korenet-payment-errors";
    public string SettlementErrorsTopic { get; init; } = "korenet-settlement-errors";

    /// <summary>Shared subscription name on both topics. Must exist on the Service Bus side.</summary>
    public string SubscriptionName { get; init; } = "pnr-error-consumer";

    /// <summary>Number of CRITICAL events within the window that triggers a flood condition.</summary>
    public int CriticalFloodThreshold { get; init; } = 3;

    /// <summary>Sliding-window size in seconds for flood detection.</summary>
    public int CriticalFloodWindowSeconds { get; init; } = 300;

    /// <summary>
    /// When true, a flood condition auto-arms the kill-switch.
    /// Defaults to FALSE so operators opt in explicitly.
    /// </summary>
    public bool AutoArmKillSwitchOnFlood { get; init; }

    /// <summary>Actor name used when auto-arming the kill-switch.</summary>
    public string? AutoArmActor { get; init; } = "PnrErrorBusConsumerService";

    public static PnrErrorBusConsumerOptions FromConfiguration(IConfiguration config)
    {
        var section = config.GetSection(ConfigSection);

        return new PnrErrorBusConsumerOptions
        {
            Enabled = section.GetValue<bool?>("Enabled") ?? true,
            ServiceBusNamespaceFqdn = section["ServiceBusNamespaceFqdn"]
                ?? Environment.GetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN"),
            ServiceBusConnectionString = section["ServiceBusConnectionString"]
                ?? config["MessageBus:ServiceBusConnectionString"]
                ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING"),
            PaymentErrorsTopic = section["PaymentErrorsTopic"] ?? "korenet-payment-errors",
            SettlementErrorsTopic = section["SettlementErrorsTopic"] ?? "korenet-settlement-errors",
            SubscriptionName = section["SubscriptionName"] ?? "pnr-error-consumer",
            CriticalFloodThreshold = section.GetValue<int?>("CriticalFloodThreshold") ?? 3,
            CriticalFloodWindowSeconds = section.GetValue<int?>("CriticalFloodWindowSeconds") ?? 300,
            AutoArmKillSwitchOnFlood = section.GetValue<bool?>("AutoArmKillSwitchOnFlood") ?? false,
            AutoArmActor = section["AutoArmActor"] ?? "PnrErrorBusConsumerService",
        };
    }
}
