namespace KorePaymentMirror.Module.Events;

/// <summary>
/// Publishes payment-mirror lifecycle events to the KoreNet Common.Fabric MessageBus
/// (Azure Service Bus). Each event is fanned out to the canonical topic plus a set
/// of channel-specific topics consumed by:
/// <list type="bullet">
///   <item><description><c>korenet-payment-mirror-events</c> — canonical audit/analytics consumer</description></item>
///   <item><description><c>korenet-realtime-broadcast</c> — OmegaOmega portal SignalR fan-out (KoreNetHub IKoreNetHubClient.OnTransactionUpdate / OnSettlementUpdate / OnBlockchainEvent)</description></item>
///   <item><description><c>korenet-teams-events</c> — Teams.Integration.Module worker consuming <c>KoreNetEventDto</c> envelopes</description></item>
///   <item><description><c>korenet-teams-notifications</c> — legacy raw event fan-out retained for backward compatibility</description></item>
///   <item><description><c>korenet-fleet-events</c> — KORS / Sentinel / Hummingbird agent fleet listeners (AgentMemoryStore-backed)</description></item>
/// </list>
/// Publication is best-effort: failures are logged and audited but never block the
/// caller (mint/settle/redeem/proceeds operations must remain authoritative on the
/// chain regardless of off-chain notification availability).
/// </summary>
public interface IPaymentMirrorEventPublisher
{
    Task PublishAsync(PaymentMirrorEvent evt, CancellationToken ct = default);
}
