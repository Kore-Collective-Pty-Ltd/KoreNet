using System;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services
{
    /// <summary>
    /// Publishes periodic heartbeats for all configured bot personas:
    ///   1. POST <c>/api/v1/fleet/agents/{agentId}/heartbeat</c> on the
    ///      KoreNet API (legacy HTTP path).
    ///   2. (Slice F) Publish a JSON envelope with subject
    ///      <c>agent.heartbeat</c> to the <c>sentinel-events</c> Service Bus
    ///      topic so consumers across the fleet can observe liveness without
    ///      requiring HTTP connectivity to the API.
    /// Bus publication is best-effort and never disables the HTTP path.
    /// </summary>
    public sealed class FleetHeartbeatReporterService : BackgroundService, IAsyncDisposable
    {
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly ILogger<FleetHeartbeatReporterService> _logger;

        private ServiceBusClient? _busClient;
        private ServiceBusSender? _busSender;
        private bool _busInitialised;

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
            var bots = _configuration.GetSection("BotAgents").GetChildren().ToList();
            var client = _httpClientFactory.CreateClient("FleetHeartbeat");
            var sender = await GetBusSenderAsync(ct);

            var httpReported = 0;
            var busReported  = 0;

            foreach (var bot in bots)
            {
                var appId = bot["AppId"];
                if (string.IsNullOrWhiteSpace(appId))
                    continue;

                // ---- (1) HTTP heartbeat (legacy path) ---------------------
                var url = $"{apiBase.TrimEnd('/')}/api/v1/fleet/agents/{appId}/heartbeat";
                using (var request = new HttpRequestMessage(HttpMethod.Post, url))
                {
                    request.Headers.TryAddWithoutValidation("X-Heartbeat-Source", "msteams-notification");
                    request.Headers.TryAddWithoutValidation("X-Agent-Error-Count", "0");

                    try
                    {
                        using var response = await client.SendAsync(request, ct);
                        if (response.IsSuccessStatusCode)
                            httpReported++;
                        else
                            _logger.LogDebug("Heartbeat for {AppId} returned {StatusCode}", appId, (int)response.StatusCode);
                    }
                    catch (Exception ex) when (!ct.IsCancellationRequested)
                    {
                        _logger.LogDebug(ex, "HTTP heartbeat for {AppId} failed", appId);
                    }
                }

                // ---- (2) Service Bus heartbeat (Slice F) ------------------
                if (sender is not null)
                {
                    try
                    {
                        var payload = new
                        {
                            agentId       = appId,
                            source        = "msteams-notification",
                            errorCount    = 0,
                            currentLoad   = 0f,
                            reportedAt    = DateTime.UtcNow.ToString("o"),
                            correlationId = Guid.NewGuid().ToString("D"),
                        };

                        var body = JsonSerializer.Serialize(payload);
                        var message = new ServiceBusMessage(Encoding.UTF8.GetBytes(body))
                        {
                            Subject       = "agent.heartbeat",
                            ContentType   = "application/json",
                            MessageId     = Guid.NewGuid().ToString("D"),
                            CorrelationId = payload.correlationId,
                        };
                        message.ApplicationProperties["agentId"]  = appId;
                        message.ApplicationProperties["heartbeat"] = "true";

                        await sender.SendMessageAsync(message, ct);
                        busReported++;
                    }
                    catch (Exception ex) when (!ct.IsCancellationRequested)
                    {
                        _logger.LogDebug(ex, "Bus heartbeat for {AppId} failed", appId);
                    }
                }
            }

            _logger.LogInformation(
                "Fleet heartbeats reported: http={HttpReported}/{Total} bus={BusReported}/{Total}",
                httpReported, bots.Count, busReported, bots.Count);
        }

        private async ValueTask<ServiceBusSender?> GetBusSenderAsync(CancellationToken ct)
        {
            if (_busInitialised)
                return _busSender;

            _busInitialised = true;

            if (!_configuration.GetValue("Fleet:HeartbeatBusEnabled", true))
            {
                _logger.LogInformation("Fleet heartbeat bus publication disabled via Fleet:HeartbeatBusEnabled=false");
                return null;
            }

            var topic = _configuration["Fleet:HeartbeatTopic"] ?? "sentinel-events";

            var fqdn = _configuration["Fleet:ServiceBusNamespaceFqdn"]
                ?? Environment.GetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN")
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_FQDN");

            var conn = _configuration["Fleet:ServiceBusConnectionString"]
                ?? _configuration["ServiceBus:ConnectionString"]
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

            try
            {
                if (!string.IsNullOrWhiteSpace(fqdn))
                {
                    _logger.LogInformation(
                        "Fleet heartbeat reporter: connecting to bus namespace {Fqdn} via Workload Identity",
                        fqdn);
                    _busClient = new ServiceBusClient(fqdn, new DefaultAzureCredential());
                }
                else if (!string.IsNullOrWhiteSpace(conn))
                {
                    _logger.LogInformation("Fleet heartbeat reporter: connecting to bus via connection string fallback");
                    _busClient = new ServiceBusClient(conn);
                }
                else
                {
                    _logger.LogInformation(
                        "Fleet heartbeat reporter: no Service Bus FQDN or connection string configured; " +
                        "bus heartbeats disabled (HTTP path still active)");
                    return null;
                }

                _busSender = _busClient.CreateSender(topic);
                await Task.Yield();
                return _busSender;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Fleet heartbeat reporter: failed to initialise Service Bus sender for topic={Topic}; " +
                    "bus heartbeats disabled (HTTP path still active)", topic);
                _busSender = null;
                if (_busClient is not null)
                {
                    try { await _busClient.DisposeAsync(); } catch { /* ignore */ }
                    _busClient = null;
                }
                return null;
            }
        }

        public override async Task StopAsync(CancellationToken cancellationToken)
        {
            await base.StopAsync(cancellationToken);
            await DisposeBusAsync();
        }

        public async ValueTask DisposeAsync()
        {
            await DisposeBusAsync();
            GC.SuppressFinalize(this);
        }

        private async Task DisposeBusAsync()
        {
            try
            {
                if (_busSender is not null)
                {
                    await _busSender.DisposeAsync();
                    _busSender = null;
                }
                if (_busClient is not null)
                {
                    await _busClient.DisposeAsync();
                    _busClient = null;
                }
            }
            catch (Exception ex)
            {
                _logger.LogDebug(ex, "Fleet heartbeat reporter: error disposing bus client");
            }
        }
    }
}
