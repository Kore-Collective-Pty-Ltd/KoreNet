using System;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services
{
    /// <summary>
    /// Publishes periodic heartbeats for all configured bot personas to the fleet registry API.
    /// </summary>
    public sealed class FleetHeartbeatReporterService : BackgroundService
    {
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly ILogger<FleetHeartbeatReporterService> _logger;

        public FleetHeartbeatReporterService(
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            ILogger<FleetHeartbeatReporterService> logger)
        {
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _logger = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            var intervalSeconds = _configuration.GetValue("Fleet:HeartbeatIntervalSeconds", 60);
            var enabled = _configuration.GetValue("Fleet:HeartbeatReporterEnabled", true);
            if (!enabled)
            {
                _logger.LogInformation("Fleet heartbeat reporter disabled via Fleet:HeartbeatReporterEnabled=false");
                return;
            }

            await Task.Delay(TimeSpan.FromSeconds(15), stoppingToken);

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await ReportHeartbeatsAsync(stoppingToken);
                }
                catch (Exception ex) when (!stoppingToken.IsCancellationRequested)
                {
                    _logger.LogWarning(ex, "Fleet heartbeat reporting cycle failed");
                }

                await Task.Delay(TimeSpan.FromSeconds(intervalSeconds), stoppingToken);
            }
        }

        private async Task ReportHeartbeatsAsync(CancellationToken ct)
        {
            var apiBase = _configuration["Fleet:ApiBaseUrl"]
                ?? "http://korenet-api.korenet.svc.cluster.local:8080";
            var bots = _configuration.GetSection("BotAgents").GetChildren();
            var client = _httpClientFactory.CreateClient("FleetHeartbeat");
            var reported = 0;

            foreach (var bot in bots)
            {
                var appId = bot["AppId"];
                if (string.IsNullOrWhiteSpace(appId))
                    continue;

                var url = $"{apiBase.TrimEnd('/')}/api/v1/fleet/agents/{appId}/heartbeat";
                using var request = new HttpRequestMessage(HttpMethod.Post, url);
                request.Headers.TryAddWithoutValidation("X-Heartbeat-Source", "msteams-notification");
                request.Headers.TryAddWithoutValidation("X-Agent-Error-Count", "0");

                using var response = await client.SendAsync(request, ct);
                if (response.IsSuccessStatusCode)
                    reported++;
                else
                    _logger.LogDebug("Heartbeat for {AppId} returned {StatusCode}", appId, (int)response.StatusCode);
            }

            _logger.LogInformation("Fleet heartbeats reported: {Reported}/{Total}", reported, bots.Count());
        }
    }
}
