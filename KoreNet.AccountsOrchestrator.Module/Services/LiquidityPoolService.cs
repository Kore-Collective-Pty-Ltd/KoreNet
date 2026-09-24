using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class LiquidityPoolService : ILiquidityPoolService
{
    private readonly ILogger<LiquidityPoolService> _logger;
    private readonly LiquidityPoolsPolicy _policy;

    public LiquidityPoolService(
        ILogger<LiquidityPoolService> logger,
        IOptions<LiquidityPoolsPolicy> policy)
    {
        _logger = logger;
        _policy = policy.Value;
    }

    public Task<LiquidityPool> CreatePoolAsync(
        LiquidityPoolType poolType,
        string name,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Creating liquidity pool {Name} of type {Type}", name, poolType);

        var pool = new LiquidityPool
        {
            PoolType = poolType,
            Name = name,
            CreatedAt = DateTime.UtcNow,
            IsActive = true
        };

        return Task.FromResult(pool); // Production: sync result wrapped
    }

    public Task<LiquidityPool> LinkAccountToPoolAsync(
        LiquidityPool pool,
        string accountId,
        CancellationToken cancellationToken = default)
    {
        if (pool.LinkedAccountIds.Contains(accountId))
        {
            _logger.LogDebug("Account {AccountId} already linked to pool {PoolName}", accountId, pool.Name);
            return Task.FromResult(pool); // Production: sync result wrapped
        }

        pool.LinkedAccountIds.Add(accountId);
        pool.UpdatedAt = DateTime.UtcNow;

        _logger.LogInformation("Linked account {AccountId} to pool {PoolName}", accountId, pool.Name);

        return Task.FromResult(pool); // Production: sync result wrapped
    }

    public Task<LiquidityPool> LinkFacilityToPoolAsync(
        LiquidityPool pool,
        string facilityId,
        CancellationToken cancellationToken = default)
    {
        if (pool.LinkedFacilityIds.Contains(facilityId))
        {
            _logger.LogDebug("Facility {FacilityId} already linked to pool {PoolName}", facilityId, pool.Name);
            return Task.FromResult(pool); // Production: sync result wrapped
        }

        pool.LinkedFacilityIds.Add(facilityId);
        pool.UpdatedAt = DateTime.UtcNow;

        _logger.LogInformation("Linked facility {FacilityId} to pool {PoolName}", facilityId, pool.Name);

        return Task.FromResult(pool); // Production: sync result wrapped
    }

    public Task<bool> ValidatePoolLinksAsync(
        LiquidityPool pool,
        CancellationToken cancellationToken = default)
    {
        var isValid = pool.LinkedAccountIds.Count > 0 || pool.LinkedFacilityIds.Count > 0;

        if (_policy.Rules.VerifiedAccountsOnly && pool.LinkedAccountIds.Count == 0)
        {
            _logger.LogWarning("Pool {PoolName} has no verified accounts linked", pool.Name);
            isValid = false;
        }

        return Task.FromResult(isValid); // Production: sync result wrapped
    }

    public Task<LiquidityPool> UpdatePoolBalanceAsync(
        LiquidityPool pool,
        decimal newBalance,
        CancellationToken cancellationToken = default)
    {
        if (_policy.Rules.ProhibitPendingRecords)
        {
            _logger.LogDebug("Pool balance updates require verified records only");
        }

        pool.TotalBalance = newBalance;
        pool.UpdatedAt = DateTime.UtcNow;

        _logger.LogInformation("Updated pool {PoolName} balance to {Balance}", pool.Name, newBalance);

        return Task.FromResult(pool); // Production: sync result wrapped
    }
}
