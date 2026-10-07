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
using Npgsql;
using Xunit;
using SecurityLevel = Common.Fabric.Security.SecurityLevel;
using KoreNet.Common.Persistence;
using System.Data.Common;

namespace KoreNet.API.Tests;

public sealed class UniversalLedgerBridgeAuthorizationTests
{
    private const string AzureVerificationConnectionVariable = "KORENET_BRIDGE_AZURE_VERIFY_CONNECTION";

    [AzurePostgresReadOnlyFact]
    public async Task AzurePostgreSql_ExistingBridgeSchema_ReadOnly()
    {
        var settings = ValidateAzureVerificationTarget(
            Environment.GetEnvironmentVariable(AzureVerificationConnectionVariable)!);
        await using var connection = KoreDb.CreateResolved(settings.ConnectionString);
        await connection.OpenAsync();
        await using var transaction = await connection.BeginTransactionAsync();
        await using (var readOnly = connection.Command(KoreDb.Sql("SET TRANSACTION READ ONLY", null, "korenet_fabric"), transaction))
            await readOnly.ExecuteNonQueryAsync();
        await using var command = connection.Command(KoreDb.Sql("""
            SELECT current_database(), current_setting('transaction_read_only'),
                   table_name, column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = @schema
              AND ((table_name = @entries AND column_name = @created)
                OR (table_name = @freezes AND column_name = @frozen))
            ORDER BY table_name
            """, null, "korenet_fabric"), transaction);
        command.AddParam("schema", "public");
        command.AddParam("entries", "ShadowLedgerEntries");
        command.AddParam("created", "CreatedAt");
        command.AddParam("freezes", "LedgerFrozenKoreIds");
        command.AddParam("frozen", "FrozenAt");
        var columns = new Dictionary<string, string>();
        await using (var rows = await command.ExecuteReaderAsync())
        {
            while (await rows.ReadAsync())
            {
                Assert.Equal("korenet_fabric", rows.GetString(0));
                Assert.Equal("on", rows.GetString(1));
                Assert.Equal("timestamp with time zone", rows.GetString(4));
                columns.Add(rows.GetString(2), rows.GetString(3));
            }
        }
        Assert.Equal(2, columns.Count);
        Assert.Equal("CreatedAt", columns["ShadowLedgerEntries"]);
        Assert.Equal("FrozenAt", columns["LedgerFrozenKoreIds"]);
        await transaction.RollbackAsync();
    }

    [Theory]
    [InlineData("localhost", "korenet_fabric", 5432)]
    [InlineData("korenetprog.postgres.database.azure.com", "postgres", 5432)]
    [InlineData("other.postgres.database.azure.com", "korenet_fabric", 5432)]
    [InlineData("korenetprog.postgres.database.azure.com", "korenet_fabric", 6432)]
    public void AzureVerificationRejectsOtherTargets(string host, string database, int port)
    {
        var settings = new NpgsqlConnectionStringBuilder { Host = host, Database = database, Port = port };
        Assert.Throws<InvalidOperationException>(() => ValidateAzureVerificationTarget(settings.ConnectionString));
    }

    [Fact]
    public void AzureVerificationRequiresTlsAndSuppressesParameterLogging()
    {
        var settings = ValidateAzureVerificationTarget(
            "Host=korenetprog.postgres.database.azure.com;Database=korenet_fabric;SSL Mode=Disable;Include Error Detail=true;Log Parameters=true");
        Assert.Equal(SslMode.VerifyFull, settings.SslMode);
        Assert.False(settings.IncludeErrorDetail);
        Assert.False(settings.LogParameters);
        Assert.False(settings.Pooling);
        Assert.Equal("-c default_transaction_read_only=on", settings.Options);
    }

    private static NpgsqlConnectionStringBuilder ValidateAzureVerificationTarget(string value)
    {
        var settings = new NpgsqlConnectionStringBuilder(value);
        if (!string.Equals(settings.Host, "korenetprog.postgres.database.azure.com", StringComparison.OrdinalIgnoreCase)
            || settings.Database != "korenet_fabric" || settings.Port != 5432)
            throw new InvalidOperationException("Azure verification requires the owner-approved server and database.");
        settings.SslMode = SslMode.VerifyFull;
        settings.IncludeErrorDetail = false;
        settings.LogParameters = false;
        settings.Pooling = false;
        settings.Timeout = 15;
        settings.CommandTimeout = 15;
        settings.Options = "-c default_transaction_read_only=on";
        settings.ApplicationName = $"bridge-schema-review-{Guid.NewGuid():N}";
        return settings;
    }

    private sealed class AzurePostgresReadOnlyFactAttribute : FactAttribute
    {
        public AzurePostgresReadOnlyFactAttribute()
        {
            if (string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable(AzureVerificationConnectionVariable)))
                Skip = "Requires the authorized Azure connection; never substitutes local or in-memory storage.";
        }
    }

    [LocalPostgresFact]
    public async Task PostgreSql_PersistsBridgeSeedAndFreezeTimestampsAcrossConnections()
    {
        var connection = new NpgsqlConnectionStringBuilder(
            Environment.GetEnvironmentVariable("KORENET_BRIDGE_TEST_POSTGRES"));
        Assert.Contains(connection.Host, new[] { "127.0.0.1", "localhost", "::1" });
        Assert.StartsWith("korenet_bridge_test_", connection.Database);
        connection.IncludeErrorDetail = false;
        var connectionString = connection.ConnectionString;
        // KoreDb defaults to SQL Server; this characterization targets loopback PostgreSQL only.
        var postgresConfiguration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["KoreDb:Provider"] = "postgresql" }).Build();
        var recordId = $"test-{Guid.NewGuid():N}";
        var frozenAt = new DateTimeOffset(2026, 9, 14, 12, 0, 0, TimeSpan.Zero);
        var startedAt = DateTimeOffset.UtcNow.AddSeconds(-1);
        string? entryId;
        DateTimeOffset createdAt;

        await using (var schema = new BridgePostgresSchema(
            new DbContextOptionsBuilder<BridgePostgresSchema>().UseKoreDb(connectionString, postgresConfiguration).Options))
        {
            await schema.Database.EnsureCreatedAsync();
        }
        var options = new DbContextOptionsBuilder<FabricDbContext>().UseKoreDb(connectionString, postgresConfiguration).Options;
        await using (var database = new FabricDbContext(options))
        {
            database.LedgerFrozenKoreIds.Add(new LedgerFrozenKoreIdEntity
            {
                KoreId = recordId, FrozenAt = frozenAt, Reason = "local-postgres-characterization"
            });
            await database.SaveChangesAsync();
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
                lick.Object, http.Object, new ConfigurationBuilder().Build(), new HttpContextAccessor(),
                NullLogger<UniversalBlockchainLedgerBridgeService>.Instance,
                new Mock<global::Common.Fabric.Services.IKoreIdService>().Object);
            var result = await service.SeedShadowLedgerAsync(new UniversalLedgerBridgeRequest
            {
                KoreId = recordId, CorrelationId = Guid.NewGuid().ToString()
            });
            Assert.True(result.Success);
            Assert.True(result.Created);
            entryId = result.EntryId;
            createdAt = await database.ShadowLedgerEntries.AsNoTracking()
                .Where(entry => entry.EntryId == entryId).Select(entry => entry.CreatedAt).SingleAsync();
            audit.Verify(service => service.LogAsync("UniversalLedgerBridge.ShadowSeeded", It.IsAny<object>()), Times.Once());
            audit.VerifyNoOtherCalls();
            chain.VerifyNoOtherCalls();
            blockchain.VerifyNoOtherCalls();
            bus.VerifyNoOtherCalls();
            lick.VerifyNoOtherCalls();
            http.VerifyNoOtherCalls();
        }

        await using var reader = KoreDb.CreateResolved(connectionString, postgresConfiguration);
        await reader.OpenAsync();
        await using var command = reader.Command(KoreDb.Sql("""
            SELECT entry."EntryId", entry."CreatedAt", frozen."FrozenAt",
                   entry."EntryType", entry."Amount", entry."Currency"
            FROM "ShadowLedgerEntries" AS entry
            JOIN "LedgerFrozenKoreIds" AS frozen ON frozen."KoreId" = entry."KoreId"
            WHERE entry."KoreId" = @koreId
            """, null, "korenet_fabric"));
        command.AddParam("koreId", recordId);
        await using var rows = await command.ExecuteReaderAsync();
        Assert.True(await rows.ReadAsync());
        Assert.Equal(entryId, rows.GetString(0));
        Assert.Equal(createdAt, rows.GetFieldValue<DateTimeOffset>(1));
        Assert.InRange(createdAt, startedAt, DateTimeOffset.UtcNow);
        Assert.Equal(frozenAt, rows.GetFieldValue<DateTimeOffset>(2));
        Assert.Equal("BRIDGE_SEED", rows.GetString(3));
        Assert.Equal(0d, rows.GetDouble(4));
        Assert.Equal("USD", rows.GetString(5));
        Assert.False(await rows.ReadAsync());
    }

    private sealed class BridgePostgresSchema(DbContextOptions<BridgePostgresSchema> options) : DbContext(options)
    {
        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            modelBuilder.Entity<LedgerEntryEntity>();
            modelBuilder.Entity<LedgerFrozenKoreIdEntity>();
        }
    }

    private sealed class LocalPostgresFactAttribute : FactAttribute
    {
        public LocalPostgresFactAttribute()
        {
            if (string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("KORENET_BRIDGE_TEST_POSTGRES")))
                Skip = "Requires a dedicated loopback korenet_bridge_test_ PostgreSQL database.";
        }
    }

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
            new Mock<global::Common.Fabric.Services.IKoreIdService>().Object);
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