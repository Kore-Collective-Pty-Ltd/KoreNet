namespace KoreVaults.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("KoreVaults", KoreVaults.Core.ServiceInfo.Name);
    }
}
