namespace GBCC.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("GBCC", GBCC.Core.ServiceInfo.Name);
    }
}
