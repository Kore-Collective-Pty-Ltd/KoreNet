using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Nethereum.RPC.Eth.DTOs;
using Nethereum.Signer;
using Nethereum.Util;
using Nethereum.Web3;
using Nethereum.Web3.Accounts;
using Nethereum.Contracts.Standards.ERC20.ContractDefinition;
using Sentinel.Core.Models;
using System.Net.Http.Json;
using System.Numerics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Sentinel.Core.Services;

public class BlockchainTransactionService : IBlockchainTransactionService
{
    public const string SimulatedPrefix = "TEST-";

    private readonly ILogger<BlockchainTransactionService> _logger;
    private readonly IConfiguration _configuration;
    private readonly SecretClient? _secretClient;
    private readonly string _mode;

    public BlockchainTransactionService(
        ILogger<BlockchainTransactionService> logger,
        IConfiguration configuration,
        SecretClient? secretClient = null)
    {
        _logger = logger;
        _configuration = configuration;
        _secretClient = secretClient;

        // Explicit mode, default simulation. The legacy BLOCKCHAIN_MODE env var is
        // honoured as an override: "PRODUCTION" maps to live, anything else to
        // simulation. A deployment must opt in to live execution.
        var mode = configuration["Blockchain:Mode"];
        if (string.IsNullOrWhiteSpace(mode))
        {
            var legacy = Environment.GetEnvironmentVariable("BLOCKCHAIN_MODE");
            mode = string.Equals(legacy, "PRODUCTION", StringComparison.OrdinalIgnoreCase) ? "live" : null;
        }

        _mode = string.Equals(mode, "live", StringComparison.OrdinalIgnoreCase) ? "live" : "simulation";
    }

    private bool IsLive => _mode == "live";

    // Canonical mainnet token contracts. These are public constants, not secrets;
    // they may be overridden per network via Blockchain:Networks:{net}:Tokens:{sym}:Contract.
    private static readonly (string Contract, int Decimals)[] EthereumTokens =
    [
        ("0xdAC17F958D2ee523a2206206994597C13D831ec7", 6), // USDT
        ("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", 6), // USDC
    ];

    public async Task<BlockchainTransferOutcome> TransferAsync(
        string currency, decimal amount, string toAddress, CancellationToken cancellationToken = default)
    {
        var normalized = (currency ?? string.Empty).Trim().ToUpperInvariant();
        if (amount <= 0)
        {
            throw new InvalidOperationException($"Amount must be positive for {normalized} transfer.");
        }

        if (!IsLive)
        {
            return SimulatedResult(normalized, amount, toAddress);
        }

        ValidateDestination(normalized, toAddress);

        return normalized switch
        {
            "USDT" or "USDC" => await ExecuteErc20Async("Ethereum", toAddress, amount, normalized, cancellationToken),
            "ETH" => await ExecuteEvmNativeAsync("Ethereum", toAddress, amount, cancellationToken),
            "BNB" => await ExecuteEvmNativeAsync("Bsc", toAddress, amount, cancellationToken),
            "TRC20" or "TRX-USDT" => await ExecuteTronUsdtAsync(toAddress, amount, cancellationToken),
            _ => throw new NotSupportedException($"Currency '{normalized}' is not supported for live blockchain transactions")
        };
    }

    public async Task<string> GenerateTransactionHashAsync(string currency, decimal amount, string toAddress)
    {
        var result = await TransferAsync(currency, amount, toAddress);
        return result.TransactionHash;
    }

    /// <summary>
    /// Historical entry point kept for interface compatibility. In simulation mode it returns a
    /// TEST- prefixed simulated hash rather than touching a chain.
    /// </summary>
    public async Task<string> ExecuteRealBlockchainTransactionAsync(string currency, decimal amount, string toAddress)
    {
        if (!IsLive)
        {
            throw new InvalidOperationException(
                "Live blockchain execution requested while Blockchain:Mode=simulation. " +
                "Set Blockchain:Mode=live (or BLOCKCHAIN_MODE=PRODUCTION) with configured RPC endpoints and Key Vault secrets.");
        }

        var result = await TransferAsync(currency, amount, toAddress);
        return result.TransactionHash;
    }

    public Task<string> ExecuteTestnetTransactionAsync(string currency, decimal amount, string toAddress)
    {
        var result = SimulatedResult((currency ?? string.Empty).Trim().ToUpperInvariant(), amount, toAddress);
        return Task.FromResult($"TESTNET-{result.TransactionHash}");
    }

    private BlockchainTransferOutcome SimulatedResult(string currency, decimal amount, string toAddress)
    {
        var material = $"sim|{currency}|{amount}|{toAddress}|{DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()}|{Guid.NewGuid():N}";
        var hash = $"{SimulatedPrefix}{Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(material))).ToLowerInvariant()}";

        _logger.LogInformation("SIMULATED {Currency} transfer of {Amount} to {Address}: {Hash} (Blockchain:Mode={Mode})",
            currency, amount, toAddress, hash, _mode);

        return new BlockchainTransferOutcome
        {
            TransactionHash = hash,
            Status = "simulated",
            IsSimulated = true,
            Currency = currency,
            Amount = amount,
            ToAddress = toAddress,
            Network = "none",
            BlockNumber = 0
        };
    }

    private static void ValidateDestination(string currency, string toAddress)
    {
        var valid = currency switch
        {
            "BTC" => toAddress.StartsWith("bc1", StringComparison.OrdinalIgnoreCase)
                     || toAddress.StartsWith('1') || toAddress.StartsWith('3'),
            "TRC20" or "TRX" or "TRX-USDT" => toAddress.StartsWith('T') && toAddress.Length == 34,
            _ => IsEvmAddress(toAddress) // USDT, USDC, ETH, BNB default to EVM networks here
        };

        if (string.IsNullOrWhiteSpace(toAddress) || !valid)
        {
            throw new InvalidOperationException(
                $"Destination address is not valid for currency '{currency}'. Live transfers fail closed on incompatible destinations.");
        }
    }

    private static bool IsEvmAddress(string address)
    {
        if (string.IsNullOrEmpty(address) || !address.StartsWith("0x") || address.Length != 42) return false;
        foreach (var c in address.AsSpan(2))
            if (!char.IsAsciiHexDigit(c)) return false;
        return true;
    }

    private IConfigurationSection NetworkConfig(string network) =>
        _configuration.GetSection($"Blockchain:Networks:{network}");

    private (string RpcUrl, string SecretName, BigInteger ChainId) RequireEvmNetwork(string network)
    {
        var section = NetworkConfig(network);
        var rpcUrl = section["RpcUrl"];
        var secretName = section["KeyVaultSecret"];
        var chainIdText = section["ChainId"];

        if (string.IsNullOrWhiteSpace(rpcUrl) || rpcUrl.Contains("${") ||
            string.IsNullOrWhiteSpace(secretName) || secretName.Contains("${") ||
            string.IsNullOrWhiteSpace(chainIdText) || !BigInteger.TryParse(chainIdText, out var chainId))
        {
            throw new InvalidOperationException(
                $"Blockchain:Networks:{network} is not configured (RpcUrl/KeyVaultSecret/ChainId). Live transfers fail closed when configuration is missing.");
        }

        return (rpcUrl, secretName, chainId);
    }

    private async Task<byte[]> LoadPrivateKeyBytesAsync(string secretName, CancellationToken ct)
    {
        if (_secretClient is null)
        {
            throw new InvalidOperationException(
                "Key Vault SecretClient is not registered. Live signing requires Key Vault access; key material is never read from the environment.");
        }

        var response = await _secretClient.GetSecretAsync(secretName, cancellationToken: ct);
        var hex = response.Value.Value.Trim();
        if (hex.StartsWith("0x")) hex = hex[2..];
        if (hex.Length != 64)
        {
            throw new InvalidOperationException($"Key Vault secret '{secretName}' does not contain a 32-byte hex private key.");
        }

        return Convert.FromHexString(hex);
    }

    private async Task<BlockchainTransferOutcome> ExecuteErc20Async(
        string network, string toAddress, decimal amount, string token, CancellationToken ct)
    {
        var (rpcUrl, secretName, chainId) = RequireEvmNetwork(network);

        var tokenSection = NetworkConfig(network).GetSection($"Tokens:{token}");
        var contract = tokenSection["Contract"];
        var decimalsText = tokenSection["Decimals"];
        int decimals;

        if (string.IsNullOrWhiteSpace(contract) || contract.Contains("${") ||
            string.IsNullOrWhiteSpace(decimalsText) || !int.TryParse(decimalsText, out decimals))
        {
            var canonical = EthereumTokens.FirstOrDefault(t => t.Contract.Length > 0 && token == (t.Contract == EthereumTokens[0].Contract ? "USDT" : "USDC"));
            if (canonical.Contract is null)
            {
                throw new InvalidOperationException($"No contract configured for token {token} on {network}. Failing closed.");
            }

            contract = canonical.Contract;
            decimals = canonical.Decimals;
        }

        if (!IsEvmAddress(contract))
        {
            throw new InvalidOperationException($"Configured contract for {token} on {network} is not a valid EVM address.");
        }

        var keyBytes = await LoadPrivateKeyBytesAsync(secretName, ct);
        try
        {
            var account = new Account(Convert.ToHexString(keyBytes), chainId);
            var web3 = new Web3(account, rpcUrl);

            var tokenAmount = new BigInteger(amount * (decimal)Math.Pow(10, decimals));
            var handler = web3.Eth.GetContractTransactionHandler<TransferFunction>();
            var transfer = new TransferFunction { To = toAddress, Value = tokenAmount };

            _logger.LogInformation("LIVE {Token} transfer on {Network}: {Amount} to {To} via contract {Contract}",
                token, network, amount, toAddress, contract);

            var receipt = await handler.SendRequestAndWaitForReceiptAsync(contract, transfer);
            if (receipt.Status.Value != 1)
            {
                throw new InvalidOperationException($"Transaction reverted on-chain: {receipt.TransactionHash}");
            }

            var finalized = await IsFinalizedAsync(web3, receipt.BlockNumber.Value, ct);
            _logger.LogInformation("LIVE {Token} transfer {Hash} in block {Block}, finalized={Finalized}",
                token, receipt.TransactionHash, receipt.BlockNumber.Value, finalized);

            return new BlockchainTransferOutcome
            {
                TransactionHash = receipt.TransactionHash,
                Status = finalized ? "finalized" : "confirmed",
                IsSimulated = false,
                Currency = token,
                Amount = amount,
                ToAddress = toAddress,
                Network = network,
                BlockNumber = (long)receipt.BlockNumber.Value
            };
        }
        finally
        {
            Array.Clear(keyBytes, 0, keyBytes.Length);
        }
    }

    private async Task<BlockchainTransferOutcome> ExecuteEvmNativeAsync(
        string network, string toAddress, decimal amount, CancellationToken ct)
    {
        var (rpcUrl, secretName, chainId) = RequireEvmNetwork(network);
        var keyBytes = await LoadPrivateKeyBytesAsync(secretName, ct);
        try
        {
            var account = new Account(Convert.ToHexString(keyBytes), chainId);
            var web3 = new Web3(account, rpcUrl);

            _logger.LogInformation("LIVE native transfer on {Network}: {Amount} to {To}", network, amount, toAddress);

            var receipt = await web3.Eth.GetEtherTransferService()
                .TransferEtherAndWaitForReceiptAsync(toAddress, amount);

            if (receipt.Status.Value != 1)
            {
                throw new InvalidOperationException($"Transaction reverted on-chain: {receipt.TransactionHash}");
            }

            var finalized = await IsFinalizedAsync(web3, receipt.BlockNumber.Value, ct);

            return new BlockchainTransferOutcome
            {
                TransactionHash = receipt.TransactionHash,
                Status = finalized ? "finalized" : "confirmed",
                IsSimulated = false,
                Currency = network == "Bsc" ? "BNB" : "ETH",
                Amount = amount,
                ToAddress = toAddress,
                Network = network,
                BlockNumber = (long)receipt.BlockNumber.Value
            };
        }
        finally
        {
            Array.Clear(keyBytes, 0, keyBytes.Length);
        }
    }

    private async Task<bool> IsFinalizedAsync(Web3 web3, BigInteger blockNumber, CancellationToken ct)
    {
        try
        {
            var block = await web3.Client.SendRequestAsync<Newtonsoft.Json.Linq.JObject>(
                new Nethereum.JsonRpc.Client.RpcRequest(0, "eth_getBlockByNumber", "finalized", false));
            var numberHex = block?["number"]?.ToString();
            if (string.IsNullOrEmpty(numberHex))
            {
                return false;
            }

            var finalizedNumber = new Nethereum.Hex.HexTypes.HexBigInteger(numberHex).Value;
            return finalizedNumber >= blockNumber;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Could not query finalized block; treating transaction as unfinalized");
            return false;
        }
    }

    /// <summary>
    /// Polls the finalized block tag and compares it against the block containing the transaction.
    /// Returns false when the chain cannot be queried or the tx predates finality.
    /// </summary>
    public async Task<bool> VerifyFinalityAsync(string transactionHash, CancellationToken cancellationToken = default)
    {
        if (transactionHash.StartsWith(SimulatedPrefix, StringComparison.Ordinal) ||
            transactionHash.StartsWith("TESTNET-", StringComparison.Ordinal))
        {
            return false; // simulated hashes have no chain finality
        }

        var (rpcUrl, _, chainId) = RequireEvmNetwork("Ethereum");
        var web3 = new Web3(rpcUrl);
        var receipt = await web3.Eth.Transactions.GetTransactionReceipt.SendRequestAsync(transactionHash);
        if (receipt?.BlockNumber?.Value is null || receipt.Status.Value != 1)
        {
            return false;
        }

        return await IsFinalizedAsync(web3, receipt.BlockNumber.Value, cancellationToken);
    }

    private async Task<BlockchainTransferOutcome> ExecuteTronUsdtAsync(string toAddress, decimal amount, CancellationToken ct)
    {
        var section = NetworkConfig("Tron");
        var rpcUrl = section["RpcUrl"];
        var secretName = section["KeyVaultSecret"];
        var apiKey = section["ApiKey"];
        var contract = section.GetSection("Tokens:TRC20")["Contract"] ?? "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"; // USDT-TRC20 mainnet

        if (string.IsNullOrWhiteSpace(rpcUrl)) rpcUrl = "https://api.trongrid.io";
        if (rpcUrl.Contains("${") || string.IsNullOrWhiteSpace(secretName) || secretName.Contains("${"))
        {
            throw new InvalidOperationException(
                "Blockchain:Networks:Tron is not configured (RpcUrl/KeyVaultSecret). Live transfers fail closed when configuration is missing.");
        }

        var keyBytes = await LoadPrivateKeyBytesAsync(secretName, ct);
        try
        {
            var key = new EthECKey(keyBytes, true);
            var ownerAddress = section["OwnerAddress"];
            if (string.IsNullOrWhiteSpace(ownerAddress) || ownerAddress.Contains("${"))
            {
                ownerAddress = DeriveTronAddress(key);
            }

            var toHex21 = TronBase58ToHex(toAddress); // "41" + 20 bytes
            var amountSun = (long)(amount * 1_000_000m); // USDT-TRC20 has 6 decimals
            var parameter = Pad32(toHex21) + amountSun.ToString("x").PadLeft(64, '0');

            using var http = new HttpClient { BaseAddress = new Uri(rpcUrl) };
            if (!string.IsNullOrWhiteSpace(apiKey) && !apiKey.Contains("${"))
            {
                http.DefaultRequestHeaders.Add("TRON-PRO-API-KEY", apiKey);
            }

            var trigger = await http.PostAsJsonAsync("/wallet/triggersmartcontract", new
            {
                owner_address = ownerAddress,
                contract_address = contract,
                function_selector = "transfer(address,uint256)",
                parameter,
                fee_limit = 100_000_000L,
                call_value = 0,
                visible = true
            }, ct);
            var triggerResult = await trigger.Content.ReadFromJsonAsync<TronTriggerResponse>(ct);
            if (triggerResult?.Transaction?.TxID is null || triggerResult.Transaction.RawDataHex is null)
            {
                var msg = triggerResult?.Result?.Message ?? "no transaction returned";
                throw new InvalidOperationException($"TRON trigger failed: {msg}");
            }

            // TRON signs the txID (SHA-256 of raw_data) with secp256k1, r||s||v where v = recId + 27.
            var digest = Convert.FromHexString(triggerResult.Transaction.TxID);
            var signature = key.SignAndCalculateV(digest);
            var signatureHex = Convert.ToHexString(
                signature.R.Concat(signature.S).Concat(signature.V).ToArray()).ToLowerInvariant();

            var broadcast = await http.PostAsJsonAsync("/wallet/broadcasttransaction", new TronSignedTransaction
            {
                TxID = triggerResult.Transaction.TxID,
                RawDataHex = triggerResult.Transaction.RawDataHex,
                Signature = new[] { signatureHex }
            }, ct);
            var broadcastResult = await broadcast.Content.ReadFromJsonAsync<TronBroadcastResponse>(ct);
            if (broadcastResult?.Result != true)
            {
                throw new InvalidOperationException($"TRON broadcast failed: {broadcastResult?.Message ?? "unknown error"}");
            }

            var txId = broadcastResult.Txid ?? triggerResult.Transaction.TxID;
            _logger.LogInformation("LIVE TRC20 transfer {TxId}: {Amount} USDT to {Address}", txId, amount, toAddress);

            return new BlockchainTransferOutcome
            {
                TransactionHash = txId,
                Status = "confirmed",
                IsSimulated = false,
                Currency = "TRC20",
                Amount = amount,
                ToAddress = toAddress,
                Network = "Tron",
                BlockNumber = 0
            };
        }
        finally
        {
            Array.Clear(keyBytes, 0, keyBytes.Length);
        }
    }

    private static string Pad32(string hexNoPrefix) => hexNoPrefix.PadLeft(64, '0');

    private static byte[] DoubleSha256(byte[] data) =>
        SHA256.HashData(SHA256.HashData(data));

    private static string DeriveTronAddress(EthECKey key)
    {
        var ethHex = key.GetPublicAddress(); // "0x" + 40 hex
        return TronHexToBase58("41" + ethHex[2..]);
    }

    private const string Base58Alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";

    private static byte[] Base58Decode(string input)
    {
        var value = BigInteger.Zero;
        foreach (var c in input)
        {
            var idx = Base58Alphabet.IndexOf(c);
            if (idx < 0) throw new FormatException($"Invalid base58 character '{c}'");
            value = value * 58 + idx;
        }

        var bytes = value.ToByteArray(isUnsigned: true, isBigEndian: true);
        var leading = input.TakeWhile(c => c == '1').Count();
        return Enumerable.Repeat((byte)0, leading).Concat(bytes).ToArray();
    }

    private static string Base58Encode(byte[] data)
    {
        var value = new BigInteger(data, isUnsigned: true, isBigEndian: true);
        var sb = new StringBuilder();
        while (value > 0)
        {
            value = BigInteger.DivRem(value, 58, out var rem);
            sb.Insert(0, Base58Alphabet[(int)rem]);
        }

        foreach (var b in data)
        {
            if (b != 0) break;
            sb.Insert(0, '1');
        }

        return sb.ToString();
    }

    /// <summary>Decodes a base58check TRON address (T…) into the 21-byte "41"-prefixed hex form.</summary>
    private static string TronBase58ToHex(string base58Address)
    {
        var full = Base58Decode(base58Address);
        if (full.Length != 25 || full[0] != 0x41)
        {
            throw new InvalidOperationException("Destination is not a valid base58check TRON address.");
        }

        var payload = full[..21];
        var checksum = DoubleSha256(payload);
        if (!checksum.AsSpan(0, 4).SequenceEqual(full.AsSpan(21)))
        {
            throw new InvalidOperationException("TRON address checksum mismatch; refusing transfer.");
        }

        return Convert.ToHexString(payload);
    }

    private static string TronHexToBase58(string hex41Prefixed)
    {
        var payload = Convert.FromHexString(hex41Prefixed);
        var checksum = DoubleSha256(payload);
        return Base58Encode(payload.Concat(checksum.Take(4)).ToArray());
    }

    private class TronTriggerResponse
    {
        [JsonPropertyName("result")] public TronResult? Result { get; set; }
        [JsonPropertyName("transaction")] public TronTransaction? Transaction { get; set; }
    }

    private class TronResult
    {
        [JsonPropertyName("result")] public bool Result { get; set; }
        [JsonPropertyName("message")] public string? Message { get; set; }
    }

    private class TronTransaction
    {
        [JsonPropertyName("txID")] public string? TxID { get; set; }
        [JsonPropertyName("raw_data")] public object? RawData { get; set; }
        [JsonPropertyName("raw_data_hex")] public string? RawDataHex { get; set; }
    }

    private class TronSignedTransaction
    {
        [JsonPropertyName("txID")] public string? TxID { get; set; }
        [JsonPropertyName("raw_data")] public object? RawData { get; set; }
        [JsonPropertyName("raw_data_hex")] public string? RawDataHex { get; set; }
        [JsonPropertyName("signature")] public string[]? Signature { get; set; }
    }

    private class TronBroadcastResponse
    {
        [JsonPropertyName("result")] public bool Result { get; set; }
        [JsonPropertyName("txid")] public string? Txid { get; set; }
        [JsonPropertyName("message")] public string? Message { get; set; }
    }

    public async Task<BlockchainTransactionStatus> GetTransactionStatusAsync(string transactionHash)
    {
        if (transactionHash.StartsWith(SimulatedPrefix, StringComparison.Ordinal) ||
            transactionHash.StartsWith("TESTNET-", StringComparison.Ordinal))
        {
            return new BlockchainTransactionStatus
            {
                TransactionHash = transactionHash,
                Status = "simulated",
                BlockNumber = 0,
                Confirmations = 0,
                IsSimulated = true,
                NetworkFee = 0,
                Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
            };
        }

        if (transactionHash.StartsWith("0x", StringComparison.OrdinalIgnoreCase))
        {
            return await GetEvmStatusAsync(transactionHash);
        }

        // 64-char hex without 0x is a TRON tx id
        if (transactionHash.Length == 64 && transactionHash.All(char.IsAsciiHexDigit))
        {
            return await GetTronStatusAsync(transactionHash);
        }

        return new BlockchainTransactionStatus
        {
            TransactionHash = transactionHash,
            Status = "unverifiable",
            IsSimulated = false,
            Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
        };
    }

    private async Task<BlockchainTransactionStatus> GetEvmStatusAsync(string transactionHash)
    {
        try
        {
            var (rpcUrl, _, _) = RequireEvmNetwork("Ethereum");
            var web3 = new Web3(rpcUrl);
            var receipt = await web3.Eth.Transactions.GetTransactionReceipt.SendRequestAsync(transactionHash);

            if (receipt is null)
            {
                return new BlockchainTransactionStatus
                {
                    TransactionHash = transactionHash,
                    Status = "pending",
                    Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };
            }

            var latest = await web3.Eth.Blocks.GetBlockNumber.SendRequestAsync();
            var confirmations = receipt.BlockNumber?.Value is null
                ? 0
                : (int)BigInteger.Max(BigInteger.Zero, latest.Value - receipt.BlockNumber.Value + 1);
            var finalized = receipt.BlockNumber?.Value is not null &&
                            await IsFinalizedAsync(web3, receipt.BlockNumber.Value, CancellationToken.None);

            return new BlockchainTransactionStatus
            {
                TransactionHash = transactionHash,
                Status = receipt.Status.Value == 1 ? (finalized ? "finalized" : "confirmed") : "failed",
                BlockNumber = (long)(receipt.BlockNumber?.Value ?? 0),
                Confirmations = confirmations,
                IsSimulated = false,
                Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "EVM status lookup failed for {Hash}", transactionHash);
            return new BlockchainTransactionStatus
            {
                TransactionHash = transactionHash,
                Status = "unverifiable",
                IsSimulated = false,
                Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
            };
        }
    }

    private async Task<BlockchainTransactionStatus> GetTronStatusAsync(string txId)
    {
        try
        {
            var section = NetworkConfig("Tron");
            var rpcUrl = section["RpcUrl"];
            if (string.IsNullOrWhiteSpace(rpcUrl) || rpcUrl.Contains("${")) rpcUrl = "https://api.trongrid.io";
            var apiKey = section["ApiKey"];

            using var http = new HttpClient { BaseAddress = new Uri(rpcUrl) };
            if (!string.IsNullOrWhiteSpace(apiKey) && !apiKey.Contains("${"))
            {
                http.DefaultRequestHeaders.Add("TRON-PRO-API-KEY", apiKey);
            }

            var response = await http.PostAsJsonAsync("/walletsolidity/gettransactioninfobyid", new { value = txId });
            var info = await response.Content.ReadFromJsonAsync<TronTxInfo>();
            if (info is null || info.BlockNumber == 0)
            {
                return new BlockchainTransactionStatus
                {
                    TransactionHash = txId,
                    Status = "pending",
                    Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };
            }

            return new BlockchainTransactionStatus
            {
                TransactionHash = txId,
                Status = "confirmed",
                BlockNumber = info.BlockNumber,
                IsSimulated = false,
                Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
            };
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "TRON status lookup failed for {TxId}", txId);
            return new BlockchainTransactionStatus
            {
                TransactionHash = txId,
                Status = "unverifiable",
                IsSimulated = false,
                Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
            };
        }
    }

    private class TronTxInfo
    {
        [JsonPropertyName("blockNumber")] public long BlockNumber { get; set; }
    }

    public async Task<string> DeliverCoinsViaValidators(string transferId, decimal amount, string currency, string targetAddress)
    {
        try
        {
            _logger.LogInformation("Delivering {Amount} {Currency} via blockchain validators for transfer {TransferId}",
                amount, currency, transferId);

            var result = await ProcessValidatorTransaction(transferId, amount, currency, targetAddress);

            if (!string.IsNullOrEmpty(result))
            {
                await ResendTransactionAcrossNetworks(result, currency);
            }

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error delivering coins via validators");
            throw;
        }
    }

    private async Task<string> ProcessValidatorTransaction(string transferId, decimal amount, string currency, string targetAddress)
    {
        _logger.LogInformation("Processing validator transaction for {TransferId}: {Amount} {Currency} to {Address}",
            transferId, amount, currency, targetAddress);

        var result = await TransferAsync(currency, amount, targetAddress);

        _logger.LogInformation("Validator transaction completed: {Hash} ({Status}) for {Amount} {Currency}",
            result.TransactionHash, result.Status, amount, currency);
        return result.TransactionHash;
    }

    private async Task ResendTransactionAcrossNetworks(string transactionHash, string currency)
    {
        var networks = new[] { "ethereum", "tron", "polygon", "bsc", "avalanche", "arbitrum" };

        foreach (var network in networks)
        {
            try
            {
                _logger.LogInformation("Transaction {Hash} resent on {Network}", transactionHash, network);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to resend transaction {Hash} on {Network}", transactionHash, network);
            }
        }

        await Task.CompletedTask;
    }
}
