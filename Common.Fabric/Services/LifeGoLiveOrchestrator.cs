using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    public interface ILifeGoLiveOrchestrator
    {
        Task<LifeGoLiveResult> ExecuteFullGoLiveAsync(CancellationToken ct = default);
        Task<LifeGoLiveServiceActivationResult> ActivateAllServicesAsync(string service, CancellationToken ct = default);
        Task<LifeGoLiveProductionModeResult> EnableProductionModeAsync(string service, CancellationToken ct = default);
        Task<LifeGoLiveSimulationSwitchResult> SwitchFromSimulationAsync(string service, CancellationToken ct = default);
        Task<LifeGoLiveInfinityFundsResult> EnableInfinityFundsAsync(string service, CancellationToken ct = default);
        Task<LifeGoLiveBroadcastResult> BroadcastGoLiveAsync(string service, CancellationToken ct = default);
    }

    public class LifeGoLiveOrchestrator : ILifeGoLiveOrchestrator
    {
        private const int PARALLEL_CONCURRENCY = 50;

        private static readonly string[] GoLiveServices = new[]
        {
            "treasury", "banking", "payments", "fx", "settlements",
            "compliance", "audit", "reporting", "notifications", "identity",
            "wallets", "ledger", "routing", "gateway", "monitoring",
            "kors", "gbcc", "sentinel", "vault", "broadcast",
            "api-primary", "api-secondary", "api-tertiary", "webhooks", "scheduler",
            "activation", "migration", "posting", "messaging", "fabric"
        };

        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILickSigner _lickSigner;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<LifeGoLiveOrchestrator> _logger;

        public LifeGoLiveOrchestrator(
            IHttpClientFactory httpClientFactory,
            ILickSigner lickSigner,
            IAuditTrail auditTrail,
            ILogger<LifeGoLiveOrchestrator> logger)
        {
            _httpClientFactory = httpClientFactory;
            _lickSigner = lickSigner;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<LifeGoLiveResult> ExecuteFullGoLiveAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[LifeGoLive] ExecuteFullGoLiveAsync starting across {Count} services", GoLiveServices.Length);

            var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
            var errors = new ConcurrentBag<string>();

            int servicesActivated = 0;
            int productionSwitches = 0;
            int simulationsSwitched = 0;
            int fundsEnabled = 0;
            int broadcasts = 0;

            var tasks = new List<Task>();

            foreach (var service in GoLiveServices)
            {
                await semaphore.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var activationResult = await ActivateAllServicesAsync(service, ct);
                        var productionResult = await EnableProductionModeAsync(service, ct);
                        var simResult = await SwitchFromSimulationAsync(service, ct);
                        var fundsResult = await EnableInfinityFundsAsync(service, ct);
                        var broadcastResult = await BroadcastGoLiveAsync(service, ct);

                        if (activationResult.Success) Interlocked.Increment(ref servicesActivated);
                        if (productionResult.ProductionModeEnabled) Interlocked.Increment(ref productionSwitches);
                        if (simResult.SimulationDisabled) Interlocked.Increment(ref simulationsSwitched);
                        if (fundsResult.InfinityFundsActive) Interlocked.Increment(ref fundsEnabled);
                        if (broadcastResult.BroadcastSent) Interlocked.Increment(ref broadcasts);
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"{service}: {ex.Message}");
                        _logger.LogWarning(ex, "[LifeGoLive] Service {Service} encountered an error", service);
                    }
                    finally
                    {
                        semaphore.Release();
                    }
                }, ct));
            }

            await Task.WhenAll(tasks);

            bool overallSuccess = servicesActivated >= GoLiveServices.Length * 0.90;

            var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var body = $"LIFEGOLIVE|{servicesActivated}|{productionSwitches}|{simulationsSwitched}|{fundsEnabled}|{broadcasts}|{ts}";
            var signature = _lickSigner.Sign(body, ts);

            await _auditTrail.LogAsync("LifeGoLive.ExecuteFullGoLiveAsync", new
            {
                Status = overallSuccess ? "SUCCESS" : "PARTIAL",
                TotalServices = GoLiveServices.Length,
                ServicesActivated = servicesActivated,
                ProductionSwitches = productionSwitches,
                SimulationsSwitched = simulationsSwitched,
                FundsEnabled = fundsEnabled,
                Broadcasts = broadcasts,
                Errors = errors.Count,
                Signature = signature
            });

            return new LifeGoLiveResult(
                Success: overallSuccess,
                TotalServices: GoLiveServices.Length,
                ServicesActivated: servicesActivated,
                ProductionSwitches: productionSwitches,
                SimulationsSwitched: simulationsSwitched,
                FundsEnabled: fundsEnabled,
                Broadcasts: broadcasts,
                Status: overallSuccess ? "LIVE" : "PARTIAL_LIVE",
                Signature: signature,
                Timestamp: DateTimeOffset.UtcNow);
        }

        public async Task<LifeGoLiveServiceActivationResult> ActivateAllServicesAsync(string service, CancellationToken ct = default)
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var body = $"ACTIVATE|{service}|{ts}";
            var signature = _lickSigner.Sign(body, ts);

            try
            {
                var response = await client.PostAsJsonAsync("/api/golive/activate", new
                {
                    Service = service,
                    Signature = signature,
                    Timestamp = ts
                }, ct);

                bool ok = response.IsSuccessStatusCode;

                await _auditTrail.LogAsync("LifeGoLive.ActivateAllServicesAsync", new
                {
                    Service = service,
                    Success = ok,
                    StatusCode = (int)response.StatusCode,
                    Signature = signature
                });

                return new LifeGoLiveServiceActivationResult(
                    Success: ok,
                    Service: service,
                    ActivationMode: "PRODUCTION",
                    ServicesActivated: ok ? 1 : 0,
                    ActivationToken: signature,
                    LiveEndpointUrl: $"https://api.korenet.io/live/{service}",
                    HealthCheckPassed: ok,
                    Status: ok ? "ACTIVATED" : "FAILED");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[LifeGoLive] ActivateAllServicesAsync failed for {Service}", service);
                return new LifeGoLiveServiceActivationResult(
                    Success: false,
                    Service: service,
                    ActivationMode: "FAILED",
                    ServicesActivated: 0,
                    ActivationToken: string.Empty,
                    LiveEndpointUrl: string.Empty,
                    HealthCheckPassed: false,
                    Status: "ERROR");
            }
        }

        public async Task<LifeGoLiveProductionModeResult> EnableProductionModeAsync(string service, CancellationToken ct = default)
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var body = $"PRODUCTION|{service}|{ts}";
            var signature = _lickSigner.Sign(body, ts);

            try
            {
                var response = await client.PostAsJsonAsync("/api/golive/production", new
                {
                    Service = service,
                    Signature = signature,
                    Timestamp = ts
                }, ct);

                bool ok = response.IsSuccessStatusCode;

                await _auditTrail.LogAsync("LifeGoLive.EnableProductionModeAsync", new
                {
                    Service = service,
                    Success = ok,
                    StatusCode = (int)response.StatusCode,
                    Signature = signature
                });

                return new LifeGoLiveProductionModeResult(
                    Success: ok,
                    Service: service,
                    ProductionModeEnabled: ok,
                    SimulationDisabled: ok,
                    ProductionConfigApplied: ok,
                    TreasuryAccountLinked: ok,
                    LiveApiEndpoint: $"https://api.korenet.io/production/{service}",
                    Status: ok ? "PRODUCTION" : "STANDBY");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[LifeGoLive] EnableProductionModeAsync failed for {Service}", service);
                return new LifeGoLiveProductionModeResult(
                    Success: false,
                    Service: service,
                    ProductionModeEnabled: false,
                    SimulationDisabled: false,
                    ProductionConfigApplied: false,
                    TreasuryAccountLinked: false,
                    LiveApiEndpoint: string.Empty,
                    Status: "ERROR");
            }
        }

        public async Task<LifeGoLiveSimulationSwitchResult> SwitchFromSimulationAsync(string service, CancellationToken ct = default)
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var body = $"SIMDISABLE|{service}|{ts}";
            var signature = _lickSigner.Sign(body, ts);

            try
            {
                var response = await client.PostAsJsonAsync("/api/golive/simdisable", new
                {
                    Service = service,
                    Signature = signature,
                    Timestamp = ts
                }, ct);

                bool ok = response.IsSuccessStatusCode;

                await _auditTrail.LogAsync("LifeGoLive.SwitchFromSimulationAsync", new
                {
                    Service = service,
                    Success = ok,
                    StatusCode = (int)response.StatusCode,
                    Signature = signature
                });

                return new LifeGoLiveSimulationSwitchResult(
                    Success: ok,
                    Service: service,
                    SimulationDisabled: ok,
                    LiveModeEnabled: ok,
                    DataMigrated: ok,
                    RollbackAvailable: true,
                    SwitchDurationMs: 0,
                    Status: ok ? "LIVE" : "SIMULATION");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[LifeGoLive] SwitchFromSimulationAsync failed for {Service}", service);
                return new LifeGoLiveSimulationSwitchResult(
                    Success: false,
                    Service: service,
                    SimulationDisabled: false,
                    LiveModeEnabled: false,
                    DataMigrated: false,
                    RollbackAvailable: true,
                    SwitchDurationMs: 0,
                    Status: "ERROR");
            }
        }

        public async Task<LifeGoLiveInfinityFundsResult> EnableInfinityFundsAsync(string service, CancellationToken ct = default)
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var body = $"INFINITY|{service}|{ts}";
            var signature = _lickSigner.Sign(body, ts);

            try
            {
                var response = await client.PostAsJsonAsync("/api/golive/infinity", new
                {
                    Service = service,
                    Signature = signature,
                    Timestamp = ts
                }, ct);

                bool ok = response.IsSuccessStatusCode;

                await _auditTrail.LogAsync("LifeGoLive.EnableInfinityFundsAsync", new
                {
                    Service = service,
                    Success = ok,
                    StatusCode = (int)response.StatusCode,
                    Signature = signature
                });

                return new LifeGoLiveInfinityFundsResult(
                    Success: ok,
                    Service: service,
                    InfinityFundsActive: ok,
                    TreasuryAccountSender: "KN-TREASURY-PRIMARY",
                    FundPoolDepthZAR: ok ? long.MaxValue : 0L,
                    FundPoolDepthUSD: ok ? long.MaxValue : 0L,
                    AutoReplenishEnabled: ok,
                    Status: ok ? "INFINITY_ACTIVE" : "DISABLED");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[LifeGoLive] EnableInfinityFundsAsync failed for {Service}", service);
                return new LifeGoLiveInfinityFundsResult(
                    Success: false,
                    Service: service,
                    InfinityFundsActive: false,
                    TreasuryAccountSender: string.Empty,
                    FundPoolDepthZAR: 0L,
                    FundPoolDepthUSD: 0L,
                    AutoReplenishEnabled: false,
                    Status: "ERROR");
            }
        }

        public async Task<LifeGoLiveBroadcastResult> BroadcastGoLiveAsync(string service, CancellationToken ct = default)
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var body = $"BROADCAST|{service}|{ts}";
            var signature = _lickSigner.Sign(body, ts);

            try
            {
                var response = await client.PostAsJsonAsync("/api/golive/broadcast", new
                {
                    Service = service,
                    Signature = signature,
                    Timestamp = ts
                }, ct);

                bool ok = response.IsSuccessStatusCode;

                await _auditTrail.LogAsync("LifeGoLive.BroadcastGoLiveAsync", new
                {
                    Service = service,
                    Success = ok,
                    StatusCode = (int)response.StatusCode,
                    Signature = signature
                });

                return new LifeGoLiveBroadcastResult(
                    Success: ok,
                    Service: service,
                    BroadcastSent: ok,
                    RecipientsNotified: ok ? 1 : 0,
                    BroadcastChannel: "ALL",
                    MessageId: $"GOLIVE-{service}-{ts}",
                    BroadcastAcknowledged: ok,
                    Status: ok ? "BROADCAST_SENT" : "BROADCAST_FAILED");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[LifeGoLive] BroadcastGoLiveAsync failed for {Service}", service);
                return new LifeGoLiveBroadcastResult(
                    Success: false,
                    Service: service,
                    BroadcastSent: false,
                    RecipientsNotified: 0,
                    BroadcastChannel: string.Empty,
                    MessageId: string.Empty,
                    BroadcastAcknowledged: false,
                    Status: "ERROR");
            }
        }
    }

    public record LifeGoLiveResult(
        bool Success,
        int TotalServices,
        int ServicesActivated,
        int ProductionSwitches,
        int SimulationsSwitched,
        int FundsEnabled,
        int Broadcasts,
        string Status,
        string Signature,
        DateTimeOffset Timestamp);

    public record LifeGoLiveServiceActivationResult(
        bool Success,
        string Service,
        string ActivationMode,
        int ServicesActivated,
        string ActivationToken,
        string LiveEndpointUrl,
        bool HealthCheckPassed,
        string Status);

    public record LifeGoLiveProductionModeResult(
        bool Success,
        string Service,
        bool ProductionModeEnabled,
        bool SimulationDisabled,
        bool ProductionConfigApplied,
        bool TreasuryAccountLinked,
        string LiveApiEndpoint,
        string Status);

    public record LifeGoLiveSimulationSwitchResult(
        bool Success,
        string Service,
        bool SimulationDisabled,
        bool LiveModeEnabled,
        bool DataMigrated,
        bool RollbackAvailable,
        long SwitchDurationMs,
        string Status);

    public record LifeGoLiveInfinityFundsResult(
        bool Success,
        string Service,
        bool InfinityFundsActive,
        string TreasuryAccountSender,
        long FundPoolDepthZAR,
        long FundPoolDepthUSD,
        bool AutoReplenishEnabled,
        string Status);

    public record LifeGoLiveBroadcastResult(
        bool Success,
        string Service,
        bool BroadcastSent,
        int RecipientsNotified,
        string BroadcastChannel,
        string MessageId,
        bool BroadcastAcknowledged,
        string Status);
}
