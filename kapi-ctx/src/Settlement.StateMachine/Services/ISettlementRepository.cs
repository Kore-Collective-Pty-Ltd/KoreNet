using KoreNet.Settlement.StateMachine.Models;

namespace KoreNet.Settlement.StateMachine.Services;

public interface ISettlementRepository
{
    Task<SettlementRecord?> GetAsync(string id, CancellationToken ct = default);
    Task SaveAsync(SettlementRecord record, CancellationToken ct = default);
    Task<IReadOnlyList<SettlementRecord>> ListByStateAsync(SettlementState state, CancellationToken ct = default);
}
