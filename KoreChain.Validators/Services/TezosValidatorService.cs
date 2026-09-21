using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface ITezosValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateTezosTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class TezosValidatorService : BaseNonEVMValidatorService, ITezosValidatorService
    {
        public TezosValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Tezos")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateTezosTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealTezosTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealTezosTransaction(string toAddress, double amount, string currency)
        {
            var tezosRpcUrl = Environment.GetEnvironmentVariable("TEZOS_RPC_URL");
            var tezosSecretKey = Environment.GetEnvironmentVariable("TEZOS_SECRET_KEY");
            
            if (string.IsNullOrEmpty(tezosRpcUrl) || string.IsNullOrEmpty(tezosSecretKey))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("TezosValidatorService", new
                    {
                        action = "CreateRealTezosTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Tezos credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Tezos transaction requires TEZOS_RPC_URL and TEZOS_SECRET_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("TezosValidatorService", new
            {
                action = "CreateRealTezosTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Tezos blockchain integration pending. Configure Taquito SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Tezos-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
                // Tezos node RPC has no lookup-by-operation-hash, so this resolves via a TzKT-compatible indexer.
                var indexerUrl = _configuration["KoreChain:Validators:Tezos:IndexerUrl"]
                    ?? Environment.GetEnvironmentVariable("TEZOS_INDEXER_URL")
                    ?? "https://api.tzkt.io";

                var lookup = await NonEvmTransactionVerifier.GetTezosAsync(indexerUrl, txHash);

                await _auditTrail.LogAsync("TezosValidatorValidation", new
                {
                    txHash,
                    validated = lookup.Confirmed,
                    blockReference = lookup.BlockReference,
                    indexerSourced = lookup.IndexerSourced,
                    error = lookup.Error,
                    timestamp = DateTime.UtcNow
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = lookup.Confirmed,
                    TransactionHash = txHash,
                    BlockNumber = lookup.BlockReference,
                    Error = lookup.Error,
            };
        }

        public override async Task<bool> IsValidatorRunningAsync()
        {
            var indexerUrl = _configuration["KoreChain:Validators:Tezos:IndexerUrl"]
                ?? Environment.GetEnvironmentVariable("TEZOS_INDEXER_URL");

            if (string.IsNullOrWhiteSpace(indexerUrl))
            {
                await _auditTrail.LogAsync("TezosValidatorService", new { action = "IsValidatorRunning", reachable = false, reason = "IndexerUrl not configured" });
                return false;
            }

            // Probing with an all-zero hash: a reachable indexer answers "not found", an unreachable one errors.
            var probe = await NonEvmTransactionVerifier.GetTezosAsync(indexerUrl, new string('0', 64));
            var reachable = !(probe.Error?.Contains("unreachable", StringComparison.OrdinalIgnoreCase) ?? false);
            await _auditTrail.LogAsync("TezosValidatorService", new { action = "IsValidatorRunning", reachable, probeError = probe.Error });
            return reachable;
        }
    }
}
