namespace Sentinel.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("Sentinel", Sentinel.Core.ServiceInfo.Name);
    }
}
