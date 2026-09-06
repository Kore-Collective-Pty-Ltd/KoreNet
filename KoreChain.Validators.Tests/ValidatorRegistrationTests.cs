using Common.Fabric.Audit;
using Common.Fabric.Security;
using KoreChain.Validators.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreChain.Validators.Tests;

/// <summary>
/// The coordinator takes 114 validator interfaces as constructor parameters, so one missing
/// registration makes it unresolvable. A compile check cannot catch that - only building the
/// container can. ISolanaValidatorService was missing and nothing noticed.
/// </summary>
public class ValidatorRegistrationTests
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

        // ValidateOnBuild surfaces a missing dependency here rather than on the first request.
        return services.BuildServiceProvider(new ServiceProviderOptions
        {
            ValidateOnBuild = true,
            ValidateScopes = true,
        });
    }

    [Fact]
    public void Container_resolves_the_coordinator_with_every_dependency_satisfied()
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();

        var coordinator = scope.ServiceProvider.GetRequiredService<IValidatorCoordinatorService>();

        Assert.NotNull(coordinator);
    }

    [Fact]
    public void Solana_validator_is_registered()
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();

        Assert.NotNull(scope.ServiceProvider.GetRequiredService<KoreChain.Validators.Types.ISolanaValidatorService>());
    }

    [Theory]
    [InlineData(typeof(KoreChain.Validators.Types.IAptosValidatorService))]
    [InlineData(typeof(KoreChain.Validators.Types.ICardanoValidatorService))]
    [InlineData(typeof(KoreChain.Validators.Types.ICosmosValidatorService))]
    [InlineData(typeof(KoreChain.Validators.Types.INearValidatorService))]
    [InlineData(typeof(KoreChain.Validators.Types.IPolkadotValidatorService))]
    public void Previously_unimplemented_validators_resolve(Type serviceType)
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();

        Assert.NotNull(scope.ServiceProvider.GetRequiredService(serviceType));
    }

    [Fact]
    public async Task Unconfigured_endpoint_fails_closed_rather_than_reporting_success()
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();

        var aptos = scope.ServiceProvider.GetRequiredService<KoreChain.Validators.Types.IAptosValidatorService>();
        var result = await aptos.ValidateTransactionAsync(new string('a', 64));

        Assert.False(result.Success);
        Assert.Contains("not configured", result.Error, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task Transaction_creation_is_refused_rather_than_fabricated()
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();

        var cardano = scope.ServiceProvider.GetRequiredService<KoreChain.Validators.Types.ICardanoValidatorService>();

        await Assert.ThrowsAsync<InvalidOperationException>(
            () => cardano.CreateCardanoTransactionAsync("addr1", 1.0, "ADA"));
    }

    /// <summary>
    /// The node-URL guard moved from the constructor to the call so the object graph can be
    /// built. That is only safe if an unconfigured validator still refuses to confirm, so this
    /// pins the property directly rather than trusting the refactor.
    /// </summary>
    [Theory]
    [InlineData(typeof(IBitcoinCashValidatorService))]
    [InlineData(typeof(IBitcoinGoldValidatorService))]
    [InlineData(typeof(IDogecoinValidatorService))]
    public async Task Unconfigured_bitcoin_family_validator_never_confirms(Type serviceType)
    {
        using var provider = BuildProvider();
        using var scope = provider.CreateScope();

        var validator = scope.ServiceProvider.GetRequiredService(serviceType);
        var method = serviceType.GetMethod("ValidateTransactionAsync")!;

        var task = (Task)method.Invoke(validator, new object[] { new string('a', 64) })!;
        await task;

        var result = (KoreChain.Validators.Types.ValidatorTransactionResult)
            task.GetType().GetProperty("Result")!.GetValue(task)!;

        Assert.False(result.Success);
        Assert.NotNull(result.Error);
    }
}
