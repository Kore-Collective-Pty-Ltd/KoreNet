using Common.Fabric.Audit;
using Common.Fabric.Security;
using KoreChain.Validators.Services;
using KoreChain.Validators.Types;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreChain.Validators.Tests;

/// <summary>
/// These pin the absence of fabricated status. Each one previously passed against a hardcoded
/// literal - a transfer reported as successful without a broadcast, a validator reported as
/// running without a probe, a signature "verified" by measuring a string.
/// </summary>
public class FabricatedStatusRegressionTests
{
    private static ServiceProvider BuildProvider()
    {
        var services = new ServiceCollection();

        services.AddLogging();
        services.AddSingleton<IConfiguration>(
            new ConfigurationBuilder().AddInMemoryCollection().Build());
        services.AddScoped<IAuditTrail, AuditTrail>();
        services.AddScoped<IEncryptionService, EncryptionService>();

        services.AddKoreChainValidators();

        return services.BuildServiceProvider(new ServiceProviderOptions
        {
            ValidateOnBuild = true,
            ValidateScopes = true,
        });
    }

    [Fact]
    public async Task Evm_transfer_without_a_broadcast_path_is_refused_not_reported_successful()
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();

        var baseChain = scope.ServiceProvider.GetRequiredService<IBaseValidatorService>();
        var result = await baseChain.CreateBaseTransactionAsync("0x0000000000000000000000000000000000000001", 1.0, "USDT");

        Assert.False(result.Success);
        Assert.NotNull(result.Error);
        Assert.Null(result.TransactionHash);
    }

    /// <summary>
    /// No node URL configured means nothing was probed, which is not the same as running.
    /// </summary>
    [Theory]
    [InlineData(typeof(IArkValidatorService))]
    [InlineData(typeof(ITezosValidatorService))]
    [InlineData(typeof(IZilliqaValidatorService))]
    public async Task Unconfigured_validator_does_not_report_itself_running(Type serviceType)
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();

        var validator = scope.ServiceProvider.GetRequiredService(serviceType);
        var method = serviceType.GetMethod("IsValidatorRunningAsync")!;
        var running = await (Task<bool>)method.Invoke(validator, Array.Empty<object>())!;

        Assert.False(running);
    }

    [Fact]
    public async Task Well_formed_signature_alone_does_not_pass_cryptographic_validation()
    {
        Environment.SetEnvironmentVariable("KORECHAIN_SIGNATURE_VERIFIER_ENDPOINT", null);
        var layer = new CryptographicValidationLayer(NullLogger.Instance);

        var block = new Block
        {
            BlockHash = new string('a', 64),
            PreviousBlockHash = new string('b', 64),
            ValidatorSignature = new string('c', 128),
            Header = new BlockHeader { MerkleRoot = new string('d', 64), ValidatorKoreId = "KORE-VALIDATOR-1" },
        };

        var result = await layer.ValidateBlockAsync(block);

        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, e => e.Contains("not cryptographically verified", StringComparison.OrdinalIgnoreCase));
    }

    [Fact]
    public async Task Well_formed_transaction_signature_alone_does_not_pass_cryptographic_validation()
    {
        Environment.SetEnvironmentVariable("KORECHAIN_SIGNATURE_VERIFIER_ENDPOINT", null);
        var layer = new CryptographicValidationLayer(NullLogger.Instance);

        var transaction = new Transaction
        {
            TransactionHash = new string('e', 64),
            TransactionKoreId = "KORE-TX-1",
            Signature = new string('f', 128),
        };

        var result = await layer.ValidateTransactionAsync(transaction);

        Assert.False(result.IsValid);
        Assert.Contains(result.Errors, e => e.Contains("not cryptographically verified", StringComparison.OrdinalIgnoreCase));
    }

    [Fact]
    public void Unscored_validation_reports_no_confidence_rather_than_full_confidence()
    {
        Assert.Null(new ValidationResult().ConfidenceScore);
    }

    /// <summary>
    /// Proof-of-authority silently compared against an empty array, so the authorised set was
    /// neither loaded nor reported as missing. It must now fail loudly when unconfigured.
    /// </summary>
    [Fact]
    public async Task Consensus_without_an_authority_registry_fails_loudly()
    {
        Environment.SetEnvironmentVariable("KORECHAIN_STAKE_REGISTRY_ENDPOINT", null);
        Environment.SetEnvironmentVariable("KORECHAIN_AUTHORITY_REGISTRY_ENDPOINT", null);

        var consensus = new KoreConsensusMechanism(
            NullLogger<KoreConsensusMechanism>.Instance,
            new AuditTrail(NullLogger<AuditTrail>.Instance));

        var block = new Block
        {
            BlockHash = new string('a', 64),
            Header = new BlockHeader { ValidatorKoreId = "KORE-VALIDATOR-1" },
        };

        await Assert.ThrowsAsync<InvalidOperationException>(() => consensus.CheckConsensusAsync(block));
    }
}
