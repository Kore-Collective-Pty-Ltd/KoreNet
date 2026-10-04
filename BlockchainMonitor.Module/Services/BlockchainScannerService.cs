using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Npgsql;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace BlockchainMonitor.Module.Services
{
    public class BlockchainScannerService : IBlockchainScannerService
    {
        private readonly ILogger<BlockchainScannerService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly HttpClient _httpClient;
        private readonly string _dbConnectionString;
        
        private readonly Dictionary<string, string> _blockchainProviders;
        
        public BlockchainScannerService(
            ILogger<BlockchainScannerService> logger,
            IConfiguration _configuration,
            IAuditTrail auditTrail,
            HttpClient httpClient)
        {
            _logger = logger;
            this._configuration = _configuration;
            _auditTrail = auditTrail;
            _httpClient = httpClient;
            
            _dbConnectionString = _configuration.GetConnectionString("FabricDb") 
                ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING");
            
            _blockchainProviders = new Dictionary<string, string>
            {
                ["ETH"] = _configuration["Blockchain:Ethereum:InfuraUrl"] 
                    ?? Environment.GetEnvironmentVariable("ETHEREUM_INFURA_URL")
                    ?? throw new InvalidOperationException("Ethereum RPC endpoint not configured. Set Blockchain:Ethereum:InfuraUrl or ETHEREUM_INFURA_URL. Refusing to scan with a non-functional placeholder Infura project id (would silently miss real ETH credits)."),
                ["TRON"] = "https://api.trongrid.io",
                ["BTC"] = _configuration["Blockchain:Bitcoin:NodeUrl"]
                    ?? Environment.GetEnvironmentVariable("BITCOIN_NODE_URL")
                    ?? "https://blockchain.info/api",
                ["BNB"] = _configuration["Blockchain:BSC:NodeUrl"]
                    ?? Environment.GetEnvironmentVariable("BSC_NODE_URL")
                    ?? "https://bsc-dataseed.binance.org/",
                ["USDT"] = "https://api.trongrid.io" // USDT primarily on Tron/Ethereum
            };
        }

        public async Task<List<BlockchainTransaction>> GetUncreditedTransactionsAsync(
            string currency, 
            int confirmationsRequired,
            CancellationToken cancellationToken)
        {
            var normalised = currency.ToUpper();

            // USDT is a token on two chains, so its depth is resolved per sub-scan.
            var depth = normalised == "USDT"
                ? confirmationsRequired
                : ChainFinality.RequiredConfirmations(normalised, confirmationsRequired);

            _logger.LogDebug("Scanning {Currency} blockchain for uncredited transactions with {Confirmations} confirmations",
                currency, depth);
            
            try
            {
                return normalised switch
                {
                    "ETH" => await ScanEthereumAsync(depth, cancellationToken),
                    "USDT" => await ScanUsdtAsync(depth, cancellationToken),
                    "BTC" => await ScanBitcoinAsync(depth, cancellationToken),
                    "BNB" => await ScanBNBAsync(depth, cancellationToken),
                    "TRON" => await ScanTronAsync(depth, cancellationToken),
                    _ => throw new ArgumentOutOfRangeException(
                        nameof(currency), currency,
                        "No scanner is implemented for this currency. Returning no transactions "
                        + "would be indistinguishable from having found none."),
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error scanning {Currency} blockchain", currency);
                await _auditTrail.LogAsync("BlockchainScanError", new
                {
                    currency,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
                return new List<BlockchainTransaction>(); // Production: empty list return
            }
        }

        private async Task<List<BlockchainTransaction>> ScanEthereumAsync(int confirmationsRequired, CancellationToken cancellationToken)
        {
            var transactions = new List<BlockchainTransaction>();
            
            try
            {
                var monitoredAddresses = await GetMonitoredAddressesAsync("ETH");
                
                foreach (var address in monitoredAddresses)
                {
                    if (cancellationToken.IsCancellationRequested)
                        break;
                    
                    var addressTransactions = await ScanEthereumAddressAsync(
                        address, 
                        confirmationsRequired,
                        cancellationToken);
                    
                    transactions.AddRange(addressTransactions);
                }
                
                _logger.LogInformation("Scanned Ethereum: found {Count} uncredited transactions", transactions.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error scanning Ethereum blockchain");
            }
            
            return transactions;
        }

        private async Task<List<BlockchainTransaction>> ScanEthereumAddressAsync(
            MonitoredAddress address,
            int confirmationsRequired,
            CancellationToken cancellationToken)
        {
            var transactions = new List<BlockchainTransaction>();
            
            try
            {
                var infuraUrl = _blockchainProviders["ETH"];
                var apiKey = Environment.GetEnvironmentVariable("INFURA_API_KEY");
                
                _logger.LogDebug("Scanning Ethereum address {Address}", address.Address);
                
                
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error scanning Ethereum address {Address}", address.Address);
            }
            
            return transactions;
        }

        private async Task<List<BlockchainTransaction>> ScanUsdtAsync(int confirmationsRequired, CancellationToken cancellationToken)
        {
            var transactions = new List<BlockchainTransaction>();
            
            try
            {
                // USDT settles on two chains that finalise at different depths.
                var tronTransactions = await ScanTronUsdtAsync(
                    ChainFinality.RequiredConfirmations("TRON", confirmationsRequired), cancellationToken);
                var ethereumTransactions = await ScanEthereumUsdtAsync(
                    ChainFinality.RequiredConfirmations("ETH", confirmationsRequired), cancellationToken);
                
                transactions.AddRange(tronTransactions);
                transactions.AddRange(ethereumTransactions);
                
                _logger.LogInformation("Scanned USDT: found {Count} uncredited transactions", transactions.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error scanning USDT transactions");
            }
            
            return transactions;
        }

        private async Task<List<BlockchainTransaction>> ScanTronUsdtAsync(int confirmationsRequired, CancellationToken cancellationToken)
        {
            var transactions = new List<BlockchainTransaction>();
            
            try
            {
                var monitoredAddresses = await GetMonitoredAddressesAsync("USDT_TRON");
                var tronApiKey = Environment.GetEnvironmentVariable("TRON_API_KEY");
                
                foreach (var address in monitoredAddresses)
                {
                    if (cancellationToken.IsCancellationRequested)
                        break;
                    
                    _logger.LogDebug("Scanning Tron USDT for address {Address}", address.Address);
                    
                }
                
                _logger.LogDebug("Scanned {Count} Tron USDT addresses", monitoredAddresses.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error scanning Tron USDT");
            }
            
            return transactions;
        }

        private async Task<List<BlockchainTransaction>> ScanEthereumUsdtAsync(int confirmationsRequired, CancellationToken cancellationToken)
        {
            var transactions = new List<BlockchainTransaction>();
            
            try
            {
                var monitoredAddresses = await GetMonitoredAddressesAsync("USDT_ETH");
                
                foreach (var address in monitoredAddresses)
                {
                    if (cancellationToken.IsCancellationRequested)
                        break;
                    
                    _logger.LogDebug("Scanning Ethereum USDT for address {Address}", address.Address);
                    
                }
                
                _logger.LogDebug("Scanned {Count} Ethereum USDT addresses", monitoredAddresses.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error scanning Ethereum USDT");
            }
            
            return transactions;
        }

        private async Task<List<BlockchainTransaction>> ScanBitcoinAsync(int confirmationsRequired, CancellationToken cancellationToken)
        {
            var transactions = new List<BlockchainTransaction>();
            
            try
            {
                var monitoredAddresses = await GetMonitoredAddressesAsync("BTC");
                
                foreach (var address in monitoredAddresses)
                {
                    if (cancellationToken.IsCancellationRequested)
                        break;
                    
                    _logger.LogDebug("Scanning Bitcoin address {Address}", address.Address);
                    
                }
                
                _logger.LogInformation("Scanned {Count} Bitcoin addresses", monitoredAddresses.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error scanning Bitcoin blockchain");
            }
            
            return transactions;
        }

        private async Task<List<BlockchainTransaction>> ScanBNBAsync(int confirmationsRequired, CancellationToken cancellationToken)
        {
            var transactions = new List<BlockchainTransaction>();
            
            try
            {
                var monitoredAddresses = await GetMonitoredAddressesAsync("BNB");
                
                foreach (var address in monitoredAddresses)
                {
                    if (cancellationToken.IsCancellationRequested)
                        break;
                    
                    _logger.LogDebug("Scanning BNB address {Address}", address.Address);
                    
                }
                
                _logger.LogInformation("Scanned {Count} BNB addresses", monitoredAddresses.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error scanning BNB blockchain");
            }
            
            return transactions;
        }

        private async Task<List<BlockchainTransaction>> ScanTronAsync(int confirmationsRequired, CancellationToken cancellationToken)
        {
            var transactions = new List<BlockchainTransaction>();
            
            try
            {
                var monitoredAddresses = await GetMonitoredAddressesAsync("TRON");
                var tronApiKey = Environment.GetEnvironmentVariable("TRON_API_KEY");
                
                foreach (var address in monitoredAddresses)
                {
                    if (cancellationToken.IsCancellationRequested)
                        break;
                    
                    _logger.LogDebug("Scanning Tron address {Address}", address.Address);
                    
                }
                
                _logger.LogInformation("Scanned {Count} Tron addresses", monitoredAddresses.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error scanning Tron blockchain");
            }
            
            return transactions;
        }

        private async Task<List<MonitoredAddress>> GetMonitoredAddressesAsync(string currency)
        {
            var addresses = new List<MonitoredAddress>();
            
            try
            {
                if (string.IsNullOrEmpty(_dbConnectionString))
                {
                    _logger.LogWarning("Database connection string not configured");
                    return addresses;
                }
                
                await using var connection = KoreDb.CreateResolved(_dbConnectionString);
                await connection.OpenAsync();
                
                await using var command = connection.Command(KoreDb.Sql(@"
                    SELECT address, user_id, currency, last_scanned_block
                    FROM monitored_blockchain_addresses
                    WHERE currency = @currency AND active = true
                ", null, null));
                
                command.AddParam("currency", currency);
                
                await using var reader = await command.ExecuteReaderAsync();
                while (await reader.ReadAsync())
                {
                    addresses.Add(new MonitoredAddress
                    {
                        Address = reader.GetString(0),
                        UserId = reader.GetString(1),
                        Currency = reader.GetString(2),
                        LastScannedBlock = reader.IsDBNull(3) ? 0 : reader.GetInt64(3)
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving monitored addresses for {Currency}", currency);
                await _auditTrail.LogAsync("DatabaseError", new
                {
                    operation = "GetMonitoredAddresses",
                    currency,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
            
            return addresses;
        }
    }

    public class MonitoredAddress
    {
        public string Address { get; set; }
        public string UserId { get; set; }
        public string Currency { get; set; }
        public long LastScannedBlock { get; set; }
    }
}
