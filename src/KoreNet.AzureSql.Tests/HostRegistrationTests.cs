using System.Text.RegularExpressions;
using FluentAssertions;
using Xunit;

namespace KoreNet.AzureSql.Tests;

/// <summary>
/// Asserts the composition root serves the contract.
/// </summary>
/// <remarks>
/// Reads <c>Program.cs</c> directly, as <c>KrptHostRegistrationParityTests</c>
/// does, because the composition root is the thing under test. A service that
/// compiles but is never mapped is the exact shape of the dead
/// <c>DatabaseGrpcService</c>: a contract callers bind to with nothing behind it.
/// </remarks>
public class HostRegistrationTests
{
    private static string ProgramSource()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null)
        {
            var candidate = Path.Combine(
                dir.FullName, "src", "KoreNet.AzureSql.Host", "Program.cs");
            if (File.Exists(candidate))
            {
                return File.ReadAllText(candidate);
            }

            dir = dir.Parent;
        }

        throw new FileNotFoundException(
            "KoreNet.AzureSql.Host/Program.cs not found walking up from "
            + AppContext.BaseDirectory);
    }

    [Fact]
    public void Host_maps_the_data_service()
    {
        ProgramSource().Should().MatchRegex(
            @"MapGrpcService<\s*KoreNetDataGrpcService\s*>\s*\(\s*\)",
            "a compiled service that is never mapped serves nothing");
    }

    [Fact]
    public void Host_resolves_the_connection_string_through_the_canonical_resolver()
    {
        var src = ProgramSource();

        src.Should().Contain("KoreNetSqlConnection.Resolve()");
        // Reading an env var directly would reintroduce the eighteen-key surface.
        src.Should().NotMatchRegex(
            @"GetEnvironmentVariable\(\s*""(POSTGRES|FABRIC|AZURE_POSTGRESQL|DB)_",
            "the host must not read a superseded key directly");
    }

    [Fact]
    public void Host_reports_superseded_keys_at_startup()
    {
        ProgramSource().Should().Contain("DetectSupersededKeys",
            "configuration drift should be loud at startup, not found at cutover");
    }

    [Fact]
    public void Host_exposes_liveness_and_readiness()
    {
        var src = ProgramSource();
        src.Should().Contain("/healthz");
        src.Should().Contain("/readyz");
    }

    [Fact]
    public void Readiness_actually_probes_the_database()
    {
        // A readiness endpoint that returns OK without touching the store reports
        // the process is up, not that it can serve.
        ProgramSource().Should().Contain("OpenConnectionAsync");
    }

    [Fact]
    public void Readiness_reports_why_it_is_not_ready()
    {
        // CanConnectAsync returns a bare bool, which leaves a NOT_READY pod
        // undiagnosable - that cost a full debugging cycle in the cluster.
        var src = ProgramSource();
        src.Should().NotMatchRegex(@"Database\.CanConnectAsync",
            "it returns a bare bool and swallows the cause");
        src.Should().Contain("detail = ex.Message");
    }

    [Fact]
    public void Liveness_does_not_depend_on_the_database()
    {
        // Liveness gated on SQL means a database blip restarts the process
        // instead of just marking the pod unready.
        ProgramSource().Should().MatchRegex(
            @"MapHealthChecks\(\s*""/healthz""\s*,\s*new HealthCheckOptions\s*\{\s*Predicate\s*=\s*_\s*=>\s*false");
    }

    [Fact]
    public void Reflection_is_not_exposed_outside_development()
    {
        var src = ProgramSource();
        var idx = src.IndexOf("MapGrpcReflectionService", StringComparison.Ordinal);
        idx.Should().BeGreaterThan(0);

        var preceding = src[..idx];
        preceding.Should().Contain("IsDevelopment()",
            "service reflection should not enumerate the contract in production");
    }
}
