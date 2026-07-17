using System.Collections.Concurrent;
using KoreVaults.Core.Models;
using Microsoft.Extensions.Logging;

namespace KoreVaults.Core.Services;

/// <summary>Vault management: hierarchy, pairing, liquidity pools, parity checks.</summary>
public sealed class VaultService : IDisposable
{
    private readonly ConcurrentDictionary<string, Vault> _vaults = new();
    private readonly ConcurrentDictionary<string, LiquidityPool> _pools = new();
    private readonly ConcurrentDictionary<string, SemaphoreSlim> _vaultLocks = new();
    private readonly ILogger<VaultService> _logger;

    public VaultService(ILogger<VaultService> logger) => _logger = logger;

    public Vault CreateVault(string institutionId, string currency, string vaultType, string? parentVaultId = null)
    {
        var vault = new Vault
        {
            VaultId = $"V-{Guid.NewGuid().ToString("N")[..12]}",
            InstitutionId = institutionId,
            Currency = currency,
            VaultType = vaultType,
            ParentVaultId = parentVaultId,
            Status = "Active"
        };
        _vaults[vault.VaultId] = vault;
        _logger.LogInformation("Vault {VaultId} created for {Institution} ({Currency}/{Type})",
            vault.VaultId, institutionId, currency, vaultType);
        return vault;
    }

    public Vault? PairVaults(string vaultId, string pairedVaultId)
    {
        if (string.Equals(vaultId, pairedVaultId, StringComparison.Ordinal))
            throw new InvalidOperationException("Cannot pair a vault with itself");

        // Acquire locks in canonical (lexicographic) order to prevent ABBA deadlock
        var firstId = string.Compare(vaultId, pairedVaultId, StringComparison.Ordinal) < 0 ? vaultId : pairedVaultId;
        var secondId = string.Compare(vaultId, pairedVaultId, StringComparison.Ordinal) < 0 ? pairedVaultId : vaultId;
        var sem1 = _vaultLocks.GetOrAdd(firstId, _ => new SemaphoreSlim(1, 1));
        sem1.Wait();
        try
        {
            var sem2 = _vaultLocks.GetOrAdd(secondId, _ => new SemaphoreSlim(1, 1));
            sem2.Wait();
            try
            {
                if (!_vaults.TryGetValue(vaultId, out var vault) || !_vaults.TryGetValue(pairedVaultId, out var pairedVault))
                    return null;

                // Reject re-pairing if either vault is already paired to a different vault.
                // Caller must explicitly unpair first to avoid leaving stale PairedVaultId on old partners.
                if (vault.PairedVaultId != null && vault.PairedVaultId != pairedVaultId)
                    throw new InvalidOperationException($"Vault {vaultId} is already paired with {vault.PairedVaultId}. Unpair first.");
                if (pairedVault.PairedVaultId != null && pairedVault.PairedVaultId != vaultId)
                    throw new InvalidOperationException($"Vault {pairedVaultId} is already paired with {pairedVault.PairedVaultId}. Unpair first.");

                var updated = vault with { PairedVaultId = pairedVaultId };
                _vaults[vaultId] = updated;
                // Set reverse pairing for bidirectional parity checks
                var updatedPaired = pairedVault with { PairedVaultId = vaultId };
                _vaults[pairedVaultId] = updatedPaired;
                _logger.LogInformation("Vault {VaultId} paired with {PairedVaultId} (bidirectional)", vaultId, pairedVaultId);
                return updated;
            }
            finally
            {
                sem2.Release();
            }
        }
        finally
        {
            sem1.Release();
        }
    }

    public Vault? UpdateBalance(string vaultId, decimal newBalance)
    {
        var sem = _vaultLocks.GetOrAdd(vaultId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_vaults.TryGetValue(vaultId, out var vault)) return null;
            var updated = vault with { Balance = newBalance, LastUpdated = DateTimeOffset.UtcNow };
            _vaults[vaultId] = updated;
            return updated;
        }
        finally
        {
            sem.Release();
        }
    }

    public Vault? ReserveBalance(string vaultId, decimal amount)
    {
        var sem = _vaultLocks.GetOrAdd(vaultId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_vaults.TryGetValue(vaultId, out var vault)) return null;
            if (vault.AvailableBalance < amount)
                throw new InvalidOperationException($"Insufficient available balance in vault {vaultId}. Available: {vault.AvailableBalance}, Requested: {amount}");
            var updated = vault with { ReservedBalance = vault.ReservedBalance + amount, LastUpdated = DateTimeOffset.UtcNow };
            _vaults[vaultId] = updated;
            return updated;
        }
        finally
        {
            sem.Release();
        }
    }

    public VaultHierarchy? GetHierarchy(string rootVaultId)
    {
        if (!_vaults.ContainsKey(rootVaultId)) return null;
        var children = _vaults.Values.Where(v => v.ParentVaultId == rootVaultId || v.VaultId == rootVaultId).ToList();
        return new VaultHierarchy { RootVaultId = rootVaultId, Children = children };
    }

    public LiquidityPool CreatePool(string currency, IReadOnlyList<string> memberVaultIds)
    {
        var totalLiquidity = memberVaultIds
            .Select(id => _vaults.TryGetValue(id, out var v) ? v.AvailableBalance : 0m)
            .Sum();
        var pool = new LiquidityPool
        {
            PoolId = $"LP-{Guid.NewGuid().ToString("N")[..8]}",
            Currency = currency,
            MemberVaultIds = memberVaultIds,
            TotalLiquidity = totalLiquidity,
            Status = "Active"
        };
        _pools[pool.PoolId] = pool;
        return pool;
    }

    public VaultParityResult CheckParity(string vaultId)
    {
        if (!_vaults.TryGetValue(vaultId, out var vault))
            throw new InvalidOperationException($"Vault {vaultId} not found");
        if (vault.PairedVaultId == null || !_vaults.TryGetValue(vault.PairedVaultId, out var paired))
            return new VaultParityResult { VaultId = vaultId, SourceBalance = vault.Balance, MirrorBalance = 0, Drift = vault.Balance, InParity = false, Severity = "NoPair" };

        var drift = Math.Abs(vault.Balance - paired.Balance);
        return new VaultParityResult
        {
            VaultId = vaultId, SourceBalance = vault.Balance, MirrorBalance = paired.Balance,
            Drift = drift, InParity = drift == 0,
            Severity = drift > 100_000 ? "Critical" : drift > 0 ? "Warning" : "Healthy"
        };
    }

    public Vault? Get(string vaultId) { _vaults.TryGetValue(vaultId, out var v); return v; }
    public IReadOnlyList<Vault> GetAll() => _vaults.Values.ToList();

    public void Dispose()
    {
        foreach (var sem in _vaultLocks.Values)
            sem.Dispose();
        _vaultLocks.Clear();
    }
}
