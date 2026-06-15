using System;
using System.Globalization;
using System.Numerics;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Nethereum.Web3;
using Nethereum.Web3.Accounts;

namespace KoreNet.API.Services.KoreChain;

public interface IKoreChainControllerRelocateService
{
    Task<KoreChainRelocateResult> RelocateErc20ViaControllerAsync(
        string tokenAddress,
        string controllerPrivateKey,
        string fromAddress,
        string toAddress,
        double amount,
        int tokenDecimals,
        string reason,
        CancellationToken ct = default);
}

public sealed class KoreChainRelocateResult
{
    public bool Success { get; set; }
    public string BurnTxHash { get; set; } = string.Empty;
    public string MintTxHash { get; set; } = string.Empty;
    public string? Error { get; set; }
}

/// <summary>
/// Moves ERC20 balance between addresses using CONTROLLER_ROLE burn + mint (no holder signature).
/// Used when KoreSafe production key is not wired but monetary operator holds controller.
/// </summary>
public sealed class KoreChainControllerRelocateService : IKoreChainControllerRelocateService
{
    private const string KoreStableV2Abi =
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

    public async Task<KoreChainRelocateResult> RelocateErc20ViaControllerAsync(
        string tokenAddress,
        string controllerPrivateKey,
        string fromAddress,
        string toAddress,
        double amount,
        int tokenDecimals,
        string reason,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(controllerPrivateKey))
        {
            return new KoreChainRelocateResult { Success = false, Error = "controller private key not configured" };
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
            fromAddress,
            toAddress,
            amount,
            controller = account.Address
        });

        try
        {
            var token = web3.Eth.GetContract(KoreStableV2Abi, tokenAddress);
            var burnFn = token.GetFunction("burn");
            var mintFn = token.GetFunction("mint");

            var burnGas = await burnFn.EstimateGasAsync(account.Address, null, null, fromAddress, amountRaw, reason);
            var burnTx = await burnFn.SendTransactionAsync(
                account.Address, burnGas, null, fromAddress, amountRaw, reason);
            await WaitForReceiptAsync(web3, burnTx);

            var mintGas = await mintFn.EstimateGasAsync(account.Address, null, null, toAddress, amountRaw, reason);
            var mintTx = await mintFn.SendTransactionAsync(
                account.Address, mintGas, null, toAddress, amountRaw, reason);
            await WaitForReceiptAsync(web3, mintTx);

            await _auditTrail.LogAsync("KoreChainControllerRelocate.Completed", new
            {
                burnTx,
                mintTx,
                fromAddress,
                toAddress,
                amount
            });

            return new KoreChainRelocateResult
            {
                Success = true,
                BurnTxHash = burnTx,
                MintTxHash = mintTx
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Controller relocate failed {From} -> {To}", fromAddress, toAddress);
            return new KoreChainRelocateResult { Success = false, Error = ex.Message };
        }
    }

    private static BigInteger ToTokenUnits(double amount, int decimals)
    {
        var scale = BigInteger.Pow(10, decimals);
        var text = amount.ToString("F" + decimals, CultureInfo.InvariantCulture);
        var parts = text.Split('.');
        var whole = BigInteger.Parse(parts[0], CultureInfo.InvariantCulture) * scale;
        if (parts.Length == 1)
        {
            return whole;
        }
        var frac = parts[1].PadRight(decimals, '0');
        if (frac.Length > decimals)
        {
            frac = frac[..decimals];
        }
        return whole + BigInteger.Parse(frac, CultureInfo.InvariantCulture);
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
