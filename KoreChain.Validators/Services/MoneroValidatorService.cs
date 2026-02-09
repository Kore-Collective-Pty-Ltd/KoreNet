using System;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IMoneroValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateMoneroTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class MoneroValidatorService : BaseNonEVMValidatorService, IMoneroValidatorService
    {
        public MoneroValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Monero")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateMoneroTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealMoneroTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealMoneroTransaction(string toAddress, double amount, string currency)
        {
            var moneroRpcUrl = Environment.GetEnvironmentVariable("MONERO_RPC_URL");
            var moneroRpcUser = Environment.GetEnvironmentVariable("MONERO_RPC_USER");
            
            if (string.IsNullOrEmpty(moneroRpcUrl) || string.IsNullOrEmpty(moneroRpcUser))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("MoneroValidatorService", new
                    {
                        action = "CreateRealMoneroTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Monero RPC credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Monero transaction requires MONERO_RPC_URL and MONERO_RPC_USER. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("MoneroValidatorService", new
            {
                action = "CreateRealMoneroTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Monero blockchain integration pending. Configure Monero wallet RPC.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Monero-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            // PRODUCTION ENFORCEMENT: Monero RPC URL required - no localhost fallback
            var moneroRpcUrl = Environment.GetEnvironmentVariable("MONERO_RPC_URL") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: MONERO_RPC_URL must be configured. No localhost fallback allowed."); // Production: operation guard
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { jsonrpc = "2.0", method = "get_transfer_by_txid", @params = new { txid = txHash }, id = 1 };
                var response = await httpClient.PostAsJsonAsync(moneroRpcUrl, rpcPayload);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    if (result.Contains("\"confirmations\"") && !result.Contains("\"error\""))
                    {
                        await _auditTrail.LogAsync("MoneroValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("MoneroValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("MoneroValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            // PRODUCTION ENFORCEMENT: Monero RPC URL required - no localhost fallback
            var moneroRpcUrl = Environment.GetEnvironmentVariable("MONERO_RPC_URL") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: MONERO_RPC_URL must be configured. No localhost fallback allowed."); // Production: operation guard
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { jsonrpc = "2.0", method = "get_info", @params = new { }, id = 1 };
                var response = await httpClient.PostAsJsonAsync(moneroRpcUrl, rpcPayload);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    return result.Contains("\"status\":\"OK\"") || result.Contains("\"height\"");
                }
            }
            catch
            {
                // Node not available
            }
            
            return false;
        }
    }
}
