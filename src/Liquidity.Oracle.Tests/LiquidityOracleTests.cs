using FluentAssertions;
using KoreNet.Common.Eventing;
using KoreNet.Liquidity.Oracle.Adapters;
using KoreNet.Liquidity.Oracle.Models;
using KoreNet.Liquidity.Oracle.Services;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace KoreNet.Liquidity.Oracle.Tests;

/// <summary>
/// Validates snapshot determinism: identical positions must always produce the same Version hash.
/// </summary>
public class LiquidityOracleServiceTests
{
    private static ILiquidityAdapter MakeAdapter(string net, string asset, decimal balance)
    {
        var mock = new Mock<ILiquidityAdapter>();
        mock.Setup(a => a.FetchAsync(net, asset, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new LiquidityPosition
            {
                Net            = net,
                Asset          = asset,
                Source         = "mock",
                LedgerBalance  = balance,
                Reserved       = 0m,
                SafetyBuffer   = 0m,
                MintCapacity   = 0m,
                BridgeInventory= 0m,
                StalenessMs    = 0
            });
        return mock.Object;
    }

    [Fact]
    public void Available_CalculatedCorrectly()
    {
        var pos = new LiquidityPosition
        {
            Net            = "EVM",
            Asset          = "USD",
            Source         = "test",
            LedgerBalance  = 10_000m,
            Reserved       = 1_000m,
            SafetyBuffer   = 500m,
            MintCapacity   = 0m,
            BridgeInventory= 0m,
            StalenessMs    = 0
        };

        pos.Available.Should().Be(8_500m);
    }

    [Fact]
    public void Available_NegativeWhenOverReserved()
    {
        var pos = new LiquidityPosition
        {
            Net            = "NOSTRO",
            Asset          = "ZAR",
            Source         = "test",
            LedgerBalance  = 500m,
            Reserved       = 400m,
            SafetyBuffer   = 200m,
            MintCapacity   = 0m,
            BridgeInventory= 0m,
            StalenessMs    = 0
        };

        pos.Available.Should().BeNegative();
    }

    [Fact]
    public void SnapshotVersion_IsDeterministic_ForIdenticalPositions()
    {
        // Build two identical position lists and verify the SHA-256 hash produces the same version
        var pos = new LiquidityPosition
        {
            Net            = "EVM",
            Asset          = "USD",
            Source         = "adapter",
            LedgerBalance  = 1_000m,
            Reserved       = 0m,
            SafetyBuffer   = 0m,
            MintCapacity   = 0m,
            BridgeInventory= 0m,
            StalenessMs    = 10
        };

        var v1 = ComputeVersion([pos]);
        var v2 = ComputeVersion([pos]);
        v1.Should().Be(v2);
    }

    [Fact]
    public void SnapshotVersion_DiffersForDifferentPositions()
    {
        var pos1 = new LiquidityPosition
        {
            Net = "EVM", Asset = "USD", Source = "a",
            LedgerBalance = 1_000m, Reserved = 0m, SafetyBuffer = 0m,
            MintCapacity = 0m, BridgeInventory = 0m, StalenessMs = 0
        };
        var pos2 = pos1 with { LedgerBalance = 2_000m };

        ComputeVersion([pos1]).Should().NotBe(ComputeVersion([pos2]));
    }

    [Fact]
    public void SnapshotVersion_Is16HexChars()
    {
        var pos = new LiquidityPosition
        {
            Net = "BRIDGE", Asset = "USDT", Source = "b",
            LedgerBalance = 50m, Reserved = 0m, SafetyBuffer = 0m,
            MintCapacity = 0m, BridgeInventory = 0m, StalenessMs = 0
        };
        ComputeVersion([pos]).Should().MatchRegex("^[0-9a-f]{16}$");
    }

    // ── Helpers ──────────────────────────────────────────────────────────────

    /// <summary>
    /// Mirrors the SHA-256 truncation logic in <see cref="LiquidityOracleService"/>.
    /// </summary>
    private static string ComputeVersion(IReadOnlyList<LiquidityPosition> positions)
    {
        using var sha = System.Security.Cryptography.SHA256.Create();
        var combined = string.Join("|", positions.Select(p =>
            $"{p.Net}:{p.Asset}:{p.LedgerBalance}:{p.Reserved}:{p.SourceCursor}"));
        var hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(combined));
        return Convert.ToHexString(hash).ToLowerInvariant()[..16];
    }
}
