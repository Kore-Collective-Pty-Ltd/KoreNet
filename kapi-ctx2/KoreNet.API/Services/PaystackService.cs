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
    public interface IPaystackService
    {
        Task<PaystackInitResult> InitializeTransactionAsync(string email, long amountKobo, string currency, string reference, string callbackUrl, CancellationToken ct = default);
        Task<PaystackVerifyResult> VerifyTransactionAsync(string reference, CancellationToken ct = default);
        Task<PaystackTransferRecipient> CreateTransferRecipientAsync(string type, string name, string accountNumber, string bankCode, string currency, CancellationToken ct = default);
        Task<PaystackTransferResult> InitiateTransferAsync(string source, long amountKobo, string recipientCode, string reason, CancellationToken ct = default);
        Task<PaystackTransferResult> VerifyTransferAsync(string reference, CancellationToken ct = default);
        Task<PaystackBankAccount> ResolveAccountNumberAsync(string accountNumber, string bankCode, CancellationToken ct = default);
        Task<PaystackBalance[]> GetBalancesAsync(CancellationToken ct = default);
        Task<PaystackBank[]> ListBanksAsync(string country = "nigeria", CancellationToken ct = default);
    }

    /// <summary>
    /// Production Paystack service.
    /// Authentication: Bearer secret key in Authorization header.
    /// Base URL: https://api.paystack.co
    /// Docs: https://paystack.com/docs/api
    /// Config keys: Paystack:SecretKey, Paystack:BaseUrl
    /// Env vars: PAYSTACK_SECRET_KEY, PAYSTACK_BASE_URL
    /// Amounts are always in kobo (NGN) or lowest currency denomination.
    /// </summary>
    public sealed class PaystackService : IPaystackService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<PaystackService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly string _baseUrl;
        private readonly string _secretKey;

        public PaystackService(HttpClient httpClient, ILogger<PaystackService> logger,
            IAuditTrail auditTrail, IConfiguration configuration)
        {
            _httpClient = httpClient;
            _logger = logger;
            _auditTrail = auditTrail;
            _baseUrl = (configuration["Paystack:BaseUrl"]
                ?? Environment.GetEnvironmentVariable("PAYSTACK_BASE_URL")
                ?? "https://api.paystack.co").TrimEnd('/');
            _secretKey = configuration["Paystack:SecretKey"]
                ?? Environment.GetEnvironmentVariable("PAYSTACK_SECRET_KEY")
                ?? throw new InvalidOperationException(
                    "Paystack secret key not configured. Set Paystack:SecretKey or PAYSTACK_SECRET_KEY.");
        }

        private HttpRequestMessage AuthedRequest(HttpMethod method, string path)
        {
            var req = new HttpRequestMessage(method, $"{_baseUrl}{path}");
            req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _secretKey);
            req.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
            return req;
        }

        private async Task<JsonElement> SendAsync(HttpRequestMessage req, string operation,
            CancellationToken ct)
        {
            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            await _auditTrail.LogAsync($"Paystack.{operation}",
                new { statusCode = (int)resp.StatusCode, url = req.RequestUri?.ToString() });

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException(
                    $"Paystack {operation} failed {(int)resp.StatusCode}: {body}");

            return JsonSerializer.Deserialize<JsonElement>(body);
        }

        /// <summary>
        /// Initialize a transaction — returns an authorization URL to redirect the customer.
        /// Amount must be in the smallest currency unit (kobo for NGN, pesewas for GHS, etc.).
        /// </summary>
        public async Task<PaystackInitResult> InitializeTransactionAsync(string email, long amountKobo,
            string currency, string reference, string callbackUrl, CancellationToken ct = default)
        {
            _logger.LogInformation("Paystack: initializing transaction {Reference} — {Amount} {Currency} for {Email}",
                reference, amountKobo, currency, email);

            var payload = JsonSerializer.Serialize(new
            {
                email,
                amount = amountKobo,
                currency = currency.ToUpperInvariant(),
                reference,
                callback_url = callbackUrl
            });

            using var req = AuthedRequest(HttpMethod.Post, "/transaction/initialize");
            req.Content = new StringContent(payload, Encoding.UTF8, "application/json");

            var json = await SendAsync(req, "InitializeTransaction", ct);
            var data = json.GetProperty("data");

            var result = new PaystackInitResult
            {
                AuthorizationUrl = data.TryGetProperty("authorization_url", out var au) ? au.GetString() ?? string.Empty : string.Empty,
                AccessCode = data.TryGetProperty("access_code", out var ac) ? ac.GetString() ?? string.Empty : string.Empty,
                Reference = data.TryGetProperty("reference", out var r) ? r.GetString() ?? reference : reference,
                Status = json.TryGetProperty("status", out var st) ? st.GetBoolean() : false
            };

            _logger.LogInformation("Paystack transaction initialized: {Reference} → {AuthUrl}",
                result.Reference, result.AuthorizationUrl);
            return result;
        }

        /// <summary>Verify a transaction by reference.</summary>
        public async Task<PaystackVerifyResult> VerifyTransactionAsync(string reference,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Paystack: verifying transaction {Reference}", reference);

            using var req = AuthedRequest(HttpMethod.Get, $"/transaction/verify/{Uri.EscapeDataString(reference)}");
            var json = await SendAsync(req, "VerifyTransaction", ct);
            var data = json.GetProperty("data");

            return new PaystackVerifyResult
            {
                Reference = reference,
                Status = data.TryGetProperty("status", out var st) ? st.GetString() ?? "unknown" : "unknown",
                GatewayResponse = data.TryGetProperty("gateway_response", out var gr) ? gr.GetString() ?? string.Empty : string.Empty,
                Amount = data.TryGetProperty("amount", out var amt) ? amt.GetInt64() : 0L,
                Currency = data.TryGetProperty("currency", out var cur) ? cur.GetString() ?? string.Empty : string.Empty,
                PaidAt = data.TryGetProperty("paid_at", out var pa) ? pa.GetString() ?? string.Empty : string.Empty,
                Channel = data.TryGetProperty("channel", out var ch) ? ch.GetString() ?? string.Empty : string.Empty
            };
        }

        /// <summary>Create a transfer recipient (bank account to send money to).</summary>
        public async Task<PaystackTransferRecipient> CreateTransferRecipientAsync(string type,
            string name, string accountNumber, string bankCode, string currency,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Paystack: creating transfer recipient {Name} ({AccountNumber}@{BankCode})",
                name, accountNumber, bankCode);

            var payload = JsonSerializer.Serialize(new
            {
                type,
                name,
                account_number = accountNumber,
                bank_code = bankCode,
                currency = currency.ToUpperInvariant()
            });

            using var req = AuthedRequest(HttpMethod.Post, "/transferrecipient");
            req.Content = new StringContent(payload, Encoding.UTF8, "application/json");

            var json = await SendAsync(req, "CreateTransferRecipient", ct);
            var data = json.GetProperty("data");

            return new PaystackTransferRecipient
            {
                RecipientCode = data.TryGetProperty("recipient_code", out var rc) ? rc.GetString() ?? string.Empty : string.Empty,
                Type = type,
                Name = name,
                AccountNumber = accountNumber,
                BankCode = bankCode,
                Currency = currency.ToUpperInvariant(),
                Active = data.TryGetProperty("active", out var active) && active.GetBoolean(),
                CreatedAt = DateTime.UtcNow
            };
        }

        /// <summary>Initiate a transfer to a recipient.</summary>
        public async Task<PaystackTransferResult> InitiateTransferAsync(string source, long amountKobo,
            string recipientCode, string reason, CancellationToken ct = default)
        {
            var reference = $"KORE-PST-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation("Paystack: initiating transfer {Reference} — {Amount} to {RecipientCode}",
                reference, amountKobo, recipientCode);

            var payload = JsonSerializer.Serialize(new
            {
                source,
                amount = amountKobo,
                recipient = recipientCode,
                reason,
                reference
            });

            using var req = AuthedRequest(HttpMethod.Post, "/transfer");
            req.Content = new StringContent(payload, Encoding.UTF8, "application/json");

            var json = await SendAsync(req, "InitiateTransfer", ct);
            var data = json.GetProperty("data");

            return new PaystackTransferResult
            {
                TransferCode = data.TryGetProperty("transfer_code", out var tc) ? tc.GetString() ?? string.Empty : string.Empty,
                Reference = reference,
                Status = data.TryGetProperty("status", out var st) ? st.GetString() ?? "pending" : "pending",
                Amount = amountKobo,
                RecipientCode = recipientCode,
                CreatedAt = DateTime.UtcNow
            };
        }

        /// <summary>Verify a transfer by reference.</summary>
        public async Task<PaystackTransferResult> VerifyTransferAsync(string reference,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Paystack: verifying transfer {Reference}", reference);
            using var req = AuthedRequest(HttpMethod.Get, $"/transfer/verify/{Uri.EscapeDataString(reference)}");
            var json = await SendAsync(req, "VerifyTransfer", ct);
            var data = json.GetProperty("data");

            return new PaystackTransferResult
            {
                TransferCode = data.TryGetProperty("transfer_code", out var tc) ? tc.GetString() ?? string.Empty : string.Empty,
                Reference = reference,
                Status = data.TryGetProperty("status", out var st) ? st.GetString() ?? "unknown" : "unknown",
                Amount = data.TryGetProperty("amount", out var a) ? a.GetInt64() : 0L,
                RecipientCode = data.TryGetProperty("recipient", out var rc) &&
                                rc.TryGetProperty("recipient_code", out var rcc) ? rcc.GetString() ?? string.Empty : string.Empty,
                CreatedAt = DateTime.UtcNow
            };
        }

        /// <summary>Resolve a bank account number to get account name (verification).</summary>
        public async Task<PaystackBankAccount> ResolveAccountNumberAsync(string accountNumber,
            string bankCode, CancellationToken ct = default)
        {
            _logger.LogInformation("Paystack: resolving account {AccountNumber} at bank {BankCode}",
                accountNumber, bankCode);
            using var req = AuthedRequest(HttpMethod.Get,
                $"/bank/resolve?account_number={Uri.EscapeDataString(accountNumber)}&bank_code={Uri.EscapeDataString(bankCode)}");
            var json = await SendAsync(req, "ResolveAccount", ct);
            var data = json.GetProperty("data");

            return new PaystackBankAccount
            {
                AccountNumber = accountNumber,
                AccountName = data.TryGetProperty("account_name", out var an) ? an.GetString() ?? string.Empty : string.Empty,
                BankId = data.TryGetProperty("bank_id", out var bi) ? bi.GetInt32() : 0,
                BankCode = bankCode,
                ResolvedAt = DateTime.UtcNow
            };
        }

        /// <summary>Get Paystack account balances (per currency).</summary>
        public async Task<PaystackBalance[]> GetBalancesAsync(CancellationToken ct = default)
        {
            using var req = AuthedRequest(HttpMethod.Get, "/balance");
            var json = await SendAsync(req, "GetBalances", ct);
            var data = json.GetProperty("data");
            var list = new List<PaystackBalance>();
            if (data.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in data.EnumerateArray())
                    list.Add(new PaystackBalance
                    {
                        Currency = item.TryGetProperty("currency", out var c) ? c.GetString() ?? string.Empty : string.Empty,
                        Balance = item.TryGetProperty("balance", out var b) ? b.GetInt64() : 0L
                    });
            }
            return list.ToArray();
        }

        /// <summary>List supported banks for a country.</summary>
        public async Task<PaystackBank[]> ListBanksAsync(string country = "nigeria",
            CancellationToken ct = default)
        {
            using var req = AuthedRequest(HttpMethod.Get,
                $"/bank?country={Uri.EscapeDataString(country)}&per_page=100");
            var json = await SendAsync(req, "ListBanks", ct);
            var data = json.GetProperty("data");
            var list = new List<PaystackBank>();
            if (data.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in data.EnumerateArray())
                    list.Add(new PaystackBank
                    {
                        Id = item.TryGetProperty("id", out var id) ? id.GetInt32() : 0,
                        Name = item.TryGetProperty("name", out var n) ? n.GetString() ?? string.Empty : string.Empty,
                        Code = item.TryGetProperty("code", out var c) ? c.GetString() ?? string.Empty : string.Empty,
                        Country = country,
                        Currency = item.TryGetProperty("currency", out var cur) ? cur.GetString() ?? string.Empty : string.Empty
                    });
            }
            return list.ToArray();
        }
    }

    // ──────────── Result / model types ────────────

    public sealed class PaystackInitResult
    {
        public string AuthorizationUrl { get; set; } = string.Empty;
        public string AccessCode { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public bool Status { get; set; }
    }

    public sealed class PaystackVerifyResult
    {
        public string Reference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string GatewayResponse { get; set; } = string.Empty;
        public long Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string PaidAt { get; set; } = string.Empty;
        public string Channel { get; set; } = string.Empty;
    }

    public sealed class PaystackTransferRecipient
    {
        public string RecipientCode { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public bool Active { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public sealed class PaystackTransferResult
    {
        public string TransferCode { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public long Amount { get; set; }
        public string RecipientCode { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public sealed class PaystackBankAccount
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public int BankId { get; set; }
        public string BankCode { get; set; } = string.Empty;
        public DateTime ResolvedAt { get; set; }
    }

    public sealed class PaystackBalance
    {
        public string Currency { get; set; } = string.Empty;
        public long Balance { get; set; }
        /// <summary>Balance in major units (divide by 100).</summary>
        public decimal BalanceMajor => Balance / 100m;
    }

    public sealed class PaystackBank
    {
        public int Id { get; set; }
        public string Name { get; set; } = string.Empty;
        public string Code { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
    }
}
