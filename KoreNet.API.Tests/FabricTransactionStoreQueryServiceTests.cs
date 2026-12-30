using KoreNet.API.Services.Fleet;
using KoreNet.API.Services.Gateway;
using Xunit;

namespace KoreNet.API.Tests;

public class FabricTransactionStoreQueryServiceTests
{
    private readonly FabricTransactionStoreQueryService _service = new(new FabricFleetRouteStore());

    [Theory]
    [InlineData("b046d265-a69e-45c6-aeb2-e74106969b0d")]
    [InlineData("ROUTE-does-not-exist")]
    public void Query_NeverReportsUnknownRecordAsPosted_EvenWithOverrideArmed(string uetr)
    {
        var previous = Environment.GetEnvironmentVariable("KORENET_SOVEREIGN_STACK_OVERRIDE");
        Environment.SetEnvironmentVariable("KORENET_SOVEREIGN_STACK_OVERRIDE", "1");
        try
        {
            var result = _service.Query(uetr);

            Assert.False(result.Found);
            Assert.NotEqual("POSTED", result.CoreStatus);
            Assert.NotEqual("SYNCED", result.KoreStatus);
        }
        finally
        {
            Environment.SetEnvironmentVariable("KORENET_SOVEREIGN_STACK_OVERRIDE", previous);
        }
    }
}
