using System.Globalization;
using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text.Json;
using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.IdentityModel.Tokens;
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
        Assert.False(SigningApprovalPolicy.InBand(limit, currency, true));
        Assert.False(SigningApprovalPolicy.InBand(limit + .01m, currency, true));
    }

    [Theory]
    [InlineData("GBP")]
    [InlineData("BTC")]
    [InlineData(null)]
    public void NoImplicitFx(string? currency) =>
        Assert.False(SigningApprovalPolicy.InBand(1m, currency, true));

    [Theory]
    [InlineData("ZAR", 2000000000d, .05d, 100000000d)]
    [InlineData("EUR", 800000000d, 1.1d, 880000000d)]
    [InlineData("USD", 999999999d, 1d, 999999999d)]
    public void OwnerPolicyUsesActualUsdValue(string currency, double amount, double rate, double expected)
    {
        var now = DateTime.UtcNow;
        var value = SigningApprovalPolicy.ValueAtRate((decimal)amount, currency, (decimal)rate, now, now,
            currency == "USD" ? "USD_DENOMINATION" : "FABRIC_FX_RATES");
        Assert.NotNull(value);
        Assert.Equal((decimal)expected, value!.Amount);
    }

    [Fact]
    public void OwnerValueRejectsThresholdStaleMissingAndInvalidQuotes()
    {
        var now = DateTime.UtcNow;
        Assert.Null(SigningApprovalPolicy.ValueAtRate(1_000_000_000m, "USD", 1m, now, now, "USD_DENOMINATION"));
        Assert.Null(SigningApprovalPolicy.ValueAtRate(950_000_000m, "EUR", 1.1m, now, now, "FABRIC_FX_RATES"));
        Assert.Null(SigningApprovalPolicy.ValueAtRate(10m, "EUR", 0m, now, now, "FABRIC_FX_RATES"));
        Assert.Null(SigningApprovalPolicy.ValueAtRate(10m, "EUR", 1m, now.AddHours(-1), now, "FABRIC_FX_RATES"));
        Assert.Null(SigningApprovalPolicy.ValueAtRate(10m, "EUR", 1m, now.AddMinutes(2), now, "FABRIC_FX_RATES"));
        Assert.Null(SigningApprovalPolicy.ValueAtRate(10m, "EUR", 1m, now, now, "USD_DENOMINATION"));
        Assert.False(SigningApprovalPolicy.InBand(100m, "EUR", true));
    }

    [Fact]
    public void OwnerInitiationRetainsValuationAndNeverFabricatesSignatures()
    {
        var now = DateTime.UtcNow;
        var row = new EscrowSettlementEntity { EscrowId = "owner-test", Amount = 2_000_000_000m, Currency = "ZAR" };
        var value = SigningApprovalPolicy.ValueAtRate(row.Amount, row.Currency, .05m, now, now, "FABRIC_FX_RATES");
        row.SignoffApproval = SigningApprovalPolicy.Store(row, new InternalDecision(SigningApprovalPolicy.Owner,
            "Owner initiation", "decision", null, "initiation", row.EscrowId, "review", now, value));
        Assert.Equal("OWNER_INITIATED", SigningApprovalPolicy.Authority(row));
        Assert.Empty(row.TreasurySignature);
        Assert.Empty(row.LegalSignature);
        Assert.False(row.BankCreditConfirmed);
    }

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
    public void ApprovalVerifierRejectsIdenticalRsaKeysInDifferentPemEncodings()
    {
        using var agent = RSA.Create(2048);
        using var portal = RSA.Create(2048);
        var now = DateTime.UtcNow.AddSeconds(-1);
        var claims = new[]
        {
            new Claim(JwtRegisteredClaimNames.Sub, SigningApprovalPolicy.Agent),
            new Claim(JwtRegisteredClaimNames.Iat, EpochTime.GetIntDate(now).ToString(CultureInfo.InvariantCulture),
                ClaimValueTypes.Integer64),
            new Claim("reason", "Synthetic read-only verification"),
            new Claim(JwtRegisteredClaimNames.Jti, Guid.NewGuid().ToString()),
            new Claim("kind", "queue"),
            new Claim("item", "synthetic-test-item"),
            new Claim("revision", "synthetic-test-revision"),
            new Claim("decision", "READ")
        };
        var token = new JwtSecurityTokenHandler().WriteToken(new JwtSecurityToken(
            issuer: SigningApprovalPolicy.Agent,
            audience: "korenet-internal-approval",
            claims: claims,
            notBefore: now,
            expires: now.AddSeconds(90),
            signingCredentials: new SigningCredentials(new RsaSecurityKey(agent), SecurityAlgorithms.RsaSha256)));

        var agentPem = agent.ExportSubjectPublicKeyInfoPem();
        IConfiguration Trust(string? portalPem) => new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?>
            {
                ["Signing:IronSheikhPublicKey"] = agentPem,
                ["Signing:PortalPublicKey"] = portalPem
            }).Build();

        Assert.NotNull(SigningApprovalPolicy.Verify(Trust(portal.ExportSubjectPublicKeyInfoPem()), token, read: true));
        Assert.NotNull(SigningApprovalPolicy.Verify(Trust(null), token, read: true));
        Assert.Null(SigningApprovalPolicy.Verify(Trust(agentPem), token, read: true));
        Assert.Null(SigningApprovalPolicy.Verify(Trust(agent.ExportRSAPublicKeyPem()), token, read: true));
        Assert.Null(SigningApprovalPolicy.Verify(Trust("invalid-test-public-key"), token, read: true));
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


    [Fact]
    public void HumanEscrowOverrideRequiresIndependentRosterActor()
    {
        const string reviewer = "buddyf@korenet.cloud";
        const string other = "guy@korenet.cloud";
        var path = Path.GetTempFileName();
        try
        {
            IConfiguration Roster(string? role, bool duplicate = false)
            {
                var entry = new { signerId = reviewer, role, entraObjectId = Guid.NewGuid().ToString() };
                File.WriteAllText(path, JsonSerializer.Serialize(new
                {
                    signers = duplicate ? new[] { entry, entry } : new[] { entry }
                }));
                return new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
                {
                    [EscrowSignerRoster.ConfigKey] = path
                }).Build();
            }

            var row = new EscrowSettlementEntity
            {
                EscrowId = "synthetic-separation", Uetr = "synthetic-uetr",
                Amount = 100m, Currency = "USD", TreasuryHoldId = "synthetic-hold",
                FinalStatus = "INITIATED_AWAITING_BANK_CONFIRMATION"
            };
            Assert.False(SigningApprovalPolicy.HumanEscrowOverrideAllowed(Roster("treasury_support"), row, reviewer));
            Assert.False(SigningApprovalPolicy.HumanEscrowOverrideAllowed(Roster("legal_primary"), row, reviewer));
            Assert.False(SigningApprovalPolicy.HumanEscrowOverrideAllowed(Roster("dual"), row, reviewer));
            Assert.False(SigningApprovalPolicy.HumanEscrowOverrideAllowed(Roster("owner"), row, reviewer));
            Assert.True(SigningApprovalPolicy.HumanEscrowOverrideAllowed(Roster(null), row, reviewer));
            Assert.False(SigningApprovalPolicy.HumanEscrowOverrideAllowed(Roster(null, true), row, reviewer));
            Assert.False(SigningApprovalPolicy.HumanEscrowOverrideAllowed(Roster(null), row, other));

            row.TreasurySignature = "synthetic-test-signature";
            row.TreasurySignerName = "Reviewer <BUDDYF@KORENET.CLOUD>";
            Assert.False(SigningApprovalPolicy.HumanEscrowOverrideAllowed(Roster(null), row, reviewer));
            row.TreasurySignerName = "Unverified display name";
            Assert.False(SigningApprovalPolicy.HumanEscrowOverrideAllowed(Roster(null), row, reviewer));
            row.TreasurySignerName = "Other <guy@korenet.cloud>";
            Assert.True(SigningApprovalPolicy.HumanEscrowOverrideAllowed(Roster("treasury_support"), row, reviewer));
            Assert.False(SigningApprovalPolicy.HumanEscrowOverrideAllowed(Roster("legal_primary"), row, reviewer));

            Assert.Empty(row.LegalSignature);
            Assert.False(row.BankCreditConfirmed);
            Assert.True(SigningApprovalPolicy.Open(row));
        }
        finally { File.Delete(path); }
    }
}
