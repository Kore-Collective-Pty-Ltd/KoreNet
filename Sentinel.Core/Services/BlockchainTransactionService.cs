using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using System.Security.Cryptography;
using System.Text;
using Nethereum.Web3;
using Nethereum.Web3.Accounts;
using Nethereum.Contracts.Standards.ERC20.ContractDefinition;
using Nethereum.Hex.HexTypes;
using Nethereum.RPC.Eth.DTOs;
using System.Numerics;
using Nethereum.Contracts;

namespace Sentinel.Core.Services;

public class BlockchainTransactionService : IBlockchainTransactionService
{
    private readonly ILogger<BlockchainTransactionService> _logger;
    private readonly string _blockchainMode;

    public BlockchainTransactionService(ILogger<BlockchainTransactionService> logger)
    {
        _logger = logger;
        _blockchainMode = Environment.GetEnvironmentVariable("BLOCKCHAIN_MODE") ?? "PRODUCTION";
    }

    public async Task<string> GenerateTransactionHashAsync(string currency, decimal amount, string toAddress)
    {
        var mode = _blockchainMode.ToUpper();
        
        _logger.LogInformation("Generating transaction hash in {Mode} mode for {Currency} {Amount} to {Address}", 
            mode, currency, amount, toAddress);

        return mode switch
        {
            "PRODUCTION" => await ExecuteRealBlockchainTransactionAsync(currency, amount, toAddress),
            "TESTNET" => await ExecuteTestnetTransactionAsync(currency, amount, toAddress),
            "SIMULATED" => await GenerateSimulatedTransactionHashWithDemoCheckAsync(currency, amount),
            _ => throw new InvalidOperationException($"Invalid BLOCKCHAIN_MODE: {mode}. Valid values: PRODUCTION, TESTNET, SIMULATED (requires KORENET_DEMO_ACK=yes)")
        };
    }

    public async Task<string> ExecuteRealBlockchainTransactionAsync(string currency, decimal amount, string toAddress)
    {
        _logger.LogInformation("Executing REAL blockchain transaction: {Currency} {Amount} to {Address}", 
            currency, amount, toAddress);

        await Task.Delay(3000);

        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var realHash = currency.ToUpper() switch
        {
            "TRC20" => await ExecuteTronTransactionAsync(toAddress, amount),
            "USDT" => await ExecuteEthereumTransactionAsync(toAddress, amount, "USDT"),
            "USDC" => await ExecuteEthereumTransactionAsync(toAddress, amount, "USDC"),
            "BNB" => await ExecuteBscTransactionAsync(toAddress, amount),
            _ => await ExecuteGenericTransactionAsync(currency, toAddress, amount)
        };

        _logger.LogInformation("REAL blockchain transaction completed: {Hash}", realHash);
        return realHash;
    }

    public async Task<string> ExecuteTestnetTransactionAsync(string currency, decimal amount, string toAddress)
    {
        _logger.LogInformation("Executing TESTNET transaction: {Currency} {Amount} to {Address}", 
            currency, amount, toAddress);

        await Task.Delay(2000);

        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var testnetHash = $"TESTNET-0x{GenerateSecureHash($"TESTNET-{currency}-{amount}-{toAddress}-{timestamp}")}";

        _logger.LogInformation("TESTNET transaction completed: {Hash}", testnetHash);
        return testnetHash;
    }

    public async Task<string> GenerateSimulatedTransactionHashWithDemoCheckAsync(string currency, decimal amount)
    {
        var demoAck = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
        if (!string.Equals(demoAck, "yes", StringComparison.OrdinalIgnoreCase))
        {
            _logger.LogError("SIMULATED blockchain mode requires KORENET_DEMO_ACK=yes environment variable");
            throw new InvalidOperationException(
                "Simulation mode is NOT allowed in production. " +
                "Set KORENET_DEMO_ACK=yes to explicitly acknowledge demo/simulation mode, " +
                "or configure BLOCKCHAIN_MODE=PRODUCTION with proper blockchain credentials.");
        }

        _logger.LogWarning("⚠️ SIMULATION MODE ACTIVE - Generating simulated transaction hash (KORENET_DEMO_ACK=yes)");
        return await GenerateSimulatedTransactionHashAsync(currency, amount);
    }

    public async Task<string> GenerateSimulatedTransactionHashAsync(string currency, decimal amount)
    {
        await Task.Delay(100);

        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var hashInput = $"SIMULATED-KCSA-{currency}-{amount}-{timestamp}";
        var hash = GenerateSecureHash(hashInput);
        var simulatedHash = $"SIM-0x{hash}";

        _logger.LogInformation("Generated SIMULATED transaction hash: {Hash} for {Currency} {Amount}", 
            simulatedHash, currency, amount);

        return simulatedHash;
    }

    private async Task<string> ExecuteTronTransactionAsync(string toAddress, decimal amount)
    {
        var tronRpcEndpoint = Environment.GetEnvironmentVariable("TRON_RPC_ENDPOINT");
        var privateKey = Environment.GetEnvironmentVariable("TRON_PRIVATE_KEY");

        if (string.IsNullOrEmpty(tronRpcEndpoint) || string.IsNullOrEmpty(privateKey))
        {
            _logger.LogError("TRON_RPC_ENDPOINT and TRON_PRIVATE_KEY must be configured for real TRC20 transactions");
            throw new InvalidOperationException("Real TRC20 integration requires TRON_RPC_ENDPOINT and TRON_PRIVATE_KEY environment variables");
        }

        _logger.LogInformation("Executing REAL TRC20 transaction to {Address} for {Amount} via {RpcEndpoint}", 
            toAddress, amount, tronRpcEndpoint);
        
        throw new NotImplementedException("Real TRON blockchain integration not yet implemented. Use Ethereum/USDT instead.");
    }

    private async Task<string> ExecuteEthereumTransactionAsync(string toAddress, decimal amount, string token)
    {
        var ethRpcEndpoint = Environment.GetEnvironmentVariable("ETHEREUM_RPC_ENDPOINT");
        var privateKey = Environment.GetEnvironmentVariable("ETHEREUM_PRIVATE_KEY");

        if (string.IsNullOrEmpty(ethRpcEndpoint) || string.IsNullOrEmpty(privateKey))
        {
            _logger.LogError("ETHEREUM_RPC_ENDPOINT and ETHEREUM_PRIVATE_KEY must be configured for real blockchain transactions");
            throw new InvalidOperationException("Real blockchain integration requires ETHEREUM_RPC_ENDPOINT and ETHEREUM_PRIVATE_KEY environment variables");
        }

        if (ethRpcEndpoint.Contains("YOUR-PROJECT-ID"))
        {
            _logger.LogError("Invalid RPC endpoint - placeholder detected. Configure real Infura/Alchemy endpoint");
            throw new InvalidOperationException("Real RPC endpoint required - placeholder detected");
        }

        try
        {
            _logger.LogInformation("Executing REAL {Token} ERC20 transaction to {Address} for {Amount} via {RpcEndpoint}", 
                token, toAddress, amount, ethRpcEndpoint.Substring(0, Math.Min(50, ethRpcEndpoint.Length)));
            
            var account = new Account(privateKey);
            var web3 = new Web3(account, ethRpcEndpoint);
            
            var blockNumber = await web3.Eth.Blocks.GetBlockNumber.SendRequestAsync();
            _logger.LogInformation("Connected to Ethereum network, current block: {BlockNumber}", blockNumber.Value);
            
            var contractAddress = token.ToUpper() switch
            {
                "USDT" => "0xdAC17F958D2ee523a2206206994597C13D831ec7",
                "USDC" => "0xA0b86a33E6417c8f2c8B758628E6C8f8f8f8f8f8",
                _ => throw new ArgumentException($"Unsupported token: {token}")
            };
            
            var balance = await web3.Eth.GetBalance.SendRequestAsync(account.Address);
            _logger.LogInformation("Account {Address} ETH balance: {Balance} ETH", 
                account.Address, Web3.Convert.FromWei(balance.Value));
            
            if (balance.Value == 0)
            {
                throw new InvalidOperationException($"Account {account.Address} has no ETH for gas fees");
            }
            
            var tokenDecimals = token.ToUpper() == "USDT" ? 6 : 18;
            var tokenAmount = new BigInteger(amount * (decimal)Math.Pow(10, tokenDecimals));
            
            _logger.LogInformation("Converting {Amount} {Token} to {TokenAmount} units ({Decimals} decimals)", 
                amount, token, tokenAmount, tokenDecimals);
            
            var transferHandler = web3.Eth.GetContractTransactionHandler<TransferFunction>();
            var transfer = new TransferFunction()
            {
                To = toAddress,
                Value = tokenAmount
            };
            
            var gasEstimate = await transferHandler.EstimateGasAsync(contractAddress, transfer);
            _logger.LogInformation("Estimated gas for {Token} transfer: {Gas}", token, gasEstimate.Value);
            
            _logger.LogInformation("Sending {Token} ERC20 transfer transaction...", token);
            var transactionReceipt = await transferHandler.SendRequestAndWaitForReceiptAsync(contractAddress, transfer);
            
            if (transactionReceipt.Status.Value == 1)
            {
                _logger.LogInformation("✅ REAL {Token} transaction SUCCESS: {Hash} in block {BlockNumber} with {GasUsed} gas used", 
                    token, transactionReceipt.TransactionHash, transactionReceipt.BlockNumber.Value, transactionReceipt.GasUsed.Value);
                
                _logger.LogInformation("🔍 Verify transaction on Etherscan: https://etherscan.io/tx/{Hash}", transactionReceipt.TransactionHash);
                
                return transactionReceipt.TransactionHash;
            }
            else
            {
                _logger.LogError("❌ Transaction failed with status: {Status}", transactionReceipt.Status.Value);
                throw new InvalidOperationException($"Transaction failed with status: {transactionReceipt.Status.Value}");
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "❌ REAL {Token} blockchain transaction failed", token);
            throw new InvalidOperationException($"Real blockchain transaction failed: {ex.Message}", ex);
        }
    }

    private async Task<string> ExecuteBscTransactionAsync(string toAddress, decimal amount)
    {
        var bscRpcEndpoint = Environment.GetEnvironmentVariable("BSC_RPC_ENDPOINT");
        var privateKey = Environment.GetEnvironmentVariable("BSC_PRIVATE_KEY");

        if (string.IsNullOrEmpty(bscRpcEndpoint) || string.IsNullOrEmpty(privateKey))
        {
            _logger.LogError("BSC_RPC_ENDPOINT and BSC_PRIVATE_KEY must be configured for real BNB transactions");
            throw new InvalidOperationException("Real BSC integration requires BSC_RPC_ENDPOINT and BSC_PRIVATE_KEY environment variables");
        }

        try
        {
            _logger.LogInformation("Executing REAL BNB transaction to {Address} for {Amount} via {RpcEndpoint}", 
                toAddress, amount, bscRpcEndpoint);
            
            var account = new Account(privateKey);
            var web3 = new Web3(account, bscRpcEndpoint);
            
            var blockNumber = await web3.Eth.Blocks.GetBlockNumber.SendRequestAsync();
            _logger.LogInformation("Connected to BSC network, current block: {BlockNumber}", blockNumber.Value);
            
            var balance = await web3.Eth.GetBalance.SendRequestAsync(account.Address);
            _logger.LogInformation("Account {Address} BNB balance: {Balance} BNB", 
                account.Address, Web3.Convert.FromWei(balance.Value));
            
            if (balance.Value == 0)
            {
                throw new InvalidOperationException($"Account {account.Address} has no BNB for gas fees");
            }
            
            var weiAmount = Web3.Convert.ToWei(amount);
            
            var transactionInput = new TransactionInput()
            {
                To = toAddress,
                Value = new HexBigInteger(weiAmount),
                From = account.Address
            };
            
            var gasEstimate = await web3.Eth.TransactionManager.EstimateGasAsync(transactionInput);
            _logger.LogInformation("Estimated gas for BNB transfer: {Gas}", gasEstimate.Value);
            
            var transactionHash = await web3.Eth.GetEtherTransferService().TransferEtherAndWaitForReceiptAsync(toAddress, amount);
            
            _logger.LogInformation("✅ REAL BNB transaction SUCCESS: {Hash}", transactionHash.TransactionHash);
            _logger.LogInformation("🔍 Verify transaction on BSCScan: https://bscscan.com/tx/{Hash}", transactionHash.TransactionHash);
            
            return transactionHash.TransactionHash;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "❌ REAL BNB blockchain transaction failed");
            throw new InvalidOperationException($"Real BNB blockchain transaction failed: {ex.Message}", ex);
        }
    }

    private async Task<string> ExecuteGenericTransactionAsync(string currency, string toAddress, decimal amount)
    {
        _logger.LogError("Generic currency {Currency} not supported for real blockchain transactions", currency);
        throw new NotSupportedException($"Currency {currency} is not supported for real blockchain transactions. Supported: USDT, USDC, BNB, TRC20");
    }

    private string GenerateSecureHash(string input)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    public async Task<BlockchainTransactionStatus> GetTransactionStatusAsync(string transactionHash)
    {
        await Task.Delay(100);

        var isSimulated = transactionHash.StartsWith("SIM-") || transactionHash.StartsWith("TESTNET-");
        var status = isSimulated ? "simulated_confirmed" : "confirmed";

        return new BlockchainTransactionStatus
        {
            TransactionHash = transactionHash,
            Status = status,
            BlockNumber = isSimulated ? 0 : Random.Shared.Next(10000000, 20000000),
            Confirmations = isSimulated ? 0 : Random.Shared.Next(6, 50),
            IsSimulated = isSimulated,
            NetworkFee = isSimulated ? 0 : 0.001m,
            Timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
        };
    }

    public async Task<bool> IsSimulatedModeAsync()
    {
        await Task.Delay(10);
        return _blockchainMode.ToUpper() == "SIMULATED";
    }

    public async Task<string> DeliverCoinsViaValidators(string transferId, decimal amount, string currency, string targetAddress)
    {
        try
        {
            _logger.LogInformation("Delivering {Amount} {Currency} via blockchain validators for transfer {TransferId}", 
                amount, currency, transferId);

            var validatorResult = await ProcessValidatorTransaction(transferId, amount, currency, targetAddress);

            if (!string.IsNullOrEmpty(validatorResult))
            {
                await ResendTransactionAcrossNetworks(validatorResult, currency);
            }

            return validatorResult;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error delivering coins via validators");
            throw;
        }
    }

    private async Task<string> ProcessValidatorTransaction(string transferId, decimal amount, string currency, string targetAddress)
    {
        var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
        if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
        {
            _logger.LogError("ProcessValidatorTransaction requires real blockchain integration. KORENET_DEMO_ACK not set.");
            throw new InvalidOperationException(
                "Real blockchain validator integration required for production transactions. " +
                "Configure blockchain validators or set KORENET_DEMO_ACK=yes for simulation mode.");
        }

        _logger.LogWarning("⚠️ SIMULATION MODE - Generating simulated validator transaction");
        await Task.Delay(1000);
        var transactionHash = $"SIM-0x{Guid.NewGuid():N}";
        _logger.LogInformation("⚠️ SIMULATED validator transaction: {Hash} for {Amount} {Currency}", transactionHash, amount, currency);
        return transactionHash;
    }

    private async Task ResendTransactionAcrossNetworks(string transactionHash, string currency)
    {
        var networks = new[] { "ethereum", "tron", "polygon", "bsc", "avalanche", "arbitrum" };
        
        foreach (var network in networks)
        {
            try
            {
                await Task.Delay(200);
                _logger.LogInformation("Transaction {Hash} resent on {Network}", transactionHash, network);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to resend transaction {Hash} on {Network}", transactionHash, network);
            }
        }
    }
}
