using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.ULL;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public class ULLSchedulerHostedService : BackgroundService, IULLScheduler
    {
        private readonly IULLLiquidityService _liq;
        private readonly ICrossAssetAggregationService _agg;
        private readonly IULLRepository _repo;
        private readonly ILogger<ULLSchedulerHostedService> _logger;

        public ULLSchedulerHostedService(IULLLiquidityService liq, ICrossAssetAggregationService agg, IULLRepository repo, ILogger<ULLSchedulerHostedService> logger)
        {
            _liq = liq;
            _agg = agg;
            _repo = repo;
            _logger = logger;
        }

        public Task StartAsync(CancellationToken ct)
        {
            return ExecuteAsync(ct);
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            var period = TimeSpan.FromMilliseconds(100);
            while (!stoppingToken.IsCancellationRequested)
            {
                var ts = DateTimeOffset.UtcNow;
                try
                {
                    var snapshot = new LiquiditySourceSnapshot
                    {
                        Timestamp = ts,
                        SigmaQce = 0m,
                        GammaConsensusIntegral = 0m,
                        Assets = { new AssetLiquidity { AssetId = "USD", AmountUsd = 0m, Beta = 0m, Lambda = 0m } }
                    };
                    var ull = await _liq.ComputeQuantumLiquidityAsync(snapshot, stoppingToken);
                    var aggregated = await _agg.AggregateAsync(Enumerable.Repeat(ull, 1), stoppingToken);
                    await _repo.StoreSnapshotAsync(ts, ull, aggregated, stoppingToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "ULL tick failed");
                }
                await Task.Delay(period, stoppingToken);
            }
        }
    }
}
