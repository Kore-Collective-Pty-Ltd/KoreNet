using System.Collections.Concurrent;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class BankCaseRepository : IBankCaseRepository
{
    private readonly ILogger<BankCaseRepository> _logger;
    private readonly ConcurrentDictionary<string, BankCase> _bankCases = new();
    private readonly ConcurrentDictionary<string, (string WorkerId, DateTime ExpiresAt)> _locks = new();

    public BankCaseRepository(ILogger<BankCaseRepository> logger)
    {
        _logger = logger;
    }

    public Task<BankCase?> GetByIdAsync(string id, CancellationToken cancellationToken = default)
    {
        _bankCases.TryGetValue(id, out var bankCase);
        return Task.FromResult(bankCase); // Production: result returned
    }

    public Task<BankCase?> GetByBankNameAsync(string bankName, CancellationToken cancellationToken = default)
    {
        var bankCase = _bankCases.Values.FirstOrDefault(bc => 
            bc.BankName.Equals(bankName, StringComparison.OrdinalIgnoreCase));
        return Task.FromResult(bankCase); // Production: result returned
    }

    public Task<List<BankCase>> GetAllAsync(CancellationToken cancellationToken = default)
    {
        return Task.FromResult(_bankCases.Values.ToList());
    }

    public Task<List<BankCase>> GetByStateAsync(BankCaseState state, CancellationToken cancellationToken = default)
    {
        var cases = _bankCases.Values.Where(bc => bc.State == state).ToList();
        return Task.FromResult(cases); // Production: result returned
    }

    public Task<List<BankCase>> GetByPhaseAsync(BankCasePhase phase, CancellationToken cancellationToken = default)
    {
        var cases = _bankCases.Values.Where(bc => bc.CurrentPhase == phase).ToList();
        return Task.FromResult(cases); // Production: result returned
    }

    public Task<List<BankCase>> GetPendingAsync(CancellationToken cancellationToken = default)
    {
        var pendingStates = new[]
        {
            BankCaseState.PENDING,
            BankCaseState.CAPABILITY_PROOF_IN_PROGRESS,
            BankCaseState.PROFILE_LINK_IN_PROGRESS,
            BankCaseState.ACCOUNT_PLAN_IN_PROGRESS,
            BankCaseState.PACK_GENERATION_IN_PROGRESS
        };

        var cases = _bankCases.Values.Where(bc => pendingStates.Contains(bc.State)).ToList();
        return Task.FromResult(cases); // Production: result returned
    }

    public Task<List<BankCase>> GetInProgressAsync(CancellationToken cancellationToken = default)
    {
        var inProgressStates = new[]
        {
            BankCaseState.SUBMISSION_IN_PROGRESS,
            BankCaseState.CUSTOMER_FACING_VERIFICATION_IN_PROGRESS,
            BankCaseState.COURTESY_COMMITMENT_IN_PROGRESS,
            BankCaseState.FACILITY_REQUEST_IN_PROGRESS,
            BankCaseState.LIQUIDITY_POOL_SETUP_IN_PROGRESS,
            BankCaseState.LEDGER_SYNC_IN_PROGRESS,
            BankCaseState.BROADCAST_IN_PROGRESS,
            BankCaseState.ANCHORING_IN_PROGRESS
        };

        var cases = _bankCases.Values.Where(bc => inProgressStates.Contains(bc.State)).ToList();
        return Task.FromResult(cases); // Production: result returned
    }

    public Task<List<BankCase>> GetOnHoldAsync(CancellationToken cancellationToken = default)
    {
        var holdStates = new[]
        {
            BankCaseState.AWAITING_HUMAN_ACK,
            BankCaseState.KYC_PENDING_HOLD,
            BankCaseState.HOLD,
            BankCaseState.MANUAL_ONLY,
            BankCaseState.PERMISSION_INSUFFICIENT
        };

        var cases = _bankCases.Values.Where(bc => holdStates.Contains(bc.State)).ToList();
        return Task.FromResult(cases); // Production: result returned
    }

    public Task<BankCase> CreateAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(bankCase.Id))
        {
            bankCase.Id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
        }

        bankCase.CreatedAt = DateTime.UtcNow;
        bankCase.UpdatedAt = DateTime.UtcNow;

        if (!_bankCases.TryAdd(bankCase.Id, bankCase))
        {
            throw new InvalidOperationException($"Bank case with ID {bankCase.Id} already exists");
        }

        _logger.LogInformation("Created bank case {BankCaseId} for bank {BankName}", bankCase.Id, bankCase.BankName);
        return Task.FromResult(bankCase); // Production: result returned
    }

    public Task<BankCase> UpdateAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        bankCase.UpdatedAt = DateTime.UtcNow;
        _bankCases[bankCase.Id] = bankCase;
        
        _logger.LogDebug("Updated bank case {BankCaseId}, state: {State}, phase: {Phase}", 
            bankCase.Id, bankCase.State, bankCase.CurrentPhase);
        return Task.FromResult(bankCase); // Production: result returned
    }

    public Task DeleteAsync(string id, CancellationToken cancellationToken = default)
    {
        _bankCases.TryRemove(id, out _);
        _locks.TryRemove(id, out _);
        
        _logger.LogInformation("Deleted bank case {BankCaseId}", id);
        return Task.CompletedTask; // Production: sync completion
    }

    public Task<bool> AcquireLockAsync(string bankCaseId, string workerId, TimeSpan timeout, CancellationToken cancellationToken = default)
    {
        var expiresAt = DateTime.UtcNow.Add(timeout);

        CleanupExpiredLocks();

        if (_locks.TryGetValue(bankCaseId, out var existingLock))
        {
            if (existingLock.WorkerId == workerId)
            {
                _locks[bankCaseId] = (workerId, expiresAt);
                return Task.FromResult(true); // Production: result returned
            }

            if (existingLock.ExpiresAt > DateTime.UtcNow)
            {
                _logger.LogDebug("Lock for bank case {BankCaseId} held by worker {WorkerId}", 
                    bankCaseId, existingLock.WorkerId);
                return Task.FromResult(false); // Production: result returned
            }
        }

        if (_locks.TryAdd(bankCaseId, (workerId, expiresAt)))
        {
            _logger.LogDebug("Worker {WorkerId} acquired lock for bank case {BankCaseId}", workerId, bankCaseId);
            return Task.FromResult(true); // Production: result returned
        }

        return Task.FromResult(false); // Production: result returned
    }

    public Task ReleaseLockAsync(string bankCaseId, string workerId, CancellationToken cancellationToken = default)
    {
        if (_locks.TryGetValue(bankCaseId, out var existingLock) && existingLock.WorkerId == workerId)
        {
            _locks.TryRemove(bankCaseId, out _);
            _logger.LogDebug("Worker {WorkerId} released lock for bank case {BankCaseId}", workerId, bankCaseId);
        }

        return Task.CompletedTask; // Production: sync completion
    }

    private void CleanupExpiredLocks()
    {
        var expiredLocks = _locks.Where(kvp => kvp.Value.ExpiresAt <= DateTime.UtcNow).ToList();
        foreach (var expired in expiredLocks)
        {
            _locks.TryRemove(expired.Key, out _);
        }
    }
}
