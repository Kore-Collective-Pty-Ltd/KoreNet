using KoreNet.Common.Eventing;
using KoreNet.Liquidity.Oracle.Adapters;
using KoreNet.Liquidity.Oracle.Models;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.Liquidity.Oracle.Services;

public sealed class LiquidityOracleService : BackgroundService
{
    private readonly IEnumerable<ILiquidityAdapter> _adapters;
    private readonly IEventPublisher _publisher;
    private readonly ILogger<LiquidityOracleService> _log;
    private LiquiditySnapshotResponse? _latest;
    private readonly SemaphoreSlim _lock = new(1, 1);

    public LiquidityOracleService(
        IEnumerable<ILiquidityAdapter> adapters,
        IEventPublisher publisher,
        ILogger<LiquidityOracleService> log)
    {
        _adapters  = adapters;
        _publisher = publisher;
        _log       = log;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _log.LogInformation("LiquidityOracle: polling every 5s");
        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await RefreshAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _log.LogError(ex, "LiquidityOracle: refresh cycle failed");
                var err = new ErrorEvent
                {
                    ErrorCode  = ErrorCodes.LiquidityInsufficient,
                    Message    = $"Liquidity snapshot refresh failed: {ex.Message}",
                    Component  = "Liquidity.Oracle",
                    Severity   = ErrorSeverity.Error,
                    Stack      = ex.ToString()
                };
                try { await _publisher.PublishErrorAsync(err, ServiceBusTopics.InfrastructureErrors, stoppingToken); }
                catch { /* publish failure must not crash background service */ }
            }
            await Task.Delay(TimeSpan.FromSeconds(5), stoppingToken);
        }
    }

    public async Task<LiquiditySnapshotResponse> GetSnapshotAsync(CancellationToken ct = default)
    {
        if (_latest is null)
            await RefreshAsync(ct);
        return _latest!;
    }

    private async Task RefreshAsync(CancellationToken ct)
    {
        var nets   = new[] { "EVM", "NOSTRO", "BRIDGE", "L2" };
        var assets = new[] { "USD", "ZAR", "EUR", "KBTC", "USDT" };

        var tasks = nets.SelectMany(net =>
            assets.SelectMany(asset =>
                _adapters.Select(a => a.FetchAsync(net, asset, ct))));

        var positions = (await Task.WhenAll(tasks)).ToList();

        var version = ComputeVersion(positions);
        var snap = new LiquiditySnapshotResponse
        {
            Version   = version,
            Positions = positions,
            Available = positions
                .GroupBy(p => $"{p.Net}:{p.Asset}")
                .ToDictionary(g => g.Key, g => g.Sum(p => p.Available)),
            AvailableRails = new() { ["SWIFT"] = "SWIFT_PROVIDER", ["EVM"] = "KOREBRIDGE" },
            HealthScores   = new() { ["SWIFT"] = 0.95, ["EVM"] = 0.98 }
        };

        await _lock.WaitAsync(ct);
        try { _latest = snap; }
        finally { _lock.Release(); }

        var envelope = EventEnvelope.Create("liquidity.snapshot.published", snap);
        await _publisher.PublishAsync(envelope, ServiceBusTopics.InfrastructureErrors, ct);

        _log.LogInformation("LiquidityOracle: snapshot {Version} published", version);
    }

    private static string ComputeVersion(IEnumerable<LiquidityPosition> positions)
    {
        var key  = string.Join("|", positions.Select(p => $"{p.Net}:{p.Asset}:{p.LedgerBalance}:{p.FetchedAt.Ticks}"));
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(key));
        return Convert.ToHexString(hash)[..8];
    }
}
