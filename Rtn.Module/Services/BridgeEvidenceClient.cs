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
