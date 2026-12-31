using System.Security.Claims;
using System.Text.Json;
using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Tests;

public class SigningApprovalPolicyTests
{
    [Theory]
    [InlineData("ZAR")]
    [InlineData("USD")]
    [InlineData("EUR")]
    public void NativeCurrencyBoundaries(string currency)
    {
        const decimal limit = 1_000_000_000m;
        Assert.False(SigningApprovalPolicy.InBand(-1m, currency, true));
        Assert.False(SigningApprovalPolicy.InBand(0m, currency));
        Assert.True(SigningApprovalPolicy.InBand(limit - .01m, currency));
        Assert.False(SigningApprovalPolicy.InBand(limit, currency));
        Assert.True(SigningApprovalPolicy.InBand(limit, currency, true));
        Assert.False(SigningApprovalPolicy.InBand(limit + .01m, currency, true));
    }

    [Theory]
    [InlineData("GBP")]
    [InlineData("BTC")]
    [InlineData(null)]
    public void NoImplicitFx(string? currency) =>
        Assert.False(SigningApprovalPolicy.InBand(1m, currency, true));

    [Fact]
    public void IdentityMustMatchTenantObjectAndMaker()
    {
        var oid = Guid.NewGuid().ToString();
        var tenant = Guid.NewGuid().ToString();
        var path = Path.GetTempFileName();
        try
        {
            File.WriteAllText(path, JsonSerializer.Serialize(new
            {
                signers = new[] { new { signerId = SigningApprovalPolicy.Owner, role = "owner", entraObjectId = oid } }
            }));
            var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["AzureAd:TenantId"] = tenant, [EscrowSignerRoster.ConfigKey] = path
            }).Build();
            ClaimsPrincipal User(string id, string tid) => new(new ClaimsIdentity(new[]
            {
                new Claim("oid", id), new Claim("tid", tid), new Claim("sub", "maker"),
                new Claim("iss", $"https://login.microsoftonline.com/{tid}/v2.0"),
                new Claim("scp", "access_as_user"), new Claim("email", SigningApprovalPolicy.Owner)
            }, "Bearer"));
            Assert.True(SigningApprovalPolicy.OwnerInitiated(config, User(oid, tenant), "maker"));
            Assert.False(SigningApprovalPolicy.OwnerInitiated(config, User(oid, tenant), "system"));
            Assert.False(SigningApprovalPolicy.OwnerInitiated(config, User(Guid.NewGuid().ToString(), tenant), "maker"));
            Assert.False(SigningApprovalPolicy.OwnerInitiated(config, User(oid, Guid.NewGuid().ToString()), "maker"));
            Assert.False(SigningApprovalPolicy.OwnerInitiated(config, null, SigningApprovalPolicy.Owner));
        }
        finally { File.Delete(path); }
    }

    [Fact]
    public void ApprovalIsBoundToEscrowAndLeavesSignaturesEmpty()
    {
        var row = new EscrowSettlementEntity
        {
            EscrowId = "test", Uetr = "unique", Amount = 100m, Currency = "USD",
            TreasuryHoldId = "held", FinalStatus = "INITIATED_AWAITING_BANK_CONFIRMATION"
        };
        Assert.True(SigningApprovalPolicy.Open(row));
        Assert.Null(SigningApprovalPolicy.Authority(row));
        var decision = new InternalDecision(SigningApprovalPolicy.Agent, "Verified", "decision-1",
            "evidence-1", "escrow", row.EscrowId, SigningApprovalPolicy.EscrowRevision(row), DateTime.UtcNow);
        row.SignoffApproval = SigningApprovalPolicy.Store(row, decision);
        row.Amount = 100.0000000000m;
        Assert.False(SigningApprovalPolicy.Open(row));
        Assert.Equal("IRON_SHEIKH_APPROVED", SigningApprovalPolicy.Authority(row));
        Assert.Empty(row.TreasurySignature);
        Assert.Empty(row.LegalSignature);
        Assert.False(row.BankCreditConfirmed);
        row.Amount += .01m;
        Assert.Throws<InvalidOperationException>(() => SigningApprovalPolicy.Authority(row));
    }
}
