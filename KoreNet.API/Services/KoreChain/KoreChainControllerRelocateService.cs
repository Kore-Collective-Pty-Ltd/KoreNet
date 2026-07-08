using System;
using System.Globalization;
using System.Numerics;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Nethereum.Web3;
using Nethereum.Web3.Accounts;

namespace KoreNet.API.Services.KoreChain;

public interface IKoreChainControllerRelocateService
{
    Task<KoreChainControllerRelocateResult> RelocateErc20ViaControllerAsync(
        string tokenAddress,
        string controllerPrivateKey,
        string burnFromAddress,
        string mintToAddress,
        double amount,
        int tokenDecimals,
        string reason,
        CancellationToken ct = default);
}

public sealed class KoreChainControllerRelocateResult
{
    public bool Success { get; set; }
    public string BurnTxHash { get; set; } = string.Empty;
    public string MintTxHash { get; set; } = string.Empty;
    public string? Error { get; set; }
}

/// <summary>
/// CONTROLLER_ROLE burn+mint relocate on KUSDv2 when KoreSafe cannot sign directly.
/// </summary>
public sealed class KoreChainControllerRelocateService : IKoreChainControllerRelocateService
{
    private const string ControllerAbi =
        "[{\"inputs\":[{\"name\":\"from\",\"type\":\"address\"},{\"name\":\"amount\",\"type\":\"uint256\"},{\"name\":\"reason\",\"type\":\"string\"}],\"name\":\"burn\",\"outputs\":[],\"stateMutability\":\"nonpayable\",\"type\":\"function\"}," +
        "{\"inputs\":[{\"name\":\"to\",\"type\":\"address\"},{\"name\":\"amount\",\"type\":\"uint256\"},{\"name\":\"reason\",\"type\":\"string\"}],\"name\":\"mint\",\"outputs\":[],\"stateMutability\":\"nonpayable\",\"type\":\"function\"}]";

    private readonly IConfiguration _configuration;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<KoreChainControllerRelocateService> _logger;

    public KoreChainControllerRelocateService(
        IConfiguration configuration,
        IAuditTrail auditTrail,
        ILogger<KoreChainControllerRelocateService> logger)
    {
        _configuration = configuration;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    public async Task<KoreChainControllerRelocateResult> RelocateErc20ViaControllerAsync(
        string tokenAddress,
        string controllerPrivateKey,
        string burnFromAddress,
        string mintToAddress,
        double amount,
        int tokenDecimals,
        string reason,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(controllerPrivateKey))
        {
            return new KoreChainControllerRelocateResult { Success = false, Error = "Controller private key not configured" };
        }

        var rpcUrl = _configuration["KoreChain:RpcUrl"] ?? "https://rpc.korenet.cloud";
        var normalizedKey = controllerPrivateKey.StartsWith("0x", StringComparison.OrdinalIgnoreCase)
            ? controllerPrivateKey
            : "0x" + controllerPrivateKey;
        var account = new Account(normalizedKey);
        var web3 = new Web3(account, rpcUrl);
        var amountRaw = ToTokenUnits(amount, tokenDecimals);

        await _auditTrail.LogAsync("KoreChainControllerRelocate.Initiated", new
        {
            tokenAddress,
            burnFromAddress,
            mintToAddress,
            amount,
            controller = account.Address
        });

        try
        {
            var token = web3.Eth.GetContract(ControllerAbi, tokenAddress);
            var burnFn = token.GetFunction("burn");
            var burnGas = await burnFn.EstimateGasAsync(account.Address, null, null, burnFromAddress, amountRaw, reason);
            var burnHash = await burnFn.SendTransactionAsync(account.Address, burnGas, null, burnFromAddress, amountRaw, reason);
            await WaitForReceiptAsync(web3, burnHash);

            var mintFn = token.GetFunction("mint");
            var mintGas = await mintFn.EstimateGasAsync(account.Address, null, null, mintToAddress, amountRaw, reason);
            var mintHash = await mintFn.SendTransactionAsync(account.Address, mintGas, null, mintToAddress, amountRaw, reason);
            await WaitForReceiptAsync(web3, mintHash);

            await _auditTrail.LogAsync("KoreChainControllerRelocate.Completed", new { burnHash, mintHash });

            return new KoreChainControllerRelocateResult
            {
                Success = true,
                BurnTxHash = burnHash,
                MintTxHash = mintHash
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Controller relocate failed");
            return new KoreChainControllerRelocateResult { Success = false, Error = ex.Message };
        }
    }

    private static BigInteger ToTokenUnits(double amount, int decimals)
    {
        var factor = BigInteger.Pow(10, decimals);
        var scaled = amount.ToString("F" + decimals, CultureInfo.InvariantCulture);
        if (scaled.Contains('.'))
        {
            var parts = scaled.Split('.');
            var whole = BigInteger.Parse(parts[0], CultureInfo.InvariantCulture);
            var frac = parts[1].PadRight(decimals, '0').Substring(0, decimals);
            return whole * factor + BigInteger.Parse(frac, CultureInfo.InvariantCulture);
        }
        return BigInteger.Parse(scaled, CultureInfo.InvariantCulture) * factor;
    }

    private static async Task WaitForReceiptAsync(Web3 web3, string txHash)
    {
        for (var i = 0; i < 90; i++)
        {
            var receipt = await web3.Eth.Transactions.GetTransactionReceipt.SendRequestAsync(txHash);
            if (receipt != null)
            {
                if (receipt.Status?.Value != 1)
                {
                    throw new InvalidOperationException($"Transaction {txHash} reverted");
                }
                return;
            }
            await Task.Delay(2000);
        }
        throw new InvalidOperationException($"Transaction {txHash} not confirmed");
    }

    private static async Task WaitForReceiptAsync(Web3 web3, string txHash)
    {
        for (var i = 0; i < 90; i++)
        {
            var receipt = await web3.Eth.Transactions.GetTransactionReceipt.SendRequestAsync(txHash);
            if (receipt != null)
            {
                if (receipt.Status?.Value != 1)
                {
                    throw new InvalidOperationException($"Transaction {txHash} reverted");
                }
                return;
            }
            await Task.Delay(2000);
        }
        throw new InvalidOperationException($"Transaction {txHash} not confirmed");
    }
}
