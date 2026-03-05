namespace VerificationPortal.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("VerificationPortal", VerificationPortal.Core.ServiceInfo.Name);
    }
}
