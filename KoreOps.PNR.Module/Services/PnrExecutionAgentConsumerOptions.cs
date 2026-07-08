using Microsoft.Extensions.Configuration;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Configuration for <see cref="PnrExecutionAgentConsumerService"/>. Bound from
/// the <c>PnrControlPlane:ExecutionAgent</c> section of <c>IConfiguration</c>.
///
/// The ExecutionAgent is the first consumer of <c>pnr.approval.approved</c>. It
/// is <b>fail-closed</b>: it delegates to the canonical, gated
/// <see cref="IPnrEmergencyPayrollOrchestrator.ExecutePaymentsAsync"/> executor
/// (which re-checks the kill-switch, dual approval and the MT199 acknowledgement
/// gate) and never moves money on its own. Defaults are conservative — the agent
/// only auto-triggers when execution is genuinely permitted; otherwise it defers.
/// </summary>
public sealed class PnrExecutionAgentConsumerOptions
{
    public const string ConfigSection = "PnrControlPlane:ExecutionAgent";

    /// <summary>Master switch for the consumer. When false the BackgroundService no-ops.</summary>
    public bool Enabled { get; init; } = true;

    /// <summary>
    /// Fully-qualified Service Bus namespace used for the plaintext error-routing
    /// sender (<c>korenet-payment-errors</c>). Preferred; used with Workload
    /// Identity / <see cref="Azure.Identity.DefaultAzureCredential"/>.
    /// </summary>
    public string? ServiceBusNamespaceFqdn { get; init; }

    /// <summary>
    /// Service Bus connection string fallback for the error-routing sender. Used
    /// only if <see cref="ServiceBusNamespaceFqdn"/> is empty. Never log this value.
    /// </summary>
    public string? ServiceBusConnectionString { get; init; }

    /// <summary>
    /// Queue/topic carrying <c>pnr.approval.approved</c> events. Defaults to the
    /// canonical topic name. If the deployment routes all PNR events through a hub
    /// queue (<c>PnrControlPlane:EventBusHubQueue</c>), set this to that queue —
    /// the agent filters by <c>EventType</c> so foreign events are ignored safely.
    /// </summary>
    public string ApprovalTopic { get; init; } = PnrTopicRegistry.ApprovalApproved;

    /// <summary>Plaintext error-routing topic. Doctrine: payment errors → korenet-payment-errors.</summary>
    public string PaymentErrorsTopic { get; init; } = "korenet-payment-errors";

    /// <summary>When true, a successful execution posts a Teams alert to <see cref="TeamsEventsTopic"/>.</summary>
    public bool PostTeamsOnSuccess { get; init; } = true;

    /// <summary>Teams alert topic (consumed by the Teams integration worker).</summary>
    public string TeamsEventsTopic { get; init; } = "korenet-teams-events";

    public static PnrExecutionAgentConsumerOptions FromConfiguration(IConfiguration config)
    {
        var section = config.GetSection(ConfigSection);

        return new PnrExecutionAgentConsumerOptions
        {
            Enabled = section.GetValue<bool?>("Enabled") ?? true,
            ServiceBusNamespaceFqdn = section["ServiceBusNamespaceFqdn"]
                ?? config["PnrControlPlane:ErrorConsumer:ServiceBusNamespaceFqdn"]
                ?? Environment.GetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN"),
            ServiceBusConnectionString = section["ServiceBusConnectionString"]
                ?? config["PnrControlPlane:ErrorConsumer:ServiceBusConnectionString"]
                ?? config["MessageBus:ServiceBusConnectionString"]
                ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING"),
            ApprovalTopic = section["ApprovalTopic"] ?? PnrTopicRegistry.ApprovalApproved,
            PaymentErrorsTopic = section["PaymentErrorsTopic"] ?? "korenet-payment-errors",
            PostTeamsOnSuccess = section.GetValue<bool?>("PostTeamsOnSuccess") ?? true,
            TeamsEventsTopic = section["TeamsEventsTopic"] ?? "korenet-teams-events",
        };
    }
}
