using System;
using BlockchainMonitor.Module.Services;
using Xunit;

namespace Sentinel.FailClosed.Tests;

/// <summary>
/// One confirmation depth was applied to five chains. At the configured default of
/// 12, BSC and TRON were credited before their own consensus considers the block
/// final, so a reorg could reverse a credited deposit.
/// </summary>
public sealed class ChainFinalityTests
{
    [Theory]
    [InlineData("BTC", 6)]
    [InlineData("ETH", 12)]
    [InlineData("BNB", 15)]
    [InlineData("TRON", 19)]
    public void EachChainDeclaresItsOwnMinimum(string chain, int expected)
    {
        // Configured below the minimum must not lower it.
        Assert.Equal(expected, ChainFinality.RequiredConfirmations(chain, configured: 1));
    }

    [Fact]
    public void TheOldGlobalDefaultWasBelowFinalityOnTwoChains()
    {
        const int oldGlobalDefault = 12;

        Assert.True(ChainFinality.RequiredConfirmations("BNB", oldGlobalDefault) > oldGlobalDefault);
        Assert.True(ChainFinality.RequiredConfirmations("TRON", oldGlobalDefault) > oldGlobalDefault);
    }

    [Fact]
    public void ConfigurationMayTightenButNeverLoosen()
    {
        Assert.Equal(50, ChainFinality.RequiredConfirmations("BTC", configured: 50));
        Assert.Equal(6, ChainFinality.RequiredConfirmations("BTC", configured: 0));
        Assert.Equal(6, ChainFinality.RequiredConfirmations("BTC", configured: -5));
    }

    [Fact]
    public void UndeclaredChainRefusesRatherThanDefaulting()
    {
        // Defaulting is how a deposit gets credited before that chain calls it final.
        Assert.Throws<ArgumentOutOfRangeException>(
            () => ChainFinality.RequiredConfirmations("SOL", configured: 12));
    }

    [Fact]
    public void UsdtHasNoSingleDepthBecauseItIsNotAChain()
    {
        // It settles on TRON and Ethereum, which finalise at different depths.
        Assert.False(ChainFinality.IsKnown("USDT"));
        Assert.Throws<ArgumentOutOfRangeException>(
            () => ChainFinality.RequiredConfirmations("USDT", configured: 12));
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData(null)]
    public void MissingChainIsRejected(string? chain)
    {
        Assert.Throws<ArgumentException>(
            () => ChainFinality.RequiredConfirmations(chain!, configured: 12));
    }

    [Theory]
    [InlineData("btc")]
    [InlineData("  ETH  ")]
    public void ChainLookupToleratesCaseAndSurroundingSpace(string chain)
    {
        Assert.True(ChainFinality.IsKnown(chain));
    }
}
