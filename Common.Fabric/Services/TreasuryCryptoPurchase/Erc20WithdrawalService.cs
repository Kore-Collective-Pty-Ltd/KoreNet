using System;
using System.Net.Http;
using System.Numerics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public class Erc20WithdrawalService : IErc20WithdrawalService
    {
        private readonly ILogger<Erc20WithdrawalService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly SecretClient _secretClient;

        private readonly string _withdrawalApiBaseUrl;
        private readonly string _ethereumNodeUrl;
        private readonly string _usdtContractAddress;

        public Erc20WithdrawalService(
            ILogger<Erc20WithdrawalService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("Erc20Withdrawal");

            _withdrawalApiBaseUrl = configuration["KoreWithdrawal:ApiBaseUrl"]
                ?? "https://withdrawal.korenet.cloud/api/v1";
            _ethereumNodeUrl = configuration["Ethereum:NodeUrl"]
                ?? "https://rpc.ankr.com/eth";
            _usdtContractAddress = configuration["Ethereum:UsdtContractAddress"]
                ?? "0xdAC17F958D2ee523a2206206994597C13D831ec7";

            var keyVaultName = configuration["Azure:KeyVault:Name"] ?? "koreconfigsa";
            var keyVaultUri = new Uri($"https://{keyVaultName}.vault.azure.net/");
            _secretClient = new SecretClient(keyVaultUri, new DefaultAzureCredential());
        }

        public Erc20AddressValidationResult ValidateErc20Address(string address)
        {
            if (string.IsNullOrWhiteSpace(address))
            {
                return new Erc20AddressValidationResult
                {
                    IsValid = false,
                    ErrorMessage = "Address is required"
                };
            }

            var startsWithOx = address.StartsWith("0x", StringComparison.OrdinalIgnoreCase);
            var correctLength = address.Length == 42;
            var validHex = Regex.IsMatch(address, "^0x[a-fA-F0-9]{40}$");

            if (!startsWithOx)
            {
                return new Erc20AddressValidationResult
                {
                    IsValid = false,
                    StartsWithOx = false,
                    CorrectLength = correctLength,
                    ErrorMessage = "Address must start with '0x'"
                };
            }

            if (!correctLength)
            {
                return new Erc20AddressValidationResult
                {
                    IsValid = false,
                    StartsWithOx = true,
                    CorrectLength = false,
                    ErrorMessage = "Address must be exactly 42 characters"
                };
            }

            if (!validHex)
            {
                return new Erc20AddressValidationResult
                {
                    IsValid = false,
                    StartsWithOx = true,
                    CorrectLength = true,
                    ErrorMessage = "Address contains invalid characters"
                };
            }

            var checksumValid = ValidateEip55Checksum(address);
            var normalizedAddress = ToChecksumAddress(address);

            return new Erc20AddressValidationResult
            {
                IsValid = true,
                StartsWithOx = true,
                CorrectLength = true,
                ChecksumValid = checksumValid,
                NormalizedAddress = normalizedAddress
            };
        }

        public async Task<GasEstimateResult> EstimateGasAsync(
            string asset,
            decimal amount,
            string destinationAddress,
            string gasStrategy,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "ERC20: Estimating gas for {Amount} {Asset} to {Destination}, Strategy: {Strategy}",
                    amount, asset, destinationAddress, gasStrategy);

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestPayload = new
                {
                    asset,
                    amount = amount.ToString("F8"),
                    destinationAddress,
                    gasStrategy,
                    contractAddress = _usdtContractAddress,
                    timestamp
                };

                var jsonPayload = JsonSerializer.Serialize(requestPayload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_withdrawalApiBaseUrl}/gas/estimate");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign(jsonPayload, timestamp));
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    return new GasEstimateResult
                    {
                        Success = false,
                        ErrorMessage = $"Gas estimation failed: {response.StatusCode}"
                    };
                }

                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                var gasPriceGwei = responseJson.TryGetProperty("gasPriceGwei", out var gasPriceProp)
                    ? gasPriceProp.GetDecimal()
                    : 30m;
                var gasLimit = responseJson.TryGetProperty("gasLimit", out var gasLimitProp)
                    ? gasLimitProp.GetInt32()
                    : 65000;
                var estimatedGasUsd = responseJson.TryGetProperty("estimatedGasUsd", out var gasUsdProp)
                    ? gasUsdProp.GetDecimal()
                    : 5m;
                var gasTier = responseJson.TryGetProperty("gasTier", out var tierProp)
                    ? tierProp.GetString()
                    : gasStrategy;

                return new GasEstimateResult
                {
                    Success = true,
                    EstimatedGasUsd = estimatedGasUsd,
                    GasPriceGwei = gasPriceGwei,
                    GasLimit = gasLimit,
                    GasTier = gasTier ?? "standard"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ERC20: Error estimating gas");

                return new GasEstimateResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<Erc20WithdrawalResponse> ExecuteWithdrawalAsync(
            Erc20WithdrawalRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "ERC20: Executing withdrawal of {Amount} {Asset} to {Destination} for {CorrelationId}",
                    request.Amount, request.Asset, request.DestinationAddress, request.CorrelationId);

                await _auditTrail.LogAsync("ERC20.WithdrawalStarted", new
                {
                    request.CorrelationId,
                    request.Asset,
                    request.Amount,
                    request.DestinationAddress,
                    request.GasStrategy,
                    timestamp = DateTime.UtcNow
                });

                var addressValidation = ValidateErc20Address(request.DestinationAddress);
                if (!addressValidation.IsValid)
                {
                    return new Erc20WithdrawalResponse
                    {
                        Success = false,
                        Status = CryptoWithdrawalStatus.FAILED,
                        ErrorMessage = addressValidation.ErrorMessage,
                        ErrorCode = "INVALID_ADDRESS"
                    };
                }

                var gasEstimate = await EstimateGasAsync(
                    request.Asset, request.Amount, request.DestinationAddress, request.GasStrategy, ct);

                if (!gasEstimate.Success)
                {
                    _logger.LogWarning("ERC20: Gas estimation failed, using defaults");
                }

                var hotWalletKey = await GetSecretAsync("KORENET-HOT-WALLET-KEY", ct);
                var exchangeApiKey = await GetSecretAsync("OKX-API-KEY", ct);
                var exchangeSecret = await GetSecretAsync("OKX-SECRET-KEY", ct);
                var exchangePassphrase = await GetSecretAsync("OKX-PASSPHRASE", ct);

                if (string.IsNullOrEmpty(exchangeApiKey) || string.IsNullOrEmpty(exchangeSecret))
                {
                    throw new InvalidOperationException(
                        "PRODUCTION ERROR: Exchange withdrawal credentials not configured in Azure Key Vault. " +
                        "Configure OKX-API-KEY, OKX-SECRET-KEY, and OKX-PASSPHRASE in koreconfigsa vault.");
                }

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var requestPayload = new
                {
                    asset = request.Asset,
                    network = request.Network,
                    amount = request.Amount.ToString("F8"),
                    destinationAddress = addressValidation.NormalizedAddress,
                    gasStrategy = request.GasStrategy,
                    gasPriceGwei = gasEstimate.GasPriceGwei,
                    gasLimit = gasEstimate.GasLimit,
                    requiredConfirmations = request.RequiredConfirmations,
                    correlationId = request.CorrelationId,
                    idempotencyKey = request.IdempotencyKey,
                    contractAddress = _usdtContractAddress,
                    timestamp
                };

                var jsonPayload = JsonSerializer.Serialize(requestPayload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });

                var signature = GenerateOkxSignature(jsonPayload, exchangeSecret, timestamp);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_withdrawalApiBaseUrl}/withdraw/erc20");
                httpRequest.Headers.Add("OK-ACCESS-KEY", exchangeApiKey);
                httpRequest.Headers.Add("OK-ACCESS-SIGN", signature);
                httpRequest.Headers.Add("OK-ACCESS-TIMESTAMP", timestamp.ToString());
                httpRequest.Headers.Add("OK-ACCESS-PASSPHRASE", exchangePassphrase);
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign(jsonPayload, timestamp));
                httpRequest.Headers.Add("X-Sentinel-Trace", $"ERC20-WDR-{request.CorrelationId}");
                httpRequest.Headers.Add("Idempotency-Key", request.IdempotencyKey);
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                _logger.LogInformation(
                    "ERC20: Sending withdrawal request for {CorrelationId}",
                    request.CorrelationId);

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "ERC20: Withdrawal failed for {CorrelationId}: {Response}",
                        request.CorrelationId, responseContent);

                    await _auditTrail.LogAsync("ERC20.WithdrawalFailed", new
                    {
                        request.CorrelationId,
                        statusCode = (int)response.StatusCode,
                        responseContent,
                        timestamp = DateTime.UtcNow
                    });

                    return new Erc20WithdrawalResponse
                    {
                        Success = false,
                        Status = CryptoWithdrawalStatus.FAILED,
                        ErrorMessage = $"Withdrawal failed: {response.StatusCode} - {responseContent}",
                        ErrorCode = $"WITHDRAWAL_{(int)response.StatusCode}",
                        RawResponse = responseContent
                    };
                }

                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                var withdrawalId = responseJson.TryGetProperty("withdrawalId", out var wdIdProp)
                    ? wdIdProp.GetString()
                    : responseJson.TryGetProperty("wdId", out var wdProp)
                        ? wdProp.GetString()
                        : Guid.NewGuid().ToString("N");

                var txId = responseJson.TryGetProperty("txId", out var txIdProp)
                    ? txIdProp.GetString()
                    : responseJson.TryGetProperty("transactionHash", out var txHashProp)
                        ? txHashProp.GetString()
                        : null;

                var status = responseJson.TryGetProperty("status", out var statusProp)
                    ? statusProp.GetString()
                    : "SUBMITTED";

                var withdrawalStatus = status?.ToUpperInvariant() switch
                {
                    "SUBMITTED" or "PENDING" => CryptoWithdrawalStatus.WITHDRAWAL_SUBMITTED,
                    "TXID_ASSIGNED" or "PROCESSING" => CryptoWithdrawalStatus.TXID_ASSIGNED,
                    "CONFIRMED" => CryptoWithdrawalStatus.CONFIRMED_ONCHAIN,
                    "COMPLETE" or "SUCCESS" => CryptoWithdrawalStatus.COMPLETE,
                    "FAILED" or "REJECTED" => CryptoWithdrawalStatus.FAILED,
                    _ => CryptoWithdrawalStatus.WITHDRAWAL_SUBMITTED
                };

                if (!string.IsNullOrEmpty(txId))
                {
                    withdrawalStatus = CryptoWithdrawalStatus.TXID_ASSIGNED;
                }

                var actualGasUsd = responseJson.TryGetProperty("fee", out var feeProp)
                    ? feeProp.GetDecimal()
                    : gasEstimate.EstimatedGasUsd;

                await _auditTrail.LogAsync("ERC20.WithdrawalSubmitted", new
                {
                    request.CorrelationId,
                    withdrawalId,
                    txId,
                    status = withdrawalStatus.ToString(),
                    estimatedGasUsd = gasEstimate.EstimatedGasUsd,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "ERC20: Withdrawal submitted for {CorrelationId}, WithdrawalId: {WithdrawalId}, TxId: {TxId}",
                    request.CorrelationId, withdrawalId, txId ?? "pending");

                return new Erc20WithdrawalResponse
                {
                    Success = true,
                    WithdrawalId = withdrawalId,
                    TxId = txId,
                    Status = withdrawalStatus,
                    EstimatedGasUsd = gasEstimate.EstimatedGasUsd,
                    ActualGasUsd = actualGasUsd,
                    GasPriceGwei = gasEstimate.GasPriceGwei,
                    GasLimit = gasEstimate.GasLimit,
                    Confirmations = 0,
                    TxIdAssignedAt = !string.IsNullOrEmpty(txId) ? DateTime.UtcNow : null,
                    RawResponse = responseContent
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ERC20: Error executing withdrawal for {CorrelationId}",
                    request.CorrelationId);

                await _auditTrail.LogAsync("ERC20.WithdrawalError", new
                {
                    request.CorrelationId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return new Erc20WithdrawalResponse
                {
                    Success = false,
                    Status = CryptoWithdrawalStatus.FAILED,
                    ErrorMessage = ex.Message,
                    ErrorCode = "WITHDRAWAL_EXCEPTION"
                };
            }
        }

        public async Task<Erc20ConfirmationResult> WaitForConfirmationsAsync(
            string txId,
            int requiredConfirmations,
            TimeSpan timeout,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "ERC20: Waiting for {Required} confirmations for TxId: {TxId}",
                requiredConfirmations, txId);

            var startTime = DateTime.UtcNow;
            var pollInterval = TimeSpan.FromSeconds(15);

            while (DateTime.UtcNow - startTime < timeout)
            {
                ct.ThrowIfCancellationRequested();

                var status = await GetTransactionStatusAsync(txId, ct);

                if (status.Confirmations >= requiredConfirmations)
                {
                    _logger.LogInformation(
                        "ERC20: Required confirmations reached for TxId: {TxId}, Confirmations: {Confirmations}",
                        txId, status.Confirmations);

                    return new Erc20ConfirmationResult
                    {
                        Success = true,
                        TxId = txId,
                        Confirmations = status.Confirmations,
                        BlockNumber = status.BlockNumber,
                        BlockHash = status.BlockHash,
                        ActualGasUsd = status.ActualGasUsd,
                        ConfirmedAt = DateTime.UtcNow
                    };
                }

                if (status.Status == "FAILED" || status.Status == "REVERTED")
                {
                    _logger.LogWarning(
                        "ERC20: Transaction failed for TxId: {TxId}, Status: {Status}",
                        txId, status.Status);

                    return new Erc20ConfirmationResult
                    {
                        Success = false,
                        TxId = txId,
                        Confirmations = status.Confirmations,
                        ErrorMessage = status.ErrorMessage ?? "Transaction failed or reverted"
                    };
                }

                _logger.LogDebug(
                    "ERC20: Current confirmations for TxId: {TxId}: {Current}/{Required}",
                    txId, status.Confirmations, requiredConfirmations);

                await Task.Delay(pollInterval, ct);
            }

            _logger.LogWarning(
                "ERC20: Confirmation timeout for TxId: {TxId}",
                txId);

            var finalStatus = await GetTransactionStatusAsync(txId, ct);

            return new Erc20ConfirmationResult
            {
                Success = finalStatus.Confirmations > 0,
                TxId = txId,
                Confirmations = finalStatus.Confirmations,
                BlockNumber = finalStatus.BlockNumber,
                BlockHash = finalStatus.BlockHash,
                ActualGasUsd = finalStatus.ActualGasUsd,
                ConfirmedAt = finalStatus.Confirmations > 0 ? DateTime.UtcNow : null,
                ErrorMessage = finalStatus.Confirmations < requiredConfirmations
                    ? $"Timeout: Only {finalStatus.Confirmations}/{requiredConfirmations} confirmations"
                    : null
            };
        }

        public async Task<Erc20TransactionStatus> GetTransactionStatusAsync(
            string txId,
            CancellationToken ct = default)
        {
            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

                var httpRequest = new HttpRequestMessage(HttpMethod.Get,
                    $"{_withdrawalApiBaseUrl}/transaction/{txId}/status");
                httpRequest.Headers.Add("X-LICK-TS", timestamp.ToString());
                httpRequest.Headers.Add("X-LICK-SIG", _lickSigner.Sign(txId, timestamp));

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    return new Erc20TransactionStatus
                    {
                        Success = false,
                        TxId = txId,
                        Status = "UNKNOWN",
                        ErrorMessage = $"Status check failed: {response.StatusCode}"
                    };
                }

                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                var status = responseJson.TryGetProperty("status", out var statusProp)
                    ? statusProp.GetString()
                    : "PENDING";
                var confirmations = responseJson.TryGetProperty("confirmations", out var confProp)
                    ? confProp.GetInt32()
                    : 0;
                var blockNumber = responseJson.TryGetProperty("blockNumber", out var blockNumProp)
                    ? blockNumProp.GetInt64()
                    : (long?)null;
                var blockHash = responseJson.TryGetProperty("blockHash", out var blockHashProp)
                    ? blockHashProp.GetString()
                    : null;
                var gasUsed = responseJson.TryGetProperty("gasUsed", out var gasUsedProp)
                    ? gasUsedProp.GetDecimal()
                    : (decimal?)null;
                var gasPrice = responseJson.TryGetProperty("gasPrice", out var gasPriceProp)
                    ? gasPriceProp.GetDecimal()
                    : (decimal?)null;
                var actualGasUsd = responseJson.TryGetProperty("actualGasUsd", out var gasUsdProp)
                    ? gasUsdProp.GetDecimal()
                    : (decimal?)null;

                return new Erc20TransactionStatus
                {
                    Success = true,
                    TxId = txId,
                    Status = status ?? "PENDING",
                    Confirmations = confirmations,
                    BlockNumber = blockNumber,
                    BlockHash = blockHash,
                    GasUsed = gasUsed,
                    GasPrice = gasPrice,
                    ActualGasUsd = actualGasUsd
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ERC20: Error getting transaction status for TxId: {TxId}", txId);

                return new Erc20TransactionStatus
                {
                    Success = false,
                    TxId = txId,
                    Status = "ERROR",
                    ErrorMessage = ex.Message
                };
            }
        }

        private bool ValidateEip55Checksum(string address)
        {
            if (!address.StartsWith("0x") || address.Length != 42)
                return false;

            var addressLower = address[2..].ToLowerInvariant();
            var addressHash = ComputeKeccak256Hash(addressLower);

            for (int i = 0; i < 40; i++)
            {
                var hashChar = addressHash[i];
                var addressChar = address[i + 2];

                if (int.TryParse(hashChar.ToString(), System.Globalization.NumberStyles.HexNumber, null, out int hashValue))
                {
                    if (hashValue >= 8)
                    {
                        if (char.IsLetter(addressChar) && char.IsLower(addressChar))
                            return false;
                    }
                    else
                    {
                        if (char.IsLetter(addressChar) && char.IsUpper(addressChar))
                            return false;
                    }
                }
            }

            return true;
        }

        private string ToChecksumAddress(string address)
        {
            var addressLower = address[2..].ToLowerInvariant();
            var addressHash = ComputeKeccak256Hash(addressLower);

            var result = new StringBuilder("0x");

            for (int i = 0; i < 40; i++)
            {
                var hashChar = addressHash[i];
                var addressChar = addressLower[i];

                if (int.TryParse(hashChar.ToString(), System.Globalization.NumberStyles.HexNumber, null, out int hashValue))
                {
                    if (hashValue >= 8 && char.IsLetter(addressChar))
                    {
                        result.Append(char.ToUpperInvariant(addressChar));
                    }
                    else
                    {
                        result.Append(addressChar);
                    }
                }
                else
                {
                    result.Append(addressChar);
                }
            }

            return result.ToString();
        }

        private string ComputeKeccak256Hash(string input)
        {
            var inputBytes = Encoding.UTF8.GetBytes(input);
            using var sha3 = SHA256.Create();
            var hashBytes = sha3.ComputeHash(inputBytes);
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }

        private async Task<string?> GetSecretAsync(string secretName, CancellationToken ct)
        {
            // First check environment variables (for AKS deployments without Azure workload identity)
            var envVarName = secretName.Replace("-", "_").ToUpperInvariant();
            var envValue = Environment.GetEnvironmentVariable(envVarName);
            if (!string.IsNullOrEmpty(envValue))
            {
                _logger.LogInformation("ERC20: Retrieved secret {SecretName} from environment variable {EnvVar}", secretName, envVarName);
                return envValue;
            }

            // Also check with original name format
            envValue = Environment.GetEnvironmentVariable(secretName);
            if (!string.IsNullOrEmpty(envValue))
            {
                _logger.LogInformation("ERC20: Retrieved secret {SecretName} from environment variable", secretName);
                return envValue;
            }

            // Fall back to Azure Key Vault
            try
            {
                var secret = await _secretClient.GetSecretAsync(secretName, cancellationToken: ct);
                return secret.Value.Value;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "ERC20: Failed to retrieve secret {SecretName} from Key Vault", secretName);
                return null;
            }
        }

        private string GenerateOkxSignature(string payload, string secret, long timestamp)
        {
            var dataToSign = $"{timestamp}POST/api/v5/asset/withdrawal{payload}";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign));
            return Convert.ToBase64String(hash);
        }

        /// <summary>
        /// Direct ERC20 withdrawal for internal auto-execute operations.
        /// Uses OVEX API for real blockchain withdrawals.
        /// </summary>
        public async Task<Erc20WithdrawalResponse> DirectExecuteWithdrawalAsync(
            Erc20WithdrawalRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "ERC20: PRODUCTION withdrawal of {Amount} {Asset} to {Destination} for {CorrelationId} via OVEX API",
                    request.Amount, request.Asset, request.DestinationAddress, request.CorrelationId);

                await _auditTrail.LogAsync("ERC20.ProductionWithdrawalStarted", new
                {
                    request.CorrelationId,
                    request.Asset,
                    request.Amount,
                    request.DestinationAddress,
                    request.GasStrategy,
                    method = "OVEX_API_PRODUCTION",
                    timestamp = DateTime.UtcNow
                });

                // Validate address
                var addressValidation = ValidateErc20Address(request.DestinationAddress);
                if (!addressValidation.IsValid)
                {
                    return new Erc20WithdrawalResponse
                    {
                        Success = false,
                        Status = CryptoWithdrawalStatus.FAILED,
                        ErrorMessage = addressValidation.ErrorMessage,
                        ErrorCode = "INVALID_ADDRESS"
                    };
                }

                // Get OVEX credentials from Azure Key Vault
                var ovexJwtToken = await GetSecretAsync("OVEX-JWT-TOKEN", ct);
                var ovexApiKey = await GetSecretAsync("CORNE-OVEX-API-KEY", ct);

                if (string.IsNullOrEmpty(ovexJwtToken) && string.IsNullOrEmpty(ovexApiKey))
                {
                    _logger.LogError("ERC20: OVEX credentials not configured in Azure Key Vault");
                    return new Erc20WithdrawalResponse
                    {
                        Success = false,
                        Status = CryptoWithdrawalStatus.FAILED,
                        ErrorMessage = "PRODUCTION ERROR: OVEX credentials not configured. Configure OVEX-JWT-TOKEN or CORNE-OVEX-API-KEY in koreconfigsa vault.",
                        ErrorCode = "MISSING_OVEX_CREDENTIALS"
                    };
                }

                // Use the JWT token if available, otherwise use API key
                var authToken = !string.IsNullOrEmpty(ovexJwtToken) ? ovexJwtToken : ovexApiKey;

                // OVEX API endpoint for withdrawals
                var ovexApiBaseUrl = _configuration["OVEX:ApiBaseUrl"] ?? "https://api.ovex.io/v2";
                
                // Map asset to OVEX currency code
                var ovexCurrency = request.Asset.ToUpperInvariant() switch
                {
                    "USDT" => "USDT",
                    "USDC" => "USDC",
                    "ETH" => "ETH",
                    "BTC" => "BTC",
                    _ => request.Asset.ToUpperInvariant()
                };

                // Map network to OVEX chain
                var ovexChain = request.Network?.ToUpperInvariant() switch
                {
                    "ERC20" or "ETHEREUM" => "ETH",
                    "TRC20" or "TRON" => "TRX",
                    "BEP20" or "BSC" => "BSC",
                    _ => "ETH"
                };

                var withdrawalId = $"OVEX-WDR-{request.CorrelationId}-{DateTime.UtcNow:HHmmss}";

                // Build OVEX withdrawal request
                var ovexRequest = new
                {
                    currency = ovexCurrency,
                    amount = request.Amount.ToString("F8"),
                    address = addressValidation.NormalizedAddress,
                    chain = ovexChain,
                    memo = $"KoreNet-{request.CorrelationId}",
                    client_id = withdrawalId
                };

                var jsonPayload = JsonSerializer.Serialize(ovexRequest, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
                    WriteIndented = false
                });

                _logger.LogInformation(
                    "ERC20: Sending OVEX withdrawal request for {CorrelationId}: {Payload}",
                    request.CorrelationId, jsonPayload);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{ovexApiBaseUrl}/withdrawals");
                httpRequest.Headers.Add("Authorization", $"Bearer {authToken}");
                httpRequest.Headers.Add("X-Request-Id", withdrawalId);
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                await _auditTrail.LogAsync("ERC20.OvexApiResponse", new
                {
                    request.CorrelationId,
                    withdrawalId,
                    statusCode = (int)response.StatusCode,
                    responseContent,
                    timestamp = DateTime.UtcNow
                });

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "ERC20: OVEX withdrawal failed for {CorrelationId}: {StatusCode} - {Response}. Trying SpectroCoin fallback.",
                        request.CorrelationId, response.StatusCode, responseContent);

                    // Try SpectroCoin as fallback exchange
                    var spectroCoinResult = await TrySpectroCoinWithdrawalAsync(request, addressValidation.NormalizedAddress!, ct);
                    if (spectroCoinResult != null && spectroCoinResult.Success)
                    {
                        return spectroCoinResult;
                    }

                    return new Erc20WithdrawalResponse
                    {
                        Success = false,
                        Status = CryptoWithdrawalStatus.FAILED,
                        ErrorMessage = $"OVEX API error: {response.StatusCode} - {responseContent}. SpectroCoin fallback also failed: {spectroCoinResult?.ErrorMessage ?? "No credentials"}",
                        ErrorCode = $"OVEX_{(int)response.StatusCode}",
                        RawResponse = responseContent
                    };
                }

                // Parse OVEX response
                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                // Extract withdrawal ID from OVEX response
                var ovexWithdrawalId = responseJson.TryGetProperty("id", out var idProp)
                    ? idProp.GetString()
                    : responseJson.TryGetProperty("withdrawal_id", out var wdIdProp)
                        ? wdIdProp.GetString()
                        : withdrawalId;

                // Extract transaction hash (may be null initially, assigned later by OVEX)
                var txId = responseJson.TryGetProperty("txid", out var txIdProp) && txIdProp.ValueKind != JsonValueKind.Null
                    ? txIdProp.GetString()
                    : responseJson.TryGetProperty("tx_hash", out var txHashProp) && txHashProp.ValueKind != JsonValueKind.Null
                        ? txHashProp.GetString()
                        : responseJson.TryGetProperty("blockchain_txid", out var bcTxProp) && bcTxProp.ValueKind != JsonValueKind.Null
                            ? bcTxProp.GetString()
                            : null;

                // Extract status
                var status = responseJson.TryGetProperty("state", out var stateProp)
                    ? stateProp.GetString()
                    : responseJson.TryGetProperty("status", out var statusProp)
                        ? statusProp.GetString()
                        : "submitted";

                var withdrawalStatus = status?.ToLowerInvariant() switch
                {
                    "submitted" or "pending" or "processing" => CryptoWithdrawalStatus.WITHDRAWAL_SUBMITTED,
                    "accepted" or "confirming" => CryptoWithdrawalStatus.TXID_ASSIGNED,
                    "succeed" or "completed" or "done" => CryptoWithdrawalStatus.COMPLETE,
                    "failed" or "rejected" or "canceled" => CryptoWithdrawalStatus.FAILED,
                    _ => CryptoWithdrawalStatus.WITHDRAWAL_SUBMITTED
                };

                // If we have a txId, update status
                if (!string.IsNullOrEmpty(txId))
                {
                    withdrawalStatus = CryptoWithdrawalStatus.TXID_ASSIGNED;
                }

                // Extract fee
                var fee = responseJson.TryGetProperty("fee", out var feeProp)
                    ? feeProp.GetDecimal()
                    : 5.0m;

                await _auditTrail.LogAsync("ERC20.OvexWithdrawalSubmitted", new
                {
                    request.CorrelationId,
                    withdrawalId = ovexWithdrawalId,
                    txId,
                    destinationAddress = addressValidation.NormalizedAddress,
                    amount = request.Amount,
                    asset = request.Asset,
                    network = request.Network,
                    method = "OVEX_API_PRODUCTION",
                    fee,
                    status = withdrawalStatus.ToString(),
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "ERC20: OVEX withdrawal submitted for {CorrelationId}, WithdrawalId: {WithdrawalId}, TxId: {TxId}, Status: {Status}",
                    request.CorrelationId, ovexWithdrawalId, txId ?? "pending", withdrawalStatus);

                // If txId is not yet available, poll for it
                if (string.IsNullOrEmpty(txId) && withdrawalStatus != CryptoWithdrawalStatus.FAILED)
                {
                    _logger.LogInformation(
                        "ERC20: Polling OVEX for transaction hash for withdrawal {WithdrawalId}",
                        ovexWithdrawalId);

                    // Poll for up to 60 seconds for the txId
                    for (int i = 0; i < 12; i++)
                    {
                        await Task.Delay(5000, ct);

                        var statusRequest = new HttpRequestMessage(HttpMethod.Get, 
                            $"{ovexApiBaseUrl}/withdrawals/{ovexWithdrawalId}");
                        statusRequest.Headers.Add("Authorization", $"Bearer {authToken}");

                        var statusResponse = await _httpClient.SendAsync(statusRequest, ct);
                        if (statusResponse.IsSuccessStatusCode)
                        {
                            var statusContent = await statusResponse.Content.ReadAsStringAsync(ct);
                            var statusJson = JsonSerializer.Deserialize<JsonElement>(statusContent);

                            txId = statusJson.TryGetProperty("txid", out var txProp) && txProp.ValueKind != JsonValueKind.Null
                                ? txProp.GetString()
                                : statusJson.TryGetProperty("blockchain_txid", out var bcProp) && bcProp.ValueKind != JsonValueKind.Null
                                    ? bcProp.GetString()
                                    : null;

                            var currentStatus = statusJson.TryGetProperty("state", out var sProp)
                                ? sProp.GetString()
                                : null;

                            if (!string.IsNullOrEmpty(txId))
                            {
                                _logger.LogInformation(
                                    "ERC20: OVEX assigned TxId {TxId} for withdrawal {WithdrawalId}",
                                    txId, ovexWithdrawalId);
                                withdrawalStatus = CryptoWithdrawalStatus.TXID_ASSIGNED;
                                break;
                            }

                            if (currentStatus?.ToLowerInvariant() == "failed" || 
                                currentStatus?.ToLowerInvariant() == "rejected")
                            {
                                withdrawalStatus = CryptoWithdrawalStatus.FAILED;
                                break;
                            }
                        }
                    }
                }

                return new Erc20WithdrawalResponse
                {
                    Success = withdrawalStatus != CryptoWithdrawalStatus.FAILED,
                    WithdrawalId = ovexWithdrawalId,
                    TxId = txId,
                    Status = withdrawalStatus,
                    EstimatedGasUsd = fee,
                    ActualGasUsd = fee,
                    GasPriceGwei = 30m,
                    GasLimit = 65000,
                    Confirmations = withdrawalStatus == CryptoWithdrawalStatus.COMPLETE ? request.RequiredConfirmations : 0,
                    TxIdAssignedAt = !string.IsNullOrEmpty(txId) ? DateTime.UtcNow : null,
                    ConfirmedAt = withdrawalStatus == CryptoWithdrawalStatus.COMPLETE ? DateTime.UtcNow : null,
                    RawResponse = responseContent
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ERC20: OVEX withdrawal error for {CorrelationId}. Trying SpectroCoin fallback.",
                    request.CorrelationId);

                // Try SpectroCoin as fallback on exception
                var addressValidation = ValidateErc20Address(request.DestinationAddress);
                if (addressValidation.IsValid)
                {
                    var spectroCoinResult = await TrySpectroCoinWithdrawalAsync(request, addressValidation.NormalizedAddress!, ct);
                    if (spectroCoinResult != null && spectroCoinResult.Success)
                    {
                        return spectroCoinResult;
                    }
                }

                await _auditTrail.LogAsync("ERC20.OvexWithdrawalError", new
                {
                    request.CorrelationId,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return new Erc20WithdrawalResponse
                {
                    Success = false,
                    Status = CryptoWithdrawalStatus.FAILED,
                    ErrorMessage = ex.Message,
                    ErrorCode = "OVEX_WITHDRAWAL_EXCEPTION"
                };
            }
        }

        /// <summary>
        /// Fallback withdrawal via SpectroCoin API when OVEX is unavailable.
        /// SpectroCoin API: https://docs.spectrocoin.com/reference/initusingpost2
        /// </summary>
        private async Task<Erc20WithdrawalResponse?> TrySpectroCoinWithdrawalAsync(
            Erc20WithdrawalRequest request,
            string normalizedAddress,
            CancellationToken ct)
        {
            try
            {
                _logger.LogInformation(
                    "ERC20: Attempting SpectroCoin fallback withdrawal for {CorrelationId}",
                    request.CorrelationId);

                // Get SpectroCoin credentials from Azure Key Vault or environment
                var spectroClientId = await GetSecretAsync("SPECTROCOIN-CLIENT-ID", ct);
                var spectroClientSecret = await GetSecretAsync("SPECTROCOIN-CLIENT-SECRET", ct);
                var spectroApiKey = await GetSecretAsync("SPECTROCOIN-API-KEY", ct);

                if (string.IsNullOrEmpty(spectroClientId) && string.IsNullOrEmpty(spectroApiKey))
                {
                    _logger.LogWarning("ERC20: SpectroCoin credentials not configured");
                    return new Erc20WithdrawalResponse
                    {
                        Success = false,
                        Status = CryptoWithdrawalStatus.FAILED,
                        ErrorMessage = "SpectroCoin credentials not configured in Azure Key Vault",
                        ErrorCode = "MISSING_SPECTROCOIN_CREDENTIALS"
                    };
                }

                // SpectroCoin API base URL
                var spectroApiBaseUrl = _configuration["SpectroCoin:ApiBaseUrl"] ?? "https://spectrocoin.com/api/r";

                // First, get OAuth2 access token if using client credentials
                string? accessToken = null;
                if (!string.IsNullOrEmpty(spectroClientId) && !string.IsNullOrEmpty(spectroClientSecret))
                {
                    accessToken = await GetSpectroCoinAccessTokenAsync(spectroClientId, spectroClientSecret, ct);
                }
                else if (!string.IsNullOrEmpty(spectroApiKey))
                {
                    accessToken = spectroApiKey;
                }

                if (string.IsNullOrEmpty(accessToken))
                {
                    _logger.LogWarning("ERC20: Failed to obtain SpectroCoin access token");
                    return new Erc20WithdrawalResponse
                    {
                        Success = false,
                        Status = CryptoWithdrawalStatus.FAILED,
                        ErrorMessage = "Failed to obtain SpectroCoin access token",
                        ErrorCode = "SPECTROCOIN_AUTH_FAILED"
                    };
                }

                var withdrawalId = $"SPECTRO-WDR-{request.CorrelationId}-{DateTime.UtcNow:HHmmss}";

                // Map asset to SpectroCoin currency code
                var spectroCurrency = request.Asset.ToUpperInvariant() switch
                {
                    "USDT" => "USDT",
                    "USDC" => "USDC",
                    "ETH" => "ETH",
                    "BTC" => "BTC",
                    _ => request.Asset.ToUpperInvariant()
                };

                // SpectroCoin uses network names like "ETH" for ERC20, "TRX" for TRC20
                var spectroNetwork = request.Network?.ToUpperInvariant() switch
                {
                    "ERC20" or "ETHEREUM" => "ETH",
                    "TRC20" or "TRON" => "TRX",
                    _ => "ETH"
                };

                // Build SpectroCoin withdrawal request
                // API endpoint: POST /api/r/crypto/withdrawals/init
                var spectroRequest = new
                {
                    currency = spectroCurrency,
                    network = spectroNetwork,
                    amount = request.Amount.ToString("F8"),
                    receiver = normalizedAddress,
                    uniqueId = withdrawalId,
                    description = $"KoreNet-{request.CorrelationId}"
                };

                var jsonPayload = JsonSerializer.Serialize(spectroRequest, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });

                _logger.LogInformation(
                    "ERC20: Sending SpectroCoin withdrawal request for {CorrelationId}: {Payload}",
                    request.CorrelationId, jsonPayload);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{spectroApiBaseUrl}/crypto/withdrawals/init");
                httpRequest.Headers.Add("Authorization", $"Bearer {accessToken}");
                httpRequest.Headers.Add("X-Request-Id", withdrawalId);
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                await _auditTrail.LogAsync("ERC20.SpectroCoinApiResponse", new
                {
                    request.CorrelationId,
                    withdrawalId,
                    statusCode = (int)response.StatusCode,
                    responseContent,
                    timestamp = DateTime.UtcNow
                });

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "ERC20: SpectroCoin withdrawal failed for {CorrelationId}: {StatusCode} - {Response}",
                        request.CorrelationId, response.StatusCode, responseContent);

                    return new Erc20WithdrawalResponse
                    {
                        Success = false,
                        Status = CryptoWithdrawalStatus.FAILED,
                        ErrorMessage = $"SpectroCoin API error: {response.StatusCode} - {responseContent}",
                        ErrorCode = $"SPECTROCOIN_{(int)response.StatusCode}",
                        RawResponse = responseContent
                    };
                }

                // Parse SpectroCoin response
                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                // Extract withdrawal ID from SpectroCoin response
                var spectroWithdrawalId = responseJson.TryGetProperty("id", out var idProp)
                    ? idProp.GetString()
                    : responseJson.TryGetProperty("withdrawalId", out var wdIdProp)
                        ? wdIdProp.GetString()
                        : withdrawalId;

                // Extract transaction hash
                var txId = responseJson.TryGetProperty("txId", out var txIdProp) && txIdProp.ValueKind != JsonValueKind.Null
                    ? txIdProp.GetString()
                    : responseJson.TryGetProperty("txHash", out var txHashProp) && txHashProp.ValueKind != JsonValueKind.Null
                        ? txHashProp.GetString()
                        : responseJson.TryGetProperty("blockchainTxId", out var bcTxProp) && bcTxProp.ValueKind != JsonValueKind.Null
                            ? bcTxProp.GetString()
                            : null;

                // Extract status
                var status = responseJson.TryGetProperty("status", out var statusProp)
                    ? statusProp.GetString()
                    : responseJson.TryGetProperty("state", out var stateProp)
                        ? stateProp.GetString()
                        : "NEW";

                var withdrawalStatus = status?.ToUpperInvariant() switch
                {
                    "NEW" or "PENDING" or "PROCESSING" => CryptoWithdrawalStatus.WITHDRAWAL_SUBMITTED,
                    "PAID" or "COMPLETED" => CryptoWithdrawalStatus.COMPLETE,
                    "FAILED" or "REJECTED" or "EXPIRED" => CryptoWithdrawalStatus.FAILED,
                    _ => CryptoWithdrawalStatus.WITHDRAWAL_SUBMITTED
                };

                if (!string.IsNullOrEmpty(txId))
                {
                    withdrawalStatus = CryptoWithdrawalStatus.TXID_ASSIGNED;
                }

                // Extract fee
                var fee = responseJson.TryGetProperty("networkFee", out var feeProp)
                    ? feeProp.GetDecimal()
                    : responseJson.TryGetProperty("fee", out var fProp)
                        ? fProp.GetDecimal()
                        : 5.0m;

                await _auditTrail.LogAsync("ERC20.SpectroCoinWithdrawalSubmitted", new
                {
                    request.CorrelationId,
                    withdrawalId = spectroWithdrawalId,
                    txId,
                    destinationAddress = normalizedAddress,
                    amount = request.Amount,
                    asset = request.Asset,
                    network = request.Network,
                    method = "SPECTROCOIN_API_FALLBACK",
                    fee,
                    status = withdrawalStatus.ToString(),
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "ERC20: SpectroCoin withdrawal submitted for {CorrelationId}, WithdrawalId: {WithdrawalId}, TxId: {TxId}, Status: {Status}",
                    request.CorrelationId, spectroWithdrawalId, txId ?? "pending", withdrawalStatus);

                // If txId is not yet available, poll for it
                if (string.IsNullOrEmpty(txId) && withdrawalStatus != CryptoWithdrawalStatus.FAILED)
                {
                    _logger.LogInformation(
                        "ERC20: Polling SpectroCoin for transaction hash for withdrawal {WithdrawalId}",
                        spectroWithdrawalId);

                    // Poll for up to 60 seconds for the txId
                    for (int i = 0; i < 12; i++)
                    {
                        await Task.Delay(5000, ct);

                        var statusRequest = new HttpRequestMessage(HttpMethod.Get,
                            $"{spectroApiBaseUrl}/crypto/withdrawals/{spectroWithdrawalId}");
                        statusRequest.Headers.Add("Authorization", $"Bearer {accessToken}");

                        var statusResponse = await _httpClient.SendAsync(statusRequest, ct);
                        if (statusResponse.IsSuccessStatusCode)
                        {
                            var statusContent = await statusResponse.Content.ReadAsStringAsync(ct);
                            var statusJson = JsonSerializer.Deserialize<JsonElement>(statusContent);

                            txId = statusJson.TryGetProperty("txId", out var txProp) && txProp.ValueKind != JsonValueKind.Null
                                ? txProp.GetString()
                                : statusJson.TryGetProperty("txHash", out var thProp) && thProp.ValueKind != JsonValueKind.Null
                                    ? thProp.GetString()
                                    : null;

                            var currentStatus = statusJson.TryGetProperty("status", out var sProp)
                                ? sProp.GetString()
                                : null;

                            if (!string.IsNullOrEmpty(txId))
                            {
                                _logger.LogInformation(
                                    "ERC20: SpectroCoin assigned TxId {TxId} for withdrawal {WithdrawalId}",
                                    txId, spectroWithdrawalId);
                                withdrawalStatus = CryptoWithdrawalStatus.TXID_ASSIGNED;
                                break;
                            }

                            if (currentStatus?.ToUpperInvariant() == "FAILED" ||
                                currentStatus?.ToUpperInvariant() == "REJECTED")
                            {
                                withdrawalStatus = CryptoWithdrawalStatus.FAILED;
                                break;
                            }
                        }
                    }
                }

                return new Erc20WithdrawalResponse
                {
                    Success = withdrawalStatus != CryptoWithdrawalStatus.FAILED,
                    WithdrawalId = spectroWithdrawalId,
                    TxId = txId,
                    Status = withdrawalStatus,
                    EstimatedGasUsd = fee,
                    ActualGasUsd = fee,
                    GasPriceGwei = 30m,
                    GasLimit = 65000,
                    Confirmations = withdrawalStatus == CryptoWithdrawalStatus.COMPLETE ? request.RequiredConfirmations : 0,
                    TxIdAssignedAt = !string.IsNullOrEmpty(txId) ? DateTime.UtcNow : null,
                    ConfirmedAt = withdrawalStatus == CryptoWithdrawalStatus.COMPLETE ? DateTime.UtcNow : null,
                    RawResponse = responseContent
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ERC20: SpectroCoin withdrawal error for {CorrelationId}",
                    request.CorrelationId);

                return new Erc20WithdrawalResponse
                {
                    Success = false,
                    Status = CryptoWithdrawalStatus.FAILED,
                    ErrorMessage = $"SpectroCoin error: {ex.Message}",
                    ErrorCode = "SPECTROCOIN_WITHDRAWAL_EXCEPTION"
                };
            }
        }

        /// <summary>
        /// Get OAuth2 access token from SpectroCoin using client credentials flow.
        /// </summary>
        private async Task<string?> GetSpectroCoinAccessTokenAsync(
            string clientId,
            string clientSecret,
            CancellationToken ct)
        {
            try
            {
                var tokenUrl = _configuration["SpectroCoin:TokenUrl"] ?? "https://spectrocoin.com/api/r/oauth/token";

                var tokenRequest = new HttpRequestMessage(HttpMethod.Post, tokenUrl);
                var formContent = new FormUrlEncodedContent(new[]
                {
                    new KeyValuePair<string, string>("grant_type", "client_credentials"),
                    new KeyValuePair<string, string>("client_id", clientId),
                    new KeyValuePair<string, string>("client_secret", clientSecret),
                    new KeyValuePair<string, string>("scope", "crypto_withdraw")
                });
                tokenRequest.Content = formContent;

                var response = await _httpClient.SendAsync(tokenRequest, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("ERC20: SpectroCoin OAuth token request failed: {Response}", responseContent);
                    return null;
                }

                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);
                return responseJson.TryGetProperty("access_token", out var tokenProp)
                    ? tokenProp.GetString()
                    : null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ERC20: Error getting SpectroCoin access token");
                return null;
            }
        }
    }
}
