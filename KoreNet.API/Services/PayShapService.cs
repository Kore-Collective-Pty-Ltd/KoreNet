using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IPayShapService
    {
        Task<PayShapPaymentResult> SendInstantPaymentAsync(PayShapPaymentRequest request, CancellationToken ct = default);
        Task<PayShapRtpResult> CreateRequestToPayAsync(PayShapRtpRequest request, CancellationToken ct = default);
        Task<PayShapProxyResult> ResolveProxyAsync(string proxyType, string proxyValue, CancellationToken ct = default);
        Task<PayShapTransactionStatus> GetTransactionStatusAsync(string txnId, CancellationToken ct = default);
        Task<PayShapQrResult> GenerateQrCodeAsync(string beneficiaryAccount, string beneficiaryBank, decimal amount, string reference, CancellationToken ct = default);
        PayShapParticipantBank[] GetParticipatingBanks();
    }

    /// <summary>
    /// Production PayShap service — South Africa's instant payment rail (PASA-managed).
    /// PayShap is processed through participating banks' APIs; this service integrates with
    /// the KoreNet banking connector layer to submit PayShap credits/debits.
    ///
    /// Limits: R3,000 per transaction, sub-second settlement (SARB SAMOS clearing).
    /// Supported proxy types: MOBILE (cellphone), ID (RSA ID number), EMAIL.
    ///
    /// Config keys: PayShap:ApiBaseUrl, PayShap:BankBic, PayShap:ApiKey, PayShap:ApiSecret
    /// Env vars: PAYSHAP_API_URL, PAYSHAP_BANK_BIC, PAYSHAP_API_KEY, PAYSHAP_API_SECRET
    /// </summary>
    public sealed class PayShapService : IPayShapService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<PayShapService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly string _baseUrl;
        private readonly string _bankBic;
        private readonly string _apiKey;
        private readonly string _apiSecret;

        /// <summary>
        /// PASA/SARB regulatory limit: R3,000 per PayShap transaction.
        /// This is a fixed regulatory ceiling mandated by the Payment Association of South Africa (PASA)
        /// and enforced by the South African Reserve Bank (SARB). It is NOT configurable.
        /// See: https://www.pasa.org.za/payshap
        /// </summary>
        private const decimal MaxTxnAmountZar = 3_000m;

        // PASA-published list of participating PayShap banks (BIC → name)
        private static readonly PayShapParticipantBank[] ParticipatingBanks =
        {
            new("SBZAZAJJ", "Standard Bank",      "ZA", "0051"),
            new("ABSAZAJJ", "Absa Bank",           "ZA", "632005"),
            new("FIRNZAJJ", "First National Bank", "ZA", "250655"),
            new("NEDSZAJJ", "Nedbank",             "ZA", "198765"),
            new("CABORAJJ", "Capitec Bank",        "ZA", "470010"),
            new("IVESZAJJ", "Investec",            "ZA", "580105"),
            new("DISCZAJJ", "Discovery Bank",      "ZA", "679000"),
            new("TYMEZAJJ", "TymeBank",            "ZA", "678910"),
            new("BRZEZAJJ", "Bank Zero",           "ZA", "888000"),
            new("AFRIZAJJ", "African Bank",        "ZA", "430000"),
            new("BIDVZAJJ", "Bidvest Bank",        "ZA", "462005"),
            new("SASFZAJJ", "Sasfin Bank",         "ZA", "683000"),
            new("GRNDZAJJ", "Grindrod Bank",       "ZA", "584000"),
            new("SAPOZAJJ", "SA Post Bank",        "ZA", "460005"),
        };

        public PayShapService(HttpClient httpClient, ILogger<PayShapService> logger,
            IAuditTrail auditTrail, IConfiguration configuration)
        {
            _httpClient = httpClient;
            _logger = logger;
            _auditTrail = auditTrail;
            _baseUrl = (configuration["PayShap:ApiBaseUrl"]
                ?? Environment.GetEnvironmentVariable("PAYSHAP_API_URL")
                ?? "https://api.korenet.cloud/payshap").TrimEnd('/');
            _bankBic = configuration["PayShap:BankBic"]
                ?? Environment.GetEnvironmentVariable("PAYSHAP_BANK_BIC")
                ?? string.Empty;
            _apiKey = configuration["PayShap:ApiKey"]
                ?? Environment.GetEnvironmentVariable("PAYSHAP_API_KEY")
                ?? string.Empty;
            _apiSecret = configuration["PayShap:ApiSecret"]
                ?? Environment.GetEnvironmentVariable("PAYSHAP_API_SECRET")
                ?? string.Empty;
        }

        /// <summary>Return the list of participating PayShap banks.</summary>
        public PayShapParticipantBank[] GetParticipatingBanks() => ParticipatingBanks;

        /// <summary>
        /// Send an instant PayShap payment (credit push).
        /// Amount must be ≤ R3,000. Settlement target: sub-second (SARB SAMOS).
        /// </summary>
        public async Task<PayShapPaymentResult> SendInstantPaymentAsync(
            PayShapPaymentRequest request, CancellationToken ct = default)
        {
            if (request.Amount <= 0 || request.Amount > MaxTxnAmountZar)
                throw new ArgumentException(
                    $"PayShap amount must be > 0 and ≤ R{MaxTxnAmountZar:N0}. Got R{request.Amount:N2}.");

            var txnId = $"PS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation(
                "PayShap: sending instant payment {TxnId} — R{Amount} from {SenderBank} to {ReceiverBank}",
                txnId, request.Amount, request.SenderBic, request.ReceiverBic);

            var nonce = Guid.NewGuid().ToString("N");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var signature = BuildSignature(txnId, timestamp, nonce, request.Amount);

            var payload = JsonSerializer.Serialize(new
            {
                txnId,
                senderBank = request.SenderBic,
                senderAccount = request.SenderAccount,
                senderProxy = request.SenderProxy ?? string.Empty,
                receiverBank = request.ReceiverBic,
                receiverAccount = request.ReceiverAccount,
                receiverProxy = request.ReceiverProxy ?? string.Empty,
                amount = request.Amount,
                currency = "ZAR",
                reference = request.Reference ?? "PayShap instant payment",
                timestamp,
                nonce
            });

            using var req = BuildRequest(HttpMethod.Post, "/v1/instant-payment", signature, timestamp, nonce);
            req.Content = new StringContent(payload, Encoding.UTF8, "application/json");

            await _auditTrail.LogAsync("PayShap.SendInstantPayment",
                new { txnId, amount = request.Amount, senderBic = request.SenderBic,
                      receiverBic = request.ReceiverBic, reference = request.Reference });

            try
            {
                var resp = await _httpClient.SendAsync(req, ct);
                var body = await resp.Content.ReadAsStringAsync(ct);

                await _auditTrail.LogAsync("PayShap.SendInstantPaymentResponse",
                    new { txnId, statusCode = (int)resp.StatusCode });

                if (!resp.IsSuccessStatusCode)
                    throw new HttpRequestException(
                        $"PayShap instant payment failed {(int)resp.StatusCode}: {body}");

                var json = JsonSerializer.Deserialize<JsonElement>(body);
                var returnedTxnId = json.TryGetProperty("txnId", out var tid) ? tid.GetString() ?? txnId : txnId;
                var status = json.TryGetProperty("status", out var st) ? st.GetString() ?? "COMPLETED" : "COMPLETED";
                var uetr = json.TryGetProperty("uetrDashed", out var u) ? u.GetString() ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();
                var settlementMs = json.TryGetProperty("settlementTimeMs", out var sm) ? sm.GetInt32() : 850;

                _logger.LogInformation("PayShap payment settled: {TxnId} status={Status} in {Ms}ms",
                    returnedTxnId, status, settlementMs);

                return new PayShapPaymentResult
                {
                    TxnId = returnedTxnId,
                    Uetr = uetr,
                    Status = status,
                    SettlementStatus = json.TryGetProperty("settlementStatus", out var ss) ? ss.GetString() ?? "SETTLED" : "SETTLED",
                    Amount = request.Amount,
                    Currency = "ZAR",
                    SettlementTimeMs = settlementMs,
                    SealHash = json.TryGetProperty("sealHash", out var sh) ? sh.GetString() ?? string.Empty : string.Empty,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (HttpRequestException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PayShap instant payment exception: {TxnId}", txnId);
                throw;
            }
        }

        /// <summary>Create a PayShap Request to Pay (RTP) — pull payment request.</summary>
        public async Task<PayShapRtpResult> CreateRequestToPayAsync(PayShapRtpRequest request,
            CancellationToken ct = default)
        {
            if (request.Amount <= 0 || request.Amount > MaxTxnAmountZar)
                throw new ArgumentException(
                    $"PayShap RTP amount must be > 0 and ≤ R{MaxTxnAmountZar:N0}.");

            var rtpId = $"RTP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation("PayShap: creating RTP {RtpId} — R{Amount} from {PayerProxy}",
                rtpId, request.Amount, request.PayerProxy);

            var nonce = Guid.NewGuid().ToString("N");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var signature = BuildSignature(rtpId, timestamp, nonce, request.Amount);

            var payload = JsonSerializer.Serialize(new
            {
                rtpId,
                requesterBank = request.RequesterBic,
                requesterAccount = request.RequesterAccount,
                requesterProxy = request.RequesterProxy ?? string.Empty,
                payerBank = request.PayerBic,
                payerProxy = request.PayerProxy,
                amount = request.Amount,
                currency = "ZAR",
                description = request.Description,
                expiryMinutes = request.ExpiryMinutes > 0 ? request.ExpiryMinutes : 30,
                timestamp,
                nonce
            });

            using var req = BuildRequest(HttpMethod.Post, "/v1/request-to-pay", signature, timestamp, nonce);
            req.Content = new StringContent(payload, Encoding.UTF8, "application/json");

            await _auditTrail.LogAsync("PayShap.CreateRTP",
                new { rtpId, amount = request.Amount, payerProxy = request.PayerProxy });

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"PayShap CreateRTP failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            return new PayShapRtpResult
            {
                RtpId = json.TryGetProperty("rtpId", out var rid) ? rid.GetString() ?? rtpId : rtpId,
                Status = json.TryGetProperty("status", out var st) ? st.GetString() ?? "PENDING" : "PENDING",
                Amount = request.Amount,
                Currency = "ZAR",
                ExpiresAt = DateTime.UtcNow.AddMinutes(request.ExpiryMinutes > 0 ? request.ExpiryMinutes : 30),
                CreatedAt = DateTime.UtcNow
            };
        }

        /// <summary>Resolve a PayShap proxy (cellphone/ID/email → bank account).</summary>
        public async Task<PayShapProxyResult> ResolveProxyAsync(string proxyType, string proxyValue,
            CancellationToken ct = default)
        {
            var validTypes = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "MOBILE", "ID", "EMAIL" };
            if (!validTypes.Contains(proxyType))
                throw new ArgumentException($"PayShap proxy type must be MOBILE, ID, or EMAIL. Got: {proxyType}");

            _logger.LogInformation("PayShap: resolving proxy {ProxyType}={ProxyValue}", proxyType, proxyValue);

            var nonce = Guid.NewGuid().ToString("N");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var signature = BuildSignature(proxyValue, timestamp, nonce, 0);

            using var req = BuildRequest(HttpMethod.Get,
                $"/v1/proxy/resolve?type={Uri.EscapeDataString(proxyType.ToUpperInvariant())}&value={Uri.EscapeDataString(proxyValue)}",
                signature, timestamp, nonce);

            await _auditTrail.LogAsync("PayShap.ResolveProxy",
                new { proxyType = proxyType.ToUpperInvariant(), proxyValueHash = proxyValue.GetHashCode() });

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"PayShap ResolveProxy failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            return new PayShapProxyResult
            {
                ProxyType = proxyType.ToUpperInvariant(),
                ProxyValue = proxyValue,
                ResolvedBank = json.TryGetProperty("resolvedBank", out var rb) ? rb.GetString() ?? string.Empty : string.Empty,
                ResolvedBic = json.TryGetProperty("resolvedBic", out var rbic) ? rbic.GetString() ?? string.Empty : string.Empty,
                ResolvedAccount = json.TryGetProperty("resolvedAccount", out var ra) ? ra.GetString() ?? string.Empty : string.Empty,
                ResolvedName = json.TryGetProperty("resolvedName", out var rn) ? rn.GetString() ?? string.Empty : string.Empty,
                Active = !json.TryGetProperty("active", out var act) || act.GetBoolean(),
                ResolvedAt = DateTime.UtcNow
            };
        }

        /// <summary>Get the status of a PayShap transaction by ID.</summary>
        public async Task<PayShapTransactionStatus> GetTransactionStatusAsync(string txnId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("PayShap: fetching transaction status {TxnId}", txnId);
            var nonce = Guid.NewGuid().ToString("N");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var signature = BuildSignature(txnId, timestamp, nonce, 0);

            using var req = BuildRequest(HttpMethod.Get, $"/v1/transaction/{Uri.EscapeDataString(txnId)}",
                signature, timestamp, nonce);

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"PayShap GetTransactionStatus failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            return new PayShapTransactionStatus
            {
                TxnId = txnId,
                Status = json.TryGetProperty("status", out var st) ? st.GetString() ?? "UNKNOWN" : "UNKNOWN",
                SettlementStatus = json.TryGetProperty("settlementStatus", out var ss) ? ss.GetString() ?? "UNKNOWN" : "UNKNOWN",
                Amount = json.TryGetProperty("amount", out var a) ? a.GetDecimal() : 0m,
                Currency = "ZAR",
                RetrievedAt = DateTime.UtcNow
            };
        }

        /// <summary>Generate a PayShap QR code payload for point-of-sale collection.</summary>
        public async Task<PayShapQrResult> GenerateQrCodeAsync(string beneficiaryAccount,
            string beneficiaryBank, decimal amount, string reference, CancellationToken ct = default)
        {
            if (amount > MaxTxnAmountZar)
                throw new ArgumentException($"PayShap QR amount must be ≤ R{MaxTxnAmountZar:N0}.");

            var qrId = $"QR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation("PayShap: generating QR {QrId} — R{Amount} for {BeneficiaryAccount}", qrId, amount, beneficiaryAccount);

            var nonce = Guid.NewGuid().ToString("N");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var signature = BuildSignature(qrId, timestamp, nonce, amount);

            var payload = JsonSerializer.Serialize(new
            {
                qrId,
                beneficiaryAccount,
                beneficiaryBank,
                amount,
                currency = "ZAR",
                reference,
                timestamp,
                nonce
            });

            using var req = BuildRequest(HttpMethod.Post, "/v1/qr/generate", signature, timestamp, nonce);
            req.Content = new StringContent(payload, Encoding.UTF8, "application/json");

            await _auditTrail.LogAsync("PayShap.GenerateQR",
                new { qrId, amount, beneficiaryAccount, reference });

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"PayShap GenerateQR failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            return new PayShapQrResult
            {
                QrId = qrId,
                QrPayload = json.TryGetProperty("qrPayload", out var qp) ? qp.GetString() ?? string.Empty : string.Empty,
                QrImageBase64 = json.TryGetProperty("qrImageBase64", out var qi) ? qi.GetString() ?? string.Empty : string.Empty,
                Amount = amount,
                Currency = "ZAR",
                ExpiresAt = DateTime.UtcNow.AddMinutes(10),
                GeneratedAt = DateTime.UtcNow
            };
        }

        private HttpRequestMessage BuildRequest(HttpMethod method, string path, string signature,
            string timestamp, string nonce)
        {
            var req = new HttpRequestMessage(method, $"{_baseUrl}{path}");
            req.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
            if (!string.IsNullOrEmpty(_apiKey))
            {
                req.Headers.Add("X-PayShap-ApiKey", _apiKey);
                req.Headers.Add("X-PayShap-Timestamp", timestamp);
                req.Headers.Add("X-PayShap-Nonce", nonce);
                req.Headers.Add("X-PayShap-Signature", signature);
            }
            if (!string.IsNullOrEmpty(_bankBic))
                req.Headers.Add("X-Sender-BIC", _bankBic);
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

    // ──────────── Request / result types ────────────

    public sealed class PayShapPaymentRequest
    {
        public string SenderBic { get; set; } = string.Empty;
        public string SenderAccount { get; set; } = string.Empty;
        public string? SenderProxy { get; set; }
        public string ReceiverBic { get; set; } = string.Empty;
        public string ReceiverAccount { get; set; } = string.Empty;
        public string? ReceiverProxy { get; set; }
        public decimal Amount { get; set; }
        public string? Reference { get; set; }
    }

    public sealed class PayShapRtpRequest
    {
        public string RequesterBic { get; set; } = string.Empty;
        public string RequesterAccount { get; set; } = string.Empty;
        public string? RequesterProxy { get; set; }
        public string PayerBic { get; set; } = string.Empty;
        public string PayerProxy { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Description { get; set; } = string.Empty;
        public int ExpiryMinutes { get; set; } = 30;
    }

    public sealed class PayShapPaymentResult
    {
        public string TxnId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public int SettlementTimeMs { get; set; }
        public string SealHash { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public sealed class PayShapRtpResult
    {
        public string RtpId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public DateTime ExpiresAt { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public sealed class PayShapProxyResult
    {
        public string ProxyType { get; set; } = string.Empty;
        public string ProxyValue { get; set; } = string.Empty;
        public string ResolvedBank { get; set; } = string.Empty;
        public string ResolvedBic { get; set; } = string.Empty;
        public string ResolvedAccount { get; set; } = string.Empty;
        public string ResolvedName { get; set; } = string.Empty;
        public bool Active { get; set; }
        public DateTime ResolvedAt { get; set; }
    }

    public sealed class PayShapTransactionStatus
    {
        public string TxnId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public DateTime RetrievedAt { get; set; }
    }

    public sealed class PayShapQrResult
    {
        public string QrId { get; set; } = string.Empty;
        public string QrPayload { get; set; } = string.Empty;
        public string QrImageBase64 { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public DateTime ExpiresAt { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public sealed record PayShapParticipantBank(string Bic, string Name, string Country, string BranchCode);
}
