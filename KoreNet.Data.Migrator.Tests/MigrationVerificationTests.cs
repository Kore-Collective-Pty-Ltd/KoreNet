using KoreNet.Data.Migrator.Services;
using System.Globalization;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Data.Migrator.Tests;

public class MigrationVerificationTests
{
    private static string HashRows(params object?[][] rows)
    {
        using var hash = HashHelper.CreateIncrementalSha256();
        foreach (var row in rows)
            LedgerHashValidator.AppendRow(hash, row);
        return HashHelper.FinalizeHash(hash);
    }

    [Fact]
    public void AmountsRetainPrecisionBeyondFourDecimalPlaces()
    {
        Assert.NotEqual(HashRows([1.00001m]), HashRows([1.00002m]));
        Assert.NotEqual(HashRows([1.00001d]), HashRows([1.00002d]));
        Assert.NotEqual(HashRows([1.00001f]), HashRows([1.00002f]));
        Assert.Equal(HashRows([1.0m]), HashRows([1.00m]));
    }

    [Fact]
    public void NullEmptyAndDelimiterContainingValuesAreDistinct()
    {
        Assert.NotEqual(HashRows(new object?[] { null }), HashRows([""]));
        Assert.NotEqual(HashRows(["a|b", "c"]), HashRows(["a", "b|c"]));
        Assert.NotEqual(HashRows(["a"], ["b"]), HashRows(["a", "b"]));
        Assert.Equal(HashRows(new object?[] { null }), HashRows([DBNull.Value]));
    }

    [Fact]
    public void NumericEncodingDoesNotDependOnHostCulture()
    {
        var original = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("fr-FR");
            Assert.Equal("123.456789", LedgerHashValidator.NormalizeValue(123.456789m));
        }
        finally
        {
            CultureInfo.CurrentCulture = original;
        }
    }

    [Fact]
    public void LocalTimestampsAndUnsupportedValuesRequireExplicitMapping()
    {
        Assert.Throws<InvalidOperationException>(() => LedgerHashValidator.NormalizeValue(
            new DateTime(2026, 9, 9, 12, 0, 0, DateTimeKind.Local)));
        Assert.Throws<NotSupportedException>(() => LedgerHashValidator.NormalizeValue(new object()));
    }

    [Fact]
    public void MissingOrSelfReferentialMappingsAreRejected()
    {
        Assert.Throws<InvalidOperationException>(() => LedgerHashValidator.ValidateMappings([]));
        Assert.Throws<InvalidOperationException>(() => LedgerHashValidator.ValidateMappings(
            [new("public.transactions", "public.transactions", "id")]));
        Assert.Throws<InvalidOperationException>(() => LedgerHashValidator.ValidateMappings(
            [new("transactions", "ledger.transactions", "id")]));
        Assert.Throws<InvalidOperationException>(() => LedgerHashValidator.ValidateMappings(
            [new("public.transactions", "ledger.transactions", "id"), new("public.transactions", "ledger.entries", "id")]));
    }

    [Fact]
    public async Task UnavailableDatabaseCannotPassLedgerVerification()
    {
        var validator = new LedgerHashValidator("not-a-connection", NullLogger<LedgerHashValidator>.Instance,
            [new("public.source", "ledger.target", "id")]);
        var result = await validator.ValidateAsync();
        Assert.False(result.AllPassed);
        Assert.Empty(result.TableHashes);
    }

    [Fact]
    public async Task UnavailableDatabaseCannotPassPostMigrationVerification()
    {
        var verifier = new PostMigrationVerifier("not-a-connection", NullLogger<PostMigrationVerifier>.Instance);
        var result = await verifier.VerifyAsync();
        Assert.False(result.Passed);
        Assert.False(result.ForeignKeysValid);
        Assert.False(result.ReadTestPassed);
        Assert.False(result.WriteTestPassed);
        Assert.False(result.TransactionTestPassed);
    }

    [Fact]
    public async Task UnconfiguredSchemaExecutionCannotReportSuccess()
    {
        var applier = new MigrationApplier("not-a-connection", NullLogger<MigrationApplier>.Instance);
        var result = await applier.ApplyMigrationsAsync();
        Assert.False(result.Success);
        Assert.Equal(0, result.MigrationsApplied);
        Assert.Empty(result.AppliedMigrations);
        Assert.Contains("SCHEMA_MIGRATION_NOT_EXECUTED", result.Error);
    }

    [Fact]
    public async Task CancelledSchemaExecutionIsNotReportedAsSuccess()
    {
        var applier = new MigrationApplier("not-a-connection", NullLogger<MigrationApplier>.Instance);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(
            () => applier.ApplyMigrationsAsync(new CancellationToken(true)));
    }
}