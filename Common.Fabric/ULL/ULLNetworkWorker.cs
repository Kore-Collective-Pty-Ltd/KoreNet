using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Validators;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.ULL
{
    public sealed class ULLBankProxyChannel
    {
        [JsonPropertyName("bic")] public string? Bic { get; set; }
        [JsonPropertyName("channel")] public string? Channel { get; set; }
        [JsonPropertyName("bank")] public string? Bank { get; set; }
        [JsonPropertyName("status")] public string? Status { get; set; }
        [JsonPropertyName("endpoint_configured")] public bool EndpointConfigured { get; set; }
        [JsonPropertyName("provenance")] public string? Provenance { get; set; }
        [JsonPropertyName("unmetRequirements")] public List<string>? UnmetRequirements { get; set; }
    }

    public interface IULLBankingChannelSource
    {
        Task<ULLBankingConnection> ObserveAsync(ULLInstitutionReference institution, CancellationToken ct = default);
    }

    /// <summary>
    /// Reads per-institution channel state from bank-proxy (GET /channels/{bic}). That is the
    /// authoritative record of whether an outbound rail exists for a bank; ULL never claims a
    /// banking connection bank-proxy does not report.
    /// </summary>
    public sealed class BankProxyChannelSource : IULLBankingChannelSource
    {
        private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(8) };
        private readonly string _baseUrl;

        public BankProxyChannelSource(IConfiguration configuration)
        {
            _baseUrl = (configuration["ULL:BankProxy:BaseUrl"] ?? configuration["BANK_PROXY_URL"] ?? "http://bank-proxy.korenet.svc.cluster.local").TrimEnd('/');
        }

        public async Task<ULLBankingConnection> ObserveAsync(ULLInstitutionReference institution, CancellationToken ct = default)
        {
            var conn = new ULLBankingConnection { BankId = institution.Id, Bic = institution.Bic, ObservedAt = DateTime.UtcNow };
            if (string.IsNullOrWhiteSpace(institution.Bic))
            {
                conn.Status = "NO_BIC_REGISTERED";
                conn.Provenance = "ULL_REFERENCE_DATA";
                return conn;
            }
            try
            {
                var ch = await Http.GetFromJsonAsync<ULLBankProxyChannel>($"{_baseUrl}/channels/{Uri.EscapeDataString(institution.Bic)}", ct);
                conn.Channel = ch?.Channel ?? string.Empty;
                conn.Status = ch?.Status ?? "UNKNOWN";
                conn.EndpointConfigured = ch?.EndpointConfigured ?? false;
                conn.UnmetRequirements = ch?.UnmetRequirements ?? new List<string>();
                conn.Provenance = ch?.Provenance ?? "BANK_PROXY";
            }
            catch (Exception ex) when (ex is not OperationCanceledException || !ct.IsCancellationRequested)
            {
                conn.Status = "BANK_PROXY_UNREACHABLE";
                conn.Provenance = "UNAVAILABLE";
                conn.UnmetRequirements = new List<string> { ex.Message };
            }
            return conn;
        }
    }

    /// <summary>
    /// Keeps the ULL network truthful: registers this host replica as a SELF validator and
    /// heartbeats it, re-probes every REMOTE validator, re-probes CBDC endpoints, and refreshes
    /// banking channel state from bank-proxy for every institution ULL knows about.
    /// </summary>
    public sealed class ULLNetworkWorker : BackgroundService
    {
        private static readonly TimeSpan Interval = TimeSpan.FromSeconds(30);
        private static readonly TimeSpan BankingInterval = TimeSpan.FromMinutes(2);
        private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(8) };

        private readonly IULLStateStore _store;
        private readonly IULLInstitutionRegistry _registry;
        private readonly IULLBankingChannelSource _banking;
        private readonly ILogger<ULLNetworkWorker> _logger;
        private readonly string _selfId;
        private readonly string _region;
        private DateTime _lastBankingRefresh = DateTime.MinValue;

        public ULLNetworkWorker(IULLStateStore store, IULLInstitutionRegistry registry, IULLBankingChannelSource banking, IConfiguration configuration, ILogger<ULLNetworkWorker> logger)
        {
            _store = store;
            _registry = registry;
            _banking = banking;
            _logger = logger;
            _region = AzureGlobalValidatorNetwork.ResolveHostRegion(configuration);
            var host = Environment.GetEnvironmentVariable("POD_NAME") ?? Environment.GetEnvironmentVariable("HOSTNAME") ?? Environment.MachineName;
            _selfId = $"ull-self-{_region}-{host}".ToLowerInvariant();
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            var registered = false;
            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    if (!registered)
                    {
                        await _store.UpsertValidatorAsync(new ULLValidatorRecord
                        {
                            ValidatorId = _selfId,
                            Region = _region,
                            Endpoint = $"in-cluster://{_selfId}",
                            Tier = "TIER1",
                            Kind = "SELF",
                            Capabilities = new List<string> { "LEDGER_INGESTION", "LIQUIDITY_AGGREGATION", "COMPLIANCE_VALIDATION" },
                            ComplianceLevel = AzureGlobalValidatorNetwork.GetRegionComplianceLevel(_region),
                            RegisteredAt = DateTime.UtcNow
                        });
                        registered = true;
                        _logger.LogInformation("ULL: SELF validator {ValidatorId} registered in {Region}", _selfId, _region);
                    }

                    await _store.HeartbeatValidatorAsync(_selfId, AzureGlobalValidatorNetwork.SelfHeartbeatTtl);
                    await PruneDeadSelfValidatorsAsync();
                    await ReprobeRemoteValidatorsAsync(stoppingToken);
                    await ReprobeCbdcAsync(stoppingToken);

                    if (DateTime.UtcNow - _lastBankingRefresh >= BankingInterval)
                    {
                        await RefreshBankingAsync(stoppingToken);
                        _lastBankingRefresh = DateTime.UtcNow;
                    }
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                {
                    break;
                }
                catch (Exception ex)
                {
                    registered = false;
                    _logger.LogError(ex, "ULL: network maintenance cycle failed — validator {ValidatorId} heartbeat may lapse", _selfId);
                }

                try { await Task.Delay(Interval, stoppingToken); }
                catch (OperationCanceledException) { break; }
            }

            try { await _store.RemoveValidatorAsync(_selfId); }
            catch (Exception ex) { _logger.LogWarning(ex, "ULL: could not deregister {ValidatorId} on shutdown; heartbeat TTL will expire it", _selfId); }
        }

        private async Task PruneDeadSelfValidatorsAsync()
        {
            foreach (var v in (await _store.GetValidatorsAsync()).Where(v => v.Kind == "SELF" && v.ValidatorId != _selfId))
            {
                if (!await _store.IsValidatorAliveAsync(v.ValidatorId) && DateTime.UtcNow - v.RegisteredAt > TimeSpan.FromMinutes(10))
                {
                    await _store.RemoveValidatorAsync(v.ValidatorId);
                    _logger.LogInformation("ULL: pruned dead SELF validator {ValidatorId} (heartbeat expired)", v.ValidatorId);
                }
            }
        }

        private async Task ReprobeRemoteValidatorsAsync(CancellationToken ct)
        {
            foreach (var v in (await _store.GetValidatorsAsync()).Where(v => v.Kind == "REMOTE"))
            {
                if (!Uri.TryCreate(v.Endpoint, UriKind.Absolute, out var endpoint))
                    continue;
                var (status, latency, detail) = await AzureGlobalValidatorNetwork.ProbeAsync(endpoint, ct);
                v.LastProbeAt = DateTime.UtcNow;
                v.LastProbeStatus = status;
                v.LastProbeLatencyMs = latency;
                v.LastProbeDetail = detail;
                await _store.UpsertValidatorAsync(v);
            }
        }

        private async Task ReprobeCbdcAsync(CancellationToken ct)
        {
            foreach (var c in await _store.GetCbdcConnectionsAsync())
            {
                if (!Uri.TryCreate(c.ApiEndpoint, UriKind.Absolute, out var endpoint))
                    continue;
                try
                {
                    using var resp = await Http.GetAsync(endpoint, ct);
                    c.LastProbeStatus = (int)resp.StatusCode;
                    c.Status = resp.IsSuccessStatusCode ? "CONNECTED" : "ENDPOINT_ERROR";
                }
                catch (Exception ex) when (ex is not OperationCanceledException || !ct.IsCancellationRequested)
                {
                    c.LastProbeStatus = null;
                    c.Status = "UNREACHABLE";
                }
                c.LastProbeAt = DateTime.UtcNow;
                await _store.UpsertCbdcConnectionAsync(c);
            }
        }

        private async Task RefreshBankingAsync(CancellationToken ct)
        {
            var ids = new HashSet<string>(_registry.References.Select(r => r.Id), StringComparer.OrdinalIgnoreCase);
            foreach (var inst in await _store.GetInstitutionsAsync())
                ids.Add(inst.InstitutionId);

            foreach (var id in ids)
            {
                var reference = _registry.Resolve(id) ?? new ULLInstitutionReference { Id = id };
                await _store.UpsertBankingConnectionAsync(await _banking.ObserveAsync(reference, ct));
            }
        }
    }
}
