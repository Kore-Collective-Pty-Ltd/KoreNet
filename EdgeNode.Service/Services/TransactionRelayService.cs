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
    private readonly IDataSovereigntyGuard _dataSovereignty;
    private readonly IJurisdictionRouter _jurisdictionRouter;
    private readonly IObservationAuditStore _auditStore;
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
        IDataSovereigntyGuard dataSovereignty,
        IJurisdictionRouter jurisdictionRouter,
        IObservationAuditStore auditStore,
        IOptions<BankConfiguration> bank,
        IOptions<EdgeNodeConfiguration> edgeConfig,
        ILogger<TransactionRelayService> logger)
    {
        _compliance = compliance;
        _dataSovereignty = dataSovereignty;
        _jurisdictionRouter = jurisdictionRouter;
        _auditStore = auditStore;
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
            return await PersistAsync(request, CreateErrorResponse(request, "RATE_LIMITED"));
        }

        // Step 1: Jurisdiction routing — resolve entry/exit nodes for this payment
        var routingDecision = await _jurisdictionRouter.RouteTransactionAsync(request);
        if (!routingDecision.JurisdictionCompliant)
        {
            Interlocked.Increment(ref _totalFailed);
            _logger.LogWarning(
                "Transaction {TransactionId} failed jurisdiction routing: {Reason}",
                request.TransactionId, routingDecision.Reason);
            return await PersistAsync(
                request,
                CreateErrorResponse(request, "JURISDICTION_ROUTING_FAILED"));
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
            return await PersistAsync(request, CreateErrorResponse(request, "SOVEREIGNTY_BLOCKED"));
        }

        // Step 3: Compliance validation
        var complianceResult = await _compliance.ValidateTransactionAsync(request);
        if (!complianceResult.Passed)
        {
            Interlocked.Increment(ref _totalFailed);
            return await PersistAsync(request, new TransactionRelayResponse
            {
                TransactionId = request.TransactionId,
                Status = "COMPLIANCE_FAILED",
                EdgeNodeId = $"edge-{_bank.Code.ToLowerInvariant()}",
                BankCode = _bank.Code,
                ProcessedAt = DateTimeOffset.UtcNow,
                Compliance = complianceResult
            });
        }

        // MACHINE LAW: edge observers may validate and route, but never transmit a bank
        // instruction. The governed bank adapter/runbook is the only execution boundary.
        Interlocked.Increment(ref _totalFailed);
        var latency = (DateTimeOffset.UtcNow - startTime).TotalMilliseconds;
        TrackLatency(latency);

        _logger.LogWarning(
            "Bank instruction relay blocked by shadow-mode policy TransactionId={TransactionId}",
            request.TransactionId);

        return await PersistAsync(request, new TransactionRelayResponse
        {
            TransactionId = request.TransactionId,
            Status = "POLICY_BLOCKED",
            EdgeNodeId = $"edge-{_bank.Code.ToLowerInvariant()}",
            BankCode = _bank.Code,
            ProcessedAt = DateTimeOffset.UtcNow,
            Compliance = complianceResult,
            CentralClusterAck = null
        });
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

    private async Task<TransactionRelayResponse> PersistAsync(
        TransactionRelayRequest request,
        TransactionRelayResponse response)
    {
        try
        {
            await _auditStore.AppendTransactionObservationAsync(request, response);
            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "PostgreSQL observation persistence failed CorrelationId={CorrelationId} EventType={EventType}",
                request.TransactionId,
                "bank.edge.transaction.observed");
            return response with
            {
                Status = "AUDIT_PERSISTENCE_FAILED",
                CentralClusterAck = null
            };
        }
    }
}
