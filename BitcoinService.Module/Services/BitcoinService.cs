using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace BitcoinService.Module.Services;

public class BitcoinService : IBitcoinService
{
    private readonly ILogger<BitcoinService> _logger;
    private readonly ConcurrentDictionary<string, WalletInfo> _wallets = new();
    private readonly ConcurrentDictionary<string, List<BitcoinAddress>> _addresses = new();
    private readonly ConcurrentDictionary<string, WalletBalance> _balances = new();
    private readonly ConcurrentDictionary<string, BitcoinTransaction> _transactions = new();
    private int _blockHeight = 870000;

    public BitcoinService(ILogger<BitcoinService> logger)
    {
        _logger = logger;
    }

    public Task<WalletInfo> CreateWalletAsync(string walletName, string walletType)
    {
        _logger.LogInformation("Creating Bitcoin wallet {WalletName} of type {WalletType}", walletName, walletType);

        var wallet = new WalletInfo(
            Guid.NewGuid().ToString(),
            walletName,
            walletType,
            DateTime.UtcNow,
            false);

        _wallets[wallet.Id] = wallet;
        _addresses[wallet.Id] = new List<BitcoinAddress>();
        _balances[wallet.Id] = new WalletBalance(wallet.Id, 0, 0, 0, 0);

        return Task.FromResult(wallet);
    }

    public Task<WalletInfo> GetWalletAsync(string walletId)
    {
        _wallets.TryGetValue(walletId, out var wallet);
        return Task.FromResult(wallet!);
    }

    public Task<WalletBalance> GetBalanceAsync(string walletId)
    {
        _balances.TryGetValue(walletId, out var balance);
        return Task.FromResult(balance ?? new WalletBalance(walletId, 0, 0, 0, 0));
    }

    public Task<string> GetNewAddressAsync(string walletId, string addressType)
    {
        _logger.LogInformation("Generating new {AddressType} address for wallet {WalletId}", addressType, walletId);

        var prefix = addressType.ToLower() switch
        {
            "bech32" => "bc1q",
            "p2sh-segwit" => "3",
            "legacy" => "1",
            _ => "bc1q"
        };

        var address = $"{prefix}{Guid.NewGuid():N}".Substring(0, addressType == "bech32" ? 42 : 34);

        if (_addresses.TryGetValue(walletId, out var addresses))
        {
            addresses.Add(new BitcoinAddress(address, addressType, "", DateTime.UtcNow, false));
        }

        return Task.FromResult(address);
    }

    public Task<IEnumerable<BitcoinAddress>> ListAddressesAsync(string walletId)
    {
        _addresses.TryGetValue(walletId, out var addresses);
        return Task.FromResult(addresses?.AsEnumerable() ?? Enumerable.Empty<BitcoinAddress>());
    }

    public Task<TransactionResult> SendToAddressAsync(SendRequest request)
    {
        _logger.LogInformation("Sending {Amount} BTC from wallet {WalletId} to {ToAddress}",
            request.Amount, request.WalletId, request.ToAddress);

        var txId = $"{Guid.NewGuid():N}";
        var fee = request.FeeRate ?? 0.00001m;

        var tx = new BitcoinTransaction(
            txId,
            request.WalletId,
            -request.Amount,
            fee,
            0,
            "send",
            DateTime.UtcNow,
            request.ToAddress,
            "");

        _transactions[txId] = tx;

        return Task.FromResult(new TransactionResult(
            true,
            txId,
            "Transaction broadcast successfully",
            fee,
            DateTime.UtcNow));
    }

    public async Task<TransactionResult> SendManyAsync(string walletId, Dictionary<string, decimal> recipients)
    {
        _logger.LogInformation("Sending to {Count} recipients from wallet {WalletId}",
            recipients.Count, walletId);

        var totalAmount = recipients.Values.Sum();
        var txId = $"{Guid.NewGuid():N}";
        var fee = 0.00002m * recipients.Count;

        foreach (var (address, amount) in recipients)
        {
            var tx = new BitcoinTransaction(
                txId,
                walletId,
                -amount,
                fee / recipients.Count,
                0,
                "send",
                DateTime.UtcNow,
                address,
                "");

            _transactions[$"{txId}_{address}"] = tx;
        }

        return await Task.FromResult(new TransactionResult(
            true,
            txId,
            $"Sent to {recipients.Count} recipients",
            fee,
            DateTime.UtcNow));
    }

    public Task<BitcoinTransaction> GetTransactionAsync(string txId)
    {
        _transactions.TryGetValue(txId, out var tx);
        return Task.FromResult(tx!);
    }

    public Task<IEnumerable<BitcoinTransaction>> ListTransactionsAsync(string walletId, int count, int skip)
    {
        var transactions = _transactions.Values
            .Where(t => t.WalletId == walletId)
            .Skip(skip)
            .Take(count)
            .AsEnumerable();
        return Task.FromResult(transactions);
    }

    public Task<IEnumerable<Utxo>> ListUnspentAsync(string walletId, int minConfirmations)
    {
        var utxos = new List<Utxo>();
        return Task.FromResult(utxos.AsEnumerable());
    }

    public Task<FeeEstimate> EstimateFeeAsync(int targetBlocks)
    {
        var feeRate = targetBlocks switch
        {
            1 => 0.00015m,
            2 => 0.00010m,
            6 => 0.00005m,
            _ => 0.00003m
        };

        return Task.FromResult(new FeeEstimate(
            targetBlocks,
            feeRate,
            feeRate * 250, // Assuming 250 vbytes
            "BTC/vB"));
    }

    public Task<string> SignMessageAsync(string walletId, string address, string message)
    {
        _logger.LogInformation("Signing message with address {Address}", address);
        var signature = Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes($"sig_{message}_{address}"));
        return Task.FromResult(signature);
    }

    public Task<bool> VerifyMessageAsync(string address, string signature, string message)
    {
        _logger.LogInformation("Verifying message signature for address {Address}", address);
        return Task.FromResult(true);
    }

    public Task<BlockInfo> GetBlockInfoAsync(string blockHash)
    {
        return Task.FromResult(new BlockInfo(
            blockHash,
            _blockHeight,
            6,
            DateTime.UtcNow.AddMinutes(-60),
            2500,
            1500000,
            $"{Guid.NewGuid():N}"));
    }

    public Task<NetworkInfo> GetNetworkInfoAsync()
    {
        return Task.FromResult(new NetworkInfo(
            "mainnet",
            270000,
            "/Satoshi:27.0.0/",
            70016,
            125,
            true,
            0.00001m));
    }

    public Task<BitcoinServiceHealth> GetHealthAsync()
    {
        var totalBalance = _balances.Values.Sum(b => b.Total);
        return Task.FromResult(new BitcoinServiceHealth(
            true,
            "mainnet",
            _blockHeight,
            125,
            true,
            totalBalance));
    }
}
