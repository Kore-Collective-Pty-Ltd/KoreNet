using Xunit;
using KoreNet.Shared.Core.Canonicalization;

namespace KoreNet_Shared.UnitTests;

public class CanonicalSerializerTests
{
    [Fact]
    public void Canonicalize_SortsKeysAlphabetically()
    {
        var input = "{\"z\": 1, \"a\": 2, \"m\": 3}";
        var result = CanonicalSerializer.Canonicalize(input);
        Assert.Equal("{\"a\":2,\"m\":3,\"z\":1}", result);
    }

    [Fact]
    public void CanonicalHash_IsDeterministic()
    {
        var json = "{\"hello\": \"world\"}";
        var hash1 = CanonicalSerializer.CanonicalHashHex(json);
        var hash2 = CanonicalSerializer.CanonicalHashHex(json);
        Assert.Equal(hash1, hash2);
    }

    [Fact]
    public void Canonicalize_HandlesDifferentKeyOrder()
    {
        var json1 = "{\"b\": 1, \"a\": 2}";
        var json2 = "{\"a\": 2, \"b\": 1}";
        Assert.Equal(
            CanonicalSerializer.CanonicalHashHex(json1),
            CanonicalSerializer.CanonicalHashHex(json2));
    }

    [Fact]
    public void Canonicalize_HandlesNestedObjects()
    {
        var input = "{\"z\": {\"b\": 2, \"a\": 1}, \"a\": 0}";
        var result = CanonicalSerializer.Canonicalize(input);
        Assert.Equal("{\"a\":0,\"z\":{\"a\":1,\"b\":2}}", result);
    }
}
