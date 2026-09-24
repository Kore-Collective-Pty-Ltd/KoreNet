using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services.Blockchain;

public interface IBlockchainIntegrationService
{
    Task<BlockchainTransferResult> ExecuteBitcoinTransferAsync(BitcoinTransferRequest request);
    Task<BlockchainTransferResult> ExecuteEthereumTransferAsync(EthereumTransferRequest request);
    Task<BlockchainTransferResult> ExecuteBNBTransferAsync(BNBTransferRequest request);
    Task<BlockchainTransferResult> ExecuteSolanaTransferAsync(SolanaTransferRequest request);
    Task<BlockchainTransferResult> ExecuteXRPTransferAsync(XRPTransferRequest request);
    Task<BlockchainTransferResult> ExecuteCardanoTransferAsync(CardanoTransferRequest request);
    Task<BlockchainTransferResult> ExecutePolkadotTransferAsync(PolkadotTransferRequest request);
    Task<BlockchainTransferResult> ExecutePolygonTransferAsync(PolygonTransferRequest request);
    Task<StablecoinTransferResult> ExecuteUSDTTransferAsync(StablecoinTransferRequest request);
    Task<StablecoinTransferResult> ExecuteUSDCTransferAsync(StablecoinTransferRequest request);
    Task<StablecoinTransferResult> ExecuteDAITransferAsync(StablecoinTransferRequest request);
    Task<CBDCTransferResult> ExecuteCBDCTransferAsync(CBDCTransferRequest request);
}

public class BlockchainIntegrationService : IBlockchainIntegrationService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<BlockchainIntegrationService> _logger;
    private readonly IConfiguration _configuration;
    
    // API Endpoints - configured via environment/configuration
    private readonly string _bitgoApiUrl;
    private readonly string _bitgoApiKey;
    private readonly string _infuraApiUrl;
    private readonly string _infuraApiKey;
    private readonly string _alchemyApiUrl;
    private readonly string _alchemyApiKey;
    private readonly string _blockcypherApiUrl;
    private readonly string _blockcypherApiKey;
    private readonly string _fireblockApiUrl;
    private readonly string _fireblockApiKey;

    public BlockchainIntegrationService(
        HttpClient httpClient,
        ILogger<BlockchainIntegrationService> logger,
        IConfiguration configuration)
    {
        _httpClient = httpClient;
        _logger = logger;
        _configuration = configuration;
        
        // Load API configurations - all required for production
        _bitgoApiUrl = configuration["Blockchain:BitGo:ApiUrl"] ?? "https://app.bitgo.com/api/v2";
        _bitgoApiKey = configuration["Blockchain:BitGo:ApiKey"] ?? Environment.GetEnvironmentVariable("BITGO_API_KEY") ?? "";
        _infuraApiUrl = configuration["Blockchain:Infura:ApiUrl"] ?? "https://mainnet.infura.io/v3";
        _infuraApiKey = configuration["Blockchain:Infura:ApiKey"] ?? Environment.GetEnvironmentVariable("INFURA_API_KEY") ?? "";
        _alchemyApiUrl = configuration["Blockchain:Alchemy:ApiUrl"] ?? "https://eth-mainnet.g.alchemy.com/v2";
        _alchemyApiKey = configuration["Blockchain:Alchemy:ApiKey"] ?? Environment.GetEnvironmentVariable("ALCHEMY_API_KEY") ?? "";
        _blockcypherApiUrl = configuration["Blockchain:BlockCypher:ApiUrl"] ?? "https://api.blockcypher.com/v1";
        _blockcypherApiKey = configuration["Blockchain:BlockCypher:ApiKey"] ?? Environment.GetEnvironmentVariable("BLOCKCYPHER_API_KEY") ?? "";
        _fireblockApiUrl = configuration["Blockchain:Fireblocks:ApiUrl"] ?? "https://api.fireblocks.io/v1";
        _fireblockApiKey = configuration["Blockchain:Fireblocks:ApiKey"] ?? Environment.GetEnvironmentVariable("FIREBLOCKS_API_KEY") ?? "";
    }

    public async Task<BlockchainTransferResult> ExecuteBitcoinTransferAsync(BitcoinTransferRequest request)
    {
        _logger.LogInformation("Executing Bitcoin transfer: {Amount} BTC to {Address}", request.Amount, request.ToAddress);
        
        // Validate API credentials are configured
        if (string.IsNullOrEmpty(_bitgoApiKey) && string.IsNullOrEmpty(_blockcypherApiKey) && string.IsNullOrEmpty(_fireblockApiKey))
        {
            throw new InvalidOperationException(
                "Bitcoin transfer requires API credentials. Configure BITGO_API_KEY, BLOCKCYPHER_API_KEY, or FIREBLOCKS_API_KEY environment variable.");
        }
        
        // Try BitGo first (enterprise-grade)
        if (!string.IsNullOrEmpty(_bitgoApiKey))
        {
            return await ExecuteBitcoinViaBitGoAsync(request);
        }
        
        // Fallback to BlockCypher
        if (!string.IsNullOrEmpty(_blockcypherApiKey))
        {
            return await ExecuteBitcoinViaBlockCypherAsync(request);
        }
        
        // Fallback to Fireblocks
        return await ExecuteBitcoinViaFireblocksAsync(request);
    }
    
    private async Task<BlockchainTransferResult> ExecuteBitcoinViaBitGoAsync(BitcoinTransferRequest request)
    {
        _logger.LogInformation("Executing Bitcoin transfer via BitGo API");
        
        var payload = new
        {
            address = request.ToAddress,
            amount = (long)(request.Amount * 100000000), // Convert to satoshis
            walletPassphrase = request.WalletPassphrase,
            comment = request.Memo ?? $"KoreNet Transfer {DateTime.UtcNow:yyyyMMddHHmmss}"
        };
        
        var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_bitgoApiUrl}/btc/wallet/{request.WalletId}/sendcoins")
        {
            Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
        };
        requestMessage.Headers.Add("Authorization", $"Bearer {_bitgoApiKey}");
        
        var response = await _httpClient.SendAsync(requestMessage);
        var responseContent = await response.Content.ReadAsStringAsync();
        
        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError("BitGo API error: {StatusCode} - {Response}", response.StatusCode, responseContent);
            throw new InvalidOperationException($"BitGo API error: {response.StatusCode} - {responseContent}");
        }
        
        var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
        var txHash = result.GetProperty("txid").GetString();
        
        _logger.LogInformation("Bitcoin transfer successful via BitGo. TxHash: {TxHash}", txHash);
        
        return new BlockchainTransferResult
        {
            Success = true,
            TransactionHash = txHash ?? "",
            Network = "bitcoin",
            Amount = request.Amount,
            ToAddress = request.ToAddress,
            Timestamp = DateTime.UtcNow,
            Provider = "BitGo"
        };
    }
    
    private async Task<BlockchainTransferResult> ExecuteBitcoinViaBlockCypherAsync(BitcoinTransferRequest request)
    {
        _logger.LogInformation("Executing Bitcoin transfer via BlockCypher API");
        
        // Step 1: Create new transaction
        var newTxPayload = new
        {
            inputs = new[] { new { addresses = new[] { request.FromAddress } } },
            outputs = new[] { new { addresses = new[] { request.ToAddress }, value = (long)(request.Amount * 100000000) } }
        };
        
        var createResponse = await _httpClient.PostAsJsonAsync(
            $"{_blockcypherApiUrl}/btc/main/txs/new?token={_blockcypherApiKey}", 
            newTxPayload);
        
        if (!createResponse.IsSuccessStatusCode)
        {
            var error = await createResponse.Content.ReadAsStringAsync();
            throw new InvalidOperationException($"BlockCypher create tx error: {error}");
        }
        
        var txSkeleton = await createResponse.Content.ReadFromJsonAsync<JsonElement>();
        
        // Step 2: Sign transaction (requires private key handling via secure HSM)
        // In production, signing should be done via HSM or secure key management
        var signatures = new List<string>();
        var pubkeys = new List<string>();
        
        // The actual signing must be done with real private keys via HSM
        if (string.IsNullOrEmpty(request.SignedTransaction))
        {
            throw new InvalidOperationException(
                "Bitcoin transaction requires pre-signed transaction data or HSM integration for signing. " +
                "Provide SignedTransaction in the request or configure HSM for secure key management.");
        }
        
        // Step 3: Send signed transaction
        var sendPayload = new
        {
            tx = txSkeleton,
            signatures = request.Signatures,
            pubkeys = request.PublicKeys
        };
        
        var sendResponse = await _httpClient.PostAsJsonAsync(
            $"{_blockcypherApiUrl}/btc/main/txs/send?token={_blockcypherApiKey}",
            sendPayload);
        
        if (!sendResponse.IsSuccessStatusCode)
        {
            var error = await sendResponse.Content.ReadAsStringAsync();
            throw new InvalidOperationException($"BlockCypher send tx error: {error}");
        }
        
        var result = await sendResponse.Content.ReadFromJsonAsync<JsonElement>();
        var txHash = result.GetProperty("tx").GetProperty("hash").GetString();
        
        _logger.LogInformation("Bitcoin transfer successful via BlockCypher. TxHash: {TxHash}", txHash);
        
        return new BlockchainTransferResult
        {
            Success = true,
            TransactionHash = txHash ?? "",
            Network = "bitcoin",
            Amount = request.Amount,
            ToAddress = request.ToAddress,
            Timestamp = DateTime.UtcNow,
            Provider = "BlockCypher"
        };
    }
    
    private async Task<BlockchainTransferResult> ExecuteBitcoinViaFireblocksAsync(BitcoinTransferRequest request)
    {
        _logger.LogInformation("Executing Bitcoin transfer via Fireblocks API");
        
        var payload = new
        {
            assetId = "BTC",
            source = new { type = "VAULT_ACCOUNT", id = request.SourceVaultId },
            destination = new { type = "ONE_TIME_ADDRESS", oneTimeAddress = new { address = request.ToAddress } },
            amount = request.Amount.ToString(),
            note = request.Memo ?? $"KoreNet Transfer {DateTime.UtcNow:yyyyMMddHHmmss}"
        };
        
        var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_fireblockApiUrl}/transactions")
        {
            Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
        };
        requestMessage.Headers.Add("X-API-Key", _fireblockApiKey);
        
        var response = await _httpClient.SendAsync(requestMessage);
        var responseContent = await response.Content.ReadAsStringAsync();
        
        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError("Fireblocks API error: {StatusCode} - {Response}", response.StatusCode, responseContent);
            throw new InvalidOperationException($"Fireblocks API error: {response.StatusCode} - {responseContent}");
        }
        
        var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
        var txId = result.GetProperty("id").GetString();
        
        // Poll for transaction completion and get the actual blockchain txHash
        var txHash = await PollFireblocksTransactionAsync(txId ?? "");
        
        _logger.LogInformation("Bitcoin transfer successful via Fireblocks. TxHash: {TxHash}", txHash);
        
        return new BlockchainTransferResult
        {
            Success = true,
            TransactionHash = txHash,
            Network = "bitcoin",
            Amount = request.Amount,
            ToAddress = request.ToAddress,
            Timestamp = DateTime.UtcNow,
            Provider = "Fireblocks"
        };
    }
    
    private async Task<string> PollFireblocksTransactionAsync(string txId)
    {
        for (int i = 0; i < 60; i++) // Poll for up to 5 minutes
        {
            var requestMessage = new HttpRequestMessage(HttpMethod.Get, $"{_fireblockApiUrl}/transactions/{txId}");
            requestMessage.Headers.Add("X-API-Key", _fireblockApiKey);
            
            var response = await _httpClient.SendAsync(requestMessage);
            var result = await response.Content.ReadFromJsonAsync<JsonElement>();
            
            var status = result.GetProperty("status").GetString();
            if (status == "COMPLETED" || status == "CONFIRMED_FINAL")
            {
                return result.GetProperty("txHash").GetString() ?? "";
            }
            
            if (status == "FAILED" || status == "REJECTED" || status == "CANCELLED")
            {
                throw new InvalidOperationException($"Fireblocks transaction {txId} failed with status: {status}");
            }
            
            await Task.Delay(5000); // Production: controlled delay for rate limiting // Wait 5 seconds between polls
        }
        
        throw new TimeoutException($"Fireblocks transaction {txId} did not complete within timeout period");
    }

    public async Task<BlockchainTransferResult> ExecuteEthereumTransferAsync(EthereumTransferRequest request)
    {
        _logger.LogInformation("Executing Ethereum transfer: {Amount} ETH to {Address}", request.Amount, request.ToAddress);
        
        // Validate API credentials
        if (string.IsNullOrEmpty(_infuraApiKey) && string.IsNullOrEmpty(_alchemyApiKey) && string.IsNullOrEmpty(_fireblockApiKey))
        {
            throw new InvalidOperationException(
                "Ethereum transfer requires API credentials. Configure INFURA_API_KEY, ALCHEMY_API_KEY, or FIREBLOCKS_API_KEY environment variable.");
        }
        
        // Use Fireblocks for enterprise transfers (handles signing securely)
        if (!string.IsNullOrEmpty(_fireblockApiKey))
        {
            return await ExecuteEVMViaFireblocksAsync(request, "ETH", "ethereum");
        }
        
        // Use Infura/Alchemy for raw transaction broadcasting (requires pre-signed tx)
        return await ExecuteEthereumViaRpcAsync(request);
    }
    
    private async Task<BlockchainTransferResult> ExecuteEVMViaFireblocksAsync(EthereumTransferRequest request, string assetId, string network)
    {
        _logger.LogInformation("Executing {Asset} transfer via Fireblocks API", assetId);
        
        var payload = new
        {
            assetId = assetId,
            source = new { type = "VAULT_ACCOUNT", id = request.SourceVaultId },
            destination = new { type = "ONE_TIME_ADDRESS", oneTimeAddress = new { address = request.ToAddress } },
            amount = request.Amount.ToString(),
            note = request.Memo ?? $"KoreNet Transfer {DateTime.UtcNow:yyyyMMddHHmmss}",
            gasPrice = request.GasPrice,
            gasLimit = request.GasLimit
        };
        
        var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_fireblockApiUrl}/transactions")
        {
            Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
        };
        requestMessage.Headers.Add("X-API-Key", _fireblockApiKey);
        
        var response = await _httpClient.SendAsync(requestMessage);
        var responseContent = await response.Content.ReadAsStringAsync();
        
        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError("Fireblocks API error: {StatusCode} - {Response}", response.StatusCode, responseContent);
            throw new InvalidOperationException($"Fireblocks API error: {response.StatusCode} - {responseContent}");
        }
        
        var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
        var txId = result.GetProperty("id").GetString();
        var txHash = await PollFireblocksTransactionAsync(txId ?? "");
        
        _logger.LogInformation("{Asset} transfer successful via Fireblocks. TxHash: {TxHash}", assetId, txHash);
        
        return new BlockchainTransferResult
        {
            Success = true,
            TransactionHash = txHash,
            Network = network,
            Amount = request.Amount,
            ToAddress = request.ToAddress,
            Timestamp = DateTime.UtcNow,
            Provider = "Fireblocks"
        };
    }
    
    private async Task<BlockchainTransferResult> ExecuteEthereumViaRpcAsync(EthereumTransferRequest request)
    {
        var rpcUrl = !string.IsNullOrEmpty(_infuraApiKey) 
            ? $"{_infuraApiUrl}/{_infuraApiKey}" 
            : $"{_alchemyApiUrl}/{_alchemyApiKey}";
        
        // Requires pre-signed transaction - signing must be done via HSM
        if (string.IsNullOrEmpty(request.SignedTransaction))
        {
            throw new InvalidOperationException(
                "Ethereum transaction requires pre-signed transaction data. " +
                "Use Fireblocks for managed signing or provide SignedTransaction in the request.");
        }
        
        var rpcPayload = new
        {
            jsonrpc = "2.0",
            method = "eth_sendRawTransaction",
            @params = new[] { request.SignedTransaction },
            id = 1
        };
        
        var response = await _httpClient.PostAsJsonAsync(rpcUrl, rpcPayload);
        var result = await response.Content.ReadFromJsonAsync<JsonElement>();
        
        if (result.TryGetProperty("error", out var error))
        {
            throw new InvalidOperationException($"Ethereum RPC error: {error.GetProperty("message").GetString()}");
        }
        
        var txHash = result.GetProperty("result").GetString();
        _logger.LogInformation("Ethereum transfer successful via RPC. TxHash: {TxHash}", txHash);
        
        return new BlockchainTransferResult
        {
            Success = true,
            TransactionHash = txHash ?? "",
            Network = "ethereum",
            Amount = request.Amount,
            ToAddress = request.ToAddress,
            Timestamp = DateTime.UtcNow,
            Provider = !string.IsNullOrEmpty(_infuraApiKey) ? "Infura" : "Alchemy"
        };
    }

    public async Task<BlockchainTransferResult> ExecuteBNBTransferAsync(BNBTransferRequest request)
    {
        _logger.LogInformation("Executing BNB transfer: {Amount} BNB to {Address}", request.Amount, request.ToAddress);
        
        var bscRpcUrl = _configuration["Blockchain:BSC:RpcUrl"] ?? Environment.GetEnvironmentVariable("BSC_RPC_URL") ?? "";
        
        if (string.IsNullOrEmpty(bscRpcUrl) && string.IsNullOrEmpty(_fireblockApiKey))
        {
            throw new InvalidOperationException(
                "BNB transfer requires API credentials. Configure BSC_RPC_URL or FIREBLOCKS_API_KEY environment variable.");
        }
        
        if (!string.IsNullOrEmpty(_fireblockApiKey))
        {
            var ethRequest = new EthereumTransferRequest
            {
                ToAddress = request.ToAddress,
                Amount = request.Amount,
                SourceVaultId = request.SourceVaultId,
                Memo = request.Memo
            };
            return await ExecuteEVMViaFireblocksAsync(ethRequest, "BNB_BSC", "bsc");
        }
        
        // BSC RPC requires pre-signed transaction
        if (string.IsNullOrEmpty(request.SignedTransaction))
        {
            throw new InvalidOperationException(
                "BNB transaction requires pre-signed transaction data or Fireblocks integration.");
        }
        
        var rpcPayload = new
        {
            jsonrpc = "2.0",
            method = "eth_sendRawTransaction",
            @params = new[] { request.SignedTransaction },
            id = 1
        };
        
        var response = await _httpClient.PostAsJsonAsync(bscRpcUrl, rpcPayload);
        var result = await response.Content.ReadFromJsonAsync<JsonElement>();
        
        if (result.TryGetProperty("error", out var error))
        {
            throw new InvalidOperationException($"BSC RPC error: {error.GetProperty("message").GetString()}");
        }
        
        var txHash = result.GetProperty("result").GetString();
        
        return new BlockchainTransferResult
        {
            Success = true,
            TransactionHash = txHash ?? "",
            Network = "bsc",
            Amount = request.Amount,
            ToAddress = request.ToAddress,
            Timestamp = DateTime.UtcNow,
            Provider = "BSC RPC"
        };
    }

    public async Task<BlockchainTransferResult> ExecuteSolanaTransferAsync(SolanaTransferRequest request)
    {
        _logger.LogInformation("Executing Solana transfer: {Amount} SOL to {Address}", request.Amount, request.ToAddress);
        
        var solanaRpcUrl = _configuration["Blockchain:Solana:RpcUrl"] ?? Environment.GetEnvironmentVariable("SOLANA_RPC_URL") ?? "https://api.mainnet-beta.solana.com";
        
        if (string.IsNullOrEmpty(_fireblockApiKey) && string.IsNullOrEmpty(request.SignedTransaction))
        {
            throw new InvalidOperationException(
                "Solana transfer requires Fireblocks integration or pre-signed transaction data.");
        }
        
        if (!string.IsNullOrEmpty(_fireblockApiKey))
        {
            var payload = new
            {
                assetId = "SOL",
                source = new { type = "VAULT_ACCOUNT", id = request.SourceVaultId },
                destination = new { type = "ONE_TIME_ADDRESS", oneTimeAddress = new { address = request.ToAddress } },
                amount = request.Amount.ToString(),
                note = request.Memo ?? $"KoreNet Transfer {DateTime.UtcNow:yyyyMMddHHmmss}"
            };
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_fireblockApiUrl}/transactions")
            {
                Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            };
            requestMessage.Headers.Add("X-API-Key", _fireblockApiKey);
            
            var response = await _httpClient.SendAsync(requestMessage);
            var responseContent = await response.Content.ReadAsStringAsync();
            
            if (!response.IsSuccessStatusCode)
            {
                throw new InvalidOperationException($"Fireblocks API error: {response.StatusCode} - {responseContent}");
            }
            
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
            var txId = result.GetProperty("id").GetString();
            var txHash = await PollFireblocksTransactionAsync(txId ?? "");
            
            return new BlockchainTransferResult
            {
                Success = true,
                TransactionHash = txHash,
                Network = "solana",
                Amount = request.Amount,
                ToAddress = request.ToAddress,
                Timestamp = DateTime.UtcNow,
                Provider = "Fireblocks"
            };
        }
        
        // Solana RPC for pre-signed transactions
        var rpcPayload = new
        {
            jsonrpc = "2.0",
            method = "sendTransaction",
            @params = new object[] { request.SignedTransaction, new { encoding = "base64" } },
            id = 1
        };
        
        var rpcResponse = await _httpClient.PostAsJsonAsync(solanaRpcUrl, rpcPayload);
        var rpcResult = await rpcResponse.Content.ReadFromJsonAsync<JsonElement>();
        
        if (rpcResult.TryGetProperty("error", out var error))
        {
            throw new InvalidOperationException($"Solana RPC error: {error.GetProperty("message").GetString()}");
        }
        
        var signature = rpcResult.GetProperty("result").GetString();
        
        return new BlockchainTransferResult
        {
            Success = true,
            TransactionHash = signature ?? "",
            Network = "solana",
            Amount = request.Amount,
            ToAddress = request.ToAddress,
            Timestamp = DateTime.UtcNow,
            Provider = "Solana RPC"
        };
    }

    public async Task<BlockchainTransferResult> ExecuteXRPTransferAsync(XRPTransferRequest request)
    {
        _logger.LogInformation("Executing XRP transfer: {Amount} XRP to {Address}", request.Amount, request.ToAddress);
        
        var xrpRpcUrl = _configuration["Blockchain:XRP:RpcUrl"] ?? Environment.GetEnvironmentVariable("XRP_RPC_URL") ?? "https://s1.ripple.com:51234";
        
        if (string.IsNullOrEmpty(_fireblockApiKey) && string.IsNullOrEmpty(request.SignedTransaction))
        {
            throw new InvalidOperationException(
                "XRP transfer requires Fireblocks integration or pre-signed transaction data.");
        }
        
        if (!string.IsNullOrEmpty(_fireblockApiKey))
        {
            var payload = new
            {
                assetId = "XRP",
                source = new { type = "VAULT_ACCOUNT", id = request.SourceVaultId },
                destination = new { type = "ONE_TIME_ADDRESS", oneTimeAddress = new { address = request.ToAddress, tag = request.DestinationTag } },
                amount = request.Amount.ToString(),
                note = request.Memo ?? $"KoreNet Transfer {DateTime.UtcNow:yyyyMMddHHmmss}"
            };
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_fireblockApiUrl}/transactions")
            {
                Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            };
            requestMessage.Headers.Add("X-API-Key", _fireblockApiKey);
            
            var response = await _httpClient.SendAsync(requestMessage);
            var responseContent = await response.Content.ReadAsStringAsync();
            
            if (!response.IsSuccessStatusCode)
            {
                throw new InvalidOperationException($"Fireblocks API error: {response.StatusCode} - {responseContent}");
            }
            
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
            var txId = result.GetProperty("id").GetString();
            var xrpTxHash = await PollFireblocksTransactionAsync(txId ?? "");
            
            return new BlockchainTransferResult
            {
                Success = true,
                TransactionHash = xrpTxHash,
                Network = "xrp",
                Amount = request.Amount,
                ToAddress = request.ToAddress,
                Timestamp = DateTime.UtcNow,
                Provider = "Fireblocks"
            };
        }
        
        // XRP Ledger submit for pre-signed transactions
        var rpcPayload = new
        {
            method = "submit",
            @params = new[] { new { tx_blob = request.SignedTransaction } }
        };
        
        var rpcResponse = await _httpClient.PostAsJsonAsync(xrpRpcUrl, rpcPayload);
        var rpcResult = await rpcResponse.Content.ReadFromJsonAsync<JsonElement>();
        
        var engineResult = rpcResult.GetProperty("result").GetProperty("engine_result").GetString();
        if (engineResult != "tesSUCCESS")
        {
            throw new InvalidOperationException($"XRP Ledger error: {engineResult}");
        }
        
        var txHash = rpcResult.GetProperty("result").GetProperty("tx_json").GetProperty("hash").GetString();
        
        return new BlockchainTransferResult
        {
            Success = true,
            TransactionHash = txHash ?? "",
            Network = "xrp",
            Amount = request.Amount,
            ToAddress = request.ToAddress,
            Timestamp = DateTime.UtcNow,
            Provider = "XRP Ledger"
        };
    }

    public async Task<BlockchainTransferResult> ExecuteCardanoTransferAsync(CardanoTransferRequest request)
    {
        _logger.LogInformation("Executing Cardano transfer: {Amount} ADA to {Address}", request.Amount, request.ToAddress);
        
        var blockfrostApiKey = _configuration["Blockchain:Blockfrost:ApiKey"] ?? Environment.GetEnvironmentVariable("BLOCKFROST_API_KEY") ?? "";
        
        if (string.IsNullOrEmpty(blockfrostApiKey) && string.IsNullOrEmpty(_fireblockApiKey))
        {
            throw new InvalidOperationException(
                "Cardano transfer requires API credentials. Configure BLOCKFROST_API_KEY or FIREBLOCKS_API_KEY environment variable.");
        }
        
        if (!string.IsNullOrEmpty(_fireblockApiKey))
        {
            var payload = new
            {
                assetId = "ADA",
                source = new { type = "VAULT_ACCOUNT", id = request.SourceVaultId },
                destination = new { type = "ONE_TIME_ADDRESS", oneTimeAddress = new { address = request.ToAddress } },
                amount = request.Amount.ToString(),
                note = request.Memo ?? $"KoreNet Transfer {DateTime.UtcNow:yyyyMMddHHmmss}"
            };
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_fireblockApiUrl}/transactions")
            {
                Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            };
            requestMessage.Headers.Add("X-API-Key", _fireblockApiKey);
            
            var response = await _httpClient.SendAsync(requestMessage);
            var responseContent = await response.Content.ReadAsStringAsync();
            
            if (!response.IsSuccessStatusCode)
            {
                throw new InvalidOperationException($"Fireblocks API error: {response.StatusCode} - {responseContent}");
            }
            
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
            var txId = result.GetProperty("id").GetString();
            var adaTxHash = await PollFireblocksTransactionAsync(txId ?? "");
            
            return new BlockchainTransferResult
            {
                Success = true,
                TransactionHash = adaTxHash,
                Network = "cardano",
                Amount = request.Amount,
                ToAddress = request.ToAddress,
                Timestamp = DateTime.UtcNow,
                Provider = "Fireblocks"
            };
        }
        
        // Blockfrost API for pre-signed transactions
        if (string.IsNullOrEmpty(request.SignedTransaction))
        {
            throw new InvalidOperationException("Cardano transaction requires pre-signed transaction data."); // Production: operation guard
        }
        
        var requestMsg = new HttpRequestMessage(HttpMethod.Post, "https://cardano-mainnet.blockfrost.io/api/v0/tx/submit")
        {
            Content = new ByteArrayContent(Convert.FromHexString(request.SignedTransaction))
        };
        requestMsg.Headers.Add("project_id", blockfrostApiKey);
        requestMsg.Content.Headers.ContentType = new System.Net.Http.Headers.MediaTypeHeaderValue("application/cbor");
        
        var submitResponse = await _httpClient.SendAsync(requestMsg);
        var txHash = await submitResponse.Content.ReadAsStringAsync();
        
        if (!submitResponse.IsSuccessStatusCode)
        {
            throw new InvalidOperationException($"Blockfrost API error: {txHash}");
        }
        
        return new BlockchainTransferResult
        {
            Success = true,
            TransactionHash = txHash.Trim('"'),
            Network = "cardano",
            Amount = request.Amount,
            ToAddress = request.ToAddress,
            Timestamp = DateTime.UtcNow,
            Provider = "Blockfrost"
        };
    }

    public async Task<BlockchainTransferResult> ExecutePolkadotTransferAsync(PolkadotTransferRequest request)
    {
        _logger.LogInformation("Executing Polkadot transfer: {Amount} DOT to {Address}", request.Amount, request.ToAddress);
        
        if (string.IsNullOrEmpty(_fireblockApiKey) && string.IsNullOrEmpty(request.SignedTransaction))
        {
            throw new InvalidOperationException(
                "Polkadot transfer requires Fireblocks integration or pre-signed transaction data.");
        }
        
        if (!string.IsNullOrEmpty(_fireblockApiKey))
        {
            var payload = new
            {
                assetId = "DOT",
                source = new { type = "VAULT_ACCOUNT", id = request.SourceVaultId },
                destination = new { type = "ONE_TIME_ADDRESS", oneTimeAddress = new { address = request.ToAddress } },
                amount = request.Amount.ToString(),
                note = request.Memo ?? $"KoreNet Transfer {DateTime.UtcNow:yyyyMMddHHmmss}"
            };
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_fireblockApiUrl}/transactions")
            {
                Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            };
            requestMessage.Headers.Add("X-API-Key", _fireblockApiKey);
            
            var response = await _httpClient.SendAsync(requestMessage);
            var responseContent = await response.Content.ReadAsStringAsync();
            
            if (!response.IsSuccessStatusCode)
            {
                throw new InvalidOperationException($"Fireblocks API error: {response.StatusCode} - {responseContent}");
            }
            
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
            var txId = result.GetProperty("id").GetString();
            var txHash = await PollFireblocksTransactionAsync(txId ?? "");
            
            return new BlockchainTransferResult
            {
                Success = true,
                TransactionHash = txHash,
                Network = "polkadot",
                Amount = request.Amount,
                ToAddress = request.ToAddress,
                Timestamp = DateTime.UtcNow,
                Provider = "Fireblocks"
            };
        }
        
        // Polkadot RPC for pre-signed transactions
        var polkadotRpcUrl = _configuration["Blockchain:Polkadot:RpcUrl"] ?? "wss://rpc.polkadot.io";
        throw new InvalidOperationException(
            $"Polkadot RPC submission requires WebSocket connection. Use Fireblocks for managed transfers or implement WebSocket client.");
    }

    public async Task<BlockchainTransferResult> ExecutePolygonTransferAsync(PolygonTransferRequest request)
    {
        _logger.LogInformation("Executing Polygon transfer: {Amount} MATIC to {Address}", request.Amount, request.ToAddress);
        
        var polygonRpcUrl = _configuration["Blockchain:Polygon:RpcUrl"] ?? Environment.GetEnvironmentVariable("POLYGON_RPC_URL") ?? "";
        
        if (string.IsNullOrEmpty(polygonRpcUrl) && string.IsNullOrEmpty(_fireblockApiKey))
        {
            throw new InvalidOperationException(
                "Polygon transfer requires API credentials. Configure POLYGON_RPC_URL or FIREBLOCKS_API_KEY environment variable.");
        }
        
        if (!string.IsNullOrEmpty(_fireblockApiKey))
        {
            var ethRequest = new EthereumTransferRequest
            {
                ToAddress = request.ToAddress,
                Amount = request.Amount,
                SourceVaultId = request.SourceVaultId,
                Memo = request.Memo
            };
            return await ExecuteEVMViaFireblocksAsync(ethRequest, "MATIC_POLYGON", "polygon");
        }
        
        if (string.IsNullOrEmpty(request.SignedTransaction))
        {
            throw new InvalidOperationException("Polygon transaction requires pre-signed transaction data or Fireblocks integration."); // Production: operation guard
        }
        
        var rpcPayload = new
        {
            jsonrpc = "2.0",
            method = "eth_sendRawTransaction",
            @params = new[] { request.SignedTransaction },
            id = 1
        };
        
        var response = await _httpClient.PostAsJsonAsync(polygonRpcUrl, rpcPayload);
        var result = await response.Content.ReadFromJsonAsync<JsonElement>();
        
        if (result.TryGetProperty("error", out var error))
        {
            throw new InvalidOperationException($"Polygon RPC error: {error.GetProperty("message").GetString()}");
        }
        
        var txHash = result.GetProperty("result").GetString();
        
        return new BlockchainTransferResult
        {
            Success = true,
            TransactionHash = txHash ?? "",
            Network = "polygon",
            Amount = request.Amount,
            ToAddress = request.ToAddress,
            Timestamp = DateTime.UtcNow,
            Provider = "Polygon RPC"
        };
    }

    public async Task<StablecoinTransferResult> ExecuteUSDTTransferAsync(StablecoinTransferRequest request)
    {
        _logger.LogInformation("Executing USDT transfer: {Amount} on {Network} to {Address}", request.Amount, request.Network, request.ToAddress);
        
        // USDT is available on multiple networks - route based on request.Network
        var network = request.Network?.ToUpperInvariant() ?? "TRC20";
        
        if (!string.IsNullOrEmpty(_fireblockApiKey))
        {
            var assetId = network switch
            {
                "ERC20" => "USDT_ERC20",
                "TRC20" => "USDT_TRX",
                "BSC" or "BEP20" => "USDT_BSC",
                "POLYGON" => "USDT_POLYGON",
                "SOLANA" => "USDT_SOL",
                _ => "USDT_TRX"
            };
            
            var payload = new
            {
                assetId = assetId,
                source = new { type = "VAULT_ACCOUNT", id = request.SourceVaultId },
                destination = new { type = "ONE_TIME_ADDRESS", oneTimeAddress = new { address = request.ToAddress } },
                amount = request.Amount.ToString(),
                note = request.Memo ?? $"KoreNet USDT Transfer {DateTime.UtcNow:yyyyMMddHHmmss}"
            };
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_fireblockApiUrl}/transactions")
            {
                Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            };
            requestMessage.Headers.Add("X-API-Key", _fireblockApiKey);
            
            var response = await _httpClient.SendAsync(requestMessage);
            var responseContent = await response.Content.ReadAsStringAsync();
            
            if (!response.IsSuccessStatusCode)
            {
                throw new InvalidOperationException($"Fireblocks API error: {response.StatusCode} - {responseContent}");
            }
            
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
            var txId = result.GetProperty("id").GetString();
            var txHash = await PollFireblocksTransactionAsync(txId ?? "");
            
            return new StablecoinTransferResult
            {
                Success = true,
                TransactionHash = txHash,
                Network = network.ToLowerInvariant(),
                Amount = request.Amount,
                ToAddress = request.ToAddress,
                Timestamp = DateTime.UtcNow,
                Provider = "Fireblocks",
                TokenSymbol = "USDT"
            };
        }
        
        throw new InvalidOperationException(
            $"USDT transfer on {network} requires Fireblocks integration or network-specific pre-signed transaction. " +
            "Configure FIREBLOCKS_API_KEY environment variable.");
    }

    public async Task<StablecoinTransferResult> ExecuteUSDCTransferAsync(StablecoinTransferRequest request)
    {
        _logger.LogInformation("Executing USDC transfer: {Amount} on {Network} to {Address}", request.Amount, request.Network, request.ToAddress);
        
        var network = request.Network?.ToUpperInvariant() ?? "ERC20";
        
        if (!string.IsNullOrEmpty(_fireblockApiKey))
        {
            var assetId = network switch
            {
                "ERC20" or "ETHEREUM" => "USDC",
                "POLYGON" => "USDC_POLYGON",
                "SOLANA" => "USDC_SOL",
                "AVALANCHE" => "USDC_AVAX",
                _ => "USDC"
            };
            
            var payload = new
            {
                assetId = assetId,
                source = new { type = "VAULT_ACCOUNT", id = request.SourceVaultId },
                destination = new { type = "ONE_TIME_ADDRESS", oneTimeAddress = new { address = request.ToAddress } },
                amount = request.Amount.ToString(),
                note = request.Memo ?? $"KoreNet USDC Transfer {DateTime.UtcNow:yyyyMMddHHmmss}"
            };
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_fireblockApiUrl}/transactions")
            {
                Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            };
            requestMessage.Headers.Add("X-API-Key", _fireblockApiKey);
            
            var response = await _httpClient.SendAsync(requestMessage);
            var responseContent = await response.Content.ReadAsStringAsync();
            
            if (!response.IsSuccessStatusCode)
            {
                throw new InvalidOperationException($"Fireblocks API error: {response.StatusCode} - {responseContent}");
            }
            
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
            var txId = result.GetProperty("id").GetString();
            var txHash = await PollFireblocksTransactionAsync(txId ?? "");
            
            return new StablecoinTransferResult
            {
                Success = true,
                TransactionHash = txHash,
                Network = network.ToLowerInvariant(),
                Amount = request.Amount,
                ToAddress = request.ToAddress,
                Timestamp = DateTime.UtcNow,
                Provider = "Fireblocks",
                TokenSymbol = "USDC"
            };
        }
        
        throw new InvalidOperationException(
            $"USDC transfer on {network} requires Fireblocks integration. Configure FIREBLOCKS_API_KEY environment variable.");
    }

    public async Task<StablecoinTransferResult> ExecuteDAITransferAsync(StablecoinTransferRequest request)
    {
        _logger.LogInformation("Executing DAI transfer: {Amount} on {Network} to {Address}", request.Amount, request.Network, request.ToAddress);
        
        var network = request.Network?.ToUpperInvariant() ?? "ERC20";
        
        if (!string.IsNullOrEmpty(_fireblockApiKey))
        {
            var assetId = network switch
            {
                "ERC20" or "ETHEREUM" => "DAI",
                "POLYGON" => "DAI_POLYGON",
                _ => "DAI"
            };
            
            var payload = new
            {
                assetId = assetId,
                source = new { type = "VAULT_ACCOUNT", id = request.SourceVaultId },
                destination = new { type = "ONE_TIME_ADDRESS", oneTimeAddress = new { address = request.ToAddress } },
                amount = request.Amount.ToString(),
                note = request.Memo ?? $"KoreNet DAI Transfer {DateTime.UtcNow:yyyyMMddHHmmss}"
            };
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_fireblockApiUrl}/transactions")
            {
                Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            };
            requestMessage.Headers.Add("X-API-Key", _fireblockApiKey);
            
            var response = await _httpClient.SendAsync(requestMessage);
            var responseContent = await response.Content.ReadAsStringAsync();
            
            if (!response.IsSuccessStatusCode)
            {
                throw new InvalidOperationException($"Fireblocks API error: {response.StatusCode} - {responseContent}");
            }
            
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
            var txId = result.GetProperty("id").GetString();
            var txHash = await PollFireblocksTransactionAsync(txId ?? "");
            
            return new StablecoinTransferResult
            {
                Success = true,
                TransactionHash = txHash,
                Network = network.ToLowerInvariant(),
                Amount = request.Amount,
                ToAddress = request.ToAddress,
                Timestamp = DateTime.UtcNow,
                Provider = "Fireblocks",
                TokenSymbol = "DAI"
            };
        }
        
        throw new InvalidOperationException(
            $"DAI transfer on {network} requires Fireblocks integration. Configure FIREBLOCKS_API_KEY environment variable.");
    }

    public async Task<CBDCTransferResult> ExecuteCBDCTransferAsync(CBDCTransferRequest request)
    {
        _logger.LogInformation("Executing CBDC transfer: {Amount} {Currency} to {Account}", request.Amount, request.CBDCType, request.ToAccount);
        
        // CBDC transfers require integration with central bank APIs
        // These are typically not publicly available and require institutional agreements
        var centralBank = GetCentralBank(request.CBDCType);
        var cbdcApiUrl = _configuration[$"Blockchain:CBDC:{request.CBDCType}:ApiUrl"] ?? "";
        var cbdcApiKey = _configuration[$"Blockchain:CBDC:{request.CBDCType}:ApiKey"] ?? "";
        
        if (string.IsNullOrEmpty(cbdcApiUrl) || string.IsNullOrEmpty(cbdcApiKey))
        {
            throw new InvalidOperationException(
                $"CBDC transfer for {request.CBDCType} requires institutional API access from {centralBank}. " +
                $"Configure Blockchain:CBDC:{request.CBDCType}:ApiUrl and ApiKey in configuration.");
        }
        
        // Generic CBDC API call structure - actual implementation varies by central bank
        var payload = new
        {
            fromAccount = request.FromAccount,
            toAccount = request.ToAccount,
            amount = request.Amount,
            currency = request.CBDCType,
            reference = request.Reference ?? $"KORENET-{DateTime.UtcNow:yyyyMMddHHmmss}",
            memo = request.Memo
        };
        
        var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{cbdcApiUrl}/transfers")
        {
            Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
        };
        requestMessage.Headers.Add("Authorization", $"Bearer {cbdcApiKey}");
        
        var response = await _httpClient.SendAsync(requestMessage);
        var responseContent = await response.Content.ReadAsStringAsync();
        
        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError("CBDC API error: {StatusCode} - {Response}", response.StatusCode, responseContent);
            throw new InvalidOperationException($"CBDC API error from {centralBank}: {response.StatusCode} - {responseContent}");
        }
        
        var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
        var transferId = result.GetProperty("transferId").GetString();
        
        _logger.LogInformation("CBDC transfer successful. TransferId: {TransferId}", transferId);
        
        return new CBDCTransferResult
        {
            Success = true,
            TransferId = transferId ?? "",
            CBDCType = request.CBDCType,
            Amount = request.Amount,
            ToAccount = request.ToAccount,
            Timestamp = DateTime.UtcNow,
            CentralBank = centralBank
        };
    }

    private string GetCentralBank(string cbdcType)
    {
        return cbdcType switch
        {
            "Digital_Yuan" or "DCEP" or "eCNY" => "People's Bank of China",
            "Digital_Euro" => "European Central Bank",
            "Digital_Dollar" or "FedNow" => "Federal Reserve",
            "Digital_Pound" => "Bank of England",
            "Digital_Rand" or "eZAR" => "South African Reserve Bank",
            _ => "Central Bank"
        };
    }
}
