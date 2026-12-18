using System.Text.Json;
using Common.Fabric.Services.TreasuryCryptoPurchase;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Guards the treasury crypto-purchase request contract against the reintroduction of
/// client-settable flags that previously allowed a single authenticated caller to skip
/// whitelisting, compliance, LICK signature validation and the APPROVED-state check, or
/// to divert execution onto fabricating "direct" code paths.
/// </summary>
public sealed class TreasuryCryptoPurchaseBypassRemovalTests
{
    [Theory]
    [InlineData(typeof(CreateTreasuryCryptoIntentRequest), "BypassWhitelistCheck")]
    [InlineData(typeof(CreateTreasuryCryptoIntentRequest), "BypassComplianceCheck")]
    [InlineData(typeof(ApproveTreasuryCryptoIntentRequest), "BypassLickValidation")]
    [InlineData(typeof(ExecuteTreasuryCryptoIntentRequest), "ForceExecution")]
    [InlineData(typeof(ExecuteTreasuryCryptoIntentRequest), "UseDirectBankAccess")]
    [InlineData(typeof(ExecuteTreasuryCryptoIntentRequest), "UseDirectLiquidityAccess")]
    public void RequestContractsExposeNoBypassProperty(Type requestType, string propertyName)
    {
        Assert.Null(requestType.GetProperty(propertyName));
    }

    [Theory]
    [InlineData(typeof(CreateTreasuryCryptoIntentRequest))]
    [InlineData(typeof(ApproveTreasuryCryptoIntentRequest))]
    [InlineData(typeof(ExecuteTreasuryCryptoIntentRequest))]
    public void RequestContractsExposeNoBypassOrForceSurfaceAtAll(Type requestType)
    {
        var offenders = requestType
            .GetProperties()
            .Where(p => p.Name.Contains("Bypass", StringComparison.OrdinalIgnoreCase)
                        || p.Name.Contains("Force", StringComparison.OrdinalIgnoreCase)
                        || p.Name.StartsWith("UseDirect", StringComparison.OrdinalIgnoreCase))
            .Select(p => p.Name)
            .ToArray();

        Assert.Empty(offenders);
    }

    /// <summary>
    /// Even if a caller posts the retired flags, model binding must not resurrect them.
    /// </summary>
    [Fact]
    public void PostedBypassFlagsAreNotBoundOntoExecuteRequest()
    {
        const string body = """
        {
            "correlationId": "test-correlation",
            "executorKoreId": "KORE-TEST",
            "forceExecution": true,
            "useDirectBankAccess": true,
            "useDirectLiquidityAccess": true
        }
        """;

        var request = JsonSerializer.Deserialize<ExecuteTreasuryCryptoIntentRequest>(
            body,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

        Assert.NotNull(request);
        Assert.Equal("test-correlation", request!.CorrelationId);

        var booleanProperties = request.GetType()
            .GetProperties()
            .Where(p => p.PropertyType == typeof(bool))
            .Select(p => p.Name)
            .ToArray();

        Assert.Empty(booleanProperties);
    }
}
