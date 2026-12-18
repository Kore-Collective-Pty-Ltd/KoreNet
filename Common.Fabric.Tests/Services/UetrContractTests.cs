using Common.Fabric.Validation;
using Xunit;

namespace Common.Fabric.Tests.Services;

public sealed class UetrContractTests
{
    [Fact]
    public void RequireCanonical_PreservesCanonicalUuidV4()
    {
        const string uetr = "c4d8e3d1-9c63-4b98-89d6-c24b5f8b7a32";

        Assert.Equal(uetr, UetrContract.RequireCanonical(uetr));
    }

    [Fact]
    public void RequireCanonical_NormalizesCaseAndWhitespace()
    {
        const string uetr = " C4D8E3D1-9C63-4B98-89D6-C24B5F8B7A32 ";

        Assert.Equal(
            "c4d8e3d1-9c63-4b98-89d6-c24b5f8b7a32",
            UetrContract.RequireCanonical(uetr));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("not-a-uetr")]
    [InlineData("6ba7b810-9dad-11d1-80b4-00c04fd430c8")]
    [InlineData("0198a8df-2eb1-7cf0-83b1-98b47ae20c8d")]
    public void RequireCanonical_RejectsMissingMalformedOrNonV4(string? value)
    {
        Assert.Throws<ArgumentException>(() => UetrContract.RequireCanonical(value));
    }
}
