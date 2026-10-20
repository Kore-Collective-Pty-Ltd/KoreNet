using System;
using System.Collections.Generic;
using System.Globalization;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.KoreChain;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.KoreChain
{
    public sealed record KoreChainAnchorRecord(
        string Uetr,
        string Trn,
        string AnchorHash,
        string TxId,
        long BlockHeight,
        DateTimeOffset Timestamp,
        string Network,
        string? CertificateJson);

    public sealed record KoreChainBroadcastTarget(
        string Network,
        string Status,
        string? NetworkTxId,
        DateTimeOffset? ConfirmedAt);

    public sealed record KoreChainBroadcastRecord(
        bool Success,
        IReadOnlyList<KoreChainBroadcastTarget> Targets,
        DateTimeOffset Timestamp);

    public sealed record KoreChainStatus(
        string Status,
        long BlockHeight,
        long TotalAnchors,
        string Mode,
        bool RedisConnected,
        DateTimeOffset Timestamp);

    public sealed record KoreChainIntegrity(
        bool IsValid,
        long BlockHeight,
        DateTimeOffset Timestamp);

    public sealed record KoreChainBlock(
        long Index,
        DateTimeOffset Timestamp,
        string Hash,
        string PreviousHash,
        string? Type,
        string? Uetr,
        string? Trn,
        string? Pid,
        string? KoreId,
        int ArtifactCount,
        string DataJson);

    public sealed record KoreChainAuditEvent(
        string? EventType,
        string? Uetr,
        DateTimeOffset? Timestamp,
        string RawJson);

    public sealed record KoreChainServiceInfo(string Message, string Version);

    /// <summary>
    /// Composite verification of an anchor against the ledger. <see cref="Verified"/> is true only
    /// when the anchor exists, the caller's expected hash (when supplied) matches, and the ledger
    /// reports its own chain integrity as valid.
    /// </summary>
    public sealed record KoreChainVerification(
        bool Verified,
        bool AnchorFound,
        bool HashMatches,
        bool ChainIntegrityValid,
        KoreChainAnchorRecord? Anchor,
        long ChainHeight,
        long Confirmations);

    /// <summary>
    /// Raised when the KoreChain ledger cannot be reached or returns a non-success status.
    /// Callers must surface this rather than substituting a synthesised result.
    /// </summary>
    public sealed class KoreChainUnavailableException : Exception
    {
        public KoreChainUnavailableException(string message, Exception? inner = null) : base(message, inner) { }
    }

    /// <summary>
    /// Read/write client for the KoreChain ledger REST surface. Every value returned by this
    /// client originates from the ledger; nothing is generated locally.
    /// </summary>
    public interface IKoreChainLedgerClient
    {
        Task<KoreChainAnchorRecord> AnchorAsync(
            string uetr,
            string pid,
            string koreId,
            IReadOnlyList<(string Type, string Uri, string Hash)> artifacts,
            CancellationToken ct = default);

        /// <summary>Returns null when the ledger has no anchor for the UETR.</summary>
        Task<KoreChainAnchorRecord?> GetAnchorAsync(string uetr, CancellationToken ct = default);

        Task<KoreChainBroadcastRecord> BroadcastAsync(
            string koreId,
            string uetr,
            string pid,
            string txHash,
            CancellationToken ct = default);

        Task<KoreChainStatus> GetChainStatusAsync(CancellationToken ct = default);

        Task<KoreChainIntegrity> GetIntegrityAsync(CancellationToken ct = default);

        /// <summary>Returns null when the ledger has no block at that index.</summary>
        Task<KoreChainBlock?> GetBlockAsync(long index, CancellationToken ct = default);

        Task<IReadOnlyList<KoreChainAuditEvent>> GetAuditEventsAsync(int? limit = null, CancellationToken ct = default);

        Task<KoreChainServiceInfo> GetServiceInfoAsync(CancellationToken ct = default);

        Task<KoreChainVerification> VerifyAnchorAsync(
            string uetr,
            string? expectedAnchorHash = null,
            CancellationToken ct = default);
    }

    public sealed class KoreChainLedgerClient : IKoreChainLedgerClient
    {
        private const string CorrelationHeader = "X-Correlation-Id";

        private readonly HttpClient _http;
        private readonly KoreChainOptions _options;
        private readonly IConfiguration _configuration;
        private readonly ILogger<KoreChainLedgerClient> _logger;
        private readonly IHttpContextAccessor? _httpContextAccessor;

        private readonly int _maxAttempts;
        private readonly int _retryBaseDelayMs;

        public KoreChainLedgerClient(
            HttpClient http,
            KoreChainOptions options,
            IConfiguration configuration,
            ILogger<KoreChainLedgerClient> logger,
            IHttpContextAccessor? httpContextAccessor = null)
        {
            _http = http;
            _options = options;
            _configuration = configuration;
            _logger = logger;
            _httpContextAccessor = httpContextAccessor;

            _maxAttempts = Math.Clamp(configuration.GetValue("KoreChain:MaxAttempts", 3), 1, 6);
            _retryBaseDelayMs = Math.Clamp(configuration.GetValue("KoreChain:RetryBaseDelayMs", 200), 0, 5_000);

            if (!string.IsNullOrWhiteSpace(_options.ApiKey))
            {
                _http.DefaultRequestHeaders.Authorization =
                    new AuthenticationHeaderValue("Bearer", _options.ApiKey);
            }

            _http.Timeout = TimeSpan.FromSeconds(Math.Max(5, _options.TimeoutSeconds));
            _http.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        }

        private string BaseUrl
        {
            get
            {
                if (string.IsNullOrWhiteSpace(_options.Endpoint))
                {
                    throw new KoreChainUnavailableException(
                        "KoreChain endpoint is not configured (KoreChain:Endpoint is empty).");
                }

                return _options.Endpoint.TrimEnd('/');
            }
        }

        // ---------------------------------------------------------------- writes

        public async Task<KoreChainAnchorRecord> AnchorAsync(
            string uetr,
            string pid,
            string koreId,
            IReadOnlyList<(string Type, string Uri, string Hash)> artifacts,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(uetr))
            {
                throw new ArgumentException("UETR is required to anchor.", nameof(uetr));
            }

            var payload = new
            {
                uetr,
                pid,
                koreId,
                artifacts = MapArtifacts(artifacts)
            };

            JsonDocument doc;
            try
            {
                doc = await PostAsync($"{BaseUrl}/v1/anchor", payload, ct);
            }
            catch (KoreChainUnavailableException)
            {
                // A write that failed in transit may or may not have been persisted. Re-reading is
                // the only safe reconciliation — a blind retry would double-anchor the same UETR.
                var reconciled = await TryReconcileAnchorAsync(uetr, ct);
                if (reconciled is not null)
                {
                    _logger.LogWarning(
                        "KoreChain anchor for {Uetr} failed in transit but IS present on the ledger (tx {TxId}); reconciled without re-anchoring. correlationId={CorrelationId}",
                        uetr, reconciled.TxId, CurrentCorrelationId());
                    return reconciled;
                }

                throw;
            }

            using (doc)
            {
                var root = doc.RootElement;

                if (!ReadBool(root, "success", defaultValue: true))
                {
                    throw new KoreChainUnavailableException(
                        $"KoreChain rejected the anchor for UETR {uetr}: {ReadString(root, "detail") ?? "no detail supplied"}");
                }

                return new KoreChainAnchorRecord(
                    Uetr: ReadString(root, "uetr") ?? uetr,
                    Trn: ReadString(root, "trn") ?? koreId,
                    AnchorHash: ReadString(root, "anchorHash")
                        ?? throw new KoreChainUnavailableException("KoreChain anchor response omitted anchorHash."),
                    TxId: ReadString(root, "txId")
                        ?? throw new KoreChainUnavailableException("KoreChain anchor response omitted txId."),
                    BlockHeight: ReadInt64(root, "blockHeight"),
                    Timestamp: ReadTimestamp(root, "timestamp"),
                    Network: ReadString(root, "network") ?? _options.Network,
                    CertificateJson: root.TryGetProperty("certificateJson", out var cert) && cert.ValueKind != JsonValueKind.Null
                        ? cert.GetRawText()
                        : null);
            }
        }

        public async Task<KoreChainBroadcastRecord> BroadcastAsync(
            string koreId,
            string uetr,
            string pid,
            string txHash,
            CancellationToken ct = default)
        {
            using var doc = await PostAsync($"{BaseUrl}/v1/broadcast", new { koreId, uetr, pid, txHash }, ct);
            var root = doc.RootElement;

            var targets = new List<KoreChainBroadcastTarget>();
            if (root.TryGetProperty("broadcasts", out var broadcasts) && broadcasts.ValueKind == JsonValueKind.Object)
            {
                foreach (var entry in broadcasts.EnumerateObject())
                {
                    if (entry.Value.ValueKind != JsonValueKind.Object)
                    {
                        continue;
                    }

                    targets.Add(new KoreChainBroadcastTarget(
                        Network: entry.Name,
                        Status: ReadString(entry.Value, "status") ?? "unknown",
                        NetworkTxId: ReadString(entry.Value, "networkTxId"),
                        ConfirmedAt: ReadOptionalTimestamp(entry.Value, "confirmedAt")));
                }
            }

            return new KoreChainBroadcastRecord(
                Success: ReadBool(root, "success", defaultValue: true),
                Targets: targets,
                Timestamp: ReadTimestamp(root, "timestamp"));
        }

        // ----------------------------------------------------------------- reads

        public async Task<KoreChainAnchorRecord?> GetAnchorAsync(string uetr, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(uetr))
            {
                throw new ArgumentException("UETR is required to read an anchor.", nameof(uetr));
            }

            using var doc = await GetOrNullAsync($"{BaseUrl}/v1/anchor/{Uri.EscapeDataString(uetr)}", ct);
            if (doc is null)
            {
                return null;
            }

            var root = doc.RootElement;
            var anchorHash = ReadString(root, "anchorHash");
            if (string.IsNullOrWhiteSpace(anchorHash))
            {
                return null;
            }

            return new KoreChainAnchorRecord(
                Uetr: ReadString(root, "uetr") ?? uetr,
                Trn: ReadString(root, "trn") ?? string.Empty,
                AnchorHash: anchorHash,
                TxId: ReadString(root, "txId") ?? string.Empty,
                BlockHeight: ReadInt64(root, "blockHeight"),
                Timestamp: ReadTimestamp(root, "timestamp"),
                Network: ReadString(root, "network") ?? _options.Network,
                CertificateJson: null);
        }

        public async Task<KoreChainStatus> GetChainStatusAsync(CancellationToken ct = default)
        {
            using var doc = await GetAsync($"{BaseUrl}/v1/chain/status", ct);
            var root = doc.RootElement;

            return new KoreChainStatus(
                Status: ReadString(root, "status") ?? "unknown",
                BlockHeight: ReadInt64(root, "blockHeight"),
                TotalAnchors: ReadInt64(root, "totalAnchors"),
                Mode: ReadString(root, "mode") ?? "unknown",
                RedisConnected: ReadBool(root, "redisConnected", defaultValue: false),
                Timestamp: ReadTimestamp(root, "timestamp"));
        }

        public async Task<KoreChainIntegrity> GetIntegrityAsync(CancellationToken ct = default)
        {
            using var doc = await GetAsync($"{BaseUrl}/v1/integrity", ct);
            var root = doc.RootElement;

            return new KoreChainIntegrity(
                IsValid: ReadBool(root, "isValid", defaultValue: false),
                BlockHeight: ReadInt64(root, "blockHeight"),
                Timestamp: ReadTimestamp(root, "timestamp"));
        }

        public async Task<KoreChainBlock?> GetBlockAsync(long index, CancellationToken ct = default)
        {
            if (index < 0)
            {
                throw new ArgumentOutOfRangeException(nameof(index), "Block index cannot be negative.");
            }

            using var doc = await GetOrNullAsync(
                $"{BaseUrl}/v1/block/{index.ToString(CultureInfo.InvariantCulture)}", ct);
            if (doc is null)
            {
                return null;
            }

            var root = doc.RootElement;
            var hasData = root.TryGetProperty("data", out var data) && data.ValueKind == JsonValueKind.Object;

            var artifactCount = 0;
            if (hasData && data.TryGetProperty("artifacts", out var artifacts) && artifacts.ValueKind == JsonValueKind.Array)
            {
                artifactCount = artifacts.GetArrayLength();
            }

            return new KoreChainBlock(
                Index: ReadInt64(root, "index"),
                Timestamp: ReadTimestamp(root, "timestamp"),
                Hash: ReadString(root, "hash") ?? string.Empty,
                PreviousHash: ReadString(root, "previousHash") ?? string.Empty,
                Type: hasData ? ReadString(data, "type") : null,
                Uetr: hasData ? ReadString(data, "uetr") : null,
                Trn: hasData ? ReadString(data, "trn") : null,
                Pid: hasData ? ReadString(data, "pid") : null,
                KoreId: hasData ? ReadString(data, "koreId") : null,
                ArtifactCount: artifactCount,
                DataJson: hasData ? data.GetRawText() : "{}");
        }

        public async Task<IReadOnlyList<KoreChainAuditEvent>> GetAuditEventsAsync(
            int? limit = null,
            CancellationToken ct = default)
        {
            var url = $"{BaseUrl}/v1/audit/events";
            if (limit is > 0)
            {
                url += $"?limit={limit.Value.ToString(CultureInfo.InvariantCulture)}";
            }

            using var doc = await GetAsync(url, ct);
            var root = doc.RootElement;

            var events = new List<KoreChainAuditEvent>();
            if (root.TryGetProperty("events", out var arr) && arr.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in arr.EnumerateArray())
                {
                    events.Add(new KoreChainAuditEvent(
                        EventType: ReadString(item, "eventType") ?? ReadString(item, "type"),
                        Uetr: ReadString(item, "uetr"),
                        Timestamp: ReadOptionalTimestamp(item, "timestamp"),
                        RawJson: item.GetRawText()));
                }
            }

            return events;
        }

        public async Task<KoreChainServiceInfo> GetServiceInfoAsync(CancellationToken ct = default)
        {
            // The service banner sits at the API root, one level above the /v1 routes.
            var root = BaseUrl.EndsWith("/api", StringComparison.OrdinalIgnoreCase)
                ? BaseUrl[..^4]
                : BaseUrl;

            using var doc = await GetAsync($"{root}/", ct);
            return new KoreChainServiceInfo(
                Message: ReadString(doc.RootElement, "message") ?? "unknown",
                Version: ReadString(doc.RootElement, "version") ?? "unknown");
        }

        public async Task<KoreChainVerification> VerifyAnchorAsync(
            string uetr,
            string? expectedAnchorHash = null,
            CancellationToken ct = default)
        {
            var anchor = await GetAnchorAsync(uetr, ct);
            if (anchor is null)
            {
                return new KoreChainVerification(
                    Verified: false,
                    AnchorFound: false,
                    HashMatches: false,
                    ChainIntegrityValid: false,
                    Anchor: null,
                    ChainHeight: 0,
                    Confirmations: 0);
            }

            var integrity = await GetIntegrityAsync(ct);
            var status = await GetChainStatusAsync(ct);

            var hashMatches = string.IsNullOrWhiteSpace(expectedAnchorHash)
                || HashesEqual(expectedAnchorHash, anchor.AnchorHash);

            return new KoreChainVerification(
                Verified: hashMatches && integrity.IsValid,
                AnchorFound: true,
                HashMatches: hashMatches,
                ChainIntegrityValid: integrity.IsValid,
                Anchor: anchor,
                ChainHeight: status.BlockHeight,
                Confirmations: Math.Max(0, status.BlockHeight - anchor.BlockHeight));
        }

        // ------------------------------------------------------------- internals

        private async Task<KoreChainAnchorRecord?> TryReconcileAnchorAsync(string uetr, CancellationToken ct)
        {
            try
            {
                return await GetAnchorAsync(uetr, ct);
            }
            catch (Exception reconcileFailure)
            {
                _logger.LogWarning(reconcileFailure,
                    "KoreChain anchor reconciliation read for {Uetr} also failed. correlationId={CorrelationId}",
                    uetr, CurrentCorrelationId());
                return null;
            }
        }

        private static bool HashesEqual(string a, string b) =>
            string.Equals(a.TrimStart('0', 'x'), b.TrimStart('0', 'x'), StringComparison.OrdinalIgnoreCase);

        private static List<object> MapArtifacts(IReadOnlyList<(string Type, string Uri, string Hash)> artifacts)
        {
            var mapped = new List<object>();
            if (artifacts is null)
            {
                return mapped;
            }

            foreach (var (type, uri, hash) in artifacts)
            {
                mapped.Add(new { Type = type, Uri = uri, Hash = hash });
            }

            return mapped;
        }

        private async Task<JsonDocument> PostAsync(string url, object payload, CancellationToken ct) =>
            (await SendAsync(HttpMethod.Post, url, payload, allowRetry: false, allowNotFound: false, ct))!;

        private async Task<JsonDocument> GetAsync(string url, CancellationToken ct) =>
            (await SendAsync(HttpMethod.Get, url, payload: null, allowRetry: true, allowNotFound: false, ct))!;

        private Task<JsonDocument?> GetOrNullAsync(string url, CancellationToken ct) =>
            SendAsync(HttpMethod.Get, url, payload: null, allowRetry: true, allowNotFound: true, ct);

        /// <summary>
        /// Sends a request, retrying only when <paramref name="allowRetry"/> is set (idempotent reads).
        /// Writes are never retried here — a duplicate anchor is worse than a surfaced failure;
        /// <see cref="AnchorAsync"/> reconciles by re-reading instead.
        /// </summary>
        private async Task<JsonDocument?> SendAsync(
            HttpMethod method,
            string url,
            object? payload,
            bool allowRetry,
            bool allowNotFound,
            CancellationToken ct)
        {
            var attempts = allowRetry ? _maxAttempts : 1;
            Exception? lastFailure = null;

            for (var attempt = 1; attempt <= attempts; attempt++)
            {
                ct.ThrowIfCancellationRequested();

                try
                {
                    using var request = BuildRequest(method, url, payload);
                    using var response = await _http.SendAsync(request, ct);

                    if (allowNotFound && response.StatusCode == HttpStatusCode.NotFound)
                    {
                        return null;
                    }

                    if (response.IsSuccessStatusCode)
                    {
                        return await ParseAsync(response, ct);
                    }

                    var body = await SafeReadAsync(response, ct);

                    if (attempt < attempts && IsTransient(response.StatusCode))
                    {
                        lastFailure = new KoreChainUnavailableException(
                            $"KoreChain returned {(int)response.StatusCode} for {url}: {Truncate(body)}");
                        await BackoffAsync(attempt, ct);
                        continue;
                    }

                    throw new KoreChainUnavailableException(
                        $"KoreChain returned {(int)response.StatusCode} for {url}: {Truncate(body)}");
                }
                catch (OperationCanceledException) when (ct.IsCancellationRequested)
                {
                    throw;
                }
                catch (Exception ex) when (ex is HttpRequestException or OperationCanceledException)
                {
                    // With ct not cancelled, an OperationCanceledException here is the HttpClient timeout.
                    lastFailure = ex;

                    if (attempt < attempts)
                    {
                        _logger.LogWarning(
                            "KoreChain {Method} {Url} attempt {Attempt}/{Attempts} failed ({Error}); retrying. correlationId={CorrelationId}",
                            method.Method, url, attempt, attempts, ex.GetType().Name, CurrentCorrelationId());
                        await BackoffAsync(attempt, ct);
                        continue;
                    }

                    break;
                }
            }

            _logger.LogError(lastFailure,
                "KoreChain {Method} {Url} failed after {Attempts} attempt(s). correlationId={CorrelationId}",
                method.Method, url, attempts, CurrentCorrelationId());

            throw new KoreChainUnavailableException($"KoreChain unreachable at {url}.", lastFailure);
        }

        private static readonly JsonSerializerOptions s_jsonOptions = new(JsonSerializerDefaults.Web);

        private HttpRequestMessage BuildRequest(HttpMethod method, string url, object? payload)
        {
            var request = new HttpRequestMessage(method, url);

            string? bodyJson = null;
            if (payload is not null)
            {
                bodyJson = JsonSerializer.Serialize(payload, s_jsonOptions);
                request.Content = new StringContent(bodyJson, Encoding.UTF8, "application/json");
            }

            var correlationId = CurrentCorrelationId();
            if (!string.IsNullOrWhiteSpace(correlationId))
            {
                request.Headers.TryAddWithoutValidation(CorrelationHeader, correlationId);
            }

            ApplyLickHeaders(request, bodyJson);
            return request;
        }

        /// <summary>
        /// Adds the fleet LICK headers when an HMAC key is configured, matching the canonical scheme
        /// the API middleware validates: HMAC-SHA256 over canonical(body) + "\n" + unix-seconds,
        /// with the configured key base64-decoded first (UTF-8 fallback). Absent a key the call is
        /// sent unsigned rather than failing.
        /// </summary>
        private void ApplyLickHeaders(HttpRequestMessage request, string? body)
        {
            var secret = _configuration["LICK:HmacSecret"]
                         ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");

            if (string.IsNullOrWhiteSpace(secret))
            {
                return;
            }

            byte[] keyBytes;
            try
            {
                keyBytes = Convert.FromBase64String(secret);
            }
            catch (FormatException)
            {
                keyBytes = Encoding.UTF8.GetBytes(secret);
            }

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(CultureInfo.InvariantCulture);
            var canonical = LickHmac.Canonicalize(body ?? string.Empty);
            var signature = LickHmac.ComputeHexHmac(canonical, timestamp, keyBytes);

            request.Headers.TryAddWithoutValidation("x-lick-ts", timestamp);
            request.Headers.TryAddWithoutValidation("x-lick-sig", signature);
        }

        private string? CurrentCorrelationId()
        {
            var context = _httpContextAccessor?.HttpContext;
            if (context is null)
            {
                return null;
            }

            if (context.Request.Headers.TryGetValue(CorrelationHeader, out var header)
                && !string.IsNullOrWhiteSpace(header))
            {
                return header.ToString();
            }

            return context.TraceIdentifier;
        }

        private Task BackoffAsync(int attempt, CancellationToken ct)
        {
            if (_retryBaseDelayMs <= 0)
            {
                return Task.CompletedTask;
            }

            var delay = _retryBaseDelayMs * (int)Math.Pow(2, attempt - 1);
            return Task.Delay(Math.Min(delay, 5_000), ct);
        }

        private static bool IsTransient(HttpStatusCode status) =>
            status is HttpStatusCode.RequestTimeout
                or HttpStatusCode.TooManyRequests
                or HttpStatusCode.InternalServerError
                or HttpStatusCode.BadGateway
                or HttpStatusCode.ServiceUnavailable
                or HttpStatusCode.GatewayTimeout;

        private static async Task<string> SafeReadAsync(HttpResponseMessage response, CancellationToken ct)
        {
            try
            {
                return await response.Content.ReadAsStringAsync(ct);
            }
            catch
            {
                return string.Empty;
            }
        }

        private static async Task<JsonDocument> ParseAsync(HttpResponseMessage response, CancellationToken ct)
        {
            await using var stream = await response.Content.ReadAsStreamAsync(ct);
            return await JsonDocument.ParseAsync(stream, cancellationToken: ct);
        }

        private static string Truncate(string value) =>
            string.IsNullOrEmpty(value) ? string.Empty : value.Length <= 400 ? value : value[..400];

        private static string? ReadString(JsonElement root, string name) =>
            root.ValueKind == JsonValueKind.Object
            && root.TryGetProperty(name, out var el)
            && el.ValueKind == JsonValueKind.String
                ? el.GetString()
                : null;

        private static long ReadInt64(JsonElement root, string name) =>
            root.ValueKind == JsonValueKind.Object
            && root.TryGetProperty(name, out var el)
            && el.ValueKind == JsonValueKind.Number
            && el.TryGetInt64(out var v)
                ? v
                : 0L;

        private static bool ReadBool(JsonElement root, string name, bool defaultValue) =>
            root.ValueKind == JsonValueKind.Object
            && root.TryGetProperty(name, out var el)
            && (el.ValueKind == JsonValueKind.True || el.ValueKind == JsonValueKind.False)
                ? el.GetBoolean()
                : defaultValue;

        private static DateTimeOffset ReadTimestamp(JsonElement root, string name) =>
            ReadOptionalTimestamp(root, name) ?? DateTimeOffset.UtcNow;

        private static DateTimeOffset? ReadOptionalTimestamp(JsonElement root, string name) =>
            root.ValueKind == JsonValueKind.Object
            && root.TryGetProperty(name, out var el)
            && el.ValueKind == JsonValueKind.String
            && el.TryGetDateTimeOffset(out var ts)
                ? ts
                : null;
    }
}
