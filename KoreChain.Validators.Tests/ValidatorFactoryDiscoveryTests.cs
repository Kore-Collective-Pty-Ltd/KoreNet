using KoreChain.Validators.Services;
using Xunit;

namespace KoreChain.Validators.Tests;

/// <summary>
/// The host previously registered 2 of the per-chain validator services and never called
/// AddKoreValidators at all, so the validation-layer stack and every other chain were
/// unreachable while the process still reported healthy. These tests keep that from recurring.
/// </summary>
public class ValidatorFactoryDiscoveryTests
{
    [Fact]
    public void Discovery_finds_the_whole_chain_validator_fleet()
    {
        var pairs = ValidatorFactory.DiscoverChainValidatorServices();

        // Guards against a convention change silently emptying the registry; the fleet was
        // 111 services when this was wired.
        Assert.True(pairs.Length >= 100, $"expected the full fleet, found {pairs.Length}");
    }

    [Fact]
    public void Every_discovered_service_exposes_its_own_interface()
    {
        var pairs = ValidatorFactory.DiscoverChainValidatorServices();

        Assert.All(pairs, pair =>
        {
            Assert.Equal("I" + pair.Implementation.Name, pair.Contract.Name);
            Assert.True(pair.Contract.IsAssignableFrom(pair.Implementation));
        });
    }

    [Fact]
    public void No_interface_is_claimed_by_two_implementations()
    {
        var pairs = ValidatorFactory.DiscoverChainValidatorServices();

        var duplicates = pairs
            .GroupBy(pair => pair.Contract)
            .Where(group => group.Count() > 1)
            .Select(group => group.Key.Name)
            .ToArray();

        Assert.True(duplicates.Length == 0, $"ambiguous registrations: {string.Join(", ", duplicates)}");
    }

    [Fact]
    public void Discovery_excludes_abstract_base_validators()
    {
        var pairs = ValidatorFactory.DiscoverChainValidatorServices();

        Assert.All(pairs, pair => Assert.False(pair.Implementation.IsAbstract));
    }
}
