using System.Linq;
using System.Text.Json;
using KoreNet.API.Models;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// High-value transfers and bank-side credit line activation previously honoured client-settable
/// flags that skipped multi-signature validation or reported a bank activation that never happened.
/// </summary>
public sealed class TransferAndCreditBypassRemovalTests
{
    [Theory]
    [InlineData(typeof(CreditLineActivationRequest))]
    [InlineData(typeof(BulkCreditLineActivationRequest))]
    public void CreditLineActivationRequestsExposeNoForceFlag(Type requestType)
    {
        Assert.Null(requestType.GetProperty("ForceActivation"));

        var offenders = requestType
            .GetProperties()
            .Where(p => p.Name.Contains("Force", StringComparison.OrdinalIgnoreCase)
                        || p.Name.Contains("Bypass", StringComparison.OrdinalIgnoreCase)
                        || p.Name.Contains("Override", StringComparison.OrdinalIgnoreCase))
            .Select(p => p.Name)
            .ToArray();

        Assert.Empty(offenders);
    }

    [Fact]
    public void PostedForceActivationIsNotBound()
    {
        const string body = """
        {
            "banks": ["HSBC"],
            "forceActivation": true
        }
        """;

        var request = JsonSerializer.Deserialize<BulkCreditLineActivationRequest>(
            body,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

        Assert.NotNull(request);
        Assert.Equal(new[] { "HSBC" }, request!.Banks);

        var booleanProperties = request.GetType()
            .GetProperties()
            .Where(p => p.PropertyType == typeof(bool))
            .Select(p => p.Name)
            .ToArray();

        Assert.Empty(booleanProperties);
    }

    /// <summary>
    /// Multi-signature validation on high-value transfers must not be skippable from the request body.
    /// </summary>
    [Theory]
    [InlineData(typeof(VaultToBankTransferRequest))]
    [InlineData(typeof(FnbFromVaultTransferRequest))]
    public void TransferRequestsExposeNoSignatureBypass(Type requestType)
    {
        Assert.Null(requestType.GetProperty("BypassSignatures"));
        Assert.Null(requestType.GetProperty("AutoApprove"));
        Assert.Null(requestType.GetProperty("SuperadminOverride"));
    }

    [Fact]
    public void PostedSignatureBypassIsNotBound()
    {
        const string body = """
        {
            "vaultId": "VAULT-1",
            "bankAccountId": "ACC-1",
            "amount": 250000000,
            "bypassSignatures": true,
            "autoApprove": true,
            "superadminOverride": true
        }
        """;

        var request = JsonSerializer.Deserialize<VaultToBankTransferRequest>(
            body,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

        Assert.NotNull(request);
        Assert.Equal(250000000m, request!.Amount);

        var booleanProperties = request.GetType()
            .GetProperties()
            .Where(p => p.PropertyType == typeof(bool))
            .Select(p => p.Name)
            .ToArray();

        Assert.Empty(booleanProperties);
    }
}
