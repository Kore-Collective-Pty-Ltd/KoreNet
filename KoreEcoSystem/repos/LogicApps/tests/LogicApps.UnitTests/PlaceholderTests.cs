namespace LogicApps.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("LogicApps", LogicApps.Core.ServiceInfo.Name);
    }
}
