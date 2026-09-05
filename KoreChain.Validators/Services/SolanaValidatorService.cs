using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    /// <summary>
    /// Read-only Solana validator. Confirms a transaction signature against the cluster.
    /// Transaction construction is intentionally not implemented: signing would require a
    /// custodial key, which this service does not hold.
    /// </summary>
    public class SolanaValidatorService : ISolanaValidatorService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly IEncryptionService _encryption;

        public SolanaValidatorService(
            IAuditTrail auditTrail,
            IConfiguration configuration,
            IEncryptionService encryption)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _encryption = encryption;
        }

        private string RpcUrl =>
            _configuration["KoreChain:Validators:Solana:RpcUrl"]
            ?? Environment.GetEnvironmentVariable("SOLANA_RPC_URL")
            ?? "https://api.mainnet-beta.solana.com";

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateSolanaTransactionAsync(
            string toAddress, double amount, string currency)
        {
            await _auditTrail.LogAsync("SolanaValidatorService", new
            {
                action = "CreateSolanaTransaction_BLOCKED",
                toAddress,
                amount,
                currency,
                error = "No signing key is held by this service",
                timestamp = DateTime.UtcNow
            });

            throw new InvalidOperationException(
                "PRODUCTION ERROR: Solana transaction creation is not implemented. This validator is " +
                "read-only and holds no signing key; returning a synthetic signature would fabricate " +
                "an on-chain transfer that never occurred.");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            var lookup = await NonEvmTransactionVerifier.GetSolanaAsync(RpcUrl, txHash);

            await _auditTrail.LogAsync("SolanaValidatorValidation", new
            {
                txHash,
                validated = lookup.Confirmed,
                blockReference = lookup.BlockReference,
                error = lookup.Error,
                timestamp = DateTime.UtcNow
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = lookup.Confirmed,
                TransactionHash = txHash,
                BlockNumber = lookup.BlockReference,
                Error = lookup.Error,
                NetworkName = "Solana-PRODUCTION"
            };
        }

        // getHealth returns "ok" only when the node is caught up with the cluster.
        public Task<bool> IsValidatorRunningAsync() =>
            NonEvmTransactionVerifier.GetSolanaHealthAsync(RpcUrl);
    }
}
