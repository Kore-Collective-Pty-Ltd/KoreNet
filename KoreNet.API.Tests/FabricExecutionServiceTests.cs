using System.Reflection;
using System.Text.Json;
using KoreNet.API.Services.Gateway;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Npgsql;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Contract tests for the /internal/fabric/execute execution plane.
/// The SA-banking-rails runbooks send PostgreSQL-style positional
/// placeholders ($1..$N); regression-guards that BindParameters adds
/// UNNAMED parameters in array order so Npgsql binds them positionally.
/// Named parameters (p1..pN) do not bind to $N placeholders.
/// </summary>
public class FabricExecutionServiceTests
{
    private static FabricExecutionService Service() =>
        new(new ConfigurationBuilder().Build(), NullLogger<FabricExecutionService>.Instance);

    private static Dictionary<string, JsonElement> Payload(string json) =>
        JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(json)!;

    [Fact]
    public async Task ExecuteAsync_RefusesUnsupportedOperation()
    {
        var result = await Service().ExecuteAsync(
            "sqlserver.execute", Payload("""{"sql":"SELECT 1"}"""));

        Assert.False(result.Success);
        Assert.StartsWith("unsupported_operation", result.Error);
    }

    [Fact]
    public async Task ExecuteAsync_RefusesMissingSql()
    {
        var result = await Service().ExecuteAsync(
            "postgres.execute", Payload("""{"parameters":[]}"""));

        Assert.False(result.Success);
        Assert.Equal("missing payload.sql", result.Error);
    }

    [Theory]
    [InlineData("DROP TABLE railsync.bank_shadow_ledger")]
    [InlineData("ALTER TABLE foo ADD COLUMN bar int")]
    [InlineData("TRUNCATE foo")]
    public async Task ExecuteAsync_RefusesDdlBeforeTouchingDatabase(string sql)
    {
        var payload = new Dictionary<string, JsonElement>
        {
            ["sql"] = JsonDocument.Parse(JsonSerializer.Serialize(sql)).RootElement.Clone(),
        };

        var result = await Service().ExecuteAsync("postgres.execute", payload);

        Assert.False(result.Success);
        Assert.StartsWith("refused_statement_kind", result.Error);
    }

    [Fact]
    public async Task ExecuteAsync_RefusesMultiStatement()
    {
        var payload = new Dictionary<string, JsonElement>
        {
            ["sql"] = JsonDocument.Parse("\"SELECT 1; SELECT 2\"").RootElement.Clone(),
        };

        var result = await Service().ExecuteAsync("postgres.execute", payload);

        Assert.False(result.Success);
        Assert.StartsWith("refused_multi_statement", result.Error);
    }

    [Fact]
    public void BindParameters_AddsUnnamedParametersInArrayOrder()
    {
        // $1..$N placeholders bind positionally: parameters must be unnamed
        // and appended in the same order the payload array declares them.
        var bind = typeof(FabricExecutionService).GetMethod(
            "BindParameters", BindingFlags.NonPublic | BindingFlags.Static);
        Assert.NotNull(bind);

        var payload = Payload(
            """
            {"sql":"UPDATE t SET a=$1 WHERE b=$2 AND c=$3 AND d=$4",
               "parameters":["FNB",42,true,null]}
            """);

        using var command = new NpgsqlCommand();
        bind!.Invoke(null, new object[] { command, payload });

        Assert.Equal(4, command.Parameters.Count);
        Assert.All(command.Parameters.Cast<NpgsqlParameter>(),
            p => Assert.True(string.IsNullOrEmpty(p.ParameterName)));

        Assert.Equal("FNB", command.Parameters[0].Value);
        Assert.Equal(42m, Convert.ToDecimal(command.Parameters[1].Value));
        Assert.Equal(true, command.Parameters[2].Value);
        Assert.Equal(DBNull.Value, command.Parameters[3].Value);
    }

    [Fact]
    public void BindParameters_NoParametersArray_AddsNothing()
    {
        var bind = typeof(FabricExecutionService).GetMethod(
            "BindParameters", BindingFlags.NonPublic | BindingFlags.Static);
        Assert.NotNull(bind);

        var payload = Payload("""{"sql":"SELECT 1"}""");

        using var command = new NpgsqlCommand();
        bind!.Invoke(null, new object[] { command, payload });

        Assert.Empty(command.Parameters);
    }
}
