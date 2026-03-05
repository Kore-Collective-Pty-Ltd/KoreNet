namespace KORS.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("KORS", KORS.Core.ServiceInfo.Name);
    }
}
