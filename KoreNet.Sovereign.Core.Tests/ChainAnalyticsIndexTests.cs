using KoreNet.Sovereign.Core.Services;
using Xunit;

namespace KoreNet.Sovereign.Core.Tests;

public sealed class ChainAnalyticsIndexTests
{
    [Fact]
    public void Build_ValidChainComputesFinalityAndProof()
    {
        var blocks = new[] { Block(1, 'a', '0', "t1"), Block(2, 'b', 'a', "t2"), Block(3, 'c', 'b', "t3") };
        var report = new ChainAnalyticsIndex().Build(blocks, 2);
        Assert.True(report.Valid);
        Assert.Equal(2, report.FinalizedTransactions);
        Assert.Equal(64, report.IndexSha256.Length);
    }

    [Fact]
    public void Build_DetectsParentMismatchAndDuplicateTransaction()
    {
        var blocks = new[] { Block(1, 'a', '0', "same"), Block(2, 'b', 'f', "same") };
        var report = new ChainAnalyticsIndex().Build(blocks, 1);
        Assert.False(report.Valid);
        Assert.Contains(report.Findings, item => item.StartsWith("PARENT_MISMATCH"));
        Assert.Contains(report.Findings, item => item.StartsWith("DUPLICATE_TRANSACTION"));
    }

    private static IndexedChainBlock Block(long height, char hash, char parent, string tx) => new(
        height, new string(hash, 64), new string(parent, 64),
        new DateTime(2026, 7, 11, 0, 0, 0, DateTimeKind.Utc).AddMinutes(height),
        [new IndexedChainTransaction(Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(tx))).ToLowerInvariant(), "from", "to", 1m, [])]);
}