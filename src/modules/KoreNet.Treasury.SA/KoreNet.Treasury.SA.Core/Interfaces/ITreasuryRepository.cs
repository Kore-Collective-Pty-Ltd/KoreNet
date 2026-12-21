using KoreNet.Treasury.SA.Core.Entities;
using KoreNet.Treasury.SA.Core.Enums;

namespace KoreNet.Treasury.SA.Core.Interfaces;

public interface ILiquidityStateRepository
{
    Task<LiquidityState?> GetByBankAndRailAsync(string bank, PasaRailType rail, CancellationToken ct = default);
    Task<IReadOnlyList<LiquidityState>> GetAllAsync(CancellationToken ct = default);
    Task AddAsync(LiquidityState state, CancellationToken ct = default);
    Task UpdateAsync(LiquidityState entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IPrefundingEventRepository
{
    Task<IReadOnlyList<PrefundingEvent>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task AddAsync(PrefundingEvent evt, CancellationToken ct = default);
    Task UpdateAsync(PrefundingEvent entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}
