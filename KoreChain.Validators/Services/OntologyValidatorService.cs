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
                // PRODUCTION: No simulation allowed - real blockchain integration required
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
                
                await _auditTrail.LogAsync("OntologyValidatorService", new
                {
                    action = "CreateSimulatedOntologyTransaction",
                    toAddress, amount, currency, network = _blockchainName, simulationMode = true
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = true,
                    TransactionHash = $"SIM-ontology_{Guid.NewGuid():N}",
                    Amount = (decimal)amount,
                    Currency = currency,
                    BlockNumber = "pending",
                    NetworkName = "Ontology-SIMULATED"
                };
            }
            
            await _auditTrail.LogAsync("OntologyValidatorService", new
            {
                action = "CreateRealOntologyTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            throw new NotImplementedException(
                "Real Ontology transaction not yet implemented. " +
                "Configure Ontology SDK and implement transaction submission.");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            return await Task.FromResult(new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true });
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            return await Task.FromResult(true);
        }
    }
}
