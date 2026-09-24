using FluentAssertions;
using KoreNet.AzureSql.Configuration;
using Xunit;

namespace KoreNet.AzureSql.Tests;

public class KoreNetSqlConnectionTests
{
    private static Func<string, string?> Env(params (string Key, string Value)[] pairs)
    {
        var map = pairs.ToDictionary(p => p.Key, p => p.Value, StringComparer.Ordinal);
        return key => map.TryGetValue(key, out var v) ? v : null;
    }

    [Fact]
    public void Resolves_the_canonical_key()
    {
        var value = KoreNetSqlConnection.Resolve(
            Env((KoreNetSqlConnection.CanonicalKey, "Server=tcp:example;Database=KoreNetProd;")));

        value.Should().Be("Server=tcp:example;Database=KoreNetProd;");
    }

    [Fact]
    public void Fails_closed_when_nothing_is_configured()
    {
        var act = () => KoreNetSqlConnection.Resolve(Env());

        act.Should().Throw<InvalidOperationException>()
            .WithMessage($"*{KoreNetSqlConnection.CanonicalKey} is not configured*");
    }

    [Fact]
    public void Never_falls_back_to_an_in_memory_store()
    {
        // The §0.6 defect: 53 services ran with no database configuration and
        // silently retained nothing. Absence must be loud.
        var act = () => KoreNetSqlConnection.Resolve(Env());

        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*no in-memory fallback*");
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    public void Blank_is_treated_as_absent(string blank)
    {
        var act = () => KoreNetSqlConnection.Resolve(
            Env((KoreNetSqlConnection.CanonicalKey, blank)));

        act.Should().Throw<InvalidOperationException>();
    }

    [Fact]
    public void Does_not_silently_read_a_superseded_key()
    {
        // A service left on POSTGRES_CONNECTION_STRING must fail, not quietly
        // keep talking to the old platform while a cutover is reported as done.
        var act = () => KoreNetSqlConnection.Resolve(
            Env(("POSTGRES_CONNECTION_STRING", "Host=korenetprog;Database=korenet_fabric")));

        act.Should().Throw<InvalidOperationException>();
    }

    [Fact]
    public void Names_the_superseded_keys_that_are_still_set()
    {
        var act = () => KoreNetSqlConnection.Resolve(
            Env(("POSTGRES_CONNECTION_STRING", "Host=korenetprog"),
                ("ConnectionStrings__FabricDb", "Host=korenetprog")));

        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*POSTGRES_CONNECTION_STRING*")
            .WithMessage("*ConnectionStrings__FabricDb*");
    }

    [Fact]
    public void Canonical_key_wins_even_when_legacy_keys_are_present()
    {
        var value = KoreNetSqlConnection.Resolve(
            Env((KoreNetSqlConnection.CanonicalKey, "Server=tcp:azure-sql;"),
                ("POSTGRES_CONNECTION_STRING", "Host=korenetprog")));

        value.Should().Be("Server=tcp:azure-sql;");
    }

    [Fact]
    public void Detects_drift_without_throwing()
    {
        var drift = KoreNetSqlConnection.DetectSupersededKeys(
            Env((KoreNetSqlConnection.CanonicalKey, "Server=tcp:azure-sql;"),
                ("DB_CONNECTION_STRING", "Host=korenetprog")));

        drift.Should().ContainSingle().Which.Should().Be("DB_CONNECTION_STRING");
    }

    [Fact]
    public void Covers_the_keys_actually_found_in_the_estate()
    {
        KoreNetSqlConnection.SupersededKeys.Should().Contain(
        [
            "POSTGRES_CONNECTION_STRING",
            "ConnectionStrings__FabricDb",
            "ConnectionStrings__DefaultConnection",
            "FABRIC_DB_CONNECTION_STRING",
            "AZURE_POSTGRESQL_CONNECTION_STRING",
            "ConnectionStrings__SentinelDb",
        ]);
    }

    [Fact]
    public void Canonical_key_is_not_listed_as_superseded()
    {
        KoreNetSqlConnection.SupersededKeys
            .Should().NotContain(KoreNetSqlConnection.CanonicalKey);
    }
}
