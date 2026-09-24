using KoreNet.AccountsOrchestrator.Module.Models;

namespace KoreNet.AccountsOrchestrator.Module.Interfaces;

public interface IBankCaseRepository
{
    Task<BankCase?> GetByIdAsync(string id, CancellationToken cancellationToken = default);
    Task<BankCase?> GetByBankNameAsync(string bankName, CancellationToken cancellationToken = default);
    Task<List<BankCase>> GetAllAsync(CancellationToken cancellationToken = default);
    Task<List<BankCase>> GetByStateAsync(BankCaseState state, CancellationToken cancellationToken = default);
    Task<List<BankCase>> GetByPhaseAsync(BankCasePhase phase, CancellationToken cancellationToken = default);
    Task<List<BankCase>> GetPendingAsync(CancellationToken cancellationToken = default);
    Task<List<BankCase>> GetInProgressAsync(CancellationToken cancellationToken = default);
    Task<List<BankCase>> GetOnHoldAsync(CancellationToken cancellationToken = default);
    Task<BankCase> CreateAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<BankCase> UpdateAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task DeleteAsync(string id, CancellationToken cancellationToken = default);
    Task<bool> AcquireLockAsync(string bankCaseId, string workerId, TimeSpan timeout, CancellationToken cancellationToken = default);
    Task ReleaseLockAsync(string bankCaseId, string workerId, CancellationToken cancellationToken = default);
}
