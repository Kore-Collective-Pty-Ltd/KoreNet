using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IStuckPaymentReconciliationService
    {
        Task<StuckPaymentReport> DetectStuckPaymentsAsync(CancellationToken ct = default);
        Task<ReconciliationResult> ReconcileStuckPaymentAsync(string paymentId, string provider, CancellationToken ct = default);
        Task<BatchReconciliationResult> ReconcileAllStuckPaymentsAsync(CancellationToken ct = default);
    }

    public class StuckPaymentReconciliationService : IStuckPaymentReconciliationService
    {
        private readonly ILogger<StuckPaymentReconciliationService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly HttpClient _httpClient;
        private readonly IWiseBusinessService _wiseService;

        private static readonly TimeSpan StuckThreshold = TimeSpan.FromMinutes(30);
        private static readonly string[] PendingStatuses = { "pending", "processing", "initiated", "submitted", "awaiting_approval", "incoming_payment_waiting" };
        private static readonly string[] TerminalSuccessStatuses = { "completed", "confirmed", "success", "outgoing_payment_sent", "funds_converted" };
        private static readonly string[] TerminalFailureStatuses = { "failed", "cancelled", "rejected", "reversed", "bounced_back", "refunded" };

        public StuckPaymentReconciliationService(
            ILogger<StuckPaymentReconciliationService> logger,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            HttpClient httpClient,
            IWiseBusinessService wiseService)
        {
            _logger = logger;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _httpClient = httpClient;
            _wiseService = wiseService;
        }

        public async Task<StuckPaymentReport> DetectStuckPaymentsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Starting stuck payment detection scan");
            
            var report = new StuckPaymentReport
            {
                ScanStartedAt = DateTime.UtcNow,
                StuckPayments = new List<StuckPaymentInfo>()
            };

            try
            {
                var wiseStuck = await DetectWiseStuckPaymentsAsync(ct);
                report.StuckPayments.AddRange(wiseStuck);

                var paystackStuck = await DetectPaystackStuckPaymentsAsync(ct);
                report.StuckPayments.AddRange(paystackStuck);

                var cryptoStuck = await DetectCryptoStuckPaymentsAsync(ct);
                report.StuckPayments.AddRange(cryptoStuck);

                report.ScanCompletedAt = DateTime.UtcNow;
                report.TotalStuckPayments = report.StuckPayments.Count;
                report.TotalStuckAmount = report.StuckPayments.Sum(p => p.Amount);

                await _auditTrail.LogAsync("StuckPaymentScanCompleted", new
                {
                    totalStuck = report.TotalStuckPayments,
                    totalAmount = report.TotalStuckAmount,
                    byProvider = report.StuckPayments.GroupBy(p => p.Provider).Select(g => new { provider = g.Key, count = g.Count(), amount = g.Sum(p => p.Amount) }),
                    scanDuration = (report.ScanCompletedAt - report.ScanStartedAt).TotalSeconds
                });

                _logger.LogInformation("Stuck payment scan completed. Found {Count} stuck payments totaling {Amount}", 
                    report.TotalStuckPayments, report.TotalStuckAmount);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during stuck payment detection");
                report.Error = ex.Message;
            }

            return report;
        }

        private async Task<List<StuckPaymentInfo>> DetectWiseStuckPaymentsAsync(CancellationToken ct)
        {
            var stuckPayments = new List<StuckPaymentInfo>();
            
            try
            {
                var wiseApiKey = _configuration["Wise:ApiKey"] ?? Environment.GetEnvironmentVariable("WISE_API_KEY");
                var wiseBaseUrl = _configuration["Wise:BaseUrl"] ?? "https://api.transferwise.com";
                var profileId = _configuration["Wise:ProfileId"] ?? Environment.GetEnvironmentVariable("WISE_PROFILE_ID");

                if (string.IsNullOrEmpty(wiseApiKey) || string.IsNullOrEmpty(profileId))
                {
                    _logger.LogWarning("Wise API credentials not configured, skipping Wise stuck payment detection");
                    return stuckPayments;
                }

                var request = new HttpRequestMessage(HttpMethod.Get, $"{wiseBaseUrl}/v1/transfers?profile={profileId}&status=processing,incoming_payment_waiting&limit=100");
                request.Headers.Add("Authorization", $"Bearer {wiseApiKey}");

                var response = await _httpClient.SendAsync(request, ct);
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("Failed to fetch Wise transfers: {StatusCode}", response.StatusCode);
                    return stuckPayments;
                }

                var content = await response.Content.ReadAsStringAsync(ct);
                var transfers = JsonSerializer.Deserialize<JsonElement>(content);

                if (transfers.ValueKind == JsonValueKind.Array)
                {
                    foreach (var transfer in transfers.EnumerateArray())
                    {
                        var createdAt = transfer.TryGetProperty("created", out var created) 
                            ? DateTime.Parse(created.GetString() ?? DateTime.UtcNow.ToString()) 
                            : DateTime.UtcNow;
                        
                        if (DateTime.UtcNow - createdAt > StuckThreshold)
                        {
                            var transferId = transfer.TryGetProperty("id", out var id) ? id.GetInt64().ToString() : "unknown";
                            var status = transfer.TryGetProperty("status", out var statusProp) ? statusProp.GetString() : "unknown";
                            var amount = transfer.TryGetProperty("targetValue", out var amountProp) ? amountProp.GetDecimal() : 0m;
                            var currency = transfer.TryGetProperty("targetCurrency", out var currProp) ? currProp.GetString() : "unknown";
                            var reference = transfer.TryGetProperty("reference", out var refProp) ? refProp.GetString() : "";

                            stuckPayments.Add(new StuckPaymentInfo
                            {
                                PaymentId = transferId,
                                Provider = "Wise",
                                Status = status ?? "unknown",
                                Amount = amount,
                                Currency = currency ?? "unknown",
                                Reference = reference ?? "",
                                CreatedAt = createdAt,
                                StuckDuration = DateTime.UtcNow - createdAt,
                                Reason = $"Transfer stuck in {status} status for {(DateTime.UtcNow - createdAt).TotalMinutes:F0} minutes"
                            });
                        }
                    }
                }

                _logger.LogInformation("Detected {Count} stuck Wise payments", stuckPayments.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error detecting Wise stuck payments");
            }

            return stuckPayments;
        }

        private async Task<List<StuckPaymentInfo>> DetectPaystackStuckPaymentsAsync(CancellationToken ct)
        {
            var stuckPayments = new List<StuckPaymentInfo>();
            
            try
            {
                var paystackSecretKey = _configuration["Paystack:SecretKey"] ?? Environment.GetEnvironmentVariable("PAYSTACK_SECRET_KEY");
                var paystackBaseUrl = _configuration["Paystack:BaseUrl"] ?? "https://api.paystack.co";

                if (string.IsNullOrEmpty(paystackSecretKey))
                {
                    _logger.LogWarning("Paystack API credentials not configured, skipping Paystack stuck payment detection");
                    return stuckPayments;
                }

                var request = new HttpRequestMessage(HttpMethod.Get, $"{paystackBaseUrl}/transfer?status=pending&perPage=100");
                request.Headers.Add("Authorization", $"Bearer {paystackSecretKey}");

                var response = await _httpClient.SendAsync(request, ct);
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("Failed to fetch Paystack transfers: {StatusCode}", response.StatusCode);
                    return stuckPayments;
                }

                var content = await response.Content.ReadAsStringAsync(ct);
                var result = JsonSerializer.Deserialize<JsonElement>(content);

                if (result.TryGetProperty("data", out var transfers) && transfers.ValueKind == JsonValueKind.Array)
                {
                    foreach (var transfer in transfers.EnumerateArray())
                    {
                        var createdAt = transfer.TryGetProperty("createdAt", out var created) 
                            ? DateTime.Parse(created.GetString() ?? DateTime.UtcNow.ToString()) 
                            : DateTime.UtcNow;
                        
                        if (DateTime.UtcNow - createdAt > StuckThreshold)
                        {
                            var transferCode = transfer.TryGetProperty("transfer_code", out var code) ? code.GetString() : "unknown";
                            var status = transfer.TryGetProperty("status", out var statusProp) ? statusProp.GetString() : "unknown";
                            var amount = transfer.TryGetProperty("amount", out var amountProp) ? amountProp.GetInt64() / 100m : 0m;
                            var currency = transfer.TryGetProperty("currency", out var currProp) ? currProp.GetString() : "NGN";
                            var reference = transfer.TryGetProperty("reference", out var refProp) ? refProp.GetString() : "";

                            stuckPayments.Add(new StuckPaymentInfo
                            {
                                PaymentId = transferCode ?? "unknown",
                                Provider = "Paystack",
                                Status = status ?? "unknown",
                                Amount = amount,
                                Currency = currency ?? "NGN",
                                Reference = reference ?? "",
                                CreatedAt = createdAt,
                                StuckDuration = DateTime.UtcNow - createdAt,
                                Reason = $"Transfer stuck in {status} status for {(DateTime.UtcNow - createdAt).TotalMinutes:F0} minutes"
                            });
                        }
                    }
                }

                _logger.LogInformation("Detected {Count} stuck Paystack payments", stuckPayments.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error detecting Paystack stuck payments");
            }

            return stuckPayments;
        }

        private async Task<List<StuckPaymentInfo>> DetectCryptoStuckPaymentsAsync(CancellationToken ct)
        {
            var stuckPayments = new List<StuckPaymentInfo>();
            
            try
            {
                var ovexJwt = _configuration["OVEX:JwtToken"] ?? Environment.GetEnvironmentVariable("OVEX_JWT_TOKEN");
                var ovexBaseUrl = _configuration["OVEX:BaseUrl"] ?? "https://api.ovex.io/v2";

                if (!string.IsNullOrEmpty(ovexJwt))
                {
                    var request = new HttpRequestMessage(HttpMethod.Get, $"{ovexBaseUrl}/withdrawals?status=pending,processing&limit=100");
                    request.Headers.Add("Authorization", $"Bearer {ovexJwt}");

                    var response = await _httpClient.SendAsync(request, ct);
                    if (response.IsSuccessStatusCode)
                    {
                        var content = await response.Content.ReadAsStringAsync(ct);
                        var withdrawals = JsonSerializer.Deserialize<JsonElement>(content);

                        if (withdrawals.ValueKind == JsonValueKind.Array)
                        {
                            foreach (var withdrawal in withdrawals.EnumerateArray())
                            {
                                var createdAt = withdrawal.TryGetProperty("created_at", out var created) 
                                    ? DateTime.Parse(created.GetString() ?? DateTime.UtcNow.ToString()) 
                                    : DateTime.UtcNow;
                                
                                if (DateTime.UtcNow - createdAt > StuckThreshold)
                                {
                                    var withdrawalId = withdrawal.TryGetProperty("id", out var id) ? id.GetString() : "unknown";
                                    var status = withdrawal.TryGetProperty("status", out var statusProp) ? statusProp.GetString() : "unknown";
                                    var amount = withdrawal.TryGetProperty("amount", out var amountProp) ? amountProp.GetDecimal() : 0m;
                                    var currency = withdrawal.TryGetProperty("currency", out var currProp) ? currProp.GetString() : "BTC";
                                    var txid = withdrawal.TryGetProperty("txid", out var txidProp) ? txidProp.GetString() : null;

                                    if (string.IsNullOrEmpty(txid))
                                    {
                                        stuckPayments.Add(new StuckPaymentInfo
                                        {
                                            PaymentId = withdrawalId ?? "unknown",
                                            Provider = "OVEX",
                                            Status = status ?? "unknown",
                                            Amount = amount,
                                            Currency = currency ?? "BTC",
                                            Reference = "",
                                            CreatedAt = createdAt,
                                            StuckDuration = DateTime.UtcNow - createdAt,
                                            Reason = $"Withdrawal stuck - no blockchain txid after {(DateTime.UtcNow - createdAt).TotalMinutes:F0} minutes"
                                        });
                                    }
                                }
                            }
                        }
                    }
                }

                _logger.LogInformation("Detected {Count} stuck crypto payments", stuckPayments.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error detecting crypto stuck payments");
            }

            return stuckPayments;
        }

        public async Task<ReconciliationResult> ReconcileStuckPaymentAsync(string paymentId, string provider, CancellationToken ct = default)
        {
            _logger.LogInformation("Attempting to reconcile stuck payment: {PaymentId} from {Provider}", paymentId, provider);

            var result = new ReconciliationResult
            {
                PaymentId = paymentId,
                Provider = provider,
                AttemptedAt = DateTime.UtcNow
            };

            try
            {
                switch (provider.ToLowerInvariant())
                {
                    case "wise":
                        result = await ReconcileWisePaymentAsync(paymentId, ct);
                        break;
                    case "paystack":
                        result = await ReconcilePaystackPaymentAsync(paymentId, ct);
                        break;
                    case "ovex":
                        result = await ReconcileOvexPaymentAsync(paymentId, ct);
                        break;
                    default:
                        result.Success = false;
                        result.Message = $"Unknown provider: {provider}";
                        break;
                }

                await _auditTrail.LogAsync("StuckPaymentReconciliation", new
                {
                    paymentId,
                    provider,
                    success = result.Success,
                    newStatus = result.NewStatus,
                    message = result.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reconciling stuck payment: {PaymentId}", paymentId);
                result.Success = false;
                result.Message = $"Reconciliation error: {ex.Message}";
            }

            return result;
        }

        private async Task<ReconciliationResult> ReconcileWisePaymentAsync(string paymentId, CancellationToken ct)
        {
            var result = new ReconciliationResult
            {
                PaymentId = paymentId,
                Provider = "Wise",
                AttemptedAt = DateTime.UtcNow
            };

            var wiseApiKey = _configuration["Wise:ApiKey"] ?? Environment.GetEnvironmentVariable("WISE_API_KEY");
            var wiseBaseUrl = _configuration["Wise:BaseUrl"] ?? "https://api.transferwise.com";

            if (string.IsNullOrEmpty(wiseApiKey))
            {
                result.Success = false;
                result.Message = "Wise API credentials not configured";
                return result;
            }

            var request = new HttpRequestMessage(HttpMethod.Get, $"{wiseBaseUrl}/v1/transfers/{paymentId}");
            request.Headers.Add("Authorization", $"Bearer {wiseApiKey}");

            var response = await _httpClient.SendAsync(request, ct);
            if (!response.IsSuccessStatusCode)
            {
                result.Success = false;
                result.Message = $"Failed to fetch transfer status: {response.StatusCode}";
                return result;
            }

            var content = await response.Content.ReadAsStringAsync(ct);
            var transfer = JsonSerializer.Deserialize<JsonElement>(content);

            var status = transfer.TryGetProperty("status", out var statusProp) ? statusProp.GetString() : "unknown";
            result.NewStatus = status;

            if (TerminalSuccessStatuses.Contains(status?.ToLowerInvariant()))
            {
                result.Success = true;
                result.Message = $"Transfer confirmed as delivered with status: {status}";
                result.RequiresManualReview = false;
            }
            else if (TerminalFailureStatuses.Contains(status?.ToLowerInvariant()))
            {
                result.Success = true;
                result.Message = $"Transfer failed/cancelled with status: {status}. Vault balance should be restored.";
                result.RequiresManualReview = true;
                result.RecommendedAction = "Restore vault balance and notify user of failed transfer";
            }
            else
            {
                result.Success = false;
                result.Message = $"Transfer still stuck in status: {status}";
                result.RequiresManualReview = true;
                result.RecommendedAction = "Contact Wise support or wait for status update";
            }

            return result;
        }

        private async Task<ReconciliationResult> ReconcilePaystackPaymentAsync(string paymentId, CancellationToken ct)
        {
            var result = new ReconciliationResult
            {
                PaymentId = paymentId,
                Provider = "Paystack",
                AttemptedAt = DateTime.UtcNow
            };

            var paystackSecretKey = _configuration["Paystack:SecretKey"] ?? Environment.GetEnvironmentVariable("PAYSTACK_SECRET_KEY");
            var paystackBaseUrl = _configuration["Paystack:BaseUrl"] ?? "https://api.paystack.co";

            if (string.IsNullOrEmpty(paystackSecretKey))
            {
                result.Success = false;
                result.Message = "Paystack API credentials not configured";
                return result;
            }

            var request = new HttpRequestMessage(HttpMethod.Get, $"{paystackBaseUrl}/transfer/verify/{paymentId}");
            request.Headers.Add("Authorization", $"Bearer {paystackSecretKey}");

            var response = await _httpClient.SendAsync(request, ct);
            if (!response.IsSuccessStatusCode)
            {
                result.Success = false;
                result.Message = $"Failed to verify transfer: {response.StatusCode}";
                return result;
            }

            var content = await response.Content.ReadAsStringAsync(ct);
            var apiResult = JsonSerializer.Deserialize<JsonElement>(content);

            var status = apiResult.TryGetProperty("data", out var data) && data.TryGetProperty("status", out var statusProp) 
                ? statusProp.GetString() 
                : "unknown";
            result.NewStatus = status;

            if (status?.Equals("success", StringComparison.OrdinalIgnoreCase) == true)
            {
                result.Success = true;
                result.Message = "Transfer confirmed as successful";
                result.RequiresManualReview = false;
            }
            else if (status?.Equals("failed", StringComparison.OrdinalIgnoreCase) == true || 
                     status?.Equals("reversed", StringComparison.OrdinalIgnoreCase) == true)
            {
                result.Success = true;
                result.Message = $"Transfer failed/reversed with status: {status}. Vault balance should be restored.";
                result.RequiresManualReview = true;
                result.RecommendedAction = "Restore vault balance and notify user of failed transfer";
            }
            else
            {
                result.Success = false;
                result.Message = $"Transfer still stuck in status: {status}";
                result.RequiresManualReview = true;
                result.RecommendedAction = "Contact Paystack support or finalize transfer manually";
            }

            return result;
        }

        private async Task<ReconciliationResult> ReconcileOvexPaymentAsync(string paymentId, CancellationToken ct)
        {
            var result = new ReconciliationResult
            {
                PaymentId = paymentId,
                Provider = "OVEX",
                AttemptedAt = DateTime.UtcNow
            };

            var ovexJwt = _configuration["OVEX:JwtToken"] ?? Environment.GetEnvironmentVariable("OVEX_JWT_TOKEN");
            var ovexBaseUrl = _configuration["OVEX:BaseUrl"] ?? "https://api.ovex.io/v2";

            if (string.IsNullOrEmpty(ovexJwt))
            {
                result.Success = false;
                result.Message = "OVEX API credentials not configured";
                return result;
            }

            var request = new HttpRequestMessage(HttpMethod.Get, $"{ovexBaseUrl}/withdrawals/{paymentId}");
            request.Headers.Add("Authorization", $"Bearer {ovexJwt}");

            var response = await _httpClient.SendAsync(request, ct);
            if (!response.IsSuccessStatusCode)
            {
                result.Success = false;
                result.Message = $"Failed to fetch withdrawal status: {response.StatusCode}";
                return result;
            }

            var content = await response.Content.ReadAsStringAsync(ct);
            var withdrawal = JsonSerializer.Deserialize<JsonElement>(content);

            var status = withdrawal.TryGetProperty("status", out var statusProp) ? statusProp.GetString() : "unknown";
            var txid = withdrawal.TryGetProperty("txid", out var txidProp) ? txidProp.GetString() : null;
            result.NewStatus = status;
            result.BlockchainTxId = txid;

            if (!string.IsNullOrEmpty(txid))
            {
                result.Success = true;
                result.Message = $"Withdrawal confirmed on blockchain with txid: {txid}";
                result.RequiresManualReview = false;
            }
            else if (status?.Equals("completed", StringComparison.OrdinalIgnoreCase) == true ||
                     status?.Equals("confirmed", StringComparison.OrdinalIgnoreCase) == true)
            {
                result.Success = true;
                result.Message = $"Withdrawal marked as {status} but no txid yet - may still be broadcasting";
                result.RequiresManualReview = true;
                result.RecommendedAction = "Wait for blockchain confirmation or contact OVEX support";
            }
            else if (status?.Equals("failed", StringComparison.OrdinalIgnoreCase) == true ||
                     status?.Equals("cancelled", StringComparison.OrdinalIgnoreCase) == true ||
                     status?.Equals("rejected", StringComparison.OrdinalIgnoreCase) == true)
            {
                result.Success = true;
                result.Message = $"Withdrawal failed with status: {status}. Vault balance should be restored.";
                result.RequiresManualReview = true;
                result.RecommendedAction = "Restore vault balance and notify user of failed withdrawal";
            }
            else
            {
                result.Success = false;
                result.Message = $"Withdrawal still stuck in status: {status}";
                result.RequiresManualReview = true;
                result.RecommendedAction = "Contact OVEX support or wait for status update";
            }

            return result;
        }

        public async Task<BatchReconciliationResult> ReconcileAllStuckPaymentsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Starting batch reconciliation of all stuck payments");

            var batchResult = new BatchReconciliationResult
            {
                StartedAt = DateTime.UtcNow,
                Results = new List<ReconciliationResult>()
            };

            try
            {
                var report = await DetectStuckPaymentsAsync(ct);

                foreach (var stuckPayment in report.StuckPayments)
                {
                    var result = await ReconcileStuckPaymentAsync(stuckPayment.PaymentId, stuckPayment.Provider, ct);
                    batchResult.Results.Add(result);

                    await Task.Delay(500, ct);
                }

                batchResult.CompletedAt = DateTime.UtcNow;
                batchResult.TotalProcessed = batchResult.Results.Count;
                batchResult.SuccessfulReconciliations = batchResult.Results.Count(r => r.Success);
                batchResult.FailedReconciliations = batchResult.Results.Count(r => !r.Success);
                batchResult.RequiringManualReview = batchResult.Results.Count(r => r.RequiresManualReview);

                await _auditTrail.LogAsync("BatchReconciliationCompleted", new
                {
                    totalProcessed = batchResult.TotalProcessed,
                    successful = batchResult.SuccessfulReconciliations,
                    failed = batchResult.FailedReconciliations,
                    manualReview = batchResult.RequiringManualReview,
                    duration = (batchResult.CompletedAt - batchResult.StartedAt).TotalSeconds
                });

                _logger.LogInformation("Batch reconciliation completed. Processed: {Total}, Successful: {Success}, Failed: {Failed}, Manual Review: {Manual}",
                    batchResult.TotalProcessed, batchResult.SuccessfulReconciliations, batchResult.FailedReconciliations, batchResult.RequiringManualReview);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during batch reconciliation");
                batchResult.Error = ex.Message;
            }

            return batchResult;
        }
    }

    public class StuckPaymentReport
    {
        public DateTime ScanStartedAt { get; set; }
        public DateTime ScanCompletedAt { get; set; }
        public int TotalStuckPayments { get; set; }
        public decimal TotalStuckAmount { get; set; }
        public List<StuckPaymentInfo> StuckPayments { get; set; } = new();
        public string Error { get; set; } = string.Empty;
    }

    public class StuckPaymentInfo
    {
        public string PaymentId { get; set; } = string.Empty;
        public string Provider { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public TimeSpan StuckDuration { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class ReconciliationResult
    {
        public string PaymentId { get; set; } = string.Empty;
        public string Provider { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string NewStatus { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public bool RequiresManualReview { get; set; }
        public string RecommendedAction { get; set; } = string.Empty;
        public string BlockchainTxId { get; set; } = string.Empty;
        public DateTime AttemptedAt { get; set; }
    }

    public class BatchReconciliationResult
    {
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public int TotalProcessed { get; set; }
        public int SuccessfulReconciliations { get; set; }
        public int FailedReconciliations { get; set; }
        public int RequiringManualReview { get; set; }
        public List<ReconciliationResult> Results { get; set; } = new();
        public string Error { get; set; } = string.Empty;
    }
}
