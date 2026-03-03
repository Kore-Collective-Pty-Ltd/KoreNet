using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Service interface for the Muntaha System M1 Deposit Rail.
    /// Provides programmatic deposit of M1 funds into the Muntaha ledger-backed infrastructure.
    /// Ledger Lifecycle: Pending -> Verified -> Posted -> Completed
    /// </summary>
    public interface IMuntahaDepositRailService
    {
        Task<MuntahaDepositResult> ExecuteFullDepositLifecycleAsync(
            string uetr, string amount, string currency, string toAccountNumber);

        Task<MuntahaReceiptResult> RecordReceiptAsync(
            string uetr, string amount, string currency, string toAccountNumber);

        Task<MuntahaStageResult> VerifyReceiptAsync(string uetr);
        Task<MuntahaStageResult> PostReceiptAsync(string uetr);
        Task<MuntahaStageResult> CompleteReceiptAsync(string uetr);
        Task<MuntahaBalanceResult> CheckBalanceAsync();
        Task<MuntahaEntryStatusResult> GetEntryStatusAsync(string uetr);
    }

    /// <summary>
    /// Implementation of the Muntaha System M1 Deposit Rail service.
    /// All operations are:
    ///   - Authenticated via JWT (Bearer Token obtained from Basic Auth)
    ///   - Audit-trailed through Common.Fabric
    ///   - Idempotent via UETR enforcement
    ///   - Routed through the Kore Gateway at https://muntaha-system.com/api/
    /// </summary>
    public class MuntahaDepositRailService : IMuntahaDepositRailService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly ILogger<MuntahaDepositRailService> _logger;
        private readonly string _muntahaEndpoint;
        private readonly string _tokenEndpoint;

        // JWT token state
        private string? _jwtToken;
        private DateTime _tokenExpiresAt = DateTime.MinValue;

        public MuntahaDepositRailService(
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            ILogger<MuntahaDepositRailService> logger)
        {
            _httpClient = httpClientFactory.CreateClient();
            _configuration = configuration;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _logger = logger;

            // PRODUCTION ENFORCEMENT: Muntaha endpoints must be explicitly configured
            _muntahaEndpoint = _configuration["Muntaha:Endpoint"]
                ?? throw new InvalidOperationException(
                    "PRODUCTION ENFORCEMENT: Muntaha:Endpoint must be configured.");
            _tokenEndpoint = _configuration["Muntaha:TokenEndpoint"]
                ?? throw new InvalidOperationException(
                    "PRODUCTION ENFORCEMENT: Muntaha:TokenEndpoint must be configured.");
        }

        /// <summary>
        /// Authenticate with the Muntaha system via Basic Auth to obtain a JWT token.
        /// POST https://muntaha-system.com/get-token
        /// </summary>
        private async Task EnsureAuthenticatedAsync()
        {
            if (!string.IsNullOrEmpty(_jwtToken) && DateTime.UtcNow < _tokenExpiresAt)
                return;

            _logger.LogInformation("Authenticating with Muntaha system");

            var basicAuthUser = _configuration["Muntaha:BasicAuthUser"]
                ?? throw new InvalidOperationException(
                    "PRODUCTION ENFORCEMENT: Muntaha:BasicAuthUser must be configured.");
            var basicAuthPass = _configuration["Muntaha:BasicAuthPass"]
                ?? throw new InvalidOperationException(
                    "PRODUCTION ENFORCEMENT: Muntaha:BasicAuthPass must be configured.");

            var credentials = Convert.ToBase64String(
                Encoding.ASCII.GetBytes($"{basicAuthUser}:{basicAuthPass}"));

            using var request = new HttpRequestMessage(HttpMethod.Post, _tokenEndpoint);
            request.Headers.Authorization = new AuthenticationHeaderValue("Basic", credentials);

            using var response = await _httpClient.SendAsync(request);
            var responseContent = await response.Content.ReadAsStringAsync();

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Muntaha authentication failed: {Status} {Body}",
                    response.StatusCode, responseContent);
                throw new InvalidOperationException(
                    $"Muntaha authentication failed: {response.StatusCode}");
            }

            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
            _jwtToken = result.GetProperty("token").GetString();
            var expiresIn = result.TryGetProperty("expires_in", out var ei) ? ei.GetInt32() : 3600;
            _tokenExpiresAt = DateTime.UtcNow.AddSeconds(expiresIn - 60); // 60s buffer

            _logger.LogInformation("Muntaha JWT token obtained, expires_in={ExpiresIn}", expiresIn);
        }

        /// <summary>
        /// Create an authorized HTTP request with JWT bearer token and LICK signature.
        /// </summary>
        private async Task<HttpRequestMessage> CreateAuthorizedRequestAsync(
            HttpMethod method, string url, object? payload = null)
        {
            await EnsureAuthenticatedAsync();

            var request = new HttpRequestMessage(method, url);
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _jwtToken);

            // Add LICK signature for KoreNet internal authentication
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var bodyJson = payload != null ? JsonSerializer.Serialize(payload) : "";
            var signature = _lickSigner.Sign(bodyJson, ts);

            request.Headers.Add("x-lick-ts", ts.ToString());
            request.Headers.Add("x-lick-sig", signature);
            request.Headers.Add("x-sentinel-trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");

            if (payload != null)
            {
                request.Content = new StringContent(bodyJson, Encoding.UTF8, "application/json");
            }

            return request;
        }

        public async Task<MuntahaDepositResult> ExecuteFullDepositLifecycleAsync(
            string uetr, string amount, string currency, string toAccountNumber)
        {
            var koreId = $"KORE-MUNTAHA-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            try
            {
                _logger.LogInformation(
                    "Starting Muntaha full deposit lifecycle: UETR={Uetr}, Amount={Amount} {Currency}",
                    uetr, amount, currency);

                await _auditTrail.LogAsync("MuntahaFullDepositInitiated", new
                {
                    KoreId = koreId,
                    Uetr = uetr,
                    Amount = amount,
                    Currency = currency,
                    ToAccountNumber = toAccountNumber,
                    Timestamp = DateTime.UtcNow
                });

                // Stage 1: Record Receipt
                var recordResult = await RecordReceiptAsync(uetr, amount, currency, toAccountNumber);
                if (!recordResult.Success)
                {
                    return new MuntahaDepositResult
                    {
                        Success = false,
                        KoreId = koreId,
                        Uetr = uetr,
                        FailedAt = "record_receipt",
                        Error = recordResult.Error
                    };
                }

                // Stage 2: Verify Receipt
                var verifyResult = await VerifyReceiptAsync(uetr);
                if (!verifyResult.Success)
                {
                    return new MuntahaDepositResult
                    {
                        Success = false,
                        KoreId = koreId,
                        Uetr = uetr,
                        FailedAt = "verify_receipt",
                        Error = verifyResult.Error
                    };
                }

                // Stage 3: Post Receipt (balance update)
                var postResult = await PostReceiptAsync(uetr);
                if (!postResult.Success)
                {
                    return new MuntahaDepositResult
                    {
                        Success = false,
                        KoreId = koreId,
                        Uetr = uetr,
                        FailedAt = "post_receipt",
                        Error = postResult.Error
                    };
                }

                // Stage 4: Complete Receipt (final settlement)
                var completeResult = await CompleteReceiptAsync(uetr);
                if (!completeResult.Success)
                {
                    return new MuntahaDepositResult
                    {
                        Success = false,
                        KoreId = koreId,
                        Uetr = uetr,
                        FailedAt = "complete_receipt",
                        Error = completeResult.Error
                    };
                }

                await _auditTrail.LogAsync("MuntahaFullDepositCompleted", new
                {
                    KoreId = koreId,
                    Uetr = uetr,
                    TxId = recordResult.TxId,
                    FinalState = "completed",
                    Status = "success",
                    Timestamp = DateTime.UtcNow
                });

                return new MuntahaDepositResult
                {
                    Success = true,
                    KoreId = koreId,
                    Uetr = uetr,
                    TxId = recordResult.TxId,
                    FinalState = "completed",
                    CreatedAt = recordResult.CreatedAt,
                    Timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Muntaha full deposit lifecycle error");
                return new MuntahaDepositResult
                {
                    Success = false,
                    KoreId = koreId,
                    Uetr = uetr,
                    Error = ex.Message
                };
            }
        }

        public async Task<MuntahaReceiptResult> RecordReceiptAsync(
            string uetr, string amount, string currency, string toAccountNumber)
        {
            try
            {
                _logger.LogInformation(
                    "Recording Muntaha receipt: UETR={Uetr}, Amount={Amount} {Currency}",
                    uetr, amount, currency);

                var url = $"{_muntahaEndpoint}/api/v1/ledger/receipt";
                var payload = new
                {
                    uetr,
                    amount,
                    currency,
                    to_account_number = toAccountNumber
                };

                using var request = await CreateAuthorizedRequestAsync(HttpMethod.Post, url, payload);
                using var response = await _httpClient.SendAsync(request);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                    await _auditTrail.LogAsync("MuntahaReceiptRecorded", new
                    {
                        Uetr = uetr,
                        TxId = result.TryGetProperty("tx_id", out var tid) ? tid.GetString() : "",
                        Status = "recorded",
                        Timestamp = DateTime.UtcNow
                    });

                    return new MuntahaReceiptResult
                    {
                        Success = true,
                        Status = "recorded",
                        TxId = result.TryGetProperty("tx_id", out var txId)
                            ? txId.GetString() ?? "" : "",
                        CreatedAt = result.TryGetProperty("created_at", out var ca)
                            ? ca.GetString() ?? "" : "",
                        Uetr = uetr,
                        LedgerState = "pending"
                    };
                }
                else
                {
                    _logger.LogError("Muntaha record receipt failed: {Status} {Body}",
                        response.StatusCode, responseContent);
                    return new MuntahaReceiptResult
                    {
                        Success = false,
                        Error = $"Record receipt failed: {response.StatusCode} - {responseContent}"
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Muntaha record receipt error");
                return new MuntahaReceiptResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<MuntahaStageResult> VerifyReceiptAsync(string uetr)
        {
            return await ExecuteStageAsync("verify", uetr, "verified");
        }

        public async Task<MuntahaStageResult> PostReceiptAsync(string uetr)
        {
            return await ExecuteStageAsync("post", uetr, "posted");
        }

        public async Task<MuntahaStageResult> CompleteReceiptAsync(string uetr)
        {
            return await ExecuteStageAsync("complete", uetr, "completed");
        }

        private async Task<MuntahaStageResult> ExecuteStageAsync(
            string stage, string uetr, string expectedState)
        {
            try
            {
                _logger.LogInformation(
                    "Executing Muntaha {Stage}: UETR={Uetr}", stage, uetr);

                var url = $"{_muntahaEndpoint}/api/v1/ledger/{stage}";
                var payload = new { uetr };

                using var request = await CreateAuthorizedRequestAsync(HttpMethod.Post, url, payload);
                using var response = await _httpClient.SendAsync(request);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync($"MuntahaReceipt{char.ToUpper(stage[0])}{stage[1..]}d", new
                    {
                        Uetr = uetr,
                        Stage = stage,
                        State = expectedState,
                        Timestamp = DateTime.UtcNow
                    });

                    return new MuntahaStageResult
                    {
                        Success = true,
                        Operation = stage,
                        Uetr = uetr,
                        LedgerState = expectedState,
                        Timestamp = DateTime.UtcNow
                    };
                }
                else
                {
                    _logger.LogError("Muntaha {Stage} failed: {Status} {Body}",
                        stage, response.StatusCode, responseContent);
                    return new MuntahaStageResult
                    {
                        Success = false,
                        Operation = stage,
                        Uetr = uetr,
                        Error = $"{stage} failed: {response.StatusCode} - {responseContent}",
                        Timestamp = DateTime.UtcNow
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Muntaha {Stage} error", stage);
                return new MuntahaStageResult
                {
                    Success = false,
                    Operation = stage,
                    Uetr = uetr,
                    Error = ex.Message,
                    Timestamp = DateTime.UtcNow
                };
            }
        }

        public async Task<MuntahaBalanceResult> CheckBalanceAsync()
        {
            try
            {
                _logger.LogInformation("Checking Muntaha balance");

                var url = $"{_muntahaEndpoint}/api/v1/balance";
                using var request = await CreateAuthorizedRequestAsync(HttpMethod.Get, url);
                using var response = await _httpClient.SendAsync(request);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                    return new MuntahaBalanceResult
                    {
                        Success = true,
                        Balance = result.TryGetProperty("balance", out var b)
                            ? b.GetString() ?? "" : "",
                        Currency = result.TryGetProperty("currency", out var c)
                            ? c.GetString() ?? "" : "",
                        AccountReference = result.TryGetProperty("account_reference", out var ar)
                            ? ar.GetString() ?? "" : "",
                        Timestamp = DateTime.UtcNow
                    };
                }
                else
                {
                    return new MuntahaBalanceResult
                    {
                        Success = false,
                        Error = $"Balance check failed: {response.StatusCode}",
                        Timestamp = DateTime.UtcNow
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Muntaha balance check error");
                return new MuntahaBalanceResult
                {
                    Success = false,
                    Error = ex.Message,
                    Timestamp = DateTime.UtcNow
                };
            }
        }

        public async Task<MuntahaEntryStatusResult> GetEntryStatusAsync(string uetr)
        {
            try
            {
                _logger.LogInformation("Getting Muntaha entry status: UETR={Uetr}", uetr);

                var url = $"{_muntahaEndpoint}/api/v1/ledger/status?uetr={Uri.EscapeDataString(uetr)}";
                using var request = await CreateAuthorizedRequestAsync(HttpMethod.Get, url);
                using var response = await _httpClient.SendAsync(request);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                    await _auditTrail.LogAsync("MuntahaEntryStatusQueried", new
                    {
                        Uetr = uetr,
                        State = result.TryGetProperty("state", out var st) ? st.GetString() : "",
                        Timestamp = DateTime.UtcNow
                    });

                    return new MuntahaEntryStatusResult
                    {
                        Success = true,
                        Uetr = uetr,
                        TxId = result.TryGetProperty("tx_id", out var tid) ? tid.GetString() ?? "" : "",
                        Amount = result.TryGetProperty("amount", out var amt) ? amt.GetString() ?? "" : "",
                        Currency = result.TryGetProperty("currency", out var cur) ? cur.GetString() ?? "" : "",
                        ToAccountNumber = result.TryGetProperty("to_account_number", out var acc) ? acc.GetString() ?? "" : "",
                        State = result.TryGetProperty("state", out var state) ? state.GetString() ?? "" : "",
                        CreatedAt = result.TryGetProperty("created_at", out var ca) ? ca.GetString() ?? "" : "",
                        VerifiedAt = result.TryGetProperty("verified_at", out var va) ? va.GetString() ?? "" : "",
                        PostedAt = result.TryGetProperty("posted_at", out var pa) ? pa.GetString() ?? "" : "",
                        CompletedAt = result.TryGetProperty("completed_at", out var coa) ? coa.GetString() ?? "" : "",
                        Timestamp = DateTime.UtcNow
                    };
                }
                else
                {
                    _logger.LogError("Muntaha entry status failed: {Status} {Body}",
                        response.StatusCode, responseContent);
                    return new MuntahaEntryStatusResult
                    {
                        Success = false,
                        Uetr = uetr,
                        Error = $"Entry status query failed: {response.StatusCode}",
                        Timestamp = DateTime.UtcNow
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Muntaha entry status error");
                return new MuntahaEntryStatusResult
                {
                    Success = false,
                    Uetr = uetr,
                    Error = ex.Message,
                    Timestamp = DateTime.UtcNow
                };
            }
        }
    }

    // ─── Result Models ──────────────────────────────────────────────────────

    public class MuntahaDepositResult
    {
        public bool Success { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string TxId { get; set; } = string.Empty;
        public string FinalState { get; set; } = string.Empty;
        public string CreatedAt { get; set; } = string.Empty;
        public string FailedAt { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class MuntahaReceiptResult
    {
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public string TxId { get; set; } = string.Empty;
        public string CreatedAt { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string LedgerState { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class MuntahaStageResult
    {
        public bool Success { get; set; }
        public string Operation { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string LedgerState { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class MuntahaBalanceResult
    {
        public bool Success { get; set; }
        public string Balance { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string AccountReference { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class MuntahaEntryStatusResult
    {
        public bool Success { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public string TxId { get; set; } = string.Empty;
        public string Amount { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string ToAccountNumber { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public string CreatedAt { get; set; } = string.Empty;
        public string VerifiedAt { get; set; } = string.Empty;
        public string PostedAt { get; set; } = string.Empty;
        public string CompletedAt { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }
}
