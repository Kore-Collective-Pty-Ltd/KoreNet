using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IOntologyValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateOntologyTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class OntologyValidatorService : BaseNonEVMValidatorService, IOntologyValidatorService
    {
        public OntologyValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Ontology")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateOntologyTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealOntologyTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealOntologyTransaction(string toAddress, double amount, string currency)
        {
            var ontologyRpcUrl = Environment.GetEnvironmentVariable("ONTOLOGY_RPC_URL");
            var ontologyPrivateKey = Environment.GetEnvironmentVariable("ONTOLOGY_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(ontologyRpcUrl) || string.IsNullOrEmpty(ontologyPrivateKey))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("OntologyValidatorService", new
                    {
                        action = "CreateRealOntologyTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Ontology credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Ontology transaction requires ONTOLOGY_RPC_URL and ONTOLOGY_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("OntologyValidatorService", new
            {
                action = "CreateRealOntologyTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Ontology blockchain integration pending. Configure Ontology SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Ontology-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var ontologyRpcUrl = Environment.GetEnvironmentVariable("ONTOLOGY_RPC_URL") ?? "https://dappnode1.ont.io:10334";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { jsonrpc = "2.0", method = "getrawtransaction", @params = new object[] { txHash, 1 }, id = 1 };
                var response = await httpClient.PostAsJsonAsync(ontologyRpcUrl, rpcPayload);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    if (result.Contains("\"Height\"") || result.Contains("\"result\""))
                    {
                        await _auditTrail.LogAsync("OntologyValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("OntologyValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("OntologyValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var ontologyRpcUrl = Environment.GetEnvironmentVariable("ONTOLOGY_RPC_URL") ?? "https://dappnode1.ont.io:10334";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { jsonrpc = "2.0", method = "getblockcount", @params = Array.Empty<object>(), id = 1 };
                var response = await httpClient.PostAsJsonAsync(ontologyRpcUrl, rpcPayload);
                
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("OntologyValidatorService", new { action = "IsValidatorRunning_Success" });
                    return true;
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("OntologyValidatorService", new { action = "IsValidatorRunning_Error", error = ex.Message });
            }
            
            return false;
        }
    }
}
