using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    /// <summary>
    /// FNB eWallet Service - Sends money to cellphone numbers via FNB eWallet
    /// Recipients receive an SMS with a voucher code to withdraw cash at any FNB ATM
    /// 
    /// Integration approach:
    /// 1. Primary: FNB Open Banking API (requires FNB partnership credentials)
    /// 2. Fallback: Paystack South Africa transfer to mobile (if available)
    /// 3. Fallback: Direct bank transfer with eWallet instruction
    /// </summary>
    public class FnbEWalletService : IFnbEWalletService
    {
        private readonly ILogger<FnbEWalletService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly string _fnbApiBaseUrl;
        private readonly string _fnbClientId;
        private readonly string _fnbClientSecret;
        private readonly string _paystackSecretKey;
        private string? _accessToken;
        private DateTime _tokenExpiry = DateTime.MinValue;

        public FnbEWalletService(
            ILogger<FnbEWalletService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("FnbEWallet");
            
            _fnbApiBaseUrl = configuration["FnbApi:BaseUrl"] ?? "https://api.fnb.co.za";
            _fnbClientId = configuration["FnbApi:ClientId"] ?? "";
            _fnbClientSecret = configuration["FnbApi:ClientSecret"] ?? "";
            _paystackSecretKey = configuration["Paystack:SecretKey"] ?? "";
            
            ConfigureHttpClient();
        }

        private void ConfigureHttpClient()
        {
            _httpClient.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
            _httpClient.DefaultRequestHeaders.Add("User-Agent", "KoreNet-FnbEWallet/7.7.7");
            _httpClient.Timeout = TimeSpan.FromSeconds(60);
        }

        /// <summary>
        /// Send money to a cellphone number via FNB eWallet
        /// </summary>
        public async Task<FnbEWalletResult> SendEWalletAsync(FnbEWalletRequest request, CancellationToken ct = default)
        {
            var operationId = $"EWALLET-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper()}";
            
            _logger.LogInformation(
                "[{OperationId}] Initiating FNB eWallet: {Amount} ZAR to {Cellphone}, Reference: {Reference}",
                operationId, request.Amount, request.Cellphone, request.Reference);

            // Validate cellphone number format (South African)
            if (!ValidateSouthAfricanCellphone(request.Cellphone))
            {
                return new FnbEWalletResult
                {
                    Success = false,
                    OperationId = operationId,
                    Message = "Invalid South African cellphone number. Must be 10 digits starting with 0 (e.g., 0821234567)",
                    Cellphone = request.Cellphone
                };
            }

            // Validate amount (FNB eWallet limits: R50 - R3000 per transaction)
            if (request.Amount < 50 || request.Amount > 3000)
            {
                return new FnbEWalletResult
                {
                    Success = false,
                    OperationId = operationId,
                    Message = "Amount must be between R50 and R3000 for FNB eWallet",
                    Cellphone = request.Cellphone,
                    Amount = request.Amount
                };
            }

            try
            {
                // Try FNB Open Banking API first
                var result = await TryFnbOpenBankingAsync(request, operationId, ct);
                if (result.Success)
                {
                    return result;
                }

                _logger.LogWarning("[{OperationId}] FNB Open Banking failed, trying Paystack fallback", operationId);

                // Fallback to Paystack if configured
                if (!string.IsNullOrEmpty(_paystackSecretKey))
                {
                    result = await TryPaystackTransferAsync(request, operationId, ct);
                    if (result.Success)
                    {
                        return result;
                    }
                }

                _logger.LogWarning("[{OperationId}] All payment methods failed", operationId);

                return new FnbEWalletResult
                {
                    Success = false,
                    OperationId = operationId,
                    Message = "FNB eWallet transfer failed. Please ensure FNB API credentials are configured or use alternative payment method.",
                    Cellphone = request.Cellphone,
                    Amount = request.Amount,
                    Reference = request.Reference
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{OperationId}] Error sending FNB eWallet", operationId);
                return new FnbEWalletResult
                {
                    Success = false,
                    OperationId = operationId,
                    Message = $"Error: {ex.Message}",
                    Cellphone = request.Cellphone,
                    Amount = request.Amount,
                    Reference = request.Reference
                };
            }
        }

        /// <summary>
        /// Try FNB Open Banking API for eWallet transfer
        /// </summary>
        private async Task<FnbEWalletResult> TryFnbOpenBankingAsync(
            FnbEWalletRequest request, 
            string operationId, 
            CancellationToken ct)
        {
            if (string.IsNullOrEmpty(_fnbClientId) || string.IsNullOrEmpty(_fnbClientSecret))
            {
                _logger.LogWarning("[{OperationId}] FNB API credentials not configured", operationId);
                return new FnbEWalletResult
                {
                    Success = false,
                    OperationId = operationId,
                    Message = "FNB API credentials not configured"
                };
            }

            try
            {
                // Get OAuth2 access token
                var token = await GetFnbAccessTokenAsync(ct);
                if (string.IsNullOrEmpty(token))
                {
                    return new FnbEWalletResult
                    {
                        Success = false,
                        OperationId = operationId,
                        Message = "Failed to obtain FNB access token"
                    };
                }

                // Prepare eWallet transfer request
                var ewalletPayload = new
                {
                    recipientCellphone = FormatCellphoneForFnb(request.Cellphone),
                    amount = request.Amount,
                    currency = "ZAR",
                    reference = request.Reference,
                    senderReference = $"KORENET-{operationId}",
                    notifyRecipient = true,
                    metadata = new
                    {
                        koreId = operationId,
                        sourceVault = request.SourceVaultId,
                        initiatedBy = "KoreNet",
                        timestamp = DateTime.UtcNow.ToString("O")
                    }
                };

                using var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_fnbApiBaseUrl}/v1/ewallet/send");
                httpRequest.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
                httpRequest.Content = JsonContent.Create(ewalletPayload);

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var content = await response.Content.ReadAsStringAsync(ct);

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(content);
                    var transactionId = result.TryGetProperty("transactionId", out var txId) 
                        ? txId.GetString() 
                        : operationId;
                    var voucherCode = result.TryGetProperty("voucherCode", out var vc) 
                        ? vc.GetString() 
                        : null;

                    _logger.LogInformation(
                        "[{OperationId}] FNB eWallet sent successfully. TransactionId: {TransactionId}",
                        operationId, transactionId);

                    return new FnbEWalletResult
                    {
                        Success = true,
                        OperationId = operationId,
                        TransactionId = transactionId,
                        VoucherCode = voucherCode,
                        Message = "FNB eWallet sent successfully. Recipient will receive SMS with withdrawal instructions.",
                        Cellphone = request.Cellphone,
                        Amount = request.Amount,
                        Reference = request.Reference,
                        Channel = "FNB_OPEN_BANKING",
                        ProcessedAt = DateTime.UtcNow
                    };
                }
                else
                {
                    _logger.LogWarning(
                        "[{OperationId}] FNB API returned {StatusCode}: {Content}",
                        operationId, response.StatusCode, content);

                    return new FnbEWalletResult
                    {
                        Success = false,
                        OperationId = operationId,
                        Message = $"FNB API error: {content}",
                        Cellphone = request.Cellphone,
                        Amount = request.Amount
                    };
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex, "[{OperationId}] FNB API connection failed", operationId);
                return new FnbEWalletResult
                {
                    Success = false,
                    OperationId = operationId,
                    Message = $"FNB API connection failed: {ex.Message}"
                };
            }
        }

        /// <summary>
        /// Fallback: Try Paystack transfer for South Africa
        /// </summary>
        private async Task<FnbEWalletResult> TryPaystackTransferAsync(
            FnbEWalletRequest request,
            string operationId,
            CancellationToken ct)
        {
            try
            {
                // First, create a transfer recipient
                var recipientPayload = new
                {
                    type = "mobile_money",
                    name = request.RecipientName ?? "eWallet Recipient",
                    account_number = FormatCellphoneForPaystack(request.Cellphone),
                    bank_code = "FNB", // FNB bank code
                    currency = "ZAR",
                    metadata = new
                    {
                        koreId = operationId,
                        cellphone = request.Cellphone
                    }
                };

                using var recipientRequest = new HttpRequestMessage(HttpMethod.Post, "https://api.paystack.co/transferrecipient");
                recipientRequest.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _paystackSecretKey);
                recipientRequest.Content = JsonContent.Create(recipientPayload);

                var recipientResponse = await _httpClient.SendAsync(recipientRequest, ct);
                var recipientContent = await recipientResponse.Content.ReadAsStringAsync(ct);

                if (!recipientResponse.IsSuccessStatusCode)
                {
                    _logger.LogWarning("[{OperationId}] Paystack recipient creation failed: {Content}", operationId, recipientContent);
                    return new FnbEWalletResult
                    {
                        Success = false,
                        OperationId = operationId,
                        Message = $"Paystack recipient creation failed: {recipientContent}"
                    };
                }

                var recipientResult = JsonSerializer.Deserialize<JsonElement>(recipientContent);
                var recipientCode = recipientResult.GetProperty("data").GetProperty("recipient_code").GetString();

                // Initiate transfer
                var transferPayload = new
                {
                    source = "balance",
                    amount = (int)(request.Amount * 100), // Convert to kobo/cents
                    recipient = recipientCode,
                    reason = request.Reference,
                    reference = operationId,
                    currency = "ZAR"
                };

                using var transferRequest = new HttpRequestMessage(HttpMethod.Post, "https://api.paystack.co/transfer");
                transferRequest.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _paystackSecretKey);
                transferRequest.Content = JsonContent.Create(transferPayload);

                var transferResponse = await _httpClient.SendAsync(transferRequest, ct);
                var transferContent = await transferResponse.Content.ReadAsStringAsync(ct);

                if (transferResponse.IsSuccessStatusCode)
                {
                    var transferResult = JsonSerializer.Deserialize<JsonElement>(transferContent);
                    var transferCode = transferResult.GetProperty("data").GetProperty("transfer_code").GetString();
                    var status = transferResult.GetProperty("data").GetProperty("status").GetString();

                    _logger.LogInformation(
                        "[{OperationId}] Paystack transfer initiated. TransferCode: {TransferCode}, Status: {Status}",
                        operationId, transferCode, status);

                    return new FnbEWalletResult
                    {
                        Success = status == "success" || status == "pending",
                        OperationId = operationId,
                        TransactionId = transferCode,
                        Message = status == "success" 
                            ? "Transfer completed successfully" 
                            : "Transfer initiated and pending",
                        Cellphone = request.Cellphone,
                        Amount = request.Amount,
                        Reference = request.Reference,
                        Channel = "PAYSTACK_TRANSFER",
                        Status = status,
                        ProcessedAt = DateTime.UtcNow
                    };
                }
                else
                {
                    _logger.LogWarning("[{OperationId}] Paystack transfer failed: {Content}", operationId, transferContent);
                    return new FnbEWalletResult
                    {
                        Success = false,
                        OperationId = operationId,
                        Message = $"Paystack transfer failed: {transferContent}"
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[{OperationId}] Paystack transfer error", operationId);
                return new FnbEWalletResult
                {
                    Success = false,
                    OperationId = operationId,
                    Message = $"Paystack error: {ex.Message}"
                };
            }
        }

        /// <summary>
        /// Get FNB OAuth2 access token
        /// </summary>
        private async Task<string?> GetFnbAccessTokenAsync(CancellationToken ct)
        {
            if (!string.IsNullOrEmpty(_accessToken) && DateTime.UtcNow < _tokenExpiry)
            {
                return _accessToken;
            }

            try
            {
                var tokenRequest = new FormUrlEncodedContent(new[]
                {
                    new KeyValuePair<string, string>("grant_type", "client_credentials"),
                    new KeyValuePair<string, string>("client_id", _fnbClientId),
                    new KeyValuePair<string, string>("client_secret", _fnbClientSecret),
                    new KeyValuePair<string, string>("scope", "ewallet_send")
                });

                var response = await _httpClient.PostAsync($"{_fnbApiBaseUrl}/auth/oauth2/token", tokenRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var tokenResponse = JsonSerializer.Deserialize<JsonElement>(content);
                    
                    _accessToken = tokenResponse.GetProperty("access_token").GetString();
                    var expiresIn = tokenResponse.TryGetProperty("expires_in", out var exp) 
                        ? exp.GetInt32() 
                        : 3600;
                    _tokenExpiry = DateTime.UtcNow.AddSeconds(expiresIn - 60); // Refresh 1 minute early
                    
                    return _accessToken;
                }
                else
                {
                    _logger.LogWarning("Failed to get FNB access token: {StatusCode}", response.StatusCode);
                    return null;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting FNB access token");
                return null;
            }
        }

        /// <summary>
        /// Check eWallet status
        /// </summary>
        public async Task<FnbEWalletResult> CheckStatusAsync(string operationId, CancellationToken ct = default)
        {
            _logger.LogInformation("[{OperationId}] Checking eWallet status", operationId);

            try
            {
                var token = await GetFnbAccessTokenAsync(ct);
                if (string.IsNullOrEmpty(token))
                {
                    return new FnbEWalletResult
                    {
                        Success = false,
                        OperationId = operationId,
                        Message = "Failed to obtain FNB access token for status check"
                    };
                }

                using var request = new HttpRequestMessage(HttpMethod.Get, $"{_fnbApiBaseUrl}/v1/ewallet/status/{operationId}");
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);

                var response = await _httpClient.SendAsync(request, ct);
                var content = await response.Content.ReadAsStringAsync(ct);

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(content);
                    var status = result.TryGetProperty("status", out var s) ? s.GetString() : "unknown";
                    var isWithdrawn = result.TryGetProperty("withdrawn", out var w) && w.GetBoolean();

                    return new FnbEWalletResult
                    {
                        Success = true,
                        OperationId = operationId,
                        Status = status,
                        IsWithdrawn = isWithdrawn,
                        Message = isWithdrawn 
                            ? "eWallet has been withdrawn by recipient" 
                            : $"eWallet status: {status}"
                    };
                }
                else
                {
                    return new FnbEWalletResult
                    {
                        Success = false,
                        OperationId = operationId,
                        Message = $"Status check failed: {content}"
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{OperationId}] Error checking eWallet status", operationId);
                return new FnbEWalletResult
                {
                    Success = false,
                    OperationId = operationId,
                    Message = $"Error: {ex.Message}"
                };
            }
        }

        /// <summary>
        /// Cancel/reverse an eWallet that hasn't been withdrawn
        /// </summary>
        public async Task<FnbEWalletResult> CancelEWalletAsync(string operationId, CancellationToken ct = default)
        {
            _logger.LogInformation("[{OperationId}] Cancelling eWallet", operationId);

            try
            {
                var token = await GetFnbAccessTokenAsync(ct);
                if (string.IsNullOrEmpty(token))
                {
                    return new FnbEWalletResult
                    {
                        Success = false,
                        OperationId = operationId,
                        Message = "Failed to obtain FNB access token for cancellation"
                    };
                }

                using var request = new HttpRequestMessage(HttpMethod.Post, $"{_fnbApiBaseUrl}/v1/ewallet/cancel/{operationId}");
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);

                var response = await _httpClient.SendAsync(request, ct);
                var content = await response.Content.ReadAsStringAsync(ct);

                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("[{OperationId}] eWallet cancelled successfully", operationId);
                    return new FnbEWalletResult
                    {
                        Success = true,
                        OperationId = operationId,
                        Status = "CANCELLED",
                        Message = "eWallet cancelled successfully. Funds will be returned to source account."
                    };
                }
                else
                {
                    return new FnbEWalletResult
                    {
                        Success = false,
                        OperationId = operationId,
                        Message = $"Cancellation failed: {content}"
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{OperationId}] Error cancelling eWallet", operationId);
                return new FnbEWalletResult
                {
                    Success = false,
                    OperationId = operationId,
                    Message = $"Error: {ex.Message}"
                };
            }
        }

        #region Helper Methods

        private bool ValidateSouthAfricanCellphone(string cellphone)
        {
            if (string.IsNullOrEmpty(cellphone))
                return false;

            // Remove spaces and dashes
            var cleaned = cellphone.Replace(" ", "").Replace("-", "");

            // South African mobile numbers: 10 digits starting with 0
            // Or international format: +27 followed by 9 digits
            if (cleaned.StartsWith("+27") && cleaned.Length == 12)
                return true;

            if (cleaned.StartsWith("27") && cleaned.Length == 11)
                return true;

            if (cleaned.StartsWith("0") && cleaned.Length == 10)
            {
                // Valid SA mobile prefixes: 06, 07, 08
                var prefix = cleaned.Substring(0, 2);
                return prefix == "06" || prefix == "07" || prefix == "08";
            }

            return false;
        }

        private string FormatCellphoneForFnb(string cellphone)
        {
            var cleaned = cellphone.Replace(" ", "").Replace("-", "");
            
            // Convert to international format without +
            if (cleaned.StartsWith("+27"))
                return cleaned.Substring(1);
            
            if (cleaned.StartsWith("0"))
                return "27" + cleaned.Substring(1);
            
            return cleaned;
        }

        private string FormatCellphoneForPaystack(string cellphone)
        {
            var cleaned = cellphone.Replace(" ", "").Replace("-", "");
            
            // Paystack expects local format
            if (cleaned.StartsWith("+27"))
                return "0" + cleaned.Substring(3);
            
            if (cleaned.StartsWith("27"))
                return "0" + cleaned.Substring(2);
            
            return cleaned;
        }

        #endregion
    }
}
