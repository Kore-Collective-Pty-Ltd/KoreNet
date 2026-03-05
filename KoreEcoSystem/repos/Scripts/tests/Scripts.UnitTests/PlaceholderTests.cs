namespace Scripts.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("Scripts", Scripts.Core.ServiceInfo.Name);
    }
}
