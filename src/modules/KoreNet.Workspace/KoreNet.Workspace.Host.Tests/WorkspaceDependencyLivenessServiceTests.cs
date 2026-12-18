using FluentAssertions;
using KoreNet.Workspace.Core.FailGate;
using KoreNet.Workspace.Infrastructure.Configuration;
using KoreNet.Workspace.Infrastructure.Services;
using KoreNet.Workspace.Host.Tests.TestInfrastructure;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace KoreNet.Workspace.Host.Tests;

public sealed class WorkspaceDependencyLivenessServiceTests
{
    [Fact]
    public async Task EnsureDependenciesReachableAsync_FailsClosed_WhenAnyDependencyReturnsServerError()
    {
        await using var server = new LocalHttpCaptureServer(request =>
        {
            if (request.RawUrl?.Contains("workflow", StringComparison.OrdinalIgnoreCase) == true)
            {
                return (500, "{\"error\":\"fail\"}", "application/json");
            }

            return (200, "{\"ok\":true}", "application/json");
        });

        using var httpClient = new HttpClient();
        var service = new WorkspaceDependencyLivenessService(
            httpClient,
            BuildOptions(server.BaseAddress),
            NullLogger<WorkspaceDependencyLivenessService>.Instance);

        var act = async () => await service.EnsureDependenciesReachableAsync("corr-ready-001", CancellationToken.None);

        var ex = await act.Should().ThrowAsync<WorkspaceFailGateException>();
        ex.Which.Code.Should().Be(WorkspaceFailGateCodes.DependencyProbeFailed);
    }

    [Fact]
    public async Task EnsureDependenciesReachableAsync_Passes_WhenDependenciesAreReachable()
    {
        await using var server = new LocalHttpCaptureServer(_ => (204, string.Empty, "application/json"));

        using var httpClient = new HttpClient();
        var service = new WorkspaceDependencyLivenessService(
            httpClient,
            BuildOptions(server.BaseAddress),
            NullLogger<WorkspaceDependencyLivenessService>.Instance);

        var act = async () => await service.EnsureDependenciesReachableAsync("corr-ready-002", CancellationToken.None);

        await act.Should().NotThrowAsync();
    }

    private static IOptions<WorkspaceLiveDependencyOptions> BuildOptions(Uri baseAddress)
    {
        return Options.Create(new WorkspaceLiveDependencyOptions
        {
            DashboardEndpoint = new Uri(baseAddress, "dashboard").ToString(),
            WorkflowEndpoint = new Uri(baseAddress, "workflow").ToString(),
            AccountingEndpoint = new Uri(baseAddress, "accounting").ToString(),
            SignatureEndpoint = new Uri(baseAddress, "signature").ToString(),
            AuditEndpoint = new Uri(baseAddress, "audit").ToString(),
        });
    }
}