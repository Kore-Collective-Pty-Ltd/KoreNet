namespace KoreNet_Common.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("KoreNet.Common", KoreNet_Common.Core.ServiceInfo.Name);
    }
}
