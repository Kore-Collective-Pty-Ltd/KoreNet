using System.Net.Http.Json;
using Grpc.Net.Client;
using KoreBridge.Module.Protos;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Rtn.Module.Models;

namespace Rtn.Module.Services
{
    /// <summary>
    /// Independent corroboration source for bridge-transfer claims.
    /// A bridge document/event is a claim — it verifies only when the
    /// bridge's own status surface confirms it (KoreBridge gRPC
    /// GetBridgeStatus, or BitcoinService /api/bridge/swap/{id}/status).
    /// Every source fails CLOSED: unreachable, timeout or ambiguous data
    /// contributes nothing and the claim stays UNCORROBORATED.
    /// Evidence strings carry provenance: "&lt;source&gt;:&lt;ref&gt;:&lt;status&gt;".
    /// Negative evidence is suffixed *_mismatch so the verifier downgrades
    /// to CONTRADICTED.
    /// </summary>
    public interface IBridgeEvidenceSource
    {
        Task<List<string>> CorroborateAsync(ConfirmationClaim claim);
    }

    /// <summary>KoreBridge gRPC status source (GetBridgeStatus).</summary>
    public sealed class KoreBridgeGrpcEvidenceSource : IBridgeEvidenceSource
    {
        private readonly KoreBridgeService.KoreBridgeServiceClient? _client;
        private readonly ILogger _logger;

        public KoreBridgeGrpcEvidenceSource(IConfiguration config,
            ILogger<KoreBridgeGrpcEvidenceSource> logger)
        {
            _logger = logger;
            var address = config["KoreBridge:Address"];
            if (string.IsNullOrEmpty(address))
            {
                _client = null;   // unconfigured -> contributes nothing
                return;
            }
            _client = new KoreBridgeService.KoreBridgeServiceClient(
                GrpcChannel.ForAddress(address));
        }

        public async Task<List<string>> CorroborateAsync(ConfirmationClaim claim)
        {
            if (_client is null || string.IsNullOrEmpty(claim.Reference))
                return new();
            var tag = $"korebridge:{claim.Reference[..Math.Min(20, claim.Reference.Length)]}";
            try
            {
                var resp = await _client.GetBridgeStatusAsync(
                    new BridgeStatusRequest { TransferKoreId = claim.Reference });
                return resp.Status?.ToUpperInvariant() switch
                {
                    "COMPLETED" or "CONFIRMED" when !string.IsNullOrEmpty(resp.TargetTxHash)
                        => new() { $"{tag}:{resp.Status.ToLowerInvariant()} mint={resp.TargetTxHash[..Math.Min(20, resp.TargetTxHash.Length)]}" },
                    "COMPLETED" or "CONFIRMED" => new() { $"{tag}:{resp.Status.ToLowerInvariant()}" },
                    "FAILED" => new() { $"{tag}:status_mismatch" },
                    _ => new(),   // pending/not_found -> no evidence
                };
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "KoreBridge evidence lookup failed for {Ref}",
                    claim.Reference);
                return new();
            }
        }
    }

    /// <summary>BitcoinService bridge REST status source
    /// (GET {base}/api/bridge/swap/{ref}/status).</summary>
    public sealed class BitcoinBridgeEvidenceSource : IBridgeEvidenceSource
    {
        private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(5) };
        private readonly string? _base;
        private readonly ILogger _logger;

        public BitcoinBridgeEvidenceSource(IConfiguration config,
            ILogger<BitcoinBridgeEvidenceSource> logger)
        {
            _logger = logger;
            var b = config["BitcoinService:BaseUrl"];
            _base = string.IsNullOrEmpty(b) ? null : b.TrimEnd('/');
        }

        public async Task<List<string>> CorroborateAsync(ConfirmationClaim claim)
        {
            if (_base is null || string.IsNullOrEmpty(claim.Reference))
                return new();
            var tag = $"btcbridge:{claim.Reference[..Math.Min(20, claim.Reference.Length)]}";
            try
            {
                var data = await Http.GetFromJsonAsync<SwapStatus>(
                    $"{_base}/api/bridge/swap/{claim.Reference}/status");
                if (data is null) return new();
                var status = (data.Status ?? "").ToLowerInvariant();
                if (status is "not_found" or "error" or "")
                    return new();
                if (status == "failed")
                    return new() { $"{tag}:status_mismatch" };
                if (status != "completed")
                    return new();   // initiated/pending — not yet evidence
                if (claim.Amount > 0 &&
                    Math.Abs(data.InputAmount - claim.Amount) > 0.01m)
                    return new() { $"{tag}:amount_mismatch" };
                if (!string.IsNullOrEmpty(claim.Currency) &&
                    !string.Equals(data.FromAsset, claim.Currency,
                        StringComparison.OrdinalIgnoreCase))
                    return new() { $"{tag}:asset_mismatch" };
                if (string.IsNullOrEmpty(data.TargetTxHash))
                    return new();
                return new() { $"{tag}:completed mint={data.TargetTxHash[..Math.Min(20, data.TargetTxHash.Length)]}" };
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "BTC bridge evidence lookup failed for {Ref}",
                    claim.Reference);
                return new();
            }
        }

        private sealed class SwapStatus
        {
            public string? Status { get; set; }
            public decimal InputAmount { get; set; }
            public string? FromAsset { get; set; }
            public string? SourceTxHash { get; set; }
            public string? TargetTxHash { get; set; }
        }
    }

    /// <summary>Generic REST status source for the wider bridge fleet:
    /// korenet-bridges chain pairs, koresafe-vale corridors, valebridge,
    /// swiftbridge, lifebridge, ledgerbridge, continentalbridge. Each
    /// provider's base comes from config key
    /// <c>Bridges:&lt;Provider&gt;:BaseUrl</c>; common status paths are
    /// probed in order. Fail-closed like every other source.</summary>
    public sealed class FleetBridgeEvidenceSource : IBridgeEvidenceSource
    {
        private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(5) };
        private static readonly string[] Providers =
        {
            "korenet-bridges", "koresafe", "valebridge", "swiftbridge",
            "lifebridge", "ledgerbridge", "continentalbridge", "wormhole",
        };
        private static readonly string[] StatusPaths =
        {
            "/api/bridge/swap/{0}/status",
            "/api/bridge/status?transferKoreId={0}",
            "/api/bridge/status?ref={0}",
            "/status/{0}",
            "/v1/transfers/{0}",
        };

        private readonly Dictionary<string, string> _bases = new();
        private readonly ILogger _logger;

        public FleetBridgeEvidenceSource(IConfiguration config,
            ILogger<FleetBridgeEvidenceSource> logger)
        {
            _logger = logger;
            foreach (var p in Providers)
            {
                var b = config[$"Bridges:{p}:BaseUrl"];
                if (!string.IsNullOrEmpty(b))
                    _bases[p] = b.TrimEnd('/');
            }
        }

        public async Task<List<string>> CorroborateAsync(ConfirmationClaim claim)
        {
            if (string.IsNullOrEmpty(claim.Reference)) return new();
            foreach (var (tag, b) in _bases)
            {
                foreach (var path in StatusPaths)
                {
                    Json? data;
                    try
                    {
                        data = await Http.GetFromJsonAsync<Json>(
                            b + string.Format(path, claim.Reference));
                    }
                    catch (Exception ex)
                    {
                        _logger.LogDebug(ex, "bridge probe {Tag} failed", tag);
                        break;  // this provider is down — next provider
                    }
                    if (data is null) continue;
                    var refs = Interpret(tag, claim, data);
                    if (refs.Count > 0) return refs;  // definitive answer
                    if (data.Status is not null) break;  // answered w/o evidence — don't probe other paths
                }
            }
            return new();
        }

        internal static List<string> Interpret(string tag, ConfirmationClaim claim, Json data)
        {
            var status = (data.Status ?? "").ToLowerInvariant();
            var rt = $"{tag}:{claim.Reference[..Math.Min(20, claim.Reference.Length)]}";
            if (status is "not_found" or "error" or "") return new();
            if (status is "failed" or "rejected" or "cancelled")
                return new() { $"{rt}:status_mismatch" };
            if (status is not ("completed" or "settled" or "confirmed" or "released"))
                return new();
            var amt = data.Amount ?? data.InputAmount;
            var asset = data.Asset ?? data.FromAsset;
            if (claim.Amount > 0 && amt.HasValue &&
                Math.Abs(amt.Value - claim.Amount) > 0.01m)
                return new() { $"{rt}:amount_mismatch" };
            if (!string.IsNullOrEmpty(claim.Currency) && asset is not null &&
                !asset.Equals(claim.Currency, StringComparison.OrdinalIgnoreCase))
                return new() { $"{rt}:asset_mismatch" };
            return new() { $"{rt}:{status}" };
        }

        internal sealed class Json
        {
            public string? Status { get; set; }
            public decimal? Amount { get; set; }
            public decimal? InputAmount { get; set; }
            public string? Asset { get; set; }
            public string? FromAsset { get; set; }
        }
    }

    /// <summary>
    /// Estate-wide evidence source: every estate component with a
    /// <c>rest:&lt;TAG&gt;</c> evidence hint is probed at config key
    /// <c>Estate:&lt;TAG&gt;:BaseUrl</c> across ledger/settlement status
    /// paths. Covers ledgers, korechain api/rpc, routers, oracles, bank
    /// and edge agents, gateways, pipelines, corridors, toggles, vaults,
    /// control plane, mesh, sentinel, monitoring and identity surfaces.
    /// Unset base = not probed — fail closed; a definitive failed /
    /// mismatch response is negative evidence.
    /// </summary>
    public sealed class EstateEvidenceSource : IBridgeEvidenceSource
    {
        private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(5) };
        private static readonly string[] StatusPaths =
        {
            "/api/transactions/{0}/status",
            "/api/settlement/{0}/status",
            "/api/ledger/records/{0}",
            "/api/status/{0}",
            "/v1/settlements/{0}",
            "/v1/transfers/{0}",
            "/status/{0}",
        };

        private readonly Dictionary<string, List<string>> _bases = new(
            StringComparer.OrdinalIgnoreCase);
        private readonly ILogger _logger;

        public EstateEvidenceSource(IConfiguration config,
            ILogger<EstateEvidenceSource> logger)
        {
            _logger = logger;
            // {tag: [base,...]} — Estate:<TAG>:BaseUrl config wins; else
            // each component's verified in-cluster service endpoint.
            // Multiple components may share a tag (56 edge agents on EDGE).
            foreach (var c in Estate.EstateRegistry.Components
                         .Where(c => c.Evidence.StartsWith(
                             "rest:", StringComparison.Ordinal)))
            {
                var tag = c.Evidence[5..];
                var b = config[$"Estate:{tag}:BaseUrl"];
                var base_ = !string.IsNullOrEmpty(b)
                    ? b.TrimEnd('/')
                    : c.Namespace == "azure"
                        ? null   // vault.azure.net — env override only
                        : $"http://{Estate.EstateRegistry.ServiceFqdn(c)}";
                if (base_ is null) continue;
                if (!_bases.TryGetValue(tag, out var list))
                    _bases[tag] = list = new();
                if (!list.Contains(base_)) list.Add(base_);
            }
        }

        public async Task<List<string>> CorroborateAsync(ConfirmationClaim claim)
        {
            if (string.IsNullOrEmpty(claim.Reference)) return new();
            foreach (var (tag, bases) in _bases)
            {
                foreach (var b in bases)
                {
                    foreach (var path in StatusPaths)
                    {
                        FleetBridgeEvidenceSource.Json? data;
                        try
                        {
                            data = await Http.GetFromJsonAsync<FleetBridgeEvidenceSource.Json>(
                                b + string.Format(path, claim.Reference));
                        }
                        catch (Exception ex)
                        {
                            _logger.LogDebug(ex, "estate probe {Tag} failed", tag);
                            break;
                        }
                        if (data is null) continue;
                        var refs = FleetBridgeEvidenceSource.Interpret(tag, claim, data);
                        if (refs.Count > 0) return refs;
                        if (data.Status is not null) break;
                    }
                }
            }
            return new();
        }
    }

    /// <summary>Fan out to all configured bridge sources.</summary>
    public sealed class CompositeBridgeEvidenceSource : IBridgeEvidenceSource
    {
        private readonly IReadOnlyList<IBridgeEvidenceSource> _sources;

        public CompositeBridgeEvidenceSource(IConfiguration config,
            ILoggerFactory loggerFactory)
        {
            _sources = new IBridgeEvidenceSource[]
            {
                new KoreBridgeGrpcEvidenceSource(config,
                    loggerFactory.CreateLogger<KoreBridgeGrpcEvidenceSource>()),
                new BitcoinBridgeEvidenceSource(config,
                    loggerFactory.CreateLogger<BitcoinBridgeEvidenceSource>()),
                new FleetBridgeEvidenceSource(config,
                    loggerFactory.CreateLogger<FleetBridgeEvidenceSource>()),
                new EstateEvidenceSource(config,
                    loggerFactory.CreateLogger<EstateEvidenceSource>()),
            };
        }

        public async Task<List<string>> CorroborateAsync(ConfirmationClaim claim)
        {
            var out_ = new List<string>();
            foreach (var s in _sources)
            {
                try { out_.AddRange(await s.CorroborateAsync(claim)); }
                catch { /* a broken source contributes nothing — fail closed */ }
            }
            return out_;
        }
    }
}
