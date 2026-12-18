using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Data;

/// <summary>
/// Database-backed implementation of IBankCaseRepository using the shared FabricDbContext (SQL Server).
/// The BankCase payload is stored as nvarchar(max) JSON text (formerly PostgreSQL JSONB).
/// Provides persistent storage for bank cases across pod restarts and supports multi-replica deployments.
/// </summary>
public class DbBankCaseRepository : IBankCaseRepository
{
    private readonly FabricDbContext _dbContext;
    private readonly ILogger<DbBankCaseRepository> _logger;
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = false
    };

    public DbBankCaseRepository(FabricDbContext dbContext, ILogger<DbBankCaseRepository> logger)
    {
        _dbContext = dbContext;
        _logger = logger;
    }

    public async Task<BankCase?> GetByIdAsync(string id, CancellationToken cancellationToken = default)
    {
        var entity = await _dbContext.BankCases
            .AsNoTracking()
            .FirstOrDefaultAsync(e => e.Id == id, cancellationToken);

        return entity != null ? MapToBankCase(entity) : null;
    }

    public async Task<BankCase?> GetByBankNameAsync(string bankName, CancellationToken cancellationToken = default)
    {
        var entity = await _dbContext.BankCases
            .AsNoTracking()
            .FirstOrDefaultAsync(e => e.BankName.ToLower() == bankName.ToLower(), cancellationToken);

        return entity != null ? MapToBankCase(entity) : null;
    }

    public async Task<List<BankCase>> GetAllAsync(CancellationToken cancellationToken = default)
    {
        var entities = await _dbContext.BankCases
            .AsNoTracking()
            .OrderBy(e => e.CreatedAt)
            .ToListAsync(cancellationToken);

        return entities.Select(MapToBankCase).ToList();
    }

    public async Task<List<BankCase>> GetByStateAsync(BankCaseState state, CancellationToken cancellationToken = default)
    {
        var stateStr = state.ToString();
        var entities = await _dbContext.BankCases
            .AsNoTracking()
            .Where(e => e.State == stateStr)
            .OrderBy(e => e.CreatedAt)
            .ToListAsync(cancellationToken);

        return entities.Select(MapToBankCase).ToList();
    }

    public async Task<List<BankCase>> GetByPhaseAsync(BankCasePhase phase, CancellationToken cancellationToken = default)
    {
        var phaseStr = phase.ToString();
        var entities = await _dbContext.BankCases
            .AsNoTracking()
            .Where(e => e.CurrentPhase == phaseStr)
            .OrderBy(e => e.CreatedAt)
            .ToListAsync(cancellationToken);

        return entities.Select(MapToBankCase).ToList();
    }

    public async Task<List<BankCase>> GetPendingAsync(CancellationToken cancellationToken = default)
    {
        var pendingStates = new[]
        {
            BankCaseState.PENDING.ToString(),
            BankCaseState.CAPABILITY_PROOF_IN_PROGRESS.ToString(),
            BankCaseState.PROFILE_LINK_IN_PROGRESS.ToString(),
            BankCaseState.ACCOUNT_PLAN_IN_PROGRESS.ToString(),
            BankCaseState.PACK_GENERATION_IN_PROGRESS.ToString()
        };

        var entities = await _dbContext.BankCases
            .AsNoTracking()
            .Where(e => pendingStates.Contains(e.State))
            .OrderBy(e => e.CreatedAt)
            .ToListAsync(cancellationToken);

        return entities.Select(MapToBankCase).ToList();
    }

    public async Task<List<BankCase>> GetInProgressAsync(CancellationToken cancellationToken = default)
    {
        var inProgressStates = new[]
        {
            BankCaseState.SUBMISSION_IN_PROGRESS.ToString(),
            BankCaseState.CUSTOMER_FACING_VERIFICATION_IN_PROGRESS.ToString(),
            BankCaseState.COURTESY_COMMITMENT_IN_PROGRESS.ToString(),
            BankCaseState.FACILITY_REQUEST_IN_PROGRESS.ToString(),
            BankCaseState.LIQUIDITY_POOL_SETUP_IN_PROGRESS.ToString(),
            BankCaseState.LEDGER_SYNC_IN_PROGRESS.ToString(),
            BankCaseState.BROADCAST_IN_PROGRESS.ToString(),
            BankCaseState.ANCHORING_IN_PROGRESS.ToString()
        };

        var entities = await _dbContext.BankCases
            .AsNoTracking()
            .Where(e => inProgressStates.Contains(e.State))
            .OrderBy(e => e.CreatedAt)
            .ToListAsync(cancellationToken);

        return entities.Select(MapToBankCase).ToList();
    }

    public async Task<List<BankCase>> GetOnHoldAsync(CancellationToken cancellationToken = default)
    {
        var holdStates = new[]
        {
            BankCaseState.AWAITING_HUMAN_ACK.ToString(),
            BankCaseState.KYC_PENDING_HOLD.ToString(),
            BankCaseState.HOLD.ToString(),
            BankCaseState.MANUAL_ONLY.ToString(),
            BankCaseState.PERMISSION_INSUFFICIENT.ToString()
        };

        var entities = await _dbContext.BankCases
            .AsNoTracking()
            .Where(e => holdStates.Contains(e.State))
            .OrderBy(e => e.CreatedAt)
            .ToListAsync(cancellationToken);

        return entities.Select(MapToBankCase).ToList();
    }

    public async Task<BankCase> CreateAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(bankCase.Id))
        {
            bankCase.Id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
        }

        bankCase.CreatedAt = DateTime.UtcNow;
        bankCase.UpdatedAt = DateTime.UtcNow;

        var entity = MapToEntity(bankCase);

        _dbContext.BankCases.Add(entity);
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation("Created bank case {BankCaseId} for bank {BankName}", bankCase.Id, bankCase.BankName);
        return bankCase;
    }

    public async Task<BankCase> UpdateAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        bankCase.UpdatedAt = DateTime.UtcNow;

        var entity = await _dbContext.BankCases.FindAsync(new object[] { bankCase.Id }, cancellationToken);
        if (entity == null)
        {
            throw new InvalidOperationException($"Bank case with ID {bankCase.Id} not found");
        }

        UpdateEntityFromBankCase(entity, bankCase);
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogDebug("Updated bank case {BankCaseId}, state: {State}, phase: {Phase}",
            bankCase.Id, bankCase.State, bankCase.CurrentPhase);
        return bankCase;
    }

    public async Task DeleteAsync(string id, CancellationToken cancellationToken = default)
    {
        var entity = await _dbContext.BankCases.FindAsync(new object[] { id }, cancellationToken);
        if (entity != null)
        {
            _dbContext.BankCases.Remove(entity);
            await _dbContext.SaveChangesAsync(cancellationToken);
        }

        // Also remove any locks
        var lockEntity = await _dbContext.BankCaseLocks.FindAsync(new object[] { id }, cancellationToken);
        if (lockEntity != null)
        {
            _dbContext.BankCaseLocks.Remove(lockEntity);
            await _dbContext.SaveChangesAsync(cancellationToken);
        }

        _logger.LogInformation("Deleted bank case {BankCaseId}", id);
    }

    public async Task<bool> AcquireLockAsync(string bankCaseId, string workerId, TimeSpan timeout, CancellationToken cancellationToken = default)
    {
        var expiresAt = DateTime.UtcNow.Add(timeout);
        var now = DateTime.UtcNow;

        // Clean up expired locks first
        await CleanupExpiredLocksAsync(cancellationToken);

        var existingLock = await _dbContext.BankCaseLocks
            .FirstOrDefaultAsync(l => l.BankCaseId == bankCaseId, cancellationToken);

        if (existingLock != null)
        {
            // Same worker can renew the lock
            if (existingLock.WorkerId == workerId)
            {
                existingLock.ExpiresAt = expiresAt;
                await _dbContext.SaveChangesAsync(cancellationToken);
                return true;
            }

            // Lock is still valid and held by another worker
            if (existingLock.ExpiresAt > now)
            {
                _logger.LogDebug("Lock for bank case {BankCaseId} held by worker {WorkerId}",
                    bankCaseId, existingLock.WorkerId);
                return false;
            }

            // Lock expired, take it over
            existingLock.WorkerId = workerId;
            existingLock.ExpiresAt = expiresAt;
            existingLock.AcquiredAt = now;
            await _dbContext.SaveChangesAsync(cancellationToken);
            _logger.LogDebug("Worker {WorkerId} acquired expired lock for bank case {BankCaseId}", workerId, bankCaseId);
            return true;
        }

        // No existing lock, create new one
        try
        {
            _dbContext.BankCaseLocks.Add(new BankCaseLockEntity
            {
                BankCaseId = bankCaseId,
                WorkerId = workerId,
                ExpiresAt = expiresAt,
                AcquiredAt = now
            });
            await _dbContext.SaveChangesAsync(cancellationToken);
            _logger.LogDebug("Worker {WorkerId} acquired lock for bank case {BankCaseId}", workerId, bankCaseId);
            return true;
        }
        catch (DbUpdateException)
        {
            // Another worker beat us to it (race condition)
            return false;
        }
    }

    public async Task ReleaseLockAsync(string bankCaseId, string workerId, CancellationToken cancellationToken = default)
    {
        var lockEntity = await _dbContext.BankCaseLocks
            .FirstOrDefaultAsync(l => l.BankCaseId == bankCaseId && l.WorkerId == workerId, cancellationToken);

        if (lockEntity != null)
        {
            _dbContext.BankCaseLocks.Remove(lockEntity);
            await _dbContext.SaveChangesAsync(cancellationToken);
            _logger.LogDebug("Worker {WorkerId} released lock for bank case {BankCaseId}", workerId, bankCaseId);
        }
    }

    private async Task CleanupExpiredLocksAsync(CancellationToken cancellationToken)
    {
        var now = DateTime.UtcNow;
        var expiredLocks = await _dbContext.BankCaseLocks
            .Where(l => l.ExpiresAt <= now)
            .ToListAsync(cancellationToken);

        if (expiredLocks.Any())
        {
            _dbContext.BankCaseLocks.RemoveRange(expiredLocks);
            await _dbContext.SaveChangesAsync(cancellationToken);
        }
    }

    private static BankCase MapToBankCase(BankCaseEntity entity)
    {
        // Deserialize the full payload from JSONB
        var bankCase = JsonSerializer.Deserialize<BankCase>(entity.PayloadJson, JsonOptions) ?? new BankCase();

        // Override with indexed columns (source of truth for these fields)
        bankCase.Id = entity.Id;
        bankCase.BankName = entity.BankName;
        bankCase.BIC = entity.BIC;
        bankCase.ConnectorName = entity.ConnectorName;
        bankCase.State = Enum.Parse<BankCaseState>(entity.State);
        bankCase.CurrentPhase = Enum.Parse<BankCasePhase>(entity.CurrentPhase);
        bankCase.CreatedAt = entity.CreatedAt;
        bankCase.UpdatedAt = entity.UpdatedAt;
        bankCase.ErrorMessage = entity.ErrorMessage;
        bankCase.HoldReason = entity.HoldReason;
        bankCase.HumanAckReceived = entity.HumanAckReceived;
        bankCase.HumanAckBy = entity.HumanAckBy;
        bankCase.HumanAckAt = entity.HumanAckAt;
        bankCase.IdempotencyKey = entity.IdempotencyKey;
        bankCase.LickSignature = entity.LickSignature;

        return bankCase;
    }

    private static BankCaseEntity MapToEntity(BankCase bankCase)
    {
        return new BankCaseEntity
        {
            Id = bankCase.Id,
            BankName = bankCase.BankName,
            BIC = bankCase.BIC,
            ConnectorName = bankCase.ConnectorName,
            State = bankCase.State.ToString(),
            CurrentPhase = bankCase.CurrentPhase.ToString(),
            CreatedAt = bankCase.CreatedAt,
            UpdatedAt = bankCase.UpdatedAt,
            ErrorMessage = bankCase.ErrorMessage,
            HoldReason = bankCase.HoldReason,
            HumanAckReceived = bankCase.HumanAckReceived,
            HumanAckBy = bankCase.HumanAckBy,
            HumanAckAt = bankCase.HumanAckAt,
            IdempotencyKey = bankCase.IdempotencyKey,
            LickSignature = bankCase.LickSignature,
            PayloadJson = JsonSerializer.Serialize(bankCase, JsonOptions)
        };
    }

    private static void UpdateEntityFromBankCase(BankCaseEntity entity, BankCase bankCase)
    {
        entity.BankName = bankCase.BankName;
        entity.BIC = bankCase.BIC;
        entity.ConnectorName = bankCase.ConnectorName;
        entity.State = bankCase.State.ToString();
        entity.CurrentPhase = bankCase.CurrentPhase.ToString();
        entity.UpdatedAt = bankCase.UpdatedAt;
        entity.ErrorMessage = bankCase.ErrorMessage;
        entity.HoldReason = bankCase.HoldReason;
        entity.HumanAckReceived = bankCase.HumanAckReceived;
        entity.HumanAckBy = bankCase.HumanAckBy;
        entity.HumanAckAt = bankCase.HumanAckAt;
        entity.IdempotencyKey = bankCase.IdempotencyKey;
        entity.LickSignature = bankCase.LickSignature;
        entity.PayloadJson = JsonSerializer.Serialize(bankCase, JsonOptions);
    }
}
