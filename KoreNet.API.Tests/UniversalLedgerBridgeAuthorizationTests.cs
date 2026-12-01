using System.IdentityModel.Tokens.Jwt;
using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Security.Claims;
using System.Security.Cryptography;
using Common.Fabric.Security;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Authorization;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Hosting.Server;
using Microsoft.AspNetCore.Hosting.Server.Features;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc.ApplicationParts;
using Microsoft.AspNetCore.Mvc.Controllers;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.EntityFrameworkCore;
using Microsoft.IdentityModel.Tokens;
using Moq;
using Xunit;
using SecurityLevel = Common.Fabric.Security.SecurityLevel;

namespace KoreNet.API.Tests;

public sealed class UniversalLedgerBridgeAuthorizationTests
{
    [Theory]
    [InlineData(true, true)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(false, false)]
    [InlineData(null, true)]
    public async Task RealSeedServiceCharacterization_WithInMemoryFreezeRecord(
        bool? autoSeedEnabled, bool frozen)
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N")).Options;
        await using var database = new FabricDbContext(options);
        const string recordId = "test-frozen-record";
        if (frozen)
        {
            database.LedgerFrozenKoreIds.Add(new LedgerFrozenKoreIdEntity
            {
                KoreId = recordId, FrozenAt = DateTimeOffset.UtcNow, Reason = "local-test-freeze"
            });
            await database.SaveChangesAsync();
        }

        var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
        if (autoSeedEnabled.HasValue)
            configuration["UniversalLedger:AutoSeedShadowLedger"] = autoSeedEnabled.Value.ToString();
        var audit = new Mock<global::Common.Fabric.Audit.IAuditTrail>(MockBehavior.Strict);
        audit.Setup(service => service.LogAsync("UniversalLedgerBridge.ShadowSeeded", It.IsAny<object>()))
            .Returns(Task.CompletedTask);
        var chain = new Mock<global::Common.Fabric.KoreChain.IKoreChainClient>(MockBehavior.Strict);
        var blockchain = new Mock<global::Common.Fabric.Services.IBlockchainOrchestrator>(MockBehavior.Strict);
        var bus = new Mock<global::Common.Fabric.Messaging.IMessageBus>(MockBehavior.Strict);
        var lick = new Mock<global::Common.Fabric.Services.IUniversalLickService>(MockBehavior.Strict);
        var http = new Mock<IHttpClientFactory>(MockBehavior.Strict);
        var service = new UniversalBlockchainLedgerBridgeService(
            database, chain.Object, blockchain.Object, bus.Object, audit.Object,
            lick.Object, http.Object, configuration, new HttpContextAccessor(),
            NullLogger<UniversalBlockchainLedgerBridgeService>.Instance,
            new Mock<global::Common.Fabric.Services.IKoreIdService>(MockBehavior.Strict).Object);
        var request = new UniversalLedgerBridgeRequest
        {
            KoreId = recordId, CorrelationId = "local-freeze-characterization"
        };

        var result = await service.SeedShadowLedgerAsync(request);
        var seedExpected = autoSeedEnabled ?? true;
        Assert.Equal(seedExpected, result.Success);
        Assert.Equal(seedExpected, result.Created);
        await using var verification = new FabricDbContext(options);
        Assert.Equal(frozen, await verification.LedgerFrozenKoreIds.AnyAsync(entry => entry.KoreId == recordId));
        if (seedExpected)
        {
            var saved = Assert.Single(await verification.ShadowLedgerEntries.AsNoTracking().ToListAsync());
            Assert.Equal(recordId, saved.KoreId);
            Assert.Equal(result.EntryId, saved.EntryId);
            Assert.Equal("BRIDGE_SEED", saved.EntryType);
            Assert.Equal(0m, saved.Amount);
            Assert.Equal("USD", saved.Currency);
            var repeated = await service.SeedShadowLedgerAsync(request);
            Assert.True(repeated.Success);
            Assert.False(repeated.Created);
            Assert.Equal(saved.EntryId, repeated.EntryId);
            Assert.Single(await verification.ShadowLedgerEntries.AsNoTracking().ToListAsync());
        }
        else
        {
            Assert.Equal("SHADOW_LEDGER_SEED_FAILED", result.FailGate);
            Assert.Empty(await verification.ShadowLedgerEntries.AsNoTracking().ToListAsync());
        }
        audit.Verify(service => service.LogAsync("UniversalLedgerBridge.ShadowSeeded", It.IsAny<object>()),
            seedExpected ? Times.Once() : Times.Never());
        audit.VerifyNoOtherCalls();
        chain.VerifyNoOtherCalls();
        blockchain.VerifyNoOtherCalls();
        bus.VerifyNoOtherCalls();
        lick.VerifyNoOtherCalls();
        http.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData("anonymous", "tenant-a", "record-a", HttpStatusCode.Unauthorized, false)]
    [InlineData("invalid-signature", "tenant-a", "record-a", HttpStatusCode.Unauthorized, false)]
    [InlineData("Reader", "tenant-a", "", HttpStatusCode.BadRequest, false)]
    [InlineData("Reader", "tenant-a", "record-a", HttpStatusCode.OK, true)]
    [InlineData("Reader", "tenant-b", "record-a", HttpStatusCode.OK, true)]
    [InlineData("Reader", "tenant-a", "record-b", HttpStatusCode.OK, true)]
    [InlineData("SuperAdmin", "tenant-a", "record-a", HttpStatusCode.OK, true)]
    public Task ControllerPolicyCharacterization_WithoutProductionMiddlewareOrPersistence(
        string credential, string tenant, string requestedRecord,
        HttpStatusCode expectedStatus, bool expectedServiceCall) =>
        RunCharacterizationAsync(credential, tenant, requestedRecord, expectedStatus,
            expectedServiceCall, false, false, null, null);

    [Theory]
    [InlineData("anonymous", "tenant-a", "record-a", false, 0, HttpStatusCode.Forbidden, "ZeroTrust_RequestDenied")]
    [InlineData("invalid-signature", "tenant-a", "record-a", true, 0, HttpStatusCode.Forbidden, "ZeroTrust_RequestDenied")]
    [InlineData("Reader", "tenant-a", "record-a", false, 0, HttpStatusCode.Forbidden, "MFA_Required")]
    [InlineData("Reader", "tenant-a", "record-a", true, null, HttpStatusCode.Unauthorized, "ZeroTrust_ContinuousAuthFailed")]
    [InlineData("Reader", "tenant-a", "record-a", true, 20, HttpStatusCode.Unauthorized, "Session_Expired")]
    [InlineData("Reader", "tenant-a", "record-a", true, 0, HttpStatusCode.OK, null)]
    [InlineData("Reader", "tenant-b", "record-a", true, 0, HttpStatusCode.OK, null)]
    [InlineData("Reader", "tenant-a", "record-b", true, 0, HttpStatusCode.OK, null)]
    public Task RealZeroTrustCharacterization_WithoutPersistence(
        string credential, string tenant, string requestedRecord, bool mfaVerified,
        int? authenticationAgeMinutes, HttpStatusCode expectedStatus, string? expectedSecurityEvent) =>
        RunCharacterizationAsync(credential, tenant, requestedRecord, expectedStatus,
            expectedStatus == HttpStatusCode.OK, true, mfaVerified, authenticationAgeMinutes, expectedSecurityEvent);

    private static async Task RunCharacterizationAsync(
        string credential, string tenant, string requestedRecord,
        HttpStatusCode expectedStatus, bool expectedServiceCall, bool includeZeroTrust,
        bool mfaVerified, int? authenticationAgeMinutes, string? expectedSecurityEvent)
    {
        var signingKey = new SymmetricSecurityKey(RandomNumberGenerator.GetBytes(32));
        var security = new Mock<IMilitaryGradeSecurity>(MockBehavior.Strict);
        security.Setup(service => service.LogSecurityEventAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<SecurityLevel>()))
            .Returns(Task.CompletedTask);
        var bridge = new Mock<IUniversalBlockchainLedgerBridgeService>(MockBehavior.Strict);
        UniversalLedgerBridgeRequest? captured = null;
        bridge.Setup(service => service.SeedShadowLedgerAsync(
                It.IsAny<UniversalLedgerBridgeRequest>(), It.IsAny<CancellationToken>()))
            .Callback<UniversalLedgerBridgeRequest, CancellationToken>((request, cancellation) => captured = request)
            .ReturnsAsync(new UniversalLedgerBridgeSeedShadowResult(
                true, null, null, false, "test-entry", requestedRecord));

        var builder = WebApplication.CreateBuilder(new WebApplicationOptions { EnvironmentName = "Testing" });
        builder.Configuration.Sources.Clear();
        builder.Logging.ClearProviders();
        builder.WebHost.ConfigureKestrel(options => options.Listen(IPAddress.Loopback, 0));
        builder.Services.AddSingleton(bridge.Object);
        builder.Services.AddSingleton(security.Object);
        builder.Services.AddAuthentication("Bearer").AddJwtBearer("Bearer", options =>
        {
            options.MapInboundClaims = false;
            options.TokenValidationParameters = new TokenValidationParameters
            {
                ValidateIssuer = true,
                ValidIssuer = "bridge-controller-test",
                ValidateAudience = true,
                ValidAudience = "bridge-controller-test",
                ValidateIssuerSigningKey = true,
                IssuerSigningKey = signingKey,
                ValidateLifetime = true,
                RequireExpirationTime = true,
                RequireSignedTokens = true,
                ClockSkew = TimeSpan.Zero,
                RoleClaimType = "role"
            };
        });
        builder.Services.AddAuthorization();
        builder.Services.AddControllers(options =>
                options.Conventions.Add(new NostroManageAuthorizationConvention()))
            .AddApplicationPart(typeof(UniversalBlockchainLedgerBridgeController).Assembly)
            .ConfigureApplicationPartManager(manager => manager.FeatureProviders.Add(new BridgeControllerOnly()));

        await using var app = builder.Build();
        app.UseRouting();
        app.UseAuthentication();
        if (includeZeroTrust)
        {
            app.Use(async (context, next) =>
            {
                Assert.False(SovereignStackOverridePolicy.AllowsFailGateOperations(context));
                await next(context);
            });
            app.UseMiddleware<ZeroTrustMiddleware>();
        }
        app.UseAuthorization();
        app.MapControllers();
        await app.StartAsync();
        try
        {
            var addresses = app.Services.GetRequiredService<IServer>().Features.Get<IServerAddressesFeature>();
            using var client = new HttpClient { BaseAddress = new Uri(Assert.Single(addresses!.Addresses)) };
            client.DefaultRequestHeaders.Add("X-Device-Fingerprint", "local-test-device");
            if (credential != "anonymous")
            {
                var tokenKey = credential == "invalid-signature"
                    ? new SymmetricSecurityKey(RandomNumberGenerator.GetBytes(32))
                    : signingKey;
                var claims = new List<Claim>
                    {
                        new Claim("sub", "test-operator"), new Claim("role", credential),
                        new Claim("tid", tenant), new Claim("koreid", "record-a")
                    };
                if (mfaVerified)
                    claims.Add(new Claim("mfa_verified", "true"));
                if (authenticationAgeMinutes.HasValue)
                    claims.Add(new Claim("auth_time", DateTimeOffset.UtcNow
                        .AddMinutes(-authenticationAgeMinutes.Value).ToUnixTimeSeconds()
                        .ToString(System.Globalization.CultureInfo.InvariantCulture)));
                var token = new JwtSecurityToken(
                    issuer: "bridge-controller-test", audience: "bridge-controller-test",
                    claims: claims,
                    notBefore: DateTime.UtcNow.AddMinutes(-1),
                    expires: DateTime.UtcNow.AddMinutes(5),
                    signingCredentials: new SigningCredentials(tokenKey, SecurityAlgorithms.HmacSha256));
                client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue(
                    "Bearer", new JwtSecurityTokenHandler().WriteToken(token));
            }

            using var response = await client.PostAsJsonAsync(
                "/api/v1/universal-ledger/blockchain-bridge/seed-shadow",
                new UniversalLedgerBridgeRequest { KoreId = requestedRecord });

            Assert.Equal(expectedStatus, response.StatusCode);
            bridge.Verify(service => service.SeedShadowLedgerAsync(
                It.IsAny<UniversalLedgerBridgeRequest>(), It.IsAny<CancellationToken>()),
                expectedServiceCall ? Times.Once() : Times.Never());
            if (expectedServiceCall)
            {
                Assert.NotNull(captured);
                Assert.Equal(requestedRecord, captured.KoreId);
                Assert.False(string.IsNullOrWhiteSpace(captured.CorrelationId));
            }
            else
            {
                Assert.Null(captured);
            }
            bridge.VerifyNoOtherCalls();
            if (expectedSecurityEvent is not null)
                security.Verify(service => service.LogSecurityEventAsync(
                    expectedSecurityEvent, It.IsAny<string>(), It.IsAny<SecurityLevel>()), Times.Once());
            else
                security.VerifyNoOtherCalls();
        }
        finally
        {
            await app.StopAsync();
        }
    }

    private sealed class BridgeControllerOnly : IApplicationFeatureProvider<ControllerFeature>
    {
        public void PopulateFeature(IEnumerable<ApplicationPart> parts, ControllerFeature feature)
        {
            var controller = typeof(UniversalBlockchainLedgerBridgeController);
            foreach (var candidate in feature.Controllers.Where(candidate => candidate.AsType() != controller).ToArray())
                feature.Controllers.Remove(candidate);
        }
    }
}
