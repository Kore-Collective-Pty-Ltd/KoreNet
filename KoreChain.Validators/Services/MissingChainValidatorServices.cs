using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    /// <summary>
    /// Shared behaviour for the read-only chain validators. Transaction construction is refused
    /// rather than faked: none of these services holds a signing key, so returning a synthetic
    /// hash would assert a transfer that never happened.
    /// </summary>
    public abstract class ReadOnlyChainValidatorBase
    {
        protected readonly IAuditTrail _auditTrail;
        protected readonly IConfiguration _configuration;
        protected readonly IEncryptionService _encryption;

        protected ReadOnlyChainValidatorBase(
            IAuditTrail auditTrail,
            IConfiguration configuration,
            IEncryptionService encryption)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _encryption = encryption;
        }

        protected abstract string ChainName { get; }

        protected string? Endpoint(string setting, string environmentVariable) =>
            _configuration[$"KoreChain:Validators:{ChainName}:{setting}"]
            ?? Environment.GetEnvironmentVariable(environmentVariable);

        protected async Task<ValidatorTransactionResult> RefuseCreateAsync(
            string toAddress, double amount, string currency)
        {
            await _auditTrail.LogAsync($"{ChainName}ValidatorService", new
            {
                action = "CreateTransaction_BLOCKED",
                toAddress,
                amount,
                currency,
                error = "No signing key is held by this service",
                timestamp = DateTime.UtcNow
            });

            throw new InvalidOperationException(
                $"PRODUCTION ERROR: {ChainName} transaction creation is not implemented. This validator " +
                "is read-only and holds no signing key; returning a synthetic transaction hash would " +
                "fabricate an on-chain transfer that never occurred.");
        }

        protected async Task<ValidatorTransactionResult> RecordAsync(string txHash, ChainLookupResult lookup)
        {
            await _auditTrail.LogAsync($"{ChainName}ValidatorValidation", new
            {
                txHash,
                validated = lookup.Confirmed,
                blockReference = lookup.BlockReference,
                indexerSourced = lookup.IndexerSourced,
                error = lookup.Error,
                timestamp = DateTime.UtcNow
            });

            return new ValidatorTransactionResult
            {
                Success = lookup.Confirmed,
                TransactionHash = txHash,
                BlockNumber = lookup.BlockReference,
                Error = lookup.Error,
                NetworkName = $"{ChainName}-PRODUCTION"
            };
        }
    }

    /// <summary>Aptos. Confirmed against a fullnode, which is authoritative.</summary>
    public class AptosValidatorService : ReadOnlyChainValidatorBase, IAptosValidatorService
    {
        public AptosValidatorService(IAuditTrail a, IConfiguration c, IEncryptionService e) : base(a, c, e) { }

        protected override string ChainName => "Aptos";

        private string? NodeUrl => Endpoint("NodeUrl", "APTOS_NODE_URL");

        public Task<ValidatorTransactionResult> CreateAptosTransactionAsync(string toAddress, double amount, string currency)
            => RefuseCreateAsync(toAddress, amount, currency);

        public async Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
            => await RecordAsync(txHash, await NonEvmTransactionVerifier.GetAptosAsync(NodeUrl, txHash));

        public async Task<bool> IsValidatorRunningAsync()
        {
            if (string.IsNullOrWhiteSpace(NodeUrl)) return false;
            var probe = await NonEvmTransactionVerifier.GetAptosAsync(NodeUrl, new string('0', 64));
            return !(probe.Error?.Contains("unreachable", StringComparison.OrdinalIgnoreCase) ?? false);
        }
    }

    /// <summary>Cosmos SDK chains, resolved against the LCD REST endpoint.</summary>
    public class CosmosValidatorService : ReadOnlyChainValidatorBase, ICosmosValidatorService
    {
        public CosmosValidatorService(IAuditTrail a, IConfiguration c, IEncryptionService e) : base(a, c, e) { }

        protected override string ChainName => "Cosmos";

        private string? LcdUrl => Endpoint("LcdUrl", "COSMOS_LCD_URL");

        public Task<ValidatorTransactionResult> CreateCosmosTransactionAsync(string toAddress, double amount, string currency)
            => RefuseCreateAsync(toAddress, amount, currency);

        public async Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
            => await RecordAsync(txHash, await NonEvmTransactionVerifier.GetCosmosAsync(LcdUrl, txHash));

        public async Task<bool> IsValidatorRunningAsync()
        {
            if (string.IsNullOrWhiteSpace(LcdUrl)) return false;
            var probe = await NonEvmTransactionVerifier.GetCosmosAsync(LcdUrl, new string('0', 64));
            return !(probe.Error?.Contains("unreachable", StringComparison.OrdinalIgnoreCase) ?? false);
        }
    }

    /// <summary>NEAR. Indexer-sourced: the node cannot resolve a hash without the sender account.</summary>
    public class NearValidatorService : ReadOnlyChainValidatorBase, INearValidatorService
    {
        public NearValidatorService(IAuditTrail a, IConfiguration c, IEncryptionService e) : base(a, c, e) { }

        protected override string ChainName => "Near";

        private string? IndexerUrl => Endpoint("IndexerUrl", "NEAR_INDEXER_URL");

        public Task<ValidatorTransactionResult> CreateNearTransactionAsync(string toAddress, double amount, string currency)
            => RefuseCreateAsync(toAddress, amount, currency);

        public async Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
            => await RecordAsync(txHash, await NonEvmTransactionVerifier.GetNearAsync(IndexerUrl, txHash));

        public Task<bool> IsValidatorRunningAsync() => Task.FromResult(!string.IsNullOrWhiteSpace(IndexerUrl));
    }

    /// <summary>Cardano. Indexer-sourced: cardano-node has no by-hash HTTP query.</summary>
    public class CardanoValidatorService : ReadOnlyChainValidatorBase, ICardanoValidatorService
    {
        public CardanoValidatorService(IAuditTrail a, IConfiguration c, IEncryptionService e) : base(a, c, e) { }

        protected override string ChainName => "Cardano";

        private string? IndexerUrl => Endpoint("IndexerUrl", "CARDANO_INDEXER_URL");

        public Task<ValidatorTransactionResult> CreateCardanoTransactionAsync(string toAddress, double amount, string currency)
            => RefuseCreateAsync(toAddress, amount, currency);

        public async Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
            => await RecordAsync(txHash, await NonEvmTransactionVerifier.GetCardanoAsync(IndexerUrl, txHash));

        public Task<bool> IsValidatorRunningAsync() => Task.FromResult(!string.IsNullOrWhiteSpace(IndexerUrl));
    }

    /// <summary>Polkadot. Indexer-sourced: substrate does not index extrinsics by hash.</summary>
    public class PolkadotValidatorService : ReadOnlyChainValidatorBase, IPolkadotValidatorService
    {
        public PolkadotValidatorService(IAuditTrail a, IConfiguration c, IEncryptionService e) : base(a, c, e) { }

        protected override string ChainName => "Polkadot";

        private string? IndexerUrl => Endpoint("IndexerUrl", "POLKADOT_INDEXER_URL");
        private string? ApiKey => Endpoint("IndexerApiKey", "POLKADOT_INDEXER_API_KEY");

        public Task<ValidatorTransactionResult> CreatePolkadotTransactionAsync(string toAddress, double amount, string currency)
            => RefuseCreateAsync(toAddress, amount, currency);

        public async Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
            => await RecordAsync(txHash, await NonEvmTransactionVerifier.GetPolkadotAsync(IndexerUrl, txHash, ApiKey));

        public Task<bool> IsValidatorRunningAsync() => Task.FromResult(!string.IsNullOrWhiteSpace(IndexerUrl));
    }
}
