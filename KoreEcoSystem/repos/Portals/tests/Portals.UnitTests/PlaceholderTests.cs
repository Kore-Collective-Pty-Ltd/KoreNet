namespace Portals.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("Portals", Portals.Core.ServiceInfo.Name);
    }
}
