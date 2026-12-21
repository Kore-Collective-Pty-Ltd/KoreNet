using Common.Fabric.Messaging;

namespace SniffSniff.Module.Services;

/// <summary>
/// Re-verifies the trace receipt chain and state on a fixed interval. A broken chain is raised as
/// CRITICAL on the error topic; the store's high-water mark makes a truncated chain fail here too.
/// </summary>
public sealed class TraceChainVerifier : BackgroundService
{
    private readonly ITraceStore _store;
    private readonly IServiceScopeFactory _scopes;
    private readonly ILogger<TraceChainVerifier> _logger;
    private readonly TimeSpan _interval;

    public TraceChainVerifier(ITraceStore store, IServiceScopeFactory scopes, IConfiguration configuration,
        ILogger<TraceChainVerifier> logger)
    {
        _store = store;
        _scopes = scopes;
        _logger = logger;
        var minutes = configuration.GetValue("SniffSniff:ChainVerifyIntervalMinutes", 5);
        _interval = TimeSpan.FromMinutes(Math.Clamp(minutes, 1, 60));
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        using var timer = new PeriodicTimer(_interval);
        do
        {
            await RunOnceAsync(stoppingToken);
        } while (await timer.WaitForNextTickAsync(stoppingToken));
    }

    public async Task<TraceChainVerification?> RunOnceAsync(CancellationToken ct)
    {
        if (!_store.IsConfigured) return null;
        try
        {
            var result = await _store.VerifyChainAsync(null, ct);
            if (!result.Valid)
            {
                _logger.LogCritical("SniffSniff trace receipt chain failed verification at {Sequence}: {Reason}",
                    result.FirstInvalidSequence, result.Reason);
                await PublishAsync("TRACE_CHAIN_INVALID", "CRITICAL", result.FirstInvalidSequence, result.Reason);
            }
            return result;
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SniffSniff trace receipt chain verification could not run");
            await PublishAsync("TRACE_CHAIN_VERIFY_FAILED", "HIGH", null, ex.GetType().Name);
            return null;
        }
    }

    private async Task PublishAsync(string errorType, string severity, long? sequence, string? reason)
    {
        try
        {
            await using var scope = _scopes.CreateAsyncScope();
            var bus = scope.ServiceProvider.GetRequiredService<IMessageBus>();
            await bus.PublishAsync(SniffSniffService.ErrorTopic, new
            {
                source = "SniffSniff.Module",
                errorType,
                severity,
                correlationId = $"SNIFF-CHAIN-{Guid.NewGuid():N}",
                firstInvalidSequence = sequence,
                reason,
                occurredAt = DateTime.UtcNow,
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SniffSniff could not publish {ErrorType}", errorType);
        }
    }
}
