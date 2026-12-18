using System.Reflection;
using System.Text.Json;
using System.Text.RegularExpressions;
using KoreNet.API.Services.Gateway;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Contract tests for the /internal/fabric/execute execution plane.
/// Positional placeholders ($1..$N) are rewritten to @p1..@pN and bound in
/// array order; the legacy "postgres.execute" operation is refused.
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
    public async Task ExecuteAsync_RefusesDecommissionedPostgresOperation()
    {
        var result = await Service().ExecuteAsync(
            "postgres.execute", Payload("""{"sql":"SELECT 1"}"""));

        Assert.False(result.Success);
        Assert.StartsWith("unsupported_operation", result.Error);
        Assert.Contains("decommissioned", result.Error);
    }

    [Fact]
    public async Task ExecuteAsync_RefusesMissingSql()
    {
        var result = await Service().ExecuteAsync(
            "sql.execute", Payload("""{"parameters":[]}"""));

        Assert.False(result.Success);
        Assert.Equal("missing payload.sql", result.Error);
    }

    [Theory]
    [InlineData("DROP TABLE railsync.bank_shadow_ledger")]
    [InlineData("ALTER TABLE foo ADD COLUMN bar int")]
    [InlineData("TRUNCATE foo")]
    [InlineData("EXEC sp_who")]
    [InlineData("DBCC CHECKDB")]
    public async Task ExecuteAsync_RefusesDdlBeforeTouchingDatabase(string sql)
    {
        var payload = new Dictionary<string, JsonElement>
        {
            ["sql"] = JsonDocument.Parse(JsonSerializer.Serialize(sql)).RootElement.Clone(),
        };

        var result = await Service().ExecuteAsync("sql.execute", payload);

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

        var result = await Service().ExecuteAsync("sql.execute", payload);

        Assert.False(result.Success);
        Assert.StartsWith("refused_multi_statement", result.Error);
    }

    [Fact]
    public void BindParameters_AddsNamedParametersInArrayOrder()
    {
        // $1..$N placeholders are rewritten to @p1..@pN: parameters must be
        // named @p1..@pN in the same order the payload array declares them.
        var bind = typeof(FabricExecutionService).GetMethod(
            "BindParameters", BindingFlags.NonPublic | BindingFlags.Static);
        Assert.NotNull(bind);

        var payload = Payload(
            """
            {"sql":"UPDATE t SET a=$1 WHERE b=$2 AND c=$3 AND d=$4",
               "parameters":["FNB",42,true,null]}
            """);

        using var command = new SqlCommand();
        bind!.Invoke(null, new object[] { command, payload });

        Assert.Equal(4, command.Parameters.Count);
        Assert.Equal("@p1", command.Parameters[0].ParameterName);
        Assert.Equal("@p4", command.Parameters[3].ParameterName);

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

        using var command = new SqlCommand();
        bind!.Invoke(null, new object[] { command, payload });

        Assert.Empty(command.Parameters);
    }

    [Fact]
    public void PositionalPlaceholders_TranslateToSqlParameters()
    {
        // $N -> @pN translation is applied to the command text before execution.
        var field = typeof(FabricExecutionService).GetField(
            "PositionalPlaceholder", BindingFlags.NonPublic | BindingFlags.Static);
        Assert.NotNull(field);
        var regex = Assert.IsType<Regex>(field!.GetValue(null));

        var translated = regex.Replace(
            "UPDATE t SET a=$1, b=$12 WHERE c=$2 AND d=$$ NOT $x",
            "@p$1");

        Assert.Equal("UPDATE t SET a=@p1, b=@p12 WHERE c=@p2 AND d=$$ NOT $x", translated);
    }
}
