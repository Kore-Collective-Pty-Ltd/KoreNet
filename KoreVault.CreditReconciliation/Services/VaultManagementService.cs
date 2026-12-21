using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data.Models;
using Fabric.Data.Data;

namespace KoreVault.CreditReconciliation.Services;

public class VaultManagementService
{
    private readonly FabricDbContext _dbContext;
    private readonly ILogger<VaultManagementService> _logger;

    public VaultManagementService(
        FabricDbContext dbContext,
        ILogger<VaultManagementService> logger)
    {
        _dbContext = dbContext;
        _logger = logger;
    }

    public async Task<CreditReconVaultBalance> GetOrCreateVaultAsync(
        string userId, 
        string currency, 
        CancellationToken cancellationToken)
    {
        var vaultId = $"{userId}-{currency}";
        
        var vault = await _dbContext.CreditReconVaultBalances
            .FirstOrDefaultAsync(v => v.VaultId == vaultId, cancellationToken);

        if (vault == null)
        {
            vault = new CreditReconVaultBalance
            {
                VaultId = vaultId,
                Currency = currency,
                Balance = 0,
                PendingCredits = 0,
                PendingDebits = 0,
                IsLocked = false,
                Version = 1
            };

            await _dbContext.CreditReconVaultBalances.AddAsync(vault, cancellationToken);
            await _dbContext.SaveChangesAsync(cancellationToken);
            
            _logger.LogInformation("Created new vault {VaultId} for user {UserId}", vaultId, userId);
        }

        return vault;
    }

    public async Task<CreditReconVaultBalance?> GetVaultAsync(string vaultId, CancellationToken cancellationToken)
    {
        return await _dbContext.CreditReconVaultBalances
            .FirstOrDefaultAsync(v => v.VaultId == vaultId, cancellationToken);
    }

    public async Task<List<CreditReconVaultBalance>> GetUserVaultsAsync(string userId, CancellationToken cancellationToken)
    {
        return await _dbContext.CreditReconVaultBalances
            .Where(v => v.VaultId.StartsWith(userId))
            .ToListAsync(cancellationToken);
    }

    public async Task<bool> LockVaultAsync(string vaultId, string reason, CancellationToken cancellationToken)
    {
        var vault = await _dbContext.CreditReconVaultBalances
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
        var vault = await _dbContext.CreditReconVaultBalances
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
