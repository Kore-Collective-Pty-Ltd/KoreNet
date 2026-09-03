using Common.Fabric.Services;
using Xunit;

namespace Common.Fabric.Tests.Services;

public class GlobalKIPResetEscrowOmnifinalUetrTests
{
    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData("ABCD1234")]
    [InlineData("11111111111111111111111111111111")]
    public void RequireCanonicalUetr_RejectsMissingOrNoncanonicalValues(string? uetr)
    {
        var error = Assert.Throws<ArgumentException>(
            () => GlobalKIPResetEscrowOmnifinalOrchestrator.RequireCanonicalUetr(uetr));

        Assert.Equal("uetr", error.ParamName);
    }

    [Fact]
    public void RequireCanonicalUetr_PreservesCallerSuppliedCanonicalValue()
    {
        const string uetr = "A8D1D950-10E8-4A70-BB63-6FE7B5A52B6F";

        var validated = GlobalKIPResetEscrowOmnifinalOrchestrator.RequireCanonicalUetr(uetr);

        Assert.Same(uetr, validated);
    }
}