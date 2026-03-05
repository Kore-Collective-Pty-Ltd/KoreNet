namespace KoreNet_Config.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("KoreNet.Config", KoreNet_Config.Core.ServiceInfo.Name);
    }
}
