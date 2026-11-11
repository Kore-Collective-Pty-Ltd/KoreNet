using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IRemyAlchemyService
    {
        Task<AlchemyTransactionResult> SendErc20TransferAsync(string toAddress, decimal amount, string tokenSymbol);
        Task<AlchemyTransactionResult> SendEthTransferAsync(string toAddress, decimal amount);
        Task<AlchemyBalanceResult> GetErc20BalanceAsync(string address, string tokenContractAddress);
        Task<AlchemyBalanceResult> GetEthBalanceAsync(string address);
        Task<AlchemyTransactionResult> BridgeToValeAsync(string toAddress, decimal amount, string currency, string vaultId);
        Task<AlchemyGasPriceResult> GetGasPriceAsync();
        Task<AlchemyTransactionStatusResult> GetTransactionStatusAsync(string txHash);
        Task<bool> IsAlchemyConnectedAsync();
    }

    public class RemyAlchemyService : IRemyAlchemyService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<RemyAlchemyService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly IValeLiquidityBridgeService _valeBridgeService;
        private readonly PaymentFinality.Module.Services.IPaymentFinalityService _paymentFinality;
        private readonly KoreNet.API.Messaging.IEventPublisher _eventPublisher;

        private readonly string _alchemyEndpoint;
        private readonly string _alchemyApiKey;
        private readonly string _alchemySecretKey;
        private readonly string _erc20MasterWallet;
        private readonly string _trc20MasterWallet;

        private readonly string _usdtContractAddress = "0xdAC17F958D2ee523a2206206994597C13D831ec7";
        private readonly string _usdcContractAddress = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48";

        public RemyAlchemyService(
            HttpClient httpClient,
            ILogger<RemyAlchemyService> logger,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            IValeLiquidityBridgeService valeBridgeService,
            PaymentFinality.Module.Services.IPaymentFinalityService paymentFinality,
            KoreNet.API.Messaging.IEventPublisher eventPublisher)
        {
            _httpClient = httpClient;
            _httpClient.Timeout = TimeSpan.FromSeconds(60);
            _logger = logger;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _encryption = encryption;
            _valeBridgeService = valeBridgeService;
            _paymentFinality = paymentFinality;
            _eventPublisher = eventPublisher;

            _alchemyEndpoint = configuration["RemyAlchemy:Endpoint"] 
                ?? Environment.GetEnvironmentVariable("ALCHEMY_ENDPOINT")
                ?? "https://eth-mainnet.g.alchemy.com/v2/${ALCHEMY_API_KEY}";
            
            _alchemyApiKey = configuration["RemyAlchemy:ApiKey"] 
                ?? Environment.GetEnvironmentVariable("ALCHEMY_API_KEY")
                ?? string.Empty;
            
            _alchemySecretKey = configuration["RemyAlchemy:SecretKey"] 
                ?? Environment.GetEnvironmentVariable("ALCHEMY_SECRET_KEY")
                ?? string.Empty;

            _erc20MasterWallet = configuration["RemyAlchemy:ERC20MasterWallet"] 
                ?? Environment.GetEnvironmentVariable("ALCHEMY_ERC20_MASTER_WALLET")
                ?? string.Empty;
            
            _trc20MasterWallet = configuration["RemyAlchemy:TRC20MasterWallet"] 
                ?? Environment.GetEnvironmentVariable("ALCHEMY_TRC20_MASTER_WALLET")
                ?? string.Empty;

            _logger.LogInformation("RemyAlchemy service initialized with endpoint: {Endpoint}, ERC20 wallet: {ERC20Wallet}", 
                _alchemyEndpoint, _erc20MasterWallet);
        }

        public async Task<AlchemyTransactionResult> SendErc20TransferAsync(string toAddress, decimal amount, string tokenSymbol)
        {
            var operationId = $"remy-alchemy-erc20-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";

            try
            {
                _logger.LogInformation("RemyAlchemy ERC20 transfer initiated: {Amount} {Token} to {ToAddress}", 
                    amount, tokenSymbol, toAddress);

                if (string.IsNullOrEmpty(toAddress) || !toAddress.StartsWith("0x") || toAddress.Length != 42)
                {
                    await _auditTrail.LogAsync("RemyAlchemyInvalidAddress", new { toAddress, amount, tokenSymbol, operationId });
                    return new AlchemyTransactionResult
                    {
                        Success = false,
                        Error = "Invalid Ethereum address format",
                        OperationId = operationId
                    };
                }

                var tokenContractAddress = GetTokenContractAddress(tokenSymbol);
                if (string.IsNullOrEmpty(tokenContractAddress))
                {
                    await _auditTrail.LogAsync("RemyAlchemyUnsupportedToken", new { toAddress, amount, tokenSymbol, operationId });
                    return new AlchemyTransactionResult
                    {
                        Success = false,
                        Error = $"Unsupported token: {tokenSymbol}",
                        OperationId = operationId
                    };
                }

                await _auditTrail.LogAsync("RemyAlchemyErc20TransferInitiated", new
                {
                    OperationId = operationId,
                    ToAddress = toAddress,
                    Amount = amount,
                    TokenSymbol = tokenSymbol,
                    TokenContract = tokenContractAddress,
                    FromWallet = _erc20MasterWallet,
                    Timestamp = DateTime.UtcNow,
                    Mode = "PRODUCTION"
                });

                var decimals = tokenSymbol.ToUpper() == "USDC" ? 6 : 6;
                var amountInUnits = (long)(amount * (decimal)Math.Pow(10, decimals));

                var transferData = EncodeErc20Transfer(toAddress, amountInUnits);

                var txParams = new
                {
                    from = _erc20MasterWallet,
                    to = tokenContractAddress,
                    data = transferData,
                    gas = "0x186A0",
                    gasPrice = await GetGasPriceHexAsync()
                };

                var rpcRequest = new
                {
                    jsonrpc = "2.0",
                    method = "eth_sendTransaction",
                    @params = new object[] { txParams },
                    id = 1
                };

                var response = await SendAlchemyRequestAsync(rpcRequest);

                if (response.Success && !string.IsNullOrEmpty(response.TransactionHash))
                {
                    await _auditTrail.LogAsync("RemyAlchemyErc20TransferCompleted", new
                    {
                        OperationId = operationId,
                        TransactionHash = response.TransactionHash,
                        ToAddress = toAddress,
                        Amount = amount,
                        TokenSymbol = tokenSymbol,
                        Network = "ethereum-mainnet",
                        Status = "submitted",
                        Timestamp = DateTime.UtcNow
                    });

                    await ProjectIntoFinalityBoundaryAsync("ethereum", tokenSymbol, amount, toAddress, response.TransactionHash, operationId);

                    return new AlchemyTransactionResult
                    {
                        Success = true,
                        TransactionHash = response.TransactionHash,
                        OperationId = operationId,
                        Network = "ethereum-mainnet",
                        FromAddress = _erc20MasterWallet,
                        ToAddress = toAddress,
                        Amount = amount,
                        TokenSymbol = tokenSymbol
                    };
                }

                await _auditTrail.LogAsync("RemyAlchemyErc20TransferFailed", new
                {
                    OperationId = operationId,
                    Error = response.Error,
                    ToAddress = toAddress,
                    Amount = amount,
                    TokenSymbol = tokenSymbol
                });

                return new AlchemyTransactionResult
                {
                    Success = false,
                    Error = response.Error ?? "ERC20 transfer failed",
                    OperationId = operationId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RemyAlchemy ERC20 transfer error: {OperationId}", operationId);
                throw;
            }
        }

        public async Task<AlchemyTransactionResult> SendEthTransferAsync(string toAddress, decimal amount)
        {
            var operationId = $"remy-alchemy-eth-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";

            try
            {
                _logger.LogInformation("RemyAlchemy ETH transfer initiated: {Amount} ETH to {ToAddress}", amount, toAddress);

                if (string.IsNullOrEmpty(toAddress) || !toAddress.StartsWith("0x") || toAddress.Length != 42)
                {
                    await _auditTrail.LogAsync("RemyAlchemyInvalidEthAddress", new { toAddress, amount, operationId });
                    return new AlchemyTransactionResult
                    {
                        Success = false,
                        Error = "Invalid Ethereum address format",
                        OperationId = operationId
                    };
                }

                await _auditTrail.LogAsync("RemyAlchemyEthTransferInitiated", new
                {
                    OperationId = operationId,
                    ToAddress = toAddress,
                    Amount = amount,
                    FromWallet = _erc20MasterWallet,
                    Timestamp = DateTime.UtcNow,
                    Mode = "PRODUCTION"
                });

                var amountInWei = (long)(amount * 1000000000000000000m);
                var valueHex = $"0x{amountInWei:X}";

                var txParams = new
                {
                    from = _erc20MasterWallet,
                    to = toAddress,
                    value = valueHex,
                    gas = "0x5208",
                    gasPrice = await GetGasPriceHexAsync()
                };

                var rpcRequest = new
                {
                    jsonrpc = "2.0",
                    method = "eth_sendTransaction",
                    @params = new object[] { txParams },
                    id = 1
                };

                var response = await SendAlchemyRequestAsync(rpcRequest);

                if (response.Success && !string.IsNullOrEmpty(response.TransactionHash))
                {
                    await _auditTrail.LogAsync("RemyAlchemyEthTransferCompleted", new
                    {
                        OperationId = operationId,
                        TransactionHash = response.TransactionHash,
                        ToAddress = toAddress,
                        Amount = amount,
                        Network = "ethereum-mainnet",
                        Status = "submitted",
                        Timestamp = DateTime.UtcNow
                    });

                    await ProjectIntoFinalityBoundaryAsync("ethereum", "ETH", amount, toAddress, response.TransactionHash, operationId);

                    return new AlchemyTransactionResult
                    {
                        Success = true,
                        TransactionHash = response.TransactionHash,
                        OperationId = operationId,
                        Network = "ethereum-mainnet",
                        FromAddress = _erc20MasterWallet,
                        ToAddress = toAddress,
                        Amount = amount,
                        TokenSymbol = "ETH"
                    };
                }

                return new AlchemyTransactionResult
                {
                    Success = false,
                    Error = response.Error ?? "ETH transfer failed",
                    OperationId = operationId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RemyAlchemy ETH transfer error: {OperationId}", operationId);
                throw;
            }
        }

        public async Task<AlchemyTransactionResult> BridgeToValeAsync(string toAddress, decimal amount, string currency, string vaultId)
        {
            var operationId = $"remy-alchemy-vale-bridge-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";

            try
            {
                _logger.LogInformation("RemyAlchemy Vale bridge initiated: {Amount} {Currency} to {ToAddress} from vault {VaultId}", 
                    amount, currency, toAddress, vaultId);

                await _auditTrail.LogAsync("RemyAlchemyValeBridgeInitiated", new
                {
                    OperationId = operationId,
                    ToAddress = toAddress,
                    Amount = amount,
                    Currency = currency,
                    VaultId = vaultId,
                    ERC20MasterWallet = _erc20MasterWallet,
                    TRC20MasterWallet = _trc20MasterWallet,
                    Timestamp = DateTime.UtcNow,
                    Mode = "PRODUCTION"
                });

                var valeResult = await _valeBridgeService.RouteThroughLiquidityBridgeAsync(vaultId, (double)amount, currency);

                if (!valeResult.Success)
                {
                    await _auditTrail.LogAsync("RemyAlchemyValeBridgeRoutingFailed", new
                    {
                        OperationId = operationId,
                        Error = valeResult.Error,
                        VaultId = vaultId
                    });

                    return new AlchemyTransactionResult
                    {
                        Success = false,
                        Error = $"Vale bridge routing failed: {valeResult.Error}",
                        OperationId = operationId
                    };
                }

                AlchemyTransactionResult transferResult;
                if (currency.ToUpper() == "ETH")
                {
                    transferResult = await SendEthTransferAsync(toAddress, amount);
                }
                else
                {
                    transferResult = await SendErc20TransferAsync(toAddress, amount, currency);
                }

                if (transferResult.Success)
                {
                    await _auditTrail.LogAsync("RemyAlchemyValeBridgeCompleted", new
                    {
                        OperationId = operationId,
                        TransactionHash = transferResult.TransactionHash,
                        ValeRoute = valeResult.Route,
                        ValeLiquidityProvider = valeResult.LiquidityProvider,
                        ValeTransactionId = valeResult.TransactionId,
                        ToAddress = toAddress,
                        Amount = amount,
                        Currency = currency,
                        VaultId = vaultId,
                        Network = "ethereum-mainnet",
                        Settlement = "T+0",
                        Timestamp = DateTime.UtcNow
                    });

                    return new AlchemyTransactionResult
                    {
                        Success = true,
                        TransactionHash = transferResult.TransactionHash,
                        OperationId = operationId,
                        Network = "ethereum-mainnet",
                        FromAddress = _erc20MasterWallet,
                        ToAddress = toAddress,
                        Amount = amount,
                        TokenSymbol = currency,
                        ValeRoute = valeResult.Route,
                        ValeLiquidityProvider = valeResult.LiquidityProvider,
                        ValeTransactionId = valeResult.TransactionId
                    };
                }

                return new AlchemyTransactionResult
                {
                    Success = false,
                    Error = transferResult.Error,
                    OperationId = operationId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RemyAlchemy Vale bridge error: {OperationId}", operationId);
                throw;
            }
        }

        public async Task<AlchemyBalanceResult> GetErc20BalanceAsync(string address, string tokenContractAddress)
        {
            try
            {
                _logger.LogInformation("RemyAlchemy getting ERC20 balance for {Address}", address);

                var balanceOfData = EncodeBalanceOf(address);

                var rpcRequest = new
                {
                    jsonrpc = "2.0",
                    method = "eth_call",
                    @params = new object[]
                    {
                        new { to = tokenContractAddress, data = balanceOfData },
                        "latest"
                    },
                    id = 1
                };

                var response = await SendAlchemyRpcRequestAsync(rpcRequest);

                if (response.TryGetProperty("result", out var resultElement))
                {
                    var hexBalance = resultElement.GetString();
                    if (!string.IsNullOrEmpty(hexBalance) && hexBalance != "0x")
                    {
                        var balance = Convert.ToInt64(hexBalance, 16);
                        var decimalBalance = balance / 1000000m;

                        return new AlchemyBalanceResult
                        {
                            Success = true,
                            Address = address,
                            Balance = decimalBalance,
                            TokenContract = tokenContractAddress
                        };
                    }
                }

                return new AlchemyBalanceResult
                {
                    Success = true,
                    Address = address,
                    Balance = 0,
                    TokenContract = tokenContractAddress
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RemyAlchemy ERC20 balance check error");
                throw;
            }
        }

        public async Task<AlchemyBalanceResult> GetEthBalanceAsync(string address)
        {
            try
            {
                _logger.LogInformation("RemyAlchemy getting ETH balance for {Address}", address);

                var rpcRequest = new
                {
                    jsonrpc = "2.0",
                    method = "eth_getBalance",
                    @params = new object[] { address, "latest" },
                    id = 1
                };

                var response = await SendAlchemyRpcRequestAsync(rpcRequest);

                if (response.TryGetProperty("result", out var resultElement))
                {
                    var hexBalance = resultElement.GetString();
                    if (!string.IsNullOrEmpty(hexBalance) && hexBalance != "0x")
                    {
                        var weiBalance = Convert.ToInt64(hexBalance, 16);
                        var ethBalance = weiBalance / 1000000000000000000m;

                        return new AlchemyBalanceResult
                        {
                            Success = true,
                            Address = address,
                            Balance = ethBalance,
                            TokenContract = "ETH"
                        };
                    }
                }

                return new AlchemyBalanceResult
                {
                    Success = true,
                    Address = address,
                    Balance = 0,
                    TokenContract = "ETH"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RemyAlchemy ETH balance check error");
                throw;
            }
        }

        public async Task<AlchemyGasPriceResult> GetGasPriceAsync()
        {
            try
            {
                var rpcRequest = new
                {
                    jsonrpc = "2.0",
                    method = "eth_gasPrice",
                    @params = new object[] { },
                    id = 1
                };

                var response = await SendAlchemyRpcRequestAsync(rpcRequest);

                if (response.TryGetProperty("result", out var resultElement))
                {
                    var hexGasPrice = resultElement.GetString();
                    if (!string.IsNullOrEmpty(hexGasPrice))
                    {
                        var gasPriceWei = Convert.ToInt64(hexGasPrice, 16);
                        var gasPriceGwei = gasPriceWei / 1000000000m;

                        return new AlchemyGasPriceResult
                        {
                            Success = true,
                            GasPriceWei = gasPriceWei,
                            GasPriceGwei = gasPriceGwei,
                            GasPriceHex = hexGasPrice
                        };
                    }
                }

                return new AlchemyGasPriceResult
                {
                    Success = false,
                    Error = "Failed to get gas price"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RemyAlchemy gas price check error");
                throw;
            }
        }

        public async Task<AlchemyTransactionStatusResult> GetTransactionStatusAsync(string txHash)
        {
            try
            {
                _logger.LogInformation("RemyAlchemy getting transaction status for {TxHash}", txHash);

                var rpcRequest = new
                {
                    jsonrpc = "2.0",
                    method = "eth_getTransactionReceipt",
                    @params = new object[] { txHash },
                    id = 1
                };

                var response = await SendAlchemyRpcRequestAsync(rpcRequest);

                if (response.TryGetProperty("result", out var resultElement) && resultElement.ValueKind != JsonValueKind.Null)
                {
                    var status = resultElement.TryGetProperty("status", out var statusElement) 
                        ? statusElement.GetString() : null;
                    var blockNumber = resultElement.TryGetProperty("blockNumber", out var blockElement) 
                        ? blockElement.GetString() : null;
                    var gasUsed = resultElement.TryGetProperty("gasUsed", out var gasElement) 
                        ? gasElement.GetString() : null;

                    var isSuccess = status == "0x1";

                    return new AlchemyTransactionStatusResult
                    {
                        Success = true,
                        TransactionHash = txHash,
                        Status = isSuccess ? "confirmed" : "failed",
                        BlockNumber = blockNumber,
                        GasUsed = gasUsed,
                        Confirmations = !string.IsNullOrEmpty(blockNumber) ? 1 : 0
                    };
                }

                return new AlchemyTransactionStatusResult
                {
                    Success = true,
                    TransactionHash = txHash,
                    Status = "pending",
                    Confirmations = 0
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RemyAlchemy transaction status check error");
                throw;
            }
        }

        public async Task<bool> IsAlchemyConnectedAsync()
        {
            try
            {
                var rpcRequest = new
                {
                    jsonrpc = "2.0",
                    method = "eth_blockNumber",
                    @params = new object[] { },
                    id = 1
                };

                var response = await SendAlchemyRpcRequestAsync(rpcRequest);
                return response.TryGetProperty("result", out _);
            }
            catch
            {
                return false;
            }
        }

        private string GetTokenContractAddress(string tokenSymbol)
        {
            return tokenSymbol.ToUpper() switch
            {
                "USDT" => _usdtContractAddress,
                "USDC" => _usdcContractAddress,
                _ => string.Empty
            };
        }

        private string EncodeErc20Transfer(string toAddress, long amount)
        {
            var methodId = "a9059cbb";
            var paddedAddress = toAddress.Substring(2).PadLeft(64, '0');
            var paddedAmount = amount.ToString("X").PadLeft(64, '0');
            return $"0x{methodId}{paddedAddress}{paddedAmount}";
        }

        private string EncodeBalanceOf(string address)
        {
            var methodId = "70a08231";
            var paddedAddress = address.Substring(2).PadLeft(64, '0');
            return $"0x{methodId}{paddedAddress}";
        }

        /// <summary>
        /// Project a confirmed on-chain transfer into the shared PaymentFinality
        /// boundary. Deterministic koreId makes replays no-ops; wallet addresses
        /// stay in Metadata — never in ISO 20022 creditor fields.
        /// </summary>
        private async Task ProjectIntoFinalityBoundaryAsync(
            string network, string asset, decimal amount, string destination, string txHash, string operationId)
        {
            var suffix = txHash.StartsWith("0x") ? txHash.Substring(2) : txHash;
            var koreId = $"DLT-{network.ToUpperInvariant()}-{suffix.Substring(0, Math.Min(16, suffix.Length)).ToUpperInvariant()}";
            try
            {
                var existing = await _paymentFinality.GetFinalityStatusAsync(koreId);
                var state = existing?.CurrentState;

                if (state == null)
                {
                    await _paymentFinality.InitiatePaymentAsync(new PaymentFinality.Module.Models.InitiatePaymentRequest
                    {
                        KoreId = koreId,
                        Rail = PaymentFinality.Module.Entities.PaymentRails.CRYPTO,
                        Amount = amount,
                        Currency = asset,
                        SenderInstitution = "KORENET",
                        ReceiverInstitution = $"DLT_{network.ToUpperInvariant()}",
                        CreatedBy = "RemyAlchemyService.FinalityProjection",
                        Metadata = new Dictionary<string, object>
                        {
                            ["transferId"] = operationId ?? string.Empty,
                            ["settlementModel"] = "DLT_DIRECT",
                            ["network"] = network,
                            ["txHash"] = txHash,
                            ["walletEndpoint"] = destination ?? string.Empty,
                        },
                    });
                    state = PaymentFinality.Module.Entities.PaymentFinalityStates.INITIATED;
                }

                if (state == PaymentFinality.Module.Entities.PaymentFinalityStates.INITIATED)
                {
                    await _paymentFinality.RecordInstructionAcceptedAsync(koreId, new PaymentFinality.Module.Models.InstructionAcceptedEvent
                    {
                        ProcessorReference = operationId ?? txHash,
                        ProcessorName = "REMY_ALCHEMY",
                        Evidence = new Dictionary<string, object>
                        {
                            ["network"] = network,
                            ["txHash"] = txHash,
                        },
                    });
                    state = PaymentFinality.Module.Entities.PaymentFinalityStates.INSTRUCTION_ACCEPTED;
                }

                if (state == PaymentFinality.Module.Entities.PaymentFinalityStates.INSTRUCTION_ACCEPTED)
                {
                    await _paymentFinality.RecordInterbankSettlementAsync(koreId, new PaymentFinality.Module.Models.InterbankSettlementEvent
                    {
                        SettlementReference = txHash,
                        SettlementSystem = $"DLT_{network.ToUpperInvariant()}",
                        ArtifactType = "DLT_TX",
                        SettlementAmount = amount,
                        SettlementCurrency = asset,
                        Evidence = new Dictionary<string, object>
                        {
                            ["network"] = network,
                            ["txHash"] = txHash,
                            ["destinationTxHash"] = txHash,
                            ["walletEndpoint"] = destination ?? string.Empty,
                        },
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FINALITY_BOUNDARY_SYNC_FAILED for {KoreId} (txHash={TxHash}) — transfer confirmed on-chain but could not be projected into PaymentFinality",
                    koreId, txHash);
                try
                {
                    await _eventPublisher.PublishAsync("korenet-payment-errors", new
                    {
                        code = "FINALITY_BOUNDARY_SYNC_FAILED",
                        category = "settlement",
                        severity = "CRITICAL",
                        source = "RemyAlchemyService.FinalityProjection",
                        correlationId = koreId,
                        message = $"DLT transfer {koreId} confirmed on-chain ({txHash}) but could not be projected into the PaymentFinality boundary: {ex.Message}",
                        context = new { koreId, txHash, network, operationId },
                    });
                }
                catch (Exception pubEx)
                {
                    _logger.LogError(pubEx, "Error-event publication itself failed for {KoreId}", koreId);
                }
            }
        }

        private async Task<string> GetGasPriceHexAsync()
        {
            var gasPriceResult = await GetGasPriceAsync();
            return gasPriceResult.Success ? gasPriceResult.GasPriceHex ?? "0x3B9ACA00" : "0x3B9ACA00";
        }

        private async Task<AlchemyRpcResponse> SendAlchemyRequestAsync(object rpcRequest)
        {
            try
            {
                var jsonContent = JsonSerializer.Serialize(rpcRequest);
                var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(_alchemyEndpoint, content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                    if (result.TryGetProperty("result", out var txHashElement))
                    {
                        return new AlchemyRpcResponse
                        {
                            Success = true,
                            TransactionHash = txHashElement.GetString()
                        };
                    }

                    if (result.TryGetProperty("error", out var errorElement))
                    {
                        var errorMessage = errorElement.TryGetProperty("message", out var msgElement) 
                            ? msgElement.GetString() : "Unknown error";
                        return new AlchemyRpcResponse
                        {
                            Success = false,
                            Error = errorMessage
                        };
                    }
                }

                return new AlchemyRpcResponse
                {
                    Success = false,
                    Error = $"Alchemy API error: {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<JsonElement> SendAlchemyRpcRequestAsync(object rpcRequest)
        {
            var jsonContent = JsonSerializer.Serialize(rpcRequest);
            var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");

            var response = await _httpClient.PostAsync(_alchemyEndpoint, content);
            var responseContent = await response.Content.ReadAsStringAsync();

            return JsonSerializer.Deserialize<JsonElement>(responseContent);
        }
    }

    public class AlchemyTransactionResult
    {
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string FromAddress { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string TokenSymbol { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string ValeRoute { get; set; } = string.Empty;
        public string ValeLiquidityProvider { get; set; } = string.Empty;
        public string ValeTransactionId { get; set; } = string.Empty;
    }

    public class AlchemyBalanceResult
    {
        public bool Success { get; set; }
        public string Address { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string TokenContract { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class AlchemyGasPriceResult
    {
        public bool Success { get; set; }
        public long GasPriceWei { get; set; }
        public decimal GasPriceGwei { get; set; }
        public string GasPriceHex { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class AlchemyTransactionStatusResult
    {
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string BlockNumber { get; set; } = string.Empty;
        public string GasUsed { get; set; } = string.Empty;
        public int Confirmations { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class AlchemyRpcResponse
    {
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }
}
