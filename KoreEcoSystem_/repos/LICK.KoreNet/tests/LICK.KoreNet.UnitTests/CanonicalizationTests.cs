using Xunit;
using LICK.KoreNet.Core.Canonicalization;

namespace LICK.KoreNet.UnitTests;

public class CanonicalizationTests
{
    [Fact]
    public void Canonicalize_SortsKeys()
    {
        var input = "{\"z\": 1, \"a\": 2}";
        var result = LickCanonicalizer.Canonicalize(input);
        Assert.Equal("{\"a\":2,\"z\":1}", result);
    }

    [Fact]
    public void CanonicalHash_IsDeterministic()
    {
        var json = "{\"hello\": \"world\"}";
        var h1 = LickCanonicalizer.CanonicalHashHex(json);
        var h2 = LickCanonicalizer.CanonicalHashHex(json);
        Assert.Equal(h1, h2);
        Assert.NotEmpty(h1);
    }

    [Fact]
    public void Canonicalize_DifferentOrderSameHash()
    {
        var j1 = "{\"b\": 1, \"a\": 2}";
        var j2 = "{\"a\": 2, \"b\": 1}";
        Assert.Equal(LickCanonicalizer.CanonicalHashHex(j1), LickCanonicalizer.CanonicalHashHex(j2));
    }

    [Fact]
    public void Canonicalize_NestedObjects()
    {
        var input = "{\"z\": {\"b\": 2, \"a\": 1}, \"a\": 0}";
        var result = LickCanonicalizer.Canonicalize(input);
        Assert.Equal("{\"a\":0,\"z\":{\"a\":1,\"b\":2}}", result);
    }

    [Fact]
    public void Canonicalize_Arrays()
    {
        var input = "{\"arr\": [3, 1, 2], \"name\": \"test\"}";
        var result = LickCanonicalizer.Canonicalize(input);
        Assert.Equal("{\"arr\":[3,1,2],\"name\":\"test\"}", result);
    }
}
