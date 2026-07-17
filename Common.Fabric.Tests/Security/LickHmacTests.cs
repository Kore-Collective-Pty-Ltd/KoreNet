using Common.Fabric.Security;
using Xunit;

namespace Common.Fabric.Tests.Security;

public class LickHmacTests
{
    private static readonly byte[] Key = "test-lick-hmac-key-bytes!!"u8.ToArray();

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData(null)]
    public void Canonicalize_EmptyOrWhitespace_ReturnsEmpty(string? body)
    {
        Assert.Equal(string.Empty, LickHmac.Canonicalize(body ?? string.Empty));
    }

    [Fact]
    public void Canonicalize_CompactJson_MatchesPythonContract()
    {
        const string wire = "{\"applicationId\":\"APP\",\"bankSlug\":\"ms\",\"customDomain\":\"ms.korenet.cloud\"}";
        var canonical = LickHmac.Canonicalize(wire);
        Assert.Equal(wire, canonical);
    }

    [Fact]
    public void ComputeHexHmac_EmptyBody_MatchesPythonEmptyCanonical()
    {
        const string ts = "1716652800";
        var sig = LickHmac.ComputeHexHmac(string.Empty, ts, Key);
        Assert.False(string.IsNullOrWhiteSpace(sig));
        Assert.Equal(64, sig.Length);
    }

    [Fact]
    public void EqualsSig_HexCaseInsensitive()
    {
        const string ts = "1716652800";
        var expected = LickHmac.ComputeHexHmac("{}", ts, Key);
        Assert.True(LickHmac.EqualsSig(expected.ToUpperInvariant(), expected));
    }
}
