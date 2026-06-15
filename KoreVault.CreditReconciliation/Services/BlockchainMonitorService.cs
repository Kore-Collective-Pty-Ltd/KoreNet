using Microsoft.EntityFrameworkCore;
using Nethereum.Web3;
using Nethereum.RPC.Eth.DTOs;
using KoreVault.CreditReconciliation.Models;
using KoreVault.CreditReconciliation.Infrastructure;
using System.Numerics;

namespace KoreVault.CreditReconciliation.Services;

public class BlockchainMonitorService : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<BlockchainMonitorService> _logger;
    private readonly IConfiguration _configuration;
    private readonly Dictionary<string, string> _providerUrls;
    private readonly int _scanInterval;
    private readonly int _confirmationsRequired;

    public BlockchainMonitorService(
        IServiceProvider serviceProvider,
        ILogger<BlockchainMonitorService> logger,
        IConfiguration configuration)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
        _configuration = configuration;
        
        _providerUrls = new Dictionary<string, string>
        {
            { "ETH", _configuration["BlockchainMonitor:Providers:ETH"] ?? "https://mainnet.infura.io/v3/YOUR_PROJECT_ID" },
            { "USDT", _configuration["BlockchainMonitor:Providers:ETH"] ?? "https://mainnet.infura.io/v3/YOUR_PROJECT_ID" },
            { "BNB", _configuration["BlockchainMonitor:Providers:BNB"] ?? "https://bsc-dataseed.binance.org/" }
        };
        
        _scanInterval = _configuration.GetValue<int>("BlockchainMonitor:ScanIntervalSeconds", 60);
        _confirmationsRequired = _configuration.GetValue<int>("BlockchainMonitor:ConfirmationsRequired", 12);
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Blockchain Monitor Service started");

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await ScanBlockchainsAsync(stoppingToken);
                await Task.Delay(TimeSpan.FromSeconds(_scanInterval), stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in blockchain monitoring loop");
                await Task.Delay(TimeSpan.FromSeconds(10), stoppingToken);
            }
        }
    }

    private async Task ScanBlockchainsAsync(CancellationToken cancellationToken)
    {
        var tasks = new List<Task>
        {
            ScanEthereumAsync("ETH", cancellationToken),
            ScanEthereumAsync("USDT", cancellationToken),
            ScanBinanceSmartChainAsync("BNB", cancellationToken)
        };

        await Task.WhenAll(tasks);
    }

    private async Task ScanEthereumAsync(string currency, CancellationToken cancellationToken)
    {
        try
        {
            using var scope = _serviceProvider.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<CreditReconciliationDbContext>();
            
            var web3 = new Web3(_providerUrls[currency]);
            var latestBlock = await web3.Eth.Blocks.GetBlockNumber.SendRequestAsync();
            var currentBlockNumber = (long)latestBlock.Value;

            var monitoredAddresses = await GetMonitoredAddressesAsync(dbContext, currency, cancellationToken);

            foreach (var address in monitoredAddresses)
            {
                var transactions = await GetTransactionsForAddressAsync(web3, address, currentBlockNumber, currency, cancellationToken);
                
                foreach (var tx in transactions)
                {
                    await ProcessTransactionAsync(dbContext, tx, currentBlockNumber, cancellationToken);
                }
            }

            await dbContext.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Scanned {Currency} blockchain at block {Block}", currency, currentBlockNumber);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error scanning {Currency} blockchain", currency);
        }
    }

    private async Task ScanBinanceSmartChainAsync(string currency, CancellationToken cancellationToken)
    {
        try
        {
            using var scope = _serviceProvider.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<CreditReconciliationDbContext>();
            
            var web3 = new Web3(_providerUrls[currency]);
            var latestBlock = await web3.Eth.Blocks.GetBlockNumber.SendRequestAsync();
            var currentBlockNumber = (long)latestBlock.Value;

            var monitoredAddresses = await GetMonitoredAddressesAsync(dbContext, currency, cancellationToken);

            foreach (var address in monitoredAddresses)
            {
                var transactions = await GetTransactionsForAddressAsync(web3, address, currentBlockNumber, currency, cancellationToken);
                
                foreach (var tx in transactions)
                {
                    await ProcessTransactionAsync(dbContext, tx, currentBlockNumber, cancellationToken);
                }
            }

            await dbContext.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Scanned {Currency} blockchain at block {Block}", currency, currentBlockNumber);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error scanning {Currency} blockchain", currency);
        }
    }

    private async Task<List<string>> GetMonitoredAddressesAsync(CreditReconciliationDbContext dbContext, string currency, CancellationToken cancellationToken)
    {
        var addresses = await dbContext.VaultBalances
            .Where(v => v.Currency == currency)
            .Select(v => v.VaultId)
            .ToListAsync(cancellationToken);

        var configAddresses = _configuration.GetSection($"BlockchainMonitor:MonitoredAddresses:{currency}").Get<string[]>();
        if (configAddresses != null)
        {
            addresses.AddRange(configAddresses);
        }

        return addresses.Distinct().ToList();
    }

    private async Task<List<BlockchainTransaction>> GetTransactionsForAddressAsync(
        Web3 web3, 
        string address, 
        long currentBlock, 
        string currency, 
        CancellationToken cancellationToken)
    {
        var transactions = new List<BlockchainTransaction>();
        
        try
        {
            var balance = await web3.Eth.GetBalance.SendRequestAsync(address);
            var blockParameter = new BlockParameter((ulong)currentBlock);
            
            var txCount = await web3.Eth.Transactions.GetTransactionCount.SendRequestAsync(address, blockParameter);
            
            var blocksToScan = Math.Min(100, currentBlock);
            
            for (long i = currentBlock - blocksToScan; i <= currentBlock; i++)
            {
                var block = await web3.Eth.Blocks.GetBlockWithTransactionsByNumber.SendRequestAsync(
                    new BlockParameter((ulong)i));
                
                if (block?.Transactions == null) continue;

                foreach (var tx in block.Transactions)
                {
                    if (tx.To?.ToLower() == address.ToLower())
                    {
                        var confirmations = (int)(currentBlock - (long)tx.BlockNumber.Value);
                        
                        transactions.Add(new BlockchainTransaction
                        {
                            TxHash = tx.TransactionHash,
                            Currency = currency,
                            FromAddress = tx.From,
                            ToAddress = tx.To,
                            Amount = Web3.Convert.FromWei(tx.Value),
                            Confirmations = confirmations,
                            BlockNumber = (long)tx.BlockNumber.Value,
                            BlockTimestamp = DateTimeOffset.FromUnixTimeSeconds((long)block.Timestamp.Value).UtcDateTime,
                            Status = confirmations >= _confirmationsRequired ? "CONFIRMED" : "PENDING"
                        });
                    }
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting transactions for address {Address}", address);
        }

        return transactions;
    }

    private async Task ProcessTransactionAsync(
        CreditReconciliationDbContext dbContext, 
        BlockchainTransaction tx, 
        long currentBlock, 
        CancellationToken cancellationToken)
    {
        var existing = await dbContext.BlockchainTransactions
            .FirstOrDefaultAsync(t => t.TxHash == tx.TxHash, cancellationToken);

        if (existing == null)
        {
            await dbContext.BlockchainTransactions.AddAsync(tx, cancellationToken);
            _logger.LogInformation("New transaction detected: {TxHash} - {Amount} {Currency}", 
                tx.TxHash, tx.Amount, tx.Currency);
        }
        else if (!existing.IsCredited && tx.Confirmations >= _confirmationsRequired)
        {
            existing.Confirmations = tx.Confirmations;
            existing.Status = "CONFIRMED";
            _logger.LogInformation("Transaction confirmed: {TxHash} with {Confirmations} confirmations", 
                tx.TxHash, tx.Confirmations);
        }
    }
}
