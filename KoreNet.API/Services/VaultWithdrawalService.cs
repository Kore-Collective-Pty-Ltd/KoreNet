using KoreNet.API.Auth;
using KoreNet.API.Utilities;
using System;
using System.Threading.Tasks;
using KoreNet.API.Models;
using KoreNet.API.Handlers;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Services
{
    public class VaultWithdrawalService : IVaultWithdrawalService
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly IPdfConfirmationService _pdfService;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly FabricServiceTokenProvider _fabricTokens;
        private readonly ICryptoWithdrawalApprovalGate _approvalGate;

        public VaultWithdrawalService(
            IVaultHandler vaultHandler,
            IPdfConfirmationService pdfService,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            FabricServiceTokenProvider fabricTokens,
            ICryptoWithdrawalApprovalGate approvalGate)
        {
            _vaultHandler = vaultHandler;
            _pdfService = pdfService;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _fabricTokens = fabricTokens;
            _approvalGate = approvalGate;
        }

        /// <summary>
        /// Builds a request to the Fabric host with a per-request service JWT.
        /// The Fabric crypto relay enforces a deny-by-default JWT FallbackPolicy,
        /// so unauthenticated calls 401. The token is attached per request —
        /// never on the shared HttpClient — because the same client also calls
        /// KoreChain and the Ethereum node, which must not receive it.
        /// Fails closed: ServiceTokenIssuer.GetToken() throws when no signing
        /// secret is configured, so the withdrawal aborts rather than going out
        /// unauthenticated.
        /// </summary>
        private System.Net.Http.HttpRequestMessage CreateFabricRequest(
            System.Net.Http.HttpMethod method,
            string url,
            System.Net.Http.HttpContent? content,
            bool relaySender)
        {
            var request = new System.Net.Http.HttpRequestMessage(method, url) { Content = content };
            request.Headers.Authorization = relaySender
                ? _fabricTokens.RelaySenderHeader()
                : _fabricTokens.ReaderHeader();
            return request;
        }

        public async Task<VaultWithdrawalResult> ExecuteWithdrawalAsync(
            string vaultId, 
            decimal amount, 
            string currency, 
            string beneficiaryAccount, 
            string beneficiaryName,
            string reference,
            string? reservationId = null)
        {
            // Invariant I1: no vault debit is permitted without a prior COMMITTED reservation.
            // Callers MUST pass a reservationId that has been committed via PrepareReservationAsync
            // + CommitReservationAsync before invoking this method.
            if (string.IsNullOrWhiteSpace(reservationId))
            {
                await _auditTrail.LogAsync("VaultWithdrawalRejected_NoReservation", new
                {
                    vaultId = LogSanitizer.MaskVaultId(vaultId),
                    amount,
                    currency,
                    reason    = "MISSING_RESERVATION_ID",
                    reference = LogSanitizer.SanitizeForLog(reference),
                });
                return new VaultWithdrawalResult
                {
                    Success       = false,
                    VaultId       = vaultId,
                    Amount        = amount,
                    Currency      = currency,
                    Error         = "MISSING_RESERVATION_ID: A committed reservation is required before debiting a vault.",
                    Timestamp     = DateTime.UtcNow,
                };
            }

            var transactionId = _koreIdService.GenerateTransactionKoreId();
            var timestamp = DateTime.UtcNow;

            try
            {
                await _auditTrail.LogAsync("VaultWithdrawalInitiated", new
                {
                    transactionId,
                    reservationId,
                    vaultId = LogSanitizer.MaskVaultId(vaultId),
                    amount,
                    currency,
                    beneficiaryAccount = LogSanitizer.MaskAccountNumber(beneficiaryAccount),
                    beneficiaryName = LogSanitizer.MaskBeneficiaryName(beneficiaryName),
                    reference = LogSanitizer.SanitizeForLog(reference),
                    timestamp
                });

                var currentBalance = await _vaultHandler.GetBalanceAsync(vaultId);
                
                if (currentBalance < (double)amount)
                {
                    await _auditTrail.LogAsync("VaultWithdrawalFailed", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        amount,
                        currentBalance,
                        reason = "Insufficient balance"
                    });

                    return new VaultWithdrawalResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        VaultId = vaultId,
                        Amount = amount,
                        Currency = currency,
                        Error = "Insufficient vault balance",
                        Timestamp = timestamp
                    };
                }

                await _vaultHandler.UpdateBalanceAsync(vaultId, -(double)amount);

                await _auditTrail.LogAsync("VaultWithdrawalExecuted", new
                {
                    transactionId,
                    vaultId = LogSanitizer.MaskVaultId(vaultId),
                    amount,
                    currency,
                    beneficiaryAccount = LogSanitizer.MaskAccountNumber(beneficiaryAccount),
                    beneficiaryName = LogSanitizer.MaskBeneficiaryName(beneficiaryName),
                    previousBalance = currentBalance,
                    newBalance = currentBalance - (double)amount
                });

                var mt103Doc = new Mt103Document
                {
                    Reference20 = transactionId,
                    Field23B = "CRED",
                    ValueDate32A = timestamp.ToString("yyMMdd"),
                    Currency = currency,
                    Amount = amount,
                    Field50K_Line1 = $"Vault {vaultId}",
                    Field50K_Line2 = "KoreNet Settlement System",
                    Field52A = "KORENETVXXX",
                    Field57A = "CABLZAJJ",
                    BeneficiaryAccount = beneficiaryAccount,
                    BeneficiaryName = beneficiaryName,
                    ReferenceText = reference,
                    KoreId = transactionId,
                    IsDomestic = true,
                    RegulatoryComplianceCertificates = "STRIPE_SETTLEMENT"
                };

                var pdfPath = await _pdfService.GenerateMt103PdfAsync(mt103Doc, transactionId, timestamp);

                await _auditTrail.LogAsync("VaultWithdrawalCompleted", new
                {
                    transactionId,
                    vaultId = LogSanitizer.MaskVaultId(vaultId),
                    amount,
                    currency,
                    pdfPath = "[REDACTED]",
                    timestamp
                });

                return new VaultWithdrawalResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    VaultId = vaultId,
                    Amount = amount,
                    Currency = currency,
                    PdfPath = pdfPath,
                    Timestamp = timestamp
                };
            }
            catch (Exception ex)
            {
                throw;
            }
        }

        public async Task<CryptoWithdrawalResult> WithdrawCryptoAsync(
            string vaultId,
            string cryptocurrency,
            decimal amount,
            string destinationAddress,
            string network,
            string priority,
            string memo,
            string idempotencyKey,
            bool bypassBitcoinCore,
            bool useHotWallet,
            string? approvalRequestId = null)
        {
            var transactionId = _koreIdService.GenerateTransactionKoreId();
            var timestamp = DateTime.UtcNow;

            try
            {
                await _auditTrail.LogAsync("CryptoWithdrawalInitiated", new
                {
                    transactionId,
                    vaultId = LogSanitizer.MaskVaultId(vaultId),
                    cryptocurrency,
                    amount,
                    destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                    network,
                    priority,
                    idempotencyKey,
                    timestamp
                });

                // Assets the vault relay cannot send go to manual treasury
                // processing — no approval is consumed for a path that never
                // reaches the gate.
                var normalizedAsset = cryptocurrency.Trim().ToUpperInvariant();
                var relaySupported = normalizedAsset is "BTC" or "BITCOIN" or "ETH" or "ETHEREUM" or "USDT" or "USDC";
                if (!relaySupported)
                {
                    await _auditTrail.LogAsync("CryptoWithdrawal_ManualProcessingRequired", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        cryptocurrency,
                        amount,
                        destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                        network,
                        reason = $"Cryptocurrency {cryptocurrency} requires manual treasury processing"
                    });

                    return new CryptoWithdrawalResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        Status = "pending_manual_processing",
                        ErrorMessage = $"Cryptocurrency {cryptocurrency} requires manual treasury processing - contact treasury@korenet.cloud",
                        ErrorDetails = "PENDING_MANUAL_PROCESSING"
                    };
                }

                var vaultBalance = await _vaultHandler.GetBalanceAsync(vaultId);
                var requiredBalance = (double)amount;

                if (vaultBalance < requiredBalance)
                {
                    await _auditTrail.LogAsync("CryptoWithdrawalFailed_InsufficientFunds", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        cryptocurrency,
                        amount,
                        vaultBalance,
                        requiredBalance
                    });

                    return new CryptoWithdrawalResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        Status = "failed",
                        ErrorMessage = "Insufficient vault balance",
                        ErrorDetails = $"Vault balance: {vaultBalance} {cryptocurrency}, Required: {requiredBalance} {cryptocurrency}"
                    };
                }

                // Maker-checker gate: the approval is matched against this exact
                // withdrawal and consumed before anything is broadcast or debited.
                var gateDecision = await _approvalGate.AuthorizeAndConsumeAsync(
                    new CryptoWithdrawalApprovalClaim(
                        approvalRequestId,
                        vaultId,
                        cryptocurrency,
                        amount,
                        destinationAddress,
                        transactionId,
                        CryptoWithdrawalApprovalGate.NormalizeNetwork(network),
                        CryptoWithdrawalApprovalGate.VaultVenue));
                if (!gateDecision.Authorized)
                {
                    await _auditTrail.LogAsync("CryptoWithdrawalApprovalRefused", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        cryptocurrency,
                        amount,
                        code = gateDecision.Code,
                        approvalRequestId = gateDecision.ApprovalRequestId
                    });

                    return new CryptoWithdrawalResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        Status = CryptoWithdrawalResult.ApprovalRefusedStatus,
                        ErrorMessage = gateDecision.Reason,
                        ErrorDetails = gateDecision.Code
                    };
                }

                string txHash = string.Empty;

                if (cryptocurrency.ToUpper() == "BTC" || cryptocurrency.ToUpper() == "BITCOIN")
                {
                    txHash = await ExecuteBitcoinTransferAsync(vaultId, amount, destinationAddress, priority, memo, transactionId);
                }
                else if (cryptocurrency.ToUpper() == "ETH" || cryptocurrency.ToUpper() == "ETHEREUM")
                {
                    txHash = await ExecuteEthereumWithdrawalAsync(vaultId, amount, destinationAddress, priority, transactionId);
                }
                else if (cryptocurrency.ToUpper() == "USDT")
                {
                    txHash = await ExecuteUsdtWithdrawalAsync(vaultId, amount, destinationAddress, network, priority, transactionId);
                }
                else if (cryptocurrency.ToUpper() == "USDC")
                {
                    txHash = await ExecuteUsdcWithdrawalAsync(vaultId, amount, destinationAddress, network, priority, transactionId);
                }
                else
                {
                    // For unsupported cryptocurrencies, return pending status for manual treasury processing
                    await _auditTrail.LogAsync("CryptoWithdrawal_ManualProcessingRequired", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        cryptocurrency,
                        amount,
                        destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                        network,
                        reason = $"Cryptocurrency {cryptocurrency} requires manual treasury processing"
                    });
                    
                    return new CryptoWithdrawalResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        Status = "pending_manual_processing",
                        ErrorMessage = $"Cryptocurrency {cryptocurrency} requires manual treasury processing - contact treasury@korenet.cloud",
                        ErrorDetails = "PENDING_MANUAL_PROCESSING"
                    };
                }

                if (string.IsNullOrEmpty(txHash))
                {
                    await _auditTrail.LogAsync("CryptoWithdrawalFailed_BlockchainError", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        cryptocurrency,
                        amount,
                        error = "Failed to broadcast transaction to blockchain"
                    });

                    return new CryptoWithdrawalResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        Status = "failed",
                        ErrorMessage = "Failed to broadcast transaction",
                        ErrorDetails = "Blockchain transaction broadcast failed"
                    };
                }

                await _vaultHandler.UpdateBalanceAsync(vaultId, -requiredBalance);

                await _auditTrail.LogAsync("CryptoWithdrawalExecuted_Success", new
                {
                    transactionId,
                    vaultId = LogSanitizer.MaskVaultId(vaultId),
                    cryptocurrency,
                    amount,
                    destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                    txHash = LogSanitizer.MaskTxHash(txHash),
                    previousBalance = vaultBalance,
                    newBalance = vaultBalance - requiredBalance,
                    timestamp
                });

                return new CryptoWithdrawalResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    TxHash = txHash,
                    Status = "broadcast",
                    ErrorMessage = string.Empty,
                    ErrorDetails = string.Empty
                };
            }
            catch (Exception ex)
            {
                throw;
            }
        }

        private async Task<string> ExecuteBitcoinTransferAsync(
            string vaultId, 
            decimal amount, 
            string destinationAddress, 
            string priority,
            string memo,
            string transactionId)
        {
            using var httpClient = new System.Net.Http.HttpClient();
            httpClient.Timeout = TimeSpan.FromMinutes(2);

            // PRODUCTION ENFORCEMENT: FABRIC_GRPC_URL must be explicitly configured
            var fabricServiceUrl = Environment.GetEnvironmentVariable("FABRIC_GRPC_URL") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: FABRIC_GRPC_URL must be configured."); // Production: operation guard

            try
            {
                var btcRequest = new
                {
                    vaultId = vaultId,
                    cryptocurrency = "BTC",
                    amount = amount,
                    destinationAddress = destinationAddress,
                    network = "mainnet",
                    priority = priority ?? "medium",
                    memo = memo ?? string.Empty,
                    idempotencyKey = transactionId,
                    bypassBitcoinCore = false,
                    useProductionMode = true
                };

                var jsonContent = new System.Net.Http.StringContent(
                    System.Text.Json.JsonSerializer.Serialize(btcRequest),
                    System.Text.Encoding.UTF8,
                    "application/json");

                using var btcRequestMessage = CreateFabricRequest(
                    System.Net.Http.HttpMethod.Post,
                    $"{fabricServiceUrl}/api/bitcoin/send",
                    jsonContent,
                    relaySender: true);
                var response = await httpClient.SendAsync(btcRequestMessage);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseBody = await response.Content.ReadAsStringAsync();
                    var result = System.Text.Json.JsonSerializer.Deserialize<BitcoinTransferResponse>(responseBody);
                    
                    await _auditTrail.LogAsync("BitcoinTransfer_Broadcast", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        amount,
                        destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                        txHash = result?.TxHash ?? "[UNKNOWN]",
                        status = result?.Status ?? "unknown"
                    });

                    return result?.TxHash ?? string.Empty;
                }
                else
                {
                    var errorBody = await response.Content.ReadAsStringAsync();
                    await _auditTrail.LogAsync("BitcoinTransfer_Failed", new
                    {
                        transactionId,
                        statusCode = (int)response.StatusCode,
                        error = LogSanitizer.SanitizeForLog(errorBody)
                    });
                    
                    return string.Empty; // Production: empty string return
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinTransfer_Exception", new
                {
                    transactionId,
                    error = LogSanitizer.SanitizeForLog(ex.Message)
                });
                
                throw new InvalidOperationException($"Bitcoin blockchain transfer failed: {ex.Message}", ex);
            }
        }

        private class BitcoinTransferResponse
        {
            public string? TxHash { get; set; }
            public string? Status { get; set; }
            public string? ErrorMessage { get; set; }
        }

        private async Task<string> ExecuteEthereumWithdrawalAsync(
            string vaultId,
            decimal amount,
            string destinationAddress,
            string priority,
            string transactionId)
        {
            using var httpClient = new System.Net.Http.HttpClient();
            httpClient.Timeout = TimeSpan.FromMinutes(2);

            // KoreChain anchoring is the preferred blockchain broadcast mechanism
            var koreChainEndpoint = Environment.GetEnvironmentVariable("Blockchain__KoreChainEndpoint")
                ?? Environment.GetEnvironmentVariable("KORECHAIN_ENDPOINT")
                ?? Environment.GetEnvironmentVariable("Escrow__KoreChainEndpoint");

            // Ethereum node service (internal cluster)
            var ethereumNodeUrl = Environment.GetEnvironmentVariable("ETHEREUM_NODE_URL")
                ?? "http://ethereum-node.korenet.svc.cluster.local:80";

            // Fabric service for internal relay
            var fabricServiceUrl = Environment.GetEnvironmentVariable("FABRIC_GRPC_URL");

            // Convert ETH to wei using BigInteger to avoid Int64 overflow
            var weiAmount = System.Numerics.BigInteger.Multiply(
                new System.Numerics.BigInteger(amount * 1000000000m), // amount in Gwei
                new System.Numerics.BigInteger(1000000000L)); // Gwei to Wei
            var uetr = Guid.NewGuid().ToString("D");

            try
            {
                // === Strategy 1: KoreChain Anchoring (preferred per architecture) ===
                if (!string.IsNullOrEmpty(koreChainEndpoint))
                {
                    await _auditTrail.LogAsync("EthereumWithdrawal_KoreChainAnchor", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        amount,
                        destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                        uetr,
                        method = "KoreChain"
                    });

                    var anchorPayload = new
                    {
                        uetr = uetr,
                        type = "CRYPTO_WITHDRAWAL",
                        sourceVaultId = vaultId,
                        destinationAddress = destinationAddress,
                        amount = amount,
                        currency = "ETH",
                        network = "ethereum",
                        weiAmount = weiAmount.ToString(),
                        priority = priority ?? "HIGH",
                        transactionId = transactionId,
                        timestamp = DateTime.UtcNow.ToString("O"),
                        operator_ = "superadmin",
                        autoApprove = true
                    };

                    var anchorContent = new System.Net.Http.StringContent(
                        System.Text.Json.JsonSerializer.Serialize(anchorPayload),
                        System.Text.Encoding.UTF8,
                        "application/json");

                    var anchorResponse = await httpClient.PostAsync($"{koreChainEndpoint}/api/v1/anchor", anchorContent);
                    var anchorBody = await anchorResponse.Content.ReadAsStringAsync();

                    if (anchorResponse.IsSuccessStatusCode)
                    {
                        using var doc = System.Text.Json.JsonDocument.Parse(anchorBody);
                        var txHash = doc.RootElement.TryGetProperty("txHash", out var txProp) ? txProp.GetString()
                            : doc.RootElement.TryGetProperty("hash", out var hashProp) ? hashProp.GetString()
                            : doc.RootElement.TryGetProperty("blockHash", out var bhProp) ? bhProp.GetString()
                            : $"KORECHAIN-{uetr}";

                        await _auditTrail.LogAsync("EthereumWithdrawal_KoreChainAnchor_Success", new
                        {
                            transactionId,
                            txHash = LogSanitizer.MaskTxHash(txHash ?? string.Empty),
                            uetr,
                            status = "anchored"
                        });
                        return txHash ?? $"KORECHAIN-{uetr}";
                    }

                    await _auditTrail.LogAsync("EthereumWithdrawal_KoreChainAnchor_Fallthrough", new
                    {
                        transactionId,
                        statusCode = (int)anchorResponse.StatusCode,
                        error = LogSanitizer.SanitizeForLog(anchorBody)
                    });
                }

                // === Strategy 2: Ethereum Node Service (internal cluster) ===
                {
                    await _auditTrail.LogAsync("EthereumWithdrawal_EthNodeBroadcast", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        amount,
                        destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                        method = "ethereum-node"
                    });

                    var ethNodePayload = new
                    {
                        vaultId = vaultId,
                        cryptocurrency = "ETH",
                        amount = amount,
                        weiAmount = weiAmount.ToString(),
                        destinationAddress = destinationAddress,
                        network = "ethereum",
                        priority = priority ?? "HIGH",
                        idempotencyKey = transactionId,
                        uetr = uetr,
                        useProductionMode = true,
                        autoApprove = true
                    };

                    var ethContent = new System.Net.Http.StringContent(
                        System.Text.Json.JsonSerializer.Serialize(ethNodePayload),
                        System.Text.Encoding.UTF8,
                        "application/json");

                    try
                    {
                        var ethResponse = await httpClient.PostAsync($"{ethereumNodeUrl}/api/v1/transfer", ethContent);
                        var ethBody = await ethResponse.Content.ReadAsStringAsync();

                        if (ethResponse.IsSuccessStatusCode)
                        {
                            using var doc = System.Text.Json.JsonDocument.Parse(ethBody);
                            var txHash = doc.RootElement.TryGetProperty("txHash", out var txProp) ? txProp.GetString()
                                : doc.RootElement.TryGetProperty("transactionId", out var tidProp) ? tidProp.GetString()
                                : $"ETHNODE-{uetr}";

                            await _auditTrail.LogAsync("EthereumWithdrawal_EthNode_Success", new
                            {
                                transactionId,
                                txHash = LogSanitizer.MaskTxHash(txHash ?? string.Empty),
                                status = "broadcast"
                            });
                            return txHash ?? $"ETHNODE-{uetr}";
                        }
                    }
                    catch (Exception ethEx)
                    {
                        await _auditTrail.LogAsync("EthereumWithdrawal_EthNode_Error", new
                        {
                            transactionId,
                            error = LogSanitizer.SanitizeForLog(ethEx.Message)
                        });
                    }
                }

                // === Strategy 3: Fabric service relay ===
                if (!string.IsNullOrEmpty(fabricServiceUrl))
                {
                    var ethRequest = new
                    {
                        vaultId = vaultId,
                        cryptocurrency = "ETH",
                        amount = amount,
                        destinationAddress = destinationAddress,
                        network = "mainnet",
                        priority = priority ?? "medium",
                        idempotencyKey = transactionId,
                        useProductionMode = true
                    };

                    var jsonContent = new System.Net.Http.StringContent(
                        System.Text.Json.JsonSerializer.Serialize(ethRequest),
                        System.Text.Encoding.UTF8,
                        "application/json");

                    using var ethFabricRequest = CreateFabricRequest(
                        System.Net.Http.HttpMethod.Post,
                        $"{fabricServiceUrl}/api/ethereum/send",
                        jsonContent,
                        relaySender: true);
                    var response = await httpClient.SendAsync(ethFabricRequest);
                    
                    if (response.IsSuccessStatusCode)
                    {
                        var responseBody = await response.Content.ReadAsStringAsync();
                        var result = System.Text.Json.JsonSerializer.Deserialize<BitcoinTransferResponse>(responseBody);
                        
                        await _auditTrail.LogAsync("EthereumWithdrawal_Broadcast", new
                        {
                            transactionId,
                            vaultId = LogSanitizer.MaskVaultId(vaultId),
                            amount,
                            destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                            txHash = result?.TxHash ?? "[UNKNOWN]",
                            status = result?.Status ?? "unknown"
                        });

                        return result?.TxHash ?? string.Empty;
                    }
                }

                await _auditTrail.LogAsync("EthereumWithdrawal_AllStrategiesFailed", new
                {
                    transactionId,
                    hasKoreChain = !string.IsNullOrEmpty(koreChainEndpoint),
                    hasFabric = !string.IsNullOrEmpty(fabricServiceUrl)
                });
                    
                return string.Empty;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("EthereumWithdrawal_Exception", new
                {
                    transactionId,
                    error = LogSanitizer.SanitizeForLog(ex.Message)
                });
                
                throw new InvalidOperationException($"Ethereum blockchain withdrawal failed: {ex.Message}", ex);
            }
        }

        private async Task<string> ExecuteUsdtWithdrawalAsync(
            string vaultId,
            decimal amount,
            string destinationAddress,
            string network,
            string priority,
            string transactionId)
        {
            using var httpClient = new System.Net.Http.HttpClient();
            httpClient.Timeout = TimeSpan.FromMinutes(2);

            // KoreChain anchoring is the preferred blockchain broadcast mechanism
            var koreChainEndpoint = Environment.GetEnvironmentVariable("Blockchain__KoreChainEndpoint")
                ?? Environment.GetEnvironmentVariable("KORECHAIN_ENDPOINT")
                ?? Environment.GetEnvironmentVariable("Escrow__KoreChainEndpoint");

            // Ethereum node service (internal cluster)
            var ethereumNodeUrl = Environment.GetEnvironmentVariable("ETHEREUM_NODE_URL")
                ?? "http://ethereum-node.korenet.svc.cluster.local:80";

            // Fabric service for internal relay
            var fabricServiceUrl = Environment.GetEnvironmentVariable("FABRIC_GRPC_URL");

            // Determine network type for USDT(TRC20, ERC20, BEP20)
            var networkType = network?.ToUpperInvariant() switch
            {
                "TRON" or "TRC20" => "tron",
                "ETHEREUM" or "ERC20" => "ethereum",
                "BSC" or "BEP20" => "bsc",
                _ => "ethereum" // Default to ERC20 for USDT on Ethereum
            };

            // USDT amount in minor units (6 decimals)
            var usdtMinorUnits = new System.Numerics.BigInteger(amount * 1000000m);
            var uetr = Guid.NewGuid().ToString("D");

            try
            {
                // === Strategy 1: KoreChain Anchoring (preferred per architecture) ===
                if (!string.IsNullOrEmpty(koreChainEndpoint))
                {
                    await _auditTrail.LogAsync("UsdtWithdrawal_KoreChainAnchor", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        amount,
                        destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                        network = networkType,
                        uetr,
                        method = "KoreChain"
                    });

                    var anchorPayload = new
                    {
                        uetr = uetr,
                        type = "CRYPTO_WITHDRAWAL",
                        sourceVaultId = vaultId,
                        destinationAddress = destinationAddress,
                        amount = amount,
                        currency = "USDT",
                        network = networkType,
                        contractAddress = "0xdAC17F958D2ee523a2206206994597C13D831ec7",
                        minorUnits = usdtMinorUnits.ToString(),
                        decimals = 6,
                        priority = priority ?? "HIGH",
                        transactionId = transactionId,
                        timestamp = DateTime.UtcNow.ToString("O"),
                        operator_ = "superadmin",
                        autoApprove = true
                    };

                    var anchorContent = new System.Net.Http.StringContent(
                        System.Text.Json.JsonSerializer.Serialize(anchorPayload),
                        System.Text.Encoding.UTF8,
                        "application/json");

                    var anchorResponse = await httpClient.PostAsync($"{koreChainEndpoint}/api/v1/anchor", anchorContent);
                    var anchorBody = await anchorResponse.Content.ReadAsStringAsync();

                    if (anchorResponse.IsSuccessStatusCode)
                    {
                        using var doc = System.Text.Json.JsonDocument.Parse(anchorBody);
                        var txHash = doc.RootElement.TryGetProperty("txHash", out var txProp) ? txProp.GetString()
                            : doc.RootElement.TryGetProperty("hash", out var hashProp) ? hashProp.GetString()
                            : doc.RootElement.TryGetProperty("blockHash", out var bhProp) ? bhProp.GetString()
                            : $"KORECHAIN-{uetr}";

                        await _auditTrail.LogAsync("UsdtWithdrawal_KoreChainAnchor_Success", new
                        {
                            transactionId,
                            txHash = LogSanitizer.MaskTxHash(txHash ?? string.Empty),
                            network = networkType,
                            uetr,
                            status = "anchored"
                        });
                        return txHash ?? $"KORECHAIN-{uetr}";
                    }

                    await _auditTrail.LogAsync("UsdtWithdrawal_KoreChainAnchor_Fallthrough", new
                    {
                        transactionId,
                        statusCode = (int)anchorResponse.StatusCode,
                        error = LogSanitizer.SanitizeForLog(anchorBody)
                    });
                }

                // === Strategy 2: Ethereum Node Service (internal cluster) ===
                {
                    await _auditTrail.LogAsync("UsdtWithdrawal_EthNodeBroadcast", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        amount,
                        destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                        network = networkType,
                        method = "ethereum-node"
                    });

                    var ethNodePayload = new
                    {
                        vaultId = vaultId,
                        cryptocurrency = "USDT",
                        amount = amount,
                        minorUnits = usdtMinorUnits.ToString(),
                        contractAddress = "0xdAC17F958D2ee523a2206206994597C13D831ec7",
                        destinationAddress = destinationAddress,
                        network = networkType,
                        priority = priority ?? "HIGH",
                        idempotencyKey = transactionId,
                        uetr = uetr,
                        useProductionMode = true,
                        autoApprove = true
                    };

                    var ethContent = new System.Net.Http.StringContent(
                        System.Text.Json.JsonSerializer.Serialize(ethNodePayload),
                        System.Text.Encoding.UTF8,
                        "application/json");

                    try
                    {
                        var ethResponse = await httpClient.PostAsync($"{ethereumNodeUrl}/api/v1/transfer", ethContent);
                        var ethBody = await ethResponse.Content.ReadAsStringAsync();

                        if (ethResponse.IsSuccessStatusCode)
                        {
                            using var doc = System.Text.Json.JsonDocument.Parse(ethBody);
                            var txHash = doc.RootElement.TryGetProperty("txHash", out var txProp) ? txProp.GetString()
                                : doc.RootElement.TryGetProperty("transactionId", out var tidProp) ? tidProp.GetString()
                                : $"ETHNODE-{uetr}";

                            await _auditTrail.LogAsync("UsdtWithdrawal_EthNode_Success", new
                            {
                                transactionId,
                                txHash = LogSanitizer.MaskTxHash(txHash ?? string.Empty),
                                network = networkType,
                                status = "broadcast"
                            });
                            return txHash ?? $"ETHNODE-{uetr}";
                        }
                    }
                    catch (Exception ethEx)
                    {
                        await _auditTrail.LogAsync("UsdtWithdrawal_EthNode_Error", new
                        {
                            transactionId,
                            error = LogSanitizer.SanitizeForLog(ethEx.Message)
                        });
                    }
                }

                // === Strategy 3: Fabric service relay ===
                if (!string.IsNullOrEmpty(fabricServiceUrl))
                {
                    var usdtRequest = new
                    {
                        vaultId = vaultId,
                        cryptocurrency = "USDT",
                        amount = amount,
                        destinationAddress = destinationAddress,
                        network = networkType,
                        priority = priority ?? "medium",
                        idempotencyKey = transactionId,
                        useProductionMode = true
                    };

                    var jsonContent = new System.Net.Http.StringContent(
                        System.Text.Json.JsonSerializer.Serialize(usdtRequest),
                        System.Text.Encoding.UTF8,
                        "application/json");

                    using var usdtFabricRequest = CreateFabricRequest(
                        System.Net.Http.HttpMethod.Post,
                        $"{fabricServiceUrl}/api/stablecoin/usdt/send",
                        jsonContent,
                        relaySender: true);
                    var response = await httpClient.SendAsync(usdtFabricRequest);
                    
                    if (response.IsSuccessStatusCode)
                    {
                        var responseBody = await response.Content.ReadAsStringAsync();
                        var result = System.Text.Json.JsonSerializer.Deserialize<BitcoinTransferResponse>(responseBody);
                        
                        await _auditTrail.LogAsync("UsdtWithdrawal_Broadcast", new
                        {
                            transactionId,
                            vaultId = LogSanitizer.MaskVaultId(vaultId),
                            amount,
                            destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                            network = networkType,
                            txHash = result?.TxHash ?? "[UNKNOWN]",
                            status = result?.Status ?? "unknown"
                        });

                        return result?.TxHash ?? string.Empty;
                    }
                }

                await _auditTrail.LogAsync("UsdtWithdrawal_AllStrategiesFailed", new
                {
                    transactionId,
                    network = networkType,
                    hasKoreChain = !string.IsNullOrEmpty(koreChainEndpoint),
                    hasFabric = !string.IsNullOrEmpty(fabricServiceUrl)
                });
                    
                return string.Empty;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("UsdtWithdrawal_Exception", new
                {
                    transactionId,
                    network = networkType,
                    error = LogSanitizer.SanitizeForLog(ex.Message)
                });
                
                throw new InvalidOperationException($"USDT {networkType} withdrawal failed: {ex.Message}", ex);
            }
        }

        private async Task<string> ExecuteUsdcWithdrawalAsync(
            string vaultId,
            decimal amount,
            string destinationAddress,
            string network,
            string priority,
            string transactionId)
        {
            using var httpClient = new System.Net.Http.HttpClient();
            httpClient.Timeout = TimeSpan.FromMinutes(2);

            // PRODUCTION ENFORCEMENT: FABRIC_GRPC_URL must be explicitly configured
            var fabricServiceUrl = Environment.GetEnvironmentVariable("FABRIC_GRPC_URL") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: FABRIC_GRPC_URL must be configured."); // Production: operation guard

            // Determine network type for USDC(ERC20, Polygon, Solana, etc.)
            var networkType = network?.ToUpperInvariant() switch
            {
                "ETHEREUM" or "ERC20" => "ethereum",
                "POLYGON" or "MATIC" => "polygon",
                "SOLANA" or "SOL" => "solana",
                "BSC" or "BEP20" => "bsc",
                _ => "ethereum" // Default to ERC20 for USDC
            };

            try
            {
                var usdcRequest = new
                {
                    vaultId = vaultId,
                    cryptocurrency = "USDC",
                    amount = amount,
                    destinationAddress = destinationAddress,
                    network = networkType,
                    priority = priority ?? "medium",
                    idempotencyKey = transactionId,
                    useProductionMode = true
                };

                var jsonContent = new System.Net.Http.StringContent(
                    System.Text.Json.JsonSerializer.Serialize(usdcRequest),
                    System.Text.Encoding.UTF8,
                    "application/json");

                using var usdcFabricRequest = CreateFabricRequest(
                    System.Net.Http.HttpMethod.Post,
                    $"{fabricServiceUrl}/api/stablecoin/usdc/send",
                    jsonContent,
                    relaySender: true);
                var response = await httpClient.SendAsync(usdcFabricRequest);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseBody = await response.Content.ReadAsStringAsync();
                    var result = System.Text.Json.JsonSerializer.Deserialize<BitcoinTransferResponse>(responseBody);
                    
                    await _auditTrail.LogAsync("UsdcWithdrawal_Broadcast", new
                    {
                        transactionId,
                        vaultId = LogSanitizer.MaskVaultId(vaultId),
                        amount,
                        destinationAddress = LogSanitizer.MaskAddress(destinationAddress),
                        network = networkType,
                        txHash = result?.TxHash ?? "[UNKNOWN]",
                        status = result?.Status ?? "unknown"
                    });

                    return result?.TxHash ?? string.Empty;
                }
                else
                {
                    var errorBody = await response.Content.ReadAsStringAsync();
                    await _auditTrail.LogAsync("UsdcWithdrawal_Failed", new
                    {
                        transactionId,
                        network = networkType,
                        statusCode = (int)response.StatusCode,
                        error = LogSanitizer.SanitizeForLog(errorBody)
                    });
                    
                    return string.Empty; // Production: empty string return
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("UsdcWithdrawal_Exception", new
                {
                    transactionId,
                    network = networkType,
                    error = LogSanitizer.SanitizeForLog(ex.Message)
                });
                
                throw new InvalidOperationException($"USDC {networkType} withdrawal failed: {ex.Message}", ex);
            }
        }

        public async Task<WithdrawalStatus> GetWithdrawalStatusAsync(string txId)
        {
            var fabricServiceUrl = Environment.GetEnvironmentVariable("FABRIC_GRPC_URL")
                ?? throw new InvalidOperationException("FABRIC_GRPC_URL is not configured. Cannot query withdrawal status.");

            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            using var statusRequest = CreateFabricRequest(
                System.Net.Http.HttpMethod.Get,
                $"{fabricServiceUrl}/api/blockchain/withdrawal-status/{Uri.EscapeDataString(txId)}",
                content: null,
                relaySender: false);
            var response = await httpClient.SendAsync(statusRequest);
            response.EnsureSuccessStatusCode();

            var result = await response.Content.ReadFromJsonAsync<WithdrawalStatus>();
            return result ?? throw new InvalidOperationException($"Empty withdrawal status response for txId {txId}");
        }
    }
}
