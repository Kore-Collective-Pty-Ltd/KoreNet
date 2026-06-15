using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Services;

public interface IFabricCryptoRelayWithdrawalStore
{
    Task<FabricCryptoRelayWithdrawalEntity?> FindByKeyAsync(string key, CancellationToken cancellationToken = default);
    Task<FabricCryptoRelayWithdrawalEntity?> FindByIdempotencyKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default);
    Task<FabricCryptoRelayWithdrawalEntity> SaveAsync(FabricCryptoRelayWithdrawalEntity record, CancellationToken cancellationToken = default);
    Task<FabricCryptoRelayWithdrawalEntity> UpdateAsync(FabricCryptoRelayWithdrawalEntity record, CancellationToken cancellationToken = default);
}

public sealed class EfFabricCryptoRelayWithdrawalStore : IFabricCryptoRelayWithdrawalStore
{
    private readonly FabricDbContext _db;

    public EfFabricCryptoRelayWithdrawalStore(FabricDbContext db)
    {
        _db = db;
    }

    public Task<FabricCryptoRelayWithdrawalEntity?> FindByKeyAsync(string key, CancellationToken cancellationToken = default)
    {
        return _db.FabricCryptoRelayWithdrawals
            .FirstOrDefaultAsync(
                w => w.IdempotencyKey == key || w.TxHash == key,
                cancellationToken);
    }

    public Task<FabricCryptoRelayWithdrawalEntity?> FindByIdempotencyKeyAsync(
        string idempotencyKey,
        CancellationToken cancellationToken = default)
    {
        return _db.FabricCryptoRelayWithdrawals
            .FirstOrDefaultAsync(w => w.IdempotencyKey == idempotencyKey, cancellationToken);
    }

    public async Task<FabricCryptoRelayWithdrawalEntity> SaveAsync(
        FabricCryptoRelayWithdrawalEntity record,
        CancellationToken cancellationToken = default)
    {
        record.Id = record.Id == Guid.Empty ? Guid.NewGuid() : record.Id;
        record.CreatedAt = record.CreatedAt == default ? DateTime.UtcNow : record.CreatedAt;
        _db.FabricCryptoRelayWithdrawals.Add(record);
        await _db.SaveChangesAsync(cancellationToken);
        return record;
    }

    public async Task<FabricCryptoRelayWithdrawalEntity> UpdateAsync(
        FabricCryptoRelayWithdrawalEntity record,
        CancellationToken cancellationToken = default)
    {
        record.UpdatedAt = DateTime.UtcNow;
        _db.FabricCryptoRelayWithdrawals.Update(record);
        await _db.SaveChangesAsync(cancellationToken);
        return record;
    }
}
