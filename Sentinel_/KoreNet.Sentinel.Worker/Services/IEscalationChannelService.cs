using KoreNet.Sentinel.Worker.Models;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Interface for escalation channel services.
/// Each channel (Teams, Email, CRM, ServiceBus, Bank, KORS, GBCC) implements this interface.
/// </summary>
public interface IEscalationChannelService
{
    /// <summary>
    /// Channel name (Teams, Email, CRM, ServiceBus).
    /// </summary>
    string ChannelName { get; }

    /// <summary>
    /// Sends an escalation notification through this channel.
    /// </summary>
    Task<ChannelResult> SendEscalationAsync(EscalationPayload payload);

    /// <summary>
    /// Checks if this channel is configured and available.
    /// </summary>
    bool IsConfigured { get; }
}

/// <summary>
/// Payload for escalation notifications.
/// </summary>
public class EscalationPayload
{
    public Guid KoreId { get; set; }
    public string? TransferId { get; set; }
    public string Rail { get; set; } = string.Empty;
    public string Bank { get; set; } = string.Empty;
    public string? BeneficiaryName { get; set; }
    public string? BeneficiaryAccount { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateOnly ValueDate { get; set; }
    public int EscalationLevel { get; set; }
    public DateTime FirstCreditConfirmedAt { get; set; }
    public TimeSpan TimeSinceCreditConfirmed { get; set; }
    public string? Uetr { get; set; }
    public string? EftConfirmationId { get; set; }
    public string? CreditConfirmationId { get; set; }
    public string EscalationId { get; set; } = string.Empty;
    public DateTime EscalationTimestamp { get; set; }
}

/// <summary>
/// Teams webhook escalation channel.
/// </summary>
public interface ITeamsEscalationService : IEscalationChannelService
{
}

/// <summary>
/// Email (Microsoft Graph API) escalation channel.
/// </summary>
public interface IEmailEscalationService : IEscalationChannelService
{
}

/// <summary>
/// CRM case creation escalation channel.
/// </summary>
public interface ICrmEscalationService : IEscalationChannelService
{
}

/// <summary>
/// Service Bus message publishing escalation channel.
/// </summary>
public interface IServiceBusEscalationService : IEscalationChannelService
{
}

/// <summary>
/// Bank-specific escalation channel.
/// Publishes per-bank escalation messages to Service Bus partitioned by bank code.
/// </summary>
public interface IBankEscalationService : IEscalationChannelService
{
}

/// <summary>
/// KORS (KoreNet Orchestration & Readiness System) escalation channel.
/// Publishes escalation events for ops visibility and corridor health monitoring.
/// </summary>
public interface IKorsEscalationService : IEscalationChannelService
{
}

/// <summary>
/// GBCC (Global Bank Compliance & Control) escalation channel.
/// Publishes escalation events for per-bank automation and compliance decisions.
/// </summary>
public interface IGbccEscalationService : IEscalationChannelService
{
}
