using KoreNet.Bankserv.SA.Core.Entities;

namespace KoreNet.Bankserv.SA.Core.Interfaces;

public interface IBankservFileRepository
{
    Task<BankservFile?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<BankservFile?> GetByChecksumAsync(string checksum, CancellationToken ct = default);
    Task AddAsync(BankservFile file, CancellationToken ct = default);
    Task UpdateAsync(BankservFile entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IBankservBatchRepository
{
    Task<BankservBatch?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task AddAsync(BankservBatch batch, CancellationToken ct = default);
    Task UpdateAsync(BankservBatch entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IBankservItemRepository
{
    Task<BankservItem?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<BankservItem?> GetByMatchKeyAsync(string matchKey, CancellationToken ct = default);
    Task AddAsync(BankservItem item, CancellationToken ct = default);
    Task AddRangeAsync(IEnumerable<BankservItem> items, CancellationToken ct = default);
    Task UpdateAsync(BankservItem entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IBankservReturnRepository
{
    Task<BankservReturn?> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task<IReadOnlyList<BankservReturn>> GetByItemIdAsync(Guid itemId, CancellationToken ct = default);
    Task AddAsync(BankservReturn ret, CancellationToken ct = default);
    Task UpdateAsync(BankservReturn entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IBankservSettlementRepository
{
    Task<BankservSettlementConfirmation?> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task<IReadOnlyList<BankservSettlementConfirmation>> GetRecentAsync(int limit, CancellationToken ct = default);
    Task AddAsync(BankservSettlementConfirmation conf, CancellationToken ct = default);
    Task UpdateAsync(BankservSettlementConfirmation entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}
