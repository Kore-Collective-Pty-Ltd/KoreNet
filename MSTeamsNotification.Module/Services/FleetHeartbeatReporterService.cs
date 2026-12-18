using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Messaging.ServiceBus;
using Azure.Security.KeyVault.Secrets;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using Microsoft.Bot.Connector.Authentication;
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
        private readonly BotFrameworkAuthentication _botAuthentication;
        private readonly ConcurrentDictionary<string, (byte[] Key, DateTimeOffset ExpiresAt)> _lickKeyCache = new(StringComparer.Ordinal);
        private readonly Lazy<SecretClient> _secretClient;
        private IReadOnlyDictionary<string, string>? _fleetFolders;

        private ServiceBusClient? _busClient;
        private ServiceBusSender? _busSender;
        private bool _busInitialised;

        public FleetHeartbeatReporterService(
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            BotFrameworkAuthentication botAuthentication,
            ILogger<FleetHeartbeatReporterService> logger)
        {
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _botAuthentication = botAuthentication;
            _logger = logger;
            _secretClient = new Lazy<SecretClient>(() =>
            {
                var vault = configuration["Fleet:AgentLickKeyVaultUrl"]
                    ?? Environment.GetEnvironmentVariable("AZURE_KEYVAULT_URL")
                    ?? Environment.GetEnvironmentVariable("AZURE_KEYVAULT_URI")
                    ?? "https://koreconfigsa.vault.azure.net/";
                return new SecretClient(new Uri(vault), new WorkloadIdentityCredential());
            });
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
                ?? "http://korenet-api:8080";
            var bots = _configuration.GetSection("BotAgents").GetChildren().ToList();
            var client = _httpClientFactory.CreateClient("FleetHeartbeat");
            var sender = await GetBusSenderAsync(ct);

            var httpReported = 0;
            var busReported  = 0;

            var fleetFolders = LoadFleetFolders();
            var multiBotAuth = _botAuthentication as MultiBotAuthentication;
            var eligibleBots = 0;
            var distinctAppIds = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

            foreach (var bot in bots)
            {
                var appId = bot["AppId"];
                if (string.IsNullOrWhiteSpace(appId))
                    continue;
                if (!distinctAppIds.Add(appId))
                    continue;

                // The multi-bot Teams host is the actual runtime for these
                // personas. Only personas present in the fleet registry AND
                // successfully registered in the runtime authentication surface
                // may emit; entries that are retired, unknown, or missing
                // credentials fail closed rather than being swept.
                if (!fleetFolders.TryGetValue(appId, out var folder))
                    continue;
                if (multiBotAuth is not null && !multiBotAuth.IsRegisteredBot(appId))
                    continue;

                var lickKey = await TryGetAgentLickKeyAsync(folder, ct);
                if (lickKey is null)
                    continue;
                eligibleBots++;

                var lickTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var httpLickSig = LickHmac.ComputeHexHmac(string.Empty, lickTs, lickKey);

                var url = $"{apiBase.TrimEnd('/')}/api/v1/fleet/agents/{appId}/heartbeat";
                using (var request = new HttpRequestMessage(HttpMethod.Post, url))
                {
                    request.Headers.TryAddWithoutValidation("X-Heartbeat-Source", $"agent-self:{appId}");
                    request.Headers.TryAddWithoutValidation("X-Agent-Error-Count", "0");
                    request.Headers.TryAddWithoutValidation("x-lick-agent", appId);
                    request.Headers.TryAddWithoutValidation("x-lick-ts", lickTs);
                    request.Headers.TryAddWithoutValidation("x-lick-sig", httpLickSig);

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

                if (sender is not null)
                {
                    try
                    {
                        var busLickTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                        var payload = new
                        {
                            agentId       = appId,
                            source        = $"agent-self:{appId}",
                            runtimeHost   = "msteams-notification",
                            errorCount    = 0,
                            currentLoad   = 0f,
                            reportedAt    = DateTime.UtcNow.ToString("o"),
                            correlationId = Guid.NewGuid().ToString("D"),
                            lickAgent     = appId,
                            lickTs        = busLickTs,
                            lickSig       = LickHmac.ComputeHexHmac(appId, busLickTs, lickKey),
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
                "Fleet self-heartbeats reported by multi-bot runtime: http={HttpReported}/{Total} bus={BusReported}/{Total} configured={Configured}",
                httpReported, eligibleBots, busReported, eligibleBots, distinctAppIds.Count);
        }

        private IReadOnlyDictionary<string, string> LoadFleetFolders()
        {
            if (_fleetFolders is not null)
                return _fleetFolders;

            var result = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            foreach (var candidate in new[]
            {
                Path.Combine(AppContext.BaseDirectory, "fleet-registry.json"),
                Path.Combine(Directory.GetCurrentDirectory(), "fleet-registry.json"),
            })
            {
                try
                {
                    if (!File.Exists(candidate))
                        continue;
                    using var doc = JsonDocument.Parse(File.ReadAllText(candidate));
                    var root = doc.RootElement;
                    var agents = root.ValueKind == JsonValueKind.Array
                        ? root
                        : root.TryGetProperty("agents", out var arr) ? arr : default;
                    if (agents.ValueKind != JsonValueKind.Array)
                        continue;
                    foreach (var agent in agents.EnumerateArray())
                    {
                        if (agent.TryGetProperty("botId", out var botId) &&
                            agent.TryGetProperty("folder", out var folder))
                        {
                            var id = botId.GetString();
                            var folderName = folder.GetString();
                            if (!string.IsNullOrWhiteSpace(id) && !string.IsNullOrWhiteSpace(folderName))
                                result[id] = folderName;
                        }
                    }
                    if (result.Count > 0)
                        break;
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to load fleet registry for heartbeat folder mapping from {Path}", candidate);
                }
            }

            _fleetFolders = result;
            return result;
        }

        private async Task<byte[]?> TryGetAgentLickKeyAsync(string folder, CancellationToken ct)
        {
            var secretName = string.Format(
                _configuration["Fleet:AgentLickKeySecretNameFormat"] ?? "fleet-{0}-lick-hmac-key",
                folder);
            var now = DateTimeOffset.UtcNow;
            if (_lickKeyCache.TryGetValue(secretName, out var cached) && now < cached.ExpiresAt)
                return cached.Key;

            try
            {
                var secret = await _secretClient.Value.GetSecretAsync(secretName, cancellationToken: ct);
                var key = DecodeLickKey(secret.Value.Value);
                _lickKeyCache[secretName] = (key, now.AddSeconds(_configuration.GetValue("Fleet:AgentLickKeyCacheSeconds", 300)));
                return key;
            }
            catch (Exception ex)
            {
                _logger.LogDebug(ex, "Per-agent LICK key unavailable for hosted fleet agent folder {Folder}", folder);
                return null;
            }
        }

        private static byte[] DecodeLickKey(string secret)
        {
            var value = (secret ?? string.Empty).Trim();
            if (value.StartsWith("0x", StringComparison.OrdinalIgnoreCase))
            {
                try { return Convert.FromHexString(value[2..]); }
                catch { }
            }
            if (value.Length == 64 && value.All(Uri.IsHexDigit))
                return Convert.FromHexString(value);
            try
            {
                var decoded = Convert.FromBase64String(value);
                if (decoded.Length > 0)
                    return decoded;
            }
            catch { }
            return Encoding.UTF8.GetBytes(value);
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

            var conn = _configuration["Fleet:HeartbeatServiceBusConnectionString"]
                ?? _configuration["Fleet:ServiceBusConnectionString"]
                ?? _configuration["ServiceBus:ConnectionString"]
                // The API heartbeat consumer is bound to the bond namespace.
                // Prefer the bond secret before legacy generic aliases so the
                // roster sweep and consumer stay on the same sentinel-events topic.
                ?? Environment.GetEnvironmentVariable("FLEET_HEARTBEAT_SERVICEBUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_BOND_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

            // Delegate construction to the centralised factory: Workload-Identity
            // first, connection-string fallback runs through
            // AzureServiceBusManagedPolicy, and any exception during construction
            // is logged + swallowed (factory returns null) so the HTTP heartbeat
            // path always stays available.
            _busClient = ServiceBusClientFactory.CreateFromExplicit(
                fqdn,
                conn,
                _logger,
                clientLabel: "fleet-heartbeat-reporter");

            if (_busClient is null)
            {
                _logger.LogInformation(
                    "Fleet heartbeat reporter: bus client could not be constructed; " +
                    "bus heartbeats disabled (HTTP path still active)");
                return null;
            }

            try
            {
                _busSender = _busClient.CreateSender(topic);
                await Task.Yield();
                return _busSender;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Fleet heartbeat reporter: failed to create sender for topic={Topic}; " +
                    "bus heartbeats disabled (HTTP path still active)", topic);
                _busSender = null;
                try { await _busClient.DisposeAsync(); } catch { /* ignore */ }
                _busClient = null;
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
