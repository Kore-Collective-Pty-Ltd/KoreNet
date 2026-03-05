namespace RegulatorPacks.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("RegulatorPacks", RegulatorPacks.Core.ServiceInfo.Name);
    }
}
