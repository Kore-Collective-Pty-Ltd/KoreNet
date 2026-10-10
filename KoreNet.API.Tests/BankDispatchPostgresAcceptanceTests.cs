using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata;
using Microsoft.Extensions.Configuration;
using Moq;
using Npgsql;
using Xunit;
using KoreNet.Common.Persistence;
using System.Data.Common;

namespace KoreNet.API.Tests;

/// <summary>
/// Relational acceptance for the bank dispatch submission fence. EF InMemory cannot execute
/// ExecuteUpdate SQL, concurrency-token predicates or unique-violation races, so these run
/// against real relational targets: a dedicated Azure SQL acceptance database (authoritative
/// arm, KORENET_DISPATCH_SQL_ACCEPTANCE) or a non-production Azure PostgreSQL database in a
/// disposable schema (legacy arm, KORENET_DISPATCH_PG_ACCEPTANCE).
/// </summary>
public sealed class BankDispatchPostgresAcceptanceTests
{
    private const string PgConnectionVariable = "KORENET_DISPATCH_PG_ACCEPTANCE";
    private const string SqlConnectionVariable = "KORENET_DISPATCH_SQL_ACCEPTANCE";

    [AzureStagingPostgresFact]
    public Task SubmissionFenceAdmitsExactlyOneSessionInPostgreSql()
        => SubmissionFenceAdmitsExactlyOneSession(AcceptanceSchema.CreatePostgresAsync);

    [AzureStagingSqlServerFact]
    public Task SubmissionFenceAdmitsExactlyOneSessionInSqlServer()
        => SubmissionFenceAdmitsExactlyOneSession(AcceptanceSchema.CreateSqlServerAsync);

    private static async Task SubmissionFenceAdmitsExactlyOneSession(Func<Task<AcceptanceSchema>> createSchema)
    {
        await using var schema = await createSchema();
        var transfer = await schema.SeedAsync("PROCESSING", DateTime.UtcNow.AddMinutes(2));

        await using var first = schema.CreateContext();
        await using var second = schema.CreateContext();
        var firstResult = await Service(first).TryBeginBankDispatchAsync(transfer.TransferId);
        var secondResult = await Service(second).TryBeginBankDispatchAsync(transfer.TransferId);

        Assert.True(firstResult);
        Assert.False(secondResult);
        Assert.Equal("SUBMITTING", await schema.ReadMovementStatusAsync(transfer.TransferId));
    }

    [AzureStagingPostgresFact]
    public Task ExpiredLeaseCannotOpenTheFenceInPostgreSql()
        => ExpiredLeaseCannotOpenTheFence(AcceptanceSchema.CreatePostgresAsync);

    [AzureStagingSqlServerFact]
    public Task ExpiredLeaseCannotOpenTheFenceInSqlServer()
        => ExpiredLeaseCannotOpenTheFence(AcceptanceSchema.CreateSqlServerAsync);

    private static async Task ExpiredLeaseCannotOpenTheFence(Func<Task<AcceptanceSchema>> createSchema)
    {
        await using var schema = await createSchema();
        var transfer = await schema.SeedAsync("PROCESSING", DateTime.UtcNow.AddMinutes(-2));

        await using var context = schema.CreateContext();
        Assert.False(await Service(context).TryBeginBankDispatchAsync(transfer.TransferId));
        Assert.Equal("PROCESSING", await schema.ReadMovementStatusAsync(transfer.TransferId));
    }

    [AzureStagingPostgresFact]
    public Task StaleClaimIsRejectedByPostgreSqlConcurrencyTokens()
        => StaleClaimIsRejectedByConcurrencyTokens(AcceptanceSchema.CreatePostgresAsync);

    [AzureStagingSqlServerFact]
    public Task StaleClaimIsRejectedBySqlServerConcurrencyTokens()
        => StaleClaimIsRejectedByConcurrencyTokens(AcceptanceSchema.CreateSqlServerAsync);

    private static async Task StaleClaimIsRejectedByConcurrencyTokens(Func<Task<AcceptanceSchema>> createSchema)
    {
        await using var schema = await createSchema();
        var transfer = await schema.SeedAsync("PROCESSING", DateTime.UtcNow.AddMinutes(-2));

        await using var stale = schema.CreateContext();
        var tracked = await stale.TreasuryTransfers.SingleAsync(row => row.TransferId == transfer.TransferId);

        await using var winner = schema.CreateContext();
        await winner.TreasuryTransfers.Where(row => row.TransferId == transfer.TransferId)
            .ExecuteUpdateAsync(update => update
                .SetProperty(row => row.MovementStatus, "SUBMITTING")
                .SetProperty(row => row.ProcessingLeaseUntil, DateTime.UtcNow.AddMinutes(2)));

        tracked.MovementStatus = "PROCESSING";
        tracked.ProcessingLeaseUntil = DateTime.UtcNow.AddMinutes(2);
        await Assert.ThrowsAsync<DbUpdateConcurrencyException>(() => stale.SaveChangesAsync());
        Assert.Equal("SUBMITTING", await schema.ReadMovementStatusAsync(transfer.TransferId));

        await using var poller = schema.CreateContext();
        Assert.Empty(await Service(poller).ClaimPendingTransfersAsync(10, TimeSpan.FromMinutes(2)));
    }

    [AzureStagingPostgresFact]
    public Task ConcurrentIdempotentQueueRacesResolveToOneTransferInPostgreSql()
        => ConcurrentIdempotentQueueRacesResolveToOneTransfer(AcceptanceSchema.CreatePostgresAsync);

    [AzureStagingSqlServerFact]
    public Task ConcurrentIdempotentQueueRacesResolveToOneTransferInSqlServer()
        => ConcurrentIdempotentQueueRacesResolveToOneTransfer(AcceptanceSchema.CreateSqlServerAsync);

    private static async Task ConcurrentIdempotentQueueRacesResolveToOneTransfer(Func<Task<AcceptanceSchema>> createSchema)
    {
        await using var schema = await createSchema();
        var key = $"acceptance-{Guid.NewGuid():N}";

        await using var first = schema.CreateContext();
        await using var second = schema.CreateContext();
        var firstResult = await Service(first).CreateBankTransferAsync(Instruction(), key);
        var secondResult = await Service(second).CreateBankTransferAsync(Instruction(), key);

        Assert.Equal(firstResult.TransferId, secondResult.TransferId);
        Assert.Equal("PENDING", secondResult.MovementStatus);
        await using var reader = schema.CreateContext();
        Assert.Equal(1, await reader.TreasuryTransfers.CountAsync(row => row.TransferId == firstResult.TransferId));
    }

    [AzureStagingPostgresFact]
    public Task ConflictingInstructionUnderTheSameKeyIsRejectedInPostgreSql()
        => ConflictingInstructionUnderTheSameKeyIsRejected(AcceptanceSchema.CreatePostgresAsync);

    [AzureStagingSqlServerFact]
    public Task ConflictingInstructionUnderTheSameKeyIsRejectedInSqlServer()
        => ConflictingInstructionUnderTheSameKeyIsRejected(AcceptanceSchema.CreateSqlServerAsync);

    private static async Task ConflictingInstructionUnderTheSameKeyIsRejected(Func<Task<AcceptanceSchema>> createSchema)
    {
        await using var schema = await createSchema();
        var key = $"acceptance-{Guid.NewGuid():N}";

        await using var first = schema.CreateContext();
        await Service(first).CreateBankTransferAsync(Instruction(), key);

        await using var second = schema.CreateContext();
        var conflicting = Instruction();
        conflicting.Amount = 99.99m;
        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Service(second).CreateBankTransferAsync(conflicting, key));
        Assert.Equal("IDEMPOTENCY_CONFLICT", error.Message);
    }

    [Theory]
    [InlineData("korenetprog.postgres.database.azure.com", "korenet_fabric")]
    [InlineData("korenetprog.postgres.database.azure.com", "staging")]
    [InlineData("pg-korenet-staging.postgres.database.azure.com", "korenet_fabric")]
    [InlineData("localhost", "ledger_freeze_acceptance_20260915")]
    [InlineData("127.0.0.1", "ledger_freeze_acceptance_20260915")]
    public void AcceptanceTargetRejectsProductionAndNonAzureHosts(string host, string database)
    {
        var candidate = new NpgsqlConnectionStringBuilder { Host = host, Database = database, Port = 5432 };
        Assert.Throws<InvalidOperationException>(() => ValidateAcceptanceTarget(candidate.ConnectionString));
    }

    [Fact]
    public void AcceptanceTargetRequiresVerifiedTlsAndSuppressesParameterLogging()
    {
        var settings = ValidateAcceptanceTarget(
            "Host=pg-korenet-staging.postgres.database.azure.com;Database=ledger_freeze_acceptance_20260915;"
            + "SSL Mode=Disable;Include Error Detail=true;Log Parameters=true");

        Assert.Equal(SslMode.VerifyFull, settings.SslMode);
        Assert.False(settings.IncludeErrorDetail);
        Assert.False(settings.LogParameters);
        Assert.False(settings.Pooling);
    }

    [Theory]
    [InlineData("localhost", "korenet_dispatch_acceptance_x")]
    [InlineData("127.0.0.1", "korenet_dispatch_acceptance_x")]
    [InlineData("korenet-sql-staging.database.windows.net", "KoreNetProd")]
    [InlineData("korenet-sql-staging.database.windows.net", "master")]
    [InlineData("korenet-sql-staging.database.windows.net", "korenet_fabric")]
    [InlineData("pg-korenet-staging.postgres.database.azure.com", "korenet_dispatch_acceptance_x")]
    public void SqlAcceptanceTargetRejectsProductionAndNonAzureHosts(string host, string database)
    {
        var candidate = new SqlConnectionStringBuilder { DataSource = host, InitialCatalog = database };
        Assert.Throws<InvalidOperationException>(() => ValidateSqlServerAcceptanceTarget(candidate.ConnectionString));
    }

    [Fact]
    public void SqlAcceptanceTargetRequiresEncryptionAndSuppressesParameterLogging()
    {
        var settings = ValidateSqlServerAcceptanceTarget(
            "Server=korenet-sql-staging.database.windows.net;Database=korenet_dispatch_acceptance_20260915;"
            + "Encrypt=False;TrustServerCertificate=True;Pooling=True;User ID=acceptance;Password=x");

        Assert.Equal(SqlConnectionEncryptOption.Mandatory, settings.Encrypt);
        Assert.False(settings.TrustServerCertificate);
        Assert.False(settings.Pooling);
    }

    private static TreasuryTransferService Service(FabricDbContext context) =>
        new(context, Mock.Of<IAuditTrail>());

    private static TreasuryTransfer Instruction() => new()
    {
        FromVaultId = "ACCEPTANCE-VAULT",
        ToRecipientCode = "ACCEPTANCE-RECIPIENT",
        Amount = 12.34m,
        Currency = "USD",
        TransferType = "standard",
        Provider = "WellsFargo",
        Method = "ACH",
        InitiatedBy = "acceptance-operator"
    };

    /// <summary>Production is never an acceptance target, and the owner requires Azure PostgreSQL.</summary>
    private static NpgsqlConnectionStringBuilder ValidateAcceptanceTarget(string value)
    {
        var settings = new NpgsqlConnectionStringBuilder(value);
        if (settings.Host is null
            || !settings.Host.EndsWith(".postgres.database.azure.com", StringComparison.OrdinalIgnoreCase)
            || settings.Host.Equals("korenetprog.postgres.database.azure.com", StringComparison.OrdinalIgnoreCase)
            || string.Equals(settings.Database, "korenet_fabric", StringComparison.OrdinalIgnoreCase)
            || string.IsNullOrWhiteSpace(settings.Database))
            throw new InvalidOperationException(
                "Bank dispatch acceptance requires a non-production Azure PostgreSQL database.");

        settings.SslMode = SslMode.VerifyFull;
        settings.IncludeErrorDetail = false;
        settings.LogParameters = false;
        settings.Pooling = false;
        settings.Timeout = 15;
        settings.CommandTimeout = 15;
        return settings;
    }

    private sealed class AzureStagingPostgresFactAttribute : FactAttribute
    {
        public AzureStagingPostgresFactAttribute()
        {
            if (string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable(ConnectionVariable)))
                Skip = "Requires an authorized non-production Azure PostgreSQL database; "
                    + "in-memory storage is never substituted for relational acceptance.";
        }
    }

    /// <summary>A disposable schema so acceptance runs never read or write existing staging tables.</summary>
    private sealed class AcceptanceSchema : IAsyncDisposable
    {
        private string _adminConnectionString = null!;
        private string _name = null!;
        private string _scopedConnectionString = null!;

        public static async Task<AcceptanceSchema> CreateAsync()
        {
            var settings = ValidateAcceptanceTarget(
                Environment.GetEnvironmentVariable(ConnectionVariable)!);
            settings.ApplicationName = $"dispatch-acceptance-{Guid.NewGuid():N}";

            var schema = new AcceptanceSchema { _name = $"dispatch_acceptance_{Guid.NewGuid():N}" };
            schema._adminConnectionString = settings.ConnectionString;
            settings.SearchPath = schema._name;
            schema._scopedConnectionString = settings.ConnectionString;

            await using (var connection = KoreDb.CreateResolved(schema._adminConnectionString))
            {
                await connection.OpenAsync();
                await using var create = connection.Command(KoreDb.Sql($"CREATE SCHEMA \"{schema._name}\"", null, "ledger_freeze_acceptance_20260915"));
                await create.ExecuteNonQueryAsync();
            }

            await using (var context = schema.CreateContext())
            await using (var connection = KoreDb.CreateResolved(schema._scopedConnectionString))
            {
                await connection.OpenAsync();
                await using var create = connection.Command(KoreDb.Sql(BuildCreateTable(context, schema._name), null, "ledger_freeze_acceptance_20260915"));
                await create.ExecuteNonQueryAsync();
            }

            return schema;
        }

        public FabricDbContext CreateContext() =>
            new(new DbContextOptionsBuilder<FabricDbContext>()
                .UseKoreDb(_scopedConnectionString)
                .Options);

        public async Task<TreasuryTransfer> SeedAsync(string movementStatus, DateTime leaseUntil)
        {
            await using var context = CreateContext();
            var transfer = new TreasuryTransfer
            {
                TransferId = $"ACC-{Guid.NewGuid():N}"[..24],
                FromVaultId = "ACCEPTANCE-VAULT",
                ToRecipientCode = "ACCEPTANCE-RECIPIENT",
                Amount = 12.34m,
                Currency = "USD",
                TransferType = "standard",
                Status = TransferStatus.Pending,
                MovementStatus = movementStatus,
                ProcessingLeaseUntil = leaseUntil,
                CreatedAt = DateTime.UtcNow,
                InitiatedBy = "acceptance-operator"
            };
            context.TreasuryTransfers.Add(transfer);
            await context.SaveChangesAsync();
            return transfer;
        }

        public async Task<string?> ReadMovementStatusAsync(string transferId)
        {
            await using var context = CreateContext();
            return await context.TreasuryTransfers.Where(row => row.TransferId == transferId)
                .Select(row => row.MovementStatus).SingleAsync();
        }

        /// <summary>DDL comes from EF's own mapping so column types cannot drift from the model.</summary>
        private static string BuildCreateTable(FabricDbContext context, string schema)
        {
            var entity = context.Model.FindEntityType(typeof(TreasuryTransfer))!;
            var table = StoreObjectIdentifier.Table(entity.GetTableName()!, entity.GetSchema());
            var columns = entity.GetProperties().Select(property =>
                $"\"{property.GetColumnName(table)}\" {property.GetColumnType(table)}"
                + (property.IsNullable ? string.Empty : " NOT NULL"));
            var key = entity.FindPrimaryKey()!.Properties
                .Select(property => $"\"{property.GetColumnName(table)}\"");
            return $"CREATE TABLE \"{schema}\".\"{entity.GetTableName()}\" ("
                + string.Join(", ", columns)
                + $", PRIMARY KEY ({string.Join(", ", key)}))";
        }

        public async ValueTask DisposeAsync()
        {
            await using var connection = KoreDb.CreateResolved(_adminConnectionString);
            await connection.OpenAsync();
            await using var drop = connection.Command(KoreDb.Sql($"DROP SCHEMA IF EXISTS \"{_name}\" CASCADE", null, "ledger_freeze_acceptance_20260915"));
            await drop.ExecuteNonQueryAsync();
        }
    }
}
