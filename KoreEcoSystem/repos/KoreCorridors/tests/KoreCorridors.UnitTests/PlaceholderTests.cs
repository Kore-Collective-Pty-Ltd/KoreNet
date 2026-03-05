namespace KoreCorridors.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("KoreCorridors", KoreCorridors.Core.ServiceInfo.Name);
    }
}
