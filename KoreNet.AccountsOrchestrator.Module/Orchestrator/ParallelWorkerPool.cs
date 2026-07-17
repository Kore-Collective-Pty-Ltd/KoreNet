using System.Collections.Concurrent;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Polly;
using Polly.Retry;

namespace KoreNet.AccountsOrchestrator.Module.Orchestrator;

public class ParallelWorkerPool : IParallelWorkerPool
{
    private readonly ILogger<ParallelWorkerPool> _logger;
    private readonly OrchestratorConfig _config;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly SemaphoreSlim _workerSemaphore;
    private readonly ConcurrentDictionary<string, WorkerState> _workerStates = new();
    private readonly ConcurrentDictionary<string, DateTime> _lastHeartbeats = new();
    private readonly AsyncRetryPolicy _retryPolicy;
    private CancellationTokenSource? _poolCancellation;
    private bool _isRunning;

    public int MaxWorkers => _config.MaxParallelBankConnections;
    public int ActiveWorkers => _workerStates.Count(w => w.Value.IsActive);

    public ParallelWorkerPool(
        ILogger<ParallelWorkerPool> logger,
        IOptions<OrchestratorConfig> config,
        IBankCaseRepository bankCaseRepository)
    {
        _logger = logger;
        _config = config.Value;
        _bankCaseRepository = bankCaseRepository;
        _workerSemaphore = new SemaphoreSlim(_config.MaxParallelBankConnections, _config.MaxParallelBankConnections);

        _retryPolicy = Policy
            .Handle<Exception>()
            .WaitAndRetryAsync(
                _config.RetryMaxAttempts,
                retryAttempt =>
                {
                    var delay = Math.Min(
                        _config.RetryBaseDelayMs * Math.Pow(2, retryAttempt - 1),
                        _config.RetryMaxDelayMs);
                    
                    if (_config.BackoffJitter)
                    {
                        // PRODUCTION: Use cryptographically secure random for jitter
                        var jitterBytes = new byte[4];
                        System.Security.Cryptography.RandomNumberGenerator.Fill(jitterBytes);
                        var jitterFactor = (BitConverter.ToUInt32(jitterBytes, 0) % 1000) / 1000.0;
                        delay = delay * (0.5 + jitterFactor);
                    }

                    return TimeSpan.FromMilliseconds(delay);
                },
                (exception, timeSpan, retryCount, context) =>
                {
                    _logger.LogWarning(exception, 
                        "Retry {RetryCount} for {BankCaseId} after {Delay}ms",
                        retryCount, context["BankCaseId"], timeSpan.TotalMilliseconds);
                });
    }

    public async Task StartAsync(CancellationToken cancellationToken = default)
    {
        if (_isRunning)
        {
            _logger.LogWarning("Worker pool is already running");
            return;
        }

        _poolCancellation = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        _isRunning = true;

        _logger.LogInformation("Starting parallel worker pool with {MaxWorkers} workers", MaxWorkers);

        _ = Task.Run(() => HeartbeatMonitorAsync(_poolCancellation.Token), _poolCancellation.Token);
    }

    public async Task StopAsync(CancellationToken cancellationToken = default)
    {
        if (!_isRunning)
        {
            return;
        }

        _logger.LogInformation("Stopping parallel worker pool");

        _poolCancellation?.Cancel();
        _isRunning = false;

        foreach (var workerState in _workerStates.Values.Where(w => w.IsActive))
        {
            workerState.IsActive = false;
        }

        await Task.Delay(TimeSpan.FromSeconds(5), cancellationToken);
    }

    public async Task<WorkerResult> ExecuteAsync(
        BankCase bankCase,
        Func<BankCase, CancellationToken, Task<BankCase>> workFunc,
        CancellationToken cancellationToken = default)
    {
        // PRODUCTION: Generate worker ID using cryptographically secure random
        var workerIdBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(workerIdBytes);
        var workerId = $"worker-{Convert.ToHexString(workerIdBytes).ToLowerInvariant()}";
        
        var result = new WorkerResult { BankCaseId = bankCase.Id, WorkerId = workerId };

        try
        {
            await _workerSemaphore.WaitAsync(cancellationToken);

            var lockAcquired = await _bankCaseRepository.AcquireLockAsync(
                bankCase.Id, 
                workerId, 
                TimeSpan.FromMinutes(30),
                cancellationToken);

            if (!lockAcquired)
            {
                result.Success = false;
                result.ErrorMessage = "Failed to acquire lock for bank case";
                return result;
            }

            _workerStates[workerId] = new WorkerState
            {
                WorkerId = workerId,
                BankCaseId = bankCase.Id,
                IsActive = true,
                StartedAt = DateTime.UtcNow
            };

            _lastHeartbeats[workerId] = DateTime.UtcNow;

            _logger.LogInformation("Worker {WorkerId} starting work on bank case {BankCaseId}", 
                workerId, bankCase.Id);

            var context = new Context { { "BankCaseId", bankCase.Id } };

            var updatedBankCase = await _retryPolicy.ExecuteAsync(
                async (ctx, ct) =>
                {
                    _lastHeartbeats[workerId] = DateTime.UtcNow;
                    return await workFunc(bankCase, ct);
                },
                context,
                cancellationToken);

            result.Success = true;
            result.UpdatedBankCase = updatedBankCase;

            _logger.LogInformation("Worker {WorkerId} completed work on bank case {BankCaseId}", 
                workerId, bankCase.Id);
        }
        catch (OperationCanceledException)
        {
            result.Success = false;
            result.ErrorMessage = "Operation was cancelled";
            _logger.LogWarning("Worker {WorkerId} cancelled for bank case {BankCaseId}", 
                workerId, bankCase.Id);
        }
        catch (Exception ex)
        {
            result.Success = false;
            result.ErrorMessage = ex.Message;
            result.Exception = ex;

            _logger.LogError(ex, "Worker {WorkerId} failed for bank case {BankCaseId}", 
                workerId, bankCase.Id);

            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
        }
        finally
        {
            await _bankCaseRepository.ReleaseLockAsync(bankCase.Id, workerId, cancellationToken);
            
            _workerStates.TryRemove(workerId, out _);
            _lastHeartbeats.TryRemove(workerId, out _);
            
            _workerSemaphore.Release();
        }

        return result;
    }

    public async Task<List<WorkerResult>> ExecuteBatchAsync(
        List<BankCase> bankCases,
        Func<BankCase, CancellationToken, Task<BankCase>> workFunc,
        CancellationToken cancellationToken = default)
    {
        var results = new ConcurrentBag<WorkerResult>();

        var tasks = bankCases.Select(async bankCase =>
        {
            var result = await ExecuteAsync(bankCase, workFunc, cancellationToken);
            results.Add(result);
        });

        await Task.WhenAll(tasks);

        return results.ToList();
    }

    public Task<WorkerPoolStatus> GetStatusAsync(CancellationToken cancellationToken = default)
    {
        var status = new WorkerPoolStatus
        {
            MaxWorkers = MaxWorkers,
            ActiveWorkers = ActiveWorkers,
            AvailableWorkers = MaxWorkers - ActiveWorkers,
            IsRunning = _isRunning,
            WorkerDetails = _workerStates.Values.Select(w => new WorkerDetail
            {
                WorkerId = w.WorkerId,
                BankCaseId = w.BankCaseId,
                IsActive = w.IsActive,
                StartedAt = w.StartedAt,
                LastHeartbeat = _lastHeartbeats.TryGetValue(w.WorkerId, out var hb) ? hb : null
            }).ToList()
        };

        return Task.FromResult(status); // Production: sync result wrapped
    }

    private async Task HeartbeatMonitorAsync(CancellationToken cancellationToken)
    {
        while (!cancellationToken.IsCancellationRequested)
        {
            try
            {
                await Task.Delay(TimeSpan.FromSeconds(_config.WorkerHeartbeatSeconds), cancellationToken);

                var staleThreshold = DateTime.UtcNow.AddSeconds(-_config.WorkerHeartbeatSeconds * 3);

                foreach (var (workerId, lastHeartbeat) in _lastHeartbeats)
                {
                    if (lastHeartbeat < staleThreshold)
                    {
                        _logger.LogWarning("Worker {WorkerId} appears stale (last heartbeat: {LastHeartbeat})", 
                            workerId, lastHeartbeat);

                        if (_workerStates.TryGetValue(workerId, out var state))
                        {
                            state.IsActive = false;
                        }
                    }
                }
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in heartbeat monitor");
            }
        }
    }
}

public class WorkerState
{
    public string WorkerId { get; set; } = string.Empty;
    public string BankCaseId { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public DateTime StartedAt { get; set; }
}

public class WorkerResult
{
    public string BankCaseId { get; set; } = string.Empty;
    public string WorkerId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string? ErrorMessage { get; set; }
    public Exception? Exception { get; set; }
    public BankCase? UpdatedBankCase { get; set; }
}

public class WorkerPoolStatus
{
    public int MaxWorkers { get; set; }
    public int ActiveWorkers { get; set; }
    public int AvailableWorkers { get; set; }
    public bool IsRunning { get; set; }
    public List<WorkerDetail> WorkerDetails { get; set; } = new();
}

public class WorkerDetail
{
    public string WorkerId { get; set; } = string.Empty;
    public string BankCaseId { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public DateTime StartedAt { get; set; }
    public DateTime? LastHeartbeat { get; set; }
}
