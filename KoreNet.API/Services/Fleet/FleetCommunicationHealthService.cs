using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Fleet
{
    public interface IFleetCommunicationHealthService
    {
        Task<FleetCommunicationHealthReport> CheckAsync(string correlationId, CancellationToken ct = default);
    }

    public sealed class FleetCommunicationHealthReport
    {
        public string CorrelationId { get; init; } = string.Empty;
        public string OverallStatus { get; init; } = "UNKNOWN";
        public bool FailClosed { get; init; } = true;
        public IReadOnlyList<FleetHealthProbeResult> Probes { get; init; } = Array.Empty<FleetHealthProbeResult>();
        public DateTime Timestamp { get; init; } = DateTime.UtcNow;
    }

    public sealed class FleetHealthProbeResult
    {
        public string Name { get; init; } = string.Empty;
        public bool Healthy { get; init; }
        public string Detail { get; init; } = string.Empty;
    }

    public sealed class FleetCommunicationHealthService : IFleetCommunicationHealthService
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly IFleetRegistry _fleetRegistry;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly ILogger<FleetCommunicationHealthService> _logger;

        public FleetCommunicationHealthService(
            IEventPublisher eventPublisher,
            IFleetRegistry fleetRegistry,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            ILogger<FleetCommunicationHealthService> logger)
        {
            _eventPublisher = eventPublisher;
            _fleetRegistry = fleetRegistry;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _logger = logger;
        }

        public async Task<FleetCommunicationHealthReport> CheckAsync(string correlationId, CancellationToken ct = default)
        {
            var probes = new List<FleetHealthProbeResult>();

            var teamsBotUrl = _configuration["Fleet:TeamsBotHealthUrl"]
                ?? "http://msteams-notification.default.svc.cluster.local:8080/health";
            probes.Add(await ProbeHttpAsync("teams-bot", teamsBotUrl, ct));

            var apiHealthUrl = _configuration["Fleet:ApiHealthUrl"]
                ?? "http://127.0.0.1:8080/health";
            probes.Add(await ProbeHttpAsync("korenet-api", apiHealthUrl, ct));

            var sbHealthy = false;
            try
            {
                sbHealthy = await _eventPublisher.HealthAsync(ct);
                probes.Add(new FleetHealthProbeResult
                {
                    Name = "eventbus",
                    Healthy = sbHealthy,
                    Detail = sbHealthy ? "Service Bus publisher connected" : "Service Bus publisher not connected"
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "{CorrelationId} EventBus health probe failed", correlationId);
                probes.Add(new FleetHealthProbeResult
                {
                    Name = "eventbus",
                    Healthy = false,
                    Detail = ex.Message
                });
            }

            var expectedAgents = _configuration.GetValue("Fleet:ExpectedAgentCount", 28);
            var registeredAgents = _fleetRegistry.Agents.Count;
            probes.Add(new FleetHealthProbeResult
            {
                Name = "fleet-registry",
                Healthy = registeredAgents >= expectedAgents,
                Detail = $"Registry has {registeredAgents} fleet agents (minimum expected {expectedAgents})"
            });

            var unhealthy = probes.FindAll(p => !p.Healthy);
            var overall = unhealthy.Count == 0 ? "HEALTHY" : unhealthy.Count <= 1 ? "DEGRADED" : "CRITICAL";

            return new FleetCommunicationHealthReport
            {
                CorrelationId = correlationId,
                OverallStatus = overall,
                FailClosed = unhealthy.Count > 0,
                Probes = probes,
                Timestamp = DateTime.UtcNow
            };
        }

        private async Task<FleetHealthProbeResult> ProbeHttpAsync(string name, string url, CancellationToken ct)
        {
            try
            {
                var client = _httpClientFactory.CreateClient("FleetHealth");
                client.Timeout = TimeSpan.FromSeconds(8);
                using var response = await client.GetAsync(url, ct);
                return new FleetHealthProbeResult
                {
                    Name = name,
                    Healthy = response.IsSuccessStatusCode,
                    Detail = $"GET {url} ? {(int)response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                return new FleetHealthProbeResult
                {
                    Name = name,
                    Healthy = false,
                    Detail = $"GET {url} failed: {ex.Message}"
                };
            }
        }
    }
}