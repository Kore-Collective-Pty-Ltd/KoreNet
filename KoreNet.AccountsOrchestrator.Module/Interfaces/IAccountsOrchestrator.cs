using KoreNet.AccountsOrchestrator.Module.Models;
using KoreNet.AccountsOrchestrator.Module.Orchestrator;

namespace KoreNet.AccountsOrchestrator.Module.Interfaces;

public interface IAccountsOrchestrator
{
    Task<BankCase> CreateBankCaseAsync(string bankName, string bic, string connectorName, CancellationToken cancellationToken = default);
    Task<BankCase> ProcessBankCaseAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<List<BankCase>> RunParallelAsync(Models.OrchestratorMode mode, int maxParallel, CancellationToken cancellationToken = default);
    Task<List<BankCase>> ResumeAsync(int maxParallel, CancellationToken cancellationToken = default);
    Task<Models.OrchestratorStatus> GetStatusAsync(CancellationToken cancellationToken = default);
    Task<DeltaImpactReport> ApplyDeltaAsync(Delta delta, CancellationToken cancellationToken = default);
    Task<BankCase> ProvideHumanAckAsync(string bankCaseId, string acknowledgedBy, CancellationToken cancellationToken = default);
    Task<BankCase> IngestEvidenceAsync(string bankCaseId, ParsedEvidence evidence, CancellationToken cancellationToken = default);
}

public interface IParallelWorkerPool
{
    int MaxWorkers { get; }
    int ActiveWorkers { get; }
    Task StartAsync(CancellationToken cancellationToken = default);
    Task StopAsync(CancellationToken cancellationToken = default);
    Task<WorkerResult> ExecuteAsync(BankCase bankCase, Func<BankCase, CancellationToken, Task<BankCase>> workFunc, CancellationToken cancellationToken = default);
    Task<List<WorkerResult>> ExecuteBatchAsync(List<BankCase> bankCases, Func<BankCase, CancellationToken, Task<BankCase>> workFunc, CancellationToken cancellationToken = default);
    Task<WorkerPoolStatus> GetStatusAsync(CancellationToken cancellationToken = default);
}

public interface IDeltaProcessor
{
    Task<DeltaImpactReport> ProcessDeltaAsync(Delta delta, CancellationToken cancellationToken = default);
    Task<List<BankCase>> GetImpactedBankCasesAsync(Delta delta, CancellationToken cancellationToken = default);
    Task<bool> ValidateDeltaAsync(Delta delta, CancellationToken cancellationToken = default);
}
