using System.Collections.Concurrent;
using System.Threading.RateLimiting;
using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Models;
using Microsoft.Extensions.Options;

namespace KoreNet.EdgeNode.Services;

public interface ITransactionRelay
{
    Task<TransactionRelayResponse> RelayTransactionAsync(TransactionRelayRequest request);
    Task<IReadOnlyList<TransactionRelayResponse>> RelayBatchAsync(IReadOnlyList<TransactionRelayRequest> requests);
    TransactionRelayMetrics GetMetrics();
}

public sealed record TransactionRelayMetrics
{
    public long TotalRelayed { get; init; }
    public long TotalFailed { get; init; }
    public double AverageLatencyMs { get; init; }
    public double CurrentTps { get; init; }
}

public sealed class TransactionRelayService : ITransactionRelay, IDisposable
{
    private readonly IComplianceEngine _compliance;
    private readonly ICentralClusterClient _centralCluster;
    private readonly IDataSovereigntyGuard _dataSovereignty;
    private readonly IJurisdictionRouter _jurisdictionRouter;
    private readonly BankConfiguration _bank;
    private readonly TransactionRelayConfig _config;
    private readonly ILogger<TransactionRelayService> _logger;
    private readonly RateLimiter _rateLimiter;
    private readonly ConcurrentQueue<double> _latencyWindow = new();

    private long _totalRelayed;
    private long _totalFailed;
    private double _latencySum;

    public TransactionRelayService(
        IComplianceEngine compliance,
        ICentralClusterClient centralCluster,
        IDataSovereigntyGuard dataSovereignty,
        IJurisdictionRouter jurisdictionRouter,
        IOptions<BankConfiguration> bank,
        IOptions<EdgeNodeConfiguration> edgeConfig,
        ILogger<TransactionRelayService> logger)
    {
        _compliance = compliance;
        _centralCluster = centralCluster;
        _dataSovereignty = dataSovereignty;
        _jurisdictionRouter = jurisdictionRouter;
        _bank = bank.Value;
        _config = edgeConfig.Value.TransactionRelay;
        _logger = logger;

        _rateLimiter = new TokenBucketRateLimiter(new TokenBucketRateLimiterOptions
        {
            TokenLimit = _config.MaxTpsPerBank,
            ReplenishmentPeriod = TimeSpan.FromSeconds(1),
            TokensPerPeriod = _config.MaxTpsPerBank,
            QueueLimit = _config.BatchSize * 2,
            QueueProcessingOrder = QueueProcessingOrder.OldestFirst
        });
    }

    public async Task<TransactionRelayResponse> RelayTransactionAsync(TransactionRelayRequest request)
    {
        var startTime = DateTimeOffset.UtcNow;

        using var lease = await _rateLimiter.AcquireAsync(1);
        if (!lease.IsAcquired)
        {
            Interlocked.Increment(ref _totalFailed);
            return CreateErrorResponse(request, "RATE_LIMITED");
        }

        // Step 1: Jurisdiction routing — resolve entry/exit nodes for this payment
        var routingDecision = _jurisdictionRouter.RouteTransaction(request);
        if (!routingDecision.JurisdictionCompliant)
        {
            Interlocked.Increment(ref _totalFailed);
            _logger.LogWarning(
                "Transaction {TransactionId} failed jurisdiction routing: {Reason}",
                request.TransactionId, routingDecision.Reason);
            return CreateErrorResponse(request, "JURISDICTION_ROUTING_FAILED");
        }

        // Step 2: Data sovereignty check
        var sovereigntyAllowed = await _dataSovereignty.ValidateDataFlowAsync(
            request.SourceBank, request.DestinationBank, request.Metadata);

        if (!sovereigntyAllowed)
        {
            Interlocked.Increment(ref _totalFailed);
            _logger.LogWarning(
                "Transaction {TransactionId} blocked by data sovereignty guard",
                request.TransactionId);
            return CreateErrorResponse(request, "SOVEREIGNTY_BLOCKED");
        }

        // Step 3: Compliance validation
        var complianceResult = await _compliance.ValidateTransactionAsync(request);
        if (!complianceResult.Passed)
        {
            Interlocked.Increment(ref _totalFailed);
            return new TransactionRelayResponse
            {
                TransactionId = request.TransactionId,
                Status = "COMPLIANCE_FAILED",
                EdgeNodeId = $"edge-{_bank.Code.ToLowerInvariant()}",
                BankCode = _bank.Code,
                ProcessedAt = DateTimeOffset.UtcNow,
                Compliance = complianceResult
            };
        }

        // Step 4: Relay to central cluster with retry
        string? ack = null;
        var attempt = 0;
        while (attempt < _config.RetryAttempts)
        {
            try
            {
                ack = await _centralCluster.RelayTransactionAsync(request);
                break;
            }
            catch (Exception ex)
            {
                attempt++;
                _logger.LogWarning(ex,
                    "Relay attempt {Attempt}/{Max} failed for {TransactionId}",
                    attempt, _config.RetryAttempts, request.TransactionId);

                if (attempt >= _config.RetryAttempts)
                {
                    Interlocked.Increment(ref _totalFailed);
                    return CreateErrorResponse(request, "RELAY_FAILED");
                }

                await Task.Delay(TimeSpan.FromMilliseconds(100 * Math.Pow(2, attempt)));
            }
        }

        Interlocked.Increment(ref _totalRelayed);
        var latency = (DateTimeOffset.UtcNow - startTime).TotalMilliseconds;
        TrackLatency(latency);

        return new TransactionRelayResponse
        {
            TransactionId = request.TransactionId,
            Status = "RELAYED",
            EdgeNodeId = $"edge-{_bank.Code.ToLowerInvariant()}",
            BankCode = _bank.Code,
            ProcessedAt = DateTimeOffset.UtcNow,
            Compliance = complianceResult,
            CentralClusterAck = ack
        };
    }

    public async Task<IReadOnlyList<TransactionRelayResponse>> RelayBatchAsync(
        IReadOnlyList<TransactionRelayRequest> requests)
    {
        var tasks = requests.Select(RelayTransactionAsync);
        var results = await Task.WhenAll(tasks);
        return results;
    }

    public TransactionRelayMetrics GetMetrics()
    {
        var total = Interlocked.Read(ref _totalRelayed);
        return new TransactionRelayMetrics
        {
            TotalRelayed = total,
            TotalFailed = Interlocked.Read(ref _totalFailed),
            AverageLatencyMs = total > 0 ? _latencySum / total : 0,
            CurrentTps = CalculateCurrentTps()
        };
    }

    public void Dispose() => _rateLimiter.Dispose();

    private void TrackLatency(double latencyMs)
    {
        Interlocked.Exchange(ref _latencySum, _latencySum + latencyMs);
        _latencyWindow.Enqueue(latencyMs);
        while (_latencyWindow.Count > 1000)
            _latencyWindow.TryDequeue(out _);
    }

    private double CalculateCurrentTps()
    {
        return _latencyWindow.Count > 0
            ? 1000.0 / _latencyWindow.Average()
            : 0;
    }

    private TransactionRelayResponse CreateErrorResponse(TransactionRelayRequest request, string status)
    {
        return new TransactionRelayResponse
        {
            TransactionId = request.TransactionId,
            Status = status,
            EdgeNodeId = $"edge-{_bank.Code.ToLowerInvariant()}",
            BankCode = _bank.Code,
            ProcessedAt = DateTimeOffset.UtcNow
        };
    }
}
