using Microsoft.EntityFrameworkCore;
using KoreVault.CreditReconciliation.Models;
using KoreVault.CreditReconciliation.Infrastructure;

namespace KoreVault.CreditReconciliation.Services;

public class VaultManagementService
{
    private readonly CreditReconciliationDbContext _dbContext;
    private readonly ILogger<VaultManagementService> _logger;

    public VaultManagementService(
        CreditReconciliationDbContext dbContext,
        ILogger<VaultManagementService> logger)
    {
        _dbContext = dbContext;
        _logger = logger;
    }

    public async Task<VaultBalance> GetOrCreateVaultAsync(
        string userId, 
        string currency, 
        CancellationToken cancellationToken)
    {
        var vaultId = $"{userId}-{currency}";
        
        var vault = await _dbContext.VaultBalances
            .FirstOrDefaultAsync(v => v.VaultId == vaultId, cancellationToken);

        if (vault == null)
        {
            vault = new VaultBalance
            {
                VaultId = vaultId,
                Currency = currency,
                Balance = 0,
                PendingCredits = 0,
                PendingDebits = 0,
                IsLocked = false,
                Version = 1
            };

            await _dbContext.VaultBalances.AddAsync(vault, cancellationToken);
            await _dbContext.SaveChangesAsync(cancellationToken);
            
            _logger.LogInformation("Created new vault {VaultId} for user {UserId}", vaultId, userId);
        }

        return vault;
    }

    public async Task<VaultBalance?> GetVaultAsync(string vaultId, CancellationToken cancellationToken)
    {
        return await _dbContext.VaultBalances
            .FirstOrDefaultAsync(v => v.VaultId == vaultId, cancellationToken);
    }

    public async Task<List<VaultBalance>> GetUserVaultsAsync(string userId, CancellationToken cancellationToken)
    {
        return await _dbContext.VaultBalances
            .Where(v => v.VaultId.StartsWith(userId))
            .ToListAsync(cancellationToken);
    }

    public async Task<bool> LockVaultAsync(string vaultId, string reason, CancellationToken cancellationToken)
    {
        var vault = await _dbContext.VaultBalances
            .FirstOrDefaultAsync(v => v.VaultId == vaultId, cancellationToken);

        if (vault != null)
        {
            vault.IsLocked = true;
            vault.LockReason = reason;
            vault.LastUpdated = DateTime.UtcNow;
            await _dbContext.SaveChangesAsync(cancellationToken);
            
            _logger.LogWarning("Vault {VaultId} locked: {Reason}", vaultId, reason);
            return true;
        }

        return false;
    }

    public async Task<bool> UnlockVaultAsync(string vaultId, CancellationToken cancellationToken)
    {
        var vault = await _dbContext.VaultBalances
            .FirstOrDefaultAsync(v => v.VaultId == vaultId, cancellationToken);

        if (vault != null)
        {
            vault.IsLocked = false;
            vault.LockReason = null;
            vault.LastUpdated = DateTime.UtcNow;
            await _dbContext.SaveChangesAsync(cancellationToken);
            
            _logger.LogInformation("Vault {VaultId} unlocked", vaultId);
            return true;
        }

        return false;
    }
}
