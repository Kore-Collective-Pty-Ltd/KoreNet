using KoreNet.Bankserv.SA.Core.Events;

namespace KoreNet.Bankserv.SA.Integration;

public interface IBankservEventPublisher
{
    Task PublishFileProcessedAsync(BankservFileProcessedEvent evt, CancellationToken ct = default);
    Task PublishReturnReceivedAsync(BankservReturnReceivedEvent evt, CancellationToken ct = default);
    Task PublishSettlementConfirmedAsync(BankservSettlementConfirmedEvent evt, CancellationToken ct = default);
}
