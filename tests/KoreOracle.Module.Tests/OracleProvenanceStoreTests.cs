using KoreOracle.Module.Services;
using Xunit;

namespace KoreOracle.Module.Tests;

public sealed class OracleProvenanceStoreTests
{
    [Fact]
    public void FindInAnchorJson_ReturnsExactPersistedMerkleNode()
    {
        const string hash = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef";
        const string anchor = """
            {"merkle_tree":{"nodes":[{"dataId":"other","hash":"ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"},{"dataId":"KORE-123","hash":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}]}}
            """;

        var result = PostgresOracleProvenanceStore.FindInAnchorJson("KORE-123", anchor, "epoch-7", "SEALED", new DateTime(2026, 8, 22, 0, 0, 0, DateTimeKind.Utc));

        Assert.NotNull(result);
        Assert.Equal(hash, result.ActualHash);
        Assert.Equal("epoch-7", result.EpochId);
        Assert.Contains("postgres:genesis_anchors", result.Sources);
    }

    [Fact]
    public void FindInAnchorJson_DoesNotUsePartialIdentifierMatches()
    {
        const string anchor = """
            {"merkle_tree":{"nodes":[{"dataId":"KORE-1234","hash":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}]}}
            """;

        Assert.Null(PostgresOracleProvenanceStore.FindInAnchorJson("KORE-123", anchor, "epoch-7", "SEALED", DateTime.UtcNow));
    }
}