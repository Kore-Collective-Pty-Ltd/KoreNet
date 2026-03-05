namespace KoreLedger.UnitTests;

public class PlaceholderTests
{
    [Fact]
    public void ServiceInfo_Name_IsCorrect()
    {
        Assert.Equal("KoreLedger", KoreLedger.Core.ServiceInfo.Name);
    }
}
