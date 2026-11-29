using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services;

// ── Contract ───────────────────────────────────────────────────────────────────

/// <summary>
/// Direct connector to the BankservAfrica PayShap switching infrastructure (PASA rail).
/// Sits below <see cref="IPayShapService"/> and can be injected wherever a lower-level
/// switch connection is required, e.g. for settlement bridging or direct-rail testing.
/// </summary>
public interface IPayShapApiConnector
{
    Task<PayShapPaymentResult>     SubmitCreditTransferAsync(PayShapPaymentRequest request, CancellationToken ct = default);
    Task<PayShapRtpResult>         SubmitRequestToPayAsync(PayShapRtpRequest request, CancellationToken ct = default);
    Task<PayShapProxyResult>       ResolveProxyAsync(string proxyType, string proxyValue, CancellationToken ct = default);
    Task<PayShapTransactionStatus> GetTransactionStatusAsync(string txnId, CancellationToken ct = default);
    Task<PayShapQrResult>         GenerateQrCodeAsync(string beneficiaryAccount, string beneficiaryBank, decimal amount, string reference, CancellationToken ct = default);
}

// ── BankservAfrica implementation ──────────────────────────────────────────────

/// <summary>
/// Calls the BankservAfrica PayShap switch directly.
/// Auth: HMAC-SHA256 over "{id}:{timestamp}:{nonce}:{amount:F2}" using the shared API secret.
/// Headers: X-PayShap-ApiKey, X-PayShap-Timestamp, X-PayShap-Nonce, X-PayShap-Signature, X-Sender-BIC.
/// Config keys: PayShap:BankservAfricaUrl, PayShap:ApiKey, PayShap:ApiSecret, PayShap:BankBic.
/// Env fallbacks: PAYSHAP_BANKSERVAFRICA_URL, PAYSHAP_API_KEY, PAYSHAP_API_SECRET, PAYSHAP_BANK_BIC.
/// </summary>
public sealed class BankservAfricaPayShapConnector : IPayShapApiConnector
{
    private readonly HttpClient _http;
    private readonly ILogger<BankservAfricaPayShapConnector> _logger;
    private readonly IAuditTrail _audit;
    private readonly string _apiKey;
    private readonly string _apiSecret;
    private readonly string _bankBic;

    private static readonly JsonSerializerOptions _json = new(JsonSerializerDefaults.Web);

    public BankservAfricaPayShapConnector(
        HttpClient http,
        ILogger<BankservAfricaPayShapConnector> logger,
        IAuditTrail audit,
        IConfiguration config)
    {
        _http      = http;
        _logger    = logger;
        _audit     = audit;
        _apiKey    = config["PayShap:ApiKey"]    ?? Environment.GetEnvironmentVariable("PAYSHAP_API_KEY")    ?? string.Empty;
        _apiSecret = config["PayShap:ApiSecret"] ?? Environment.GetEnvironmentVariable("PAYSHAP_API_SECRET") ?? string.Empty;
        _bankBic   = config["PayShap:BankBic"]   ?? Environment.GetEnvironmentVariable("PAYSHAP_BANK_BIC")   ?? string.Empty;
    }

    // ── SubmitCreditTransferAsync ──────────────────────────────────────────────

    public async Task<PayShapPaymentResult> SubmitCreditTransferAsync(
        PayShapPaymentRequest request, CancellationToken ct)
    {
        var txnId     = $"PS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        var uetr      = Guid.NewGuid().ToString();
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var nonce     = Guid.NewGuid().ToString("N");
        var signature = BuildSignature(txnId, timestamp, nonce, request.Amount);

        var payload = new
        {
            txnId,
            uetr,
            senderBic       = request.SenderBic,
            senderAccount   = request.SenderAccount,
            senderProxy     = request.SenderProxy,
            receiverBic     = request.ReceiverBic,
            receiverAccount = request.ReceiverAccount,
            receiverProxy   = request.ReceiverProxy,
            amount          = request.Amount,
            currency        = "ZAR",
            reference       = request.Reference
        };

        using var req = BuildRequest(HttpMethod.Post, "/v1/payment", signature, timestamp, nonce);
        req.Content = new StringContent(
            JsonSerializer.Serialize(payload, _json), Encoding.UTF8, "application/json");

        _logger.LogInformation(
            "[PayShapConnector] Credit transfer {TxnId} {Amount} ZAR → {ReceiverBic}",
            txnId, request.Amount, request.ReceiverBic);

        using var resp = await _http.SendAsync(req, ct);
        var body = await resp.Content.ReadAsStringAsync(ct);

        if (!resp.IsSuccessStatusCode)
        {
            _logger.LogError(
                "[PayShapConnector] Credit transfer {TxnId} failed HTTP {Status}: {Body}",
                txnId, (int)resp.StatusCode, body);
            throw new HttpRequestException(
                $"PayShap switch rejected credit transfer ({(int)resp.StatusCode}): {body}");
        }

        var root = JsonSerializer.Deserialize<JsonElement>(body, _json);

        var bankTxnId = RequiredAcknowledgementString(root, "txnId");
        var bankUetr = RequiredAcknowledgementString(root, "uetr");
        var bankStatus = RequiredAcknowledgementString(root, "status");
        if (!Guid.TryParse(bankUetr, out var acknowledgedUetr)
            || acknowledgedUetr != Guid.Parse(uetr))
        {
            throw new InvalidOperationException("PayShap acknowledgement UETR mismatch; outcome UNKNOWN; do not retry.");
        }

        await _audit.LogAsync("PAYSHAP_CONNECTOR_CREDIT_PUSH", new
        {
            txnId,
            amount   = request.Amount,
            receiver = request.ReceiverBic
        });

        return new PayShapPaymentResult
        {
            TxnId            = bankTxnId,
            Uetr             = bankUetr,
            Status           = bankStatus,
            SettlementStatus = root.TryGetProperty("settlementStatus", out var v) ? v.GetString() ?? string.Empty : string.Empty,
            Amount           = request.Amount,
            Currency         = "ZAR",
            SettlementTimeMs = root.TryGetProperty("settlementTimeMs", out v)     ? (int)v.GetInt64()             : 0,
            SealHash         = root.TryGetProperty("sealHash",         out v)     ? v.GetString() ?? string.Empty : string.Empty,
            Timestamp        = DateTime.UtcNow
        };
    }

    private static string RequiredAcknowledgementString(JsonElement root, string name)
    {
        if (root.ValueKind != JsonValueKind.Object
            || !root.TryGetProperty(name, out var value)
            || value.ValueKind != JsonValueKind.String
            || string.IsNullOrWhiteSpace(value.GetString()))
        {
            throw new InvalidOperationException($"PayShap acknowledgement missing {name}; outcome UNKNOWN; do not retry.");
        }
        return value.GetString()!;
    }

    // ── SubmitRequestToPayAsync ────────────────────────────────────────────────

    public async Task<PayShapRtpResult> SubmitRequestToPayAsync(
        PayShapRtpRequest request, CancellationToken ct)
    {
        var rtpId     = $"RTP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var nonce     = Guid.NewGuid().ToString("N");
        var signature = BuildSignature(rtpId, timestamp, nonce, request.Amount);

        var payload = new
        {
            rtpId,
            requesterBic     = request.RequesterBic,
            requesterAccount = request.RequesterAccount,
            requesterProxy   = request.RequesterProxy,
            payerBic         = request.PayerBic,
            payerProxy       = request.PayerProxy,
            amount           = request.Amount,
            currency         = "ZAR",
            description      = request.Description,
            expiryMinutes    = request.ExpiryMinutes
        };

        using var req = BuildRequest(HttpMethod.Post, "/v1/request-to-pay", signature, timestamp, nonce);
        req.Content = new StringContent(
            JsonSerializer.Serialize(payload, _json), Encoding.UTF8, "application/json");

        _logger.LogInformation(
            "[PayShapConnector] RTP {RtpId} {Amount} ZAR → payer {PayerBic}",
            rtpId, request.Amount, request.PayerBic);

        using var resp = await _http.SendAsync(req, ct);
        var body = await resp.Content.ReadAsStringAsync(ct);

        if (!resp.IsSuccessStatusCode)
        {
            _logger.LogError(
                "[PayShapConnector] RTP {RtpId} failed HTTP {Status}: {Body}",
                rtpId, (int)resp.StatusCode, body);
            throw new HttpRequestException(
                $"PayShap switch rejected RTP ({(int)resp.StatusCode}): {body}");
        }

        var root = JsonSerializer.Deserialize<JsonElement>(body, _json);

        await _audit.LogAsync("PAYSHAP_CONNECTOR_RTP", new
        {
            rtpId,
            amount = request.Amount,
            payer  = request.PayerBic
        });

        return new PayShapRtpResult
        {
            RtpId     = root.TryGetProperty("rtpId",     out var v) ? v.GetString() ?? rtpId   : rtpId,
            Status    = root.TryGetProperty("status",    out v)     ? v.GetString() ?? "PENDING": "PENDING",
            Amount    = request.Amount,
            Currency  = "ZAR",
            ExpiresAt = root.TryGetProperty("expiresAt", out v)     ? v.GetDateTime()
                                                                     : DateTime.UtcNow.AddMinutes(request.ExpiryMinutes),
            CreatedAt = DateTime.UtcNow
        };
    }

    // ── ResolveProxyAsync ──────────────────────────────────────────────────────

    public async Task<PayShapProxyResult> ResolveProxyAsync(
        string proxyType, string proxyValue, CancellationToken ct)
    {
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var nonce     = Guid.NewGuid().ToString("N");
        // Use proxyValue as the 'id' term so the switch can correlate the lookup in its logs
        var signature = BuildSignature(proxyValue, timestamp, nonce, 0m);

        using var req = BuildRequest(
            HttpMethod.Get,
            $"/v1/proxy/resolve?type={Uri.EscapeDataString(proxyType)}&value={Uri.EscapeDataString(proxyValue)}",
            signature, timestamp, nonce);

        using var resp = await _http.SendAsync(req, ct);
        var body = await resp.Content.ReadAsStringAsync(ct);

        if (!resp.IsSuccessStatusCode)
        {
            _logger.LogError(
                "[PayShapConnector] Proxy resolve {Type}/{Value} failed HTTP {Status}: {Body}",
                proxyType, proxyValue, (int)resp.StatusCode, body);
            throw new HttpRequestException(
                $"PayShap proxy resolution failed ({(int)resp.StatusCode}): {body}");
        }

        var root = JsonSerializer.Deserialize<JsonElement>(body, _json);

        return new PayShapProxyResult
        {
            ProxyType       = proxyType,
            ProxyValue      = proxyValue,
            ResolvedBank    = root.TryGetProperty("resolvedBank",    out var v) ? v.GetString() ?? string.Empty : string.Empty,
            ResolvedBic     = root.TryGetProperty("resolvedBic",     out v)     ? v.GetString() ?? string.Empty : string.Empty,
            ResolvedAccount = root.TryGetProperty("resolvedAccount", out v)     ? v.GetString() ?? string.Empty : string.Empty,
            ResolvedName    = root.TryGetProperty("resolvedName",    out v)     ? v.GetString() ?? string.Empty : string.Empty,
            Active          = root.TryGetProperty("active",          out v) && v.GetBoolean(),
            ResolvedAt      = DateTime.UtcNow
        };
    }

    // ── GetTransactionStatusAsync ──────────────────────────────────────────────

    public async Task<PayShapTransactionStatus> GetTransactionStatusAsync(
        string txnId, CancellationToken ct)
    {
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var nonce     = Guid.NewGuid().ToString("N");
        var signature = BuildSignature(txnId, timestamp, nonce, 0m);

        using var req = BuildRequest(
            HttpMethod.Get,
            $"/v1/transaction/{Uri.EscapeDataString(txnId)}",
            signature, timestamp, nonce);

        using var resp = await _http.SendAsync(req, ct);
        var body = await resp.Content.ReadAsStringAsync(ct);

        if (!resp.IsSuccessStatusCode)
        {
            _logger.LogError(
                "[PayShapConnector] Status query {TxnId} failed HTTP {Status}: {Body}",
                txnId, (int)resp.StatusCode, body);
            throw new HttpRequestException(
                $"PayShap status query failed ({(int)resp.StatusCode}): {body}");
        }

        var root = JsonSerializer.Deserialize<JsonElement>(body, _json);

        return new PayShapTransactionStatus
        {
            TxnId            = txnId,
            Status           = root.TryGetProperty("status",           out var v) ? v.GetString() ?? string.Empty : string.Empty,
            SettlementStatus = root.TryGetProperty("settlementStatus", out v)     ? v.GetString() ?? string.Empty : string.Empty,
            Amount           = root.TryGetProperty("amount",           out v)     ? v.GetDecimal()                : 0m,
            Currency         = "ZAR",
            RetrievedAt      = DateTime.UtcNow
        };
    }

    // ── GenerateQrCodeAsync ────────────────────────────────────────────────────

    public async Task<PayShapQrResult> GenerateQrCodeAsync(
        string beneficiaryAccount, string beneficiaryBank, decimal amount, string reference, CancellationToken ct)
    {
        var qrId      = $"QR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var nonce     = Guid.NewGuid().ToString("N");
        var signature = BuildSignature(qrId, timestamp, nonce, amount);

        var payload = new
        {
            qrId,
            beneficiaryAccount,
            beneficiaryBic   = beneficiaryBank,
            amount,
            currency         = "ZAR",
            reference,
            expirySeconds    = 600   // 10 minutes — PASA QR window
        };

        using var req = BuildRequest(HttpMethod.Post, "/v1/qr/generate", signature, timestamp, nonce);
        req.Content = new StringContent(
            JsonSerializer.Serialize(payload, _json), Encoding.UTF8, "application/json");

        _logger.LogInformation(
            "[PayShapConnector] QR {QrId} {Amount} ZAR for {BeneficiaryBank}",
            qrId, amount, beneficiaryBank);

        using var resp = await _http.SendAsync(req, ct);
        var body = await resp.Content.ReadAsStringAsync(ct);

        if (!resp.IsSuccessStatusCode)
        {
            _logger.LogError(
                "[PayShapConnector] QR {QrId} failed HTTP {Status}: {Body}",
                qrId, (int)resp.StatusCode, body);
            throw new HttpRequestException(
                $"PayShap QR generation failed ({(int)resp.StatusCode}): {body}");
        }

        var root = JsonSerializer.Deserialize<JsonElement>(body, _json);

        await _audit.LogAsync("PAYSHAP_CONNECTOR_QR", new
        {
            qrId,
            amount,
            beneficiaryBank
        });

        return new PayShapQrResult
        {
            QrId          = root.TryGetProperty("qrId",          out var v) ? v.GetString() ?? qrId         : qrId,
            QrPayload     = root.TryGetProperty("qrPayload",     out v)     ? v.GetString() ?? string.Empty  : string.Empty,
            QrImageBase64 = root.TryGetProperty("qrImageBase64", out v)     ? v.GetString() ?? string.Empty  : string.Empty,
            Amount        = amount,
            Currency      = "ZAR",
            ExpiresAt     = DateTime.UtcNow.AddMinutes(10),
            GeneratedAt   = DateTime.UtcNow
        };
    }

    // ── Private helpers ────────────────────────────────────────────────────────

    private HttpRequestMessage BuildRequest(
        HttpMethod method, string path, string signature, string timestamp, string nonce)
    {
        var req = new HttpRequestMessage(method, path);
        req.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

        if (!string.IsNullOrEmpty(_apiKey))
        {
            req.Headers.Add("X-PayShap-ApiKey",    _apiKey);
            req.Headers.Add("X-PayShap-Timestamp", timestamp);
            req.Headers.Add("X-PayShap-Nonce",     nonce);
            req.Headers.Add("X-PayShap-Signature", signature);
        }

        if (!string.IsNullOrEmpty(_bankBic))
            req.Headers.Add("X-Sender-BIC", _bankBic);

        // Declare all known KoreNet egress IPs so BankservAfrica's WAF can identify the source.
        // Override via KORENET_EGRESS_IPS env var (comma-separated) if new IPs are provisioned.
        var egressIps = Environment.GetEnvironmentVariable("KORENET_EGRESS_IPS")
            ?? "172.191.111.161,172.191.98.135,172.191.137.241,40.127.12.1,20.87.234.226,102.133.232.98,102.37.177.153,20.45.133.123,20.87.252.183,4.253.1.75,20.164.80.134,20.164.75.52,102.37.234.49,102.133.233.201,4.253.65.85,4.253.13.17,4.253.99.153,4.253.88.33";
        req.Headers.TryAddWithoutValidation("X-KoreNet-Egress-IPs", egressIps);
        req.Headers.TryAddWithoutValidation("X-Sender-IP", egressIps.Split(',')[0]);

        return req;
    }

    private string BuildSignature(string id, string timestamp, string nonce, decimal amount)
    {
        if (string.IsNullOrEmpty(_apiSecret)) return string.Empty;
        var data = $"{id}:{timestamp}:{nonce}:{amount:F2}";
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_apiSecret));
        return Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(data))).ToLowerInvariant();
    }
}
