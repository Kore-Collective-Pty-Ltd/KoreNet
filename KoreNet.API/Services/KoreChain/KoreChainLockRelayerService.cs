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

public interface IKoreChainLockRelayerService
{
    Task<KoreChainLockResult> LockErc20ForBridgeAsync(
        string tokenAddress,
        string fromPrivateKey,
        double amount,
        int tokenDecimals,
        ulong destinationChainId,
        string destinationAddress,
        CancellationToken ct = default);
}

public sealed class KoreChainLockResult
{
    public bool Success { get; set; }
    public string TransactionHash { get; set; } = string.Empty;
    public ulong LockId { get; set; }
    public string? Error { get; set; }
}

/// <summary>
/// Broadcasts real EscrowVault.lockERC20 on KoreChain (chain 7777) for cross-chain bridge legs.
/// </summary>
public sealed class KoreChainLockRelayerService : IKoreChainLockRelayerService
{
    private const string Erc20Abi =
        "[{\"constant\":false,\"inputs\":[{\"name\":\"spender\",\"type\":\"address\"},{\"name\":\"value\",\"type\":\"uint256\"}],\"name\":\"approve\",\"outputs\":[{\"name\":\"\",\"type\":\"bool\"}],\"type\":\"function\"}," +
        "{\"constant\":true,\"inputs\":[{\"name\":\"_owner\",\"type\":\"address\"}],\"name\":\"balanceOf\",\"outputs\":[{\"name\":\"balance\",\"type\":\"uint256\"}],\"type\":\"function\"}]";

    private const string EscrowVaultAbi =
        "[{\"inputs\":[{\"name\":\"token\",\"type\":\"address\"},{\"name\":\"amount\",\"type\":\"uint256\"},{\"name\":\"destChainId\",\"type\":\"uint256\"},{\"name\":\"destRecipient\",\"type\":\"bytes32\"}],\"name\":\"lockERC20\",\"outputs\":[{\"name\":\"lockId\",\"type\":\"uint256\"}],\"stateMutability\":\"nonpayable\",\"type\":\"function\"}]";

    private readonly IConfiguration _configuration;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<KoreChainLockRelayerService> _logger;

    public KoreChainLockRelayerService(
        IConfiguration configuration,
        IAuditTrail auditTrail,
        ILogger<KoreChainLockRelayerService> logger)
    {
        _configuration = configuration;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    public async Task<KoreChainLockResult> LockErc20ForBridgeAsync(
        string tokenAddress,
        string fromPrivateKey,
        double amount,
        int tokenDecimals,
        ulong destinationChainId,
        string destinationAddress,
        CancellationToken ct = default)
    {
        var rpcUrl = _configuration["KoreChain:RpcUrl"] ?? "https://rpc.korenet.cloud";

        // Fail closed: never fall back to a hard-coded (dev/Hardhat) escrow address.
        // An incorrect escrow vault on a live chain would lock funds into the wrong
        // contract, so the escrow vault MUST be explicitly configured.
        var escrowVault = _configuration["KoreChain:Bridge:EscrowVault"];
        if (string.IsNullOrWhiteSpace(escrowVault))
        {
            return new KoreChainLockResult
            {
                Success = false,
                Error = "KoreChain:Bridge:EscrowVault is not configured. Refusing to lock against a default/dev escrow address."
            };
        }

        if (string.IsNullOrWhiteSpace(fromPrivateKey))
        {
            return new KoreChainLockResult { Success = false, Error = "KoreChain deployer private key not configured" };
        }

        var normalizedKey = fromPrivateKey.StartsWith("0x", StringComparison.OrdinalIgnoreCase)
            ? fromPrivateKey
            : "0x" + fromPrivateKey;
        var account = new Account(normalizedKey);
        var web3 = new Web3(account, rpcUrl);

        var amountRaw = ToTokenUnits(amount, tokenDecimals);
        var destRecipient = AddressToBytes32(destinationAddress);

        await _auditTrail.LogAsync("KoreChainLock.Initiated", new
        {
            tokenAddress,
            amount,
            destinationChainId,
            destinationAddress,
            from = account.Address,
            escrowVault
        });

        try
        {
            var token = web3.Eth.GetContract(Erc20Abi, tokenAddress);
            var balanceFn = token.GetFunction("balanceOf");
            var balance = await balanceFn.CallAsync<BigInteger>(account.Address);
            if (balance < amountRaw)
            {
                return new KoreChainLockResult
                {
                    Success = false,
                    Error = $"Insufficient token balance: {balance} < {amountRaw}"
                };
            }

            var approveFn = token.GetFunction("approve");
            var approveGas = await approveFn.EstimateGasAsync(account.Address, null, null, escrowVault, amountRaw);
            await approveFn.SendTransactionAsync(account.Address, approveGas, null, escrowVault, amountRaw);

            var vault = web3.Eth.GetContract(EscrowVaultAbi, escrowVault);
            var lockFn = vault.GetFunction("lockERC20");
            var lockGas = await lockFn.EstimateGasAsync(
                account.Address,
                null,
                null,
                tokenAddress,
                amountRaw,
                new BigInteger(destinationChainId),
                destRecipient);
            var txHash = await lockFn.SendTransactionAsync(
                account.Address,
                lockGas,
                null,
                tokenAddress,
                amountRaw,
                new BigInteger(destinationChainId),
                destRecipient);

            var receipt = await WaitForReceiptAsync(web3, txHash);
            if (receipt == null)
            {
                return new KoreChainLockResult { Success = false, Error = "Lock transaction not confirmed", TransactionHash = txHash };
            }

            if (receipt.Status?.Value != 1)
            {
                _logger.LogError("KoreChain lockERC20 reverted: tx {TxHash} receipt status {Status}", txHash, receipt.Status?.Value);
                await _auditTrail.LogAsync("KoreChainLock.Reverted", new { txHash, status = receipt.Status?.Value.ToString() });
                return new KoreChainLockResult { Success = false, Error = "Lock transaction reverted on-chain (receipt status != 1)", TransactionHash = txHash };
            }

            await _auditTrail.LogAsync("KoreChainLock.Completed", new { txHash, from = account.Address });

            return new KoreChainLockResult
            {
                Success = true,
                TransactionHash = txHash,
                LockId = 0
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreChain lockERC20 failed");
            await _auditTrail.LogAsync("KoreChainLock.Failed", new { error = ex.Message });
            return new KoreChainLockResult { Success = false, Error = ex.Message };
        }
    }

    private static BigInteger ToTokenUnits(double amount, int decimals)
    {
        var scaled = decimal.Parse(amount.ToString(CultureInfo.InvariantCulture), CultureInfo.InvariantCulture)
            * (decimal)Math.Pow(10, decimals);
        return new BigInteger(scaled);
    }

    private static byte[] AddressToBytes32(string address)
    {
        var hex = address.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? address[2..] : address;
        var addrBytes = Convert.FromHexString(hex.PadLeft(40, '0'));
        var padded = new byte[32];
        Array.Copy(addrBytes, 0, padded, 12, 20);
        return padded;
    }

    private static async Task<Nethereum.RPC.Eth.DTOs.TransactionReceipt?> WaitForReceiptAsync(Web3 web3, string txHash)
    {
        for (var i = 0; i < 90; i++)
        {
            var receipt = await web3.Eth.Transactions.GetTransactionReceipt.SendRequestAsync(txHash);
            if (receipt != null) return receipt;
            await Task.Delay(2000);
        }
        return null;
    }
}
