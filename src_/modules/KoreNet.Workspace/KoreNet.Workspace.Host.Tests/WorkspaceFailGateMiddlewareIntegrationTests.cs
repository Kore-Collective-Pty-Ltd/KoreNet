using System.Text;
using System.Text.Json.Nodes;
using FluentAssertions;
using KoreNet.Workspace.Core.FailGate;
using KoreNet.Workspace.Host.Middleware;
using KoreNet.Workspace.Host.Tests.TestInfrastructure;
using KoreNet.Workspace.Infrastructure.Configuration;
using KoreNet.Workspace.Infrastructure.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace KoreNet.Workspace.Host.Tests;

public sealed class WorkspaceFailGateMiddlewareIntegrationTests
{
    [Fact]
    public async Task InvokeAsync_EmitsAuditEvent_AndReturnsStructuredProblem()
    {
        await using var auditServer = new LocalHttpCaptureServer(_ => (200, "{\"ok\":true}", "application/json"));

        var options = Options.Create(new WorkspaceLiveDependencyOptions
        {
            DashboardEndpoint = new Uri(auditServer.BaseAddress, "dashboard").ToString(),
            WorkflowEndpoint = new Uri(auditServer.BaseAddress, "workflow").ToString(),
            AccountingEndpoint = new Uri(auditServer.BaseAddress, "accounting").ToString(),
            SignatureEndpoint = new Uri(auditServer.BaseAddress, "signature").ToString(),
            AuditEndpoint = new Uri(auditServer.BaseAddress, "audit").ToString(),
        });

        using var httpClient = new HttpClient();
        var auditPublisher = new WorkspaceFailGateAuditPublisher(httpClient, options, NullLogger<WorkspaceFailGateAuditPublisher>.Instance);

        RequestDelegate failingNext = _ => throw new WorkspaceFailGateException(
            WorkspaceFailGateCodes.MissingCorrelationId,
            "Missing required x-correlation-id header.",
            "corr-mw-001",
            400,
            "MEDIUM");

        var middleware = new WorkspaceFailGateMiddleware(failingNext, NullLogger<WorkspaceFailGateMiddleware>.Instance);

        var context = new DefaultHttpContext();
        context.Request.Path = "/api/workspace/workflows/execute";
        context.Request.Method = HttpMethods.Post;
        context.Request.Headers["x-correlation-id"] = "corr-mw-001";
        context.Response.Body = new MemoryStream();

        await middleware.InvokeAsync(context, auditPublisher);

        context.Response.StatusCode.Should().Be(400);

        context.Response.Body.Position = 0;
        using var reader = new StreamReader(context.Response.Body, Encoding.UTF8);
        var problemPayload = await reader.ReadToEndAsync();
        var problemJson = JsonNode.Parse(problemPayload)!;

        problemJson["status"]!.GetValue<int>().Should().Be(400);
        problemJson["code"]!.GetValue<string>().Should().Be(WorkspaceFailGateCodes.MissingCorrelationId);
        problemJson["correlationId"]!.GetValue<string>().Should().Be("corr-mw-001");
        problemJson["severity"]!.GetValue<string>().Should().Be("MEDIUM");

        await Task.Delay(150);
        auditServer.CapturedBodies.Should().NotBeEmpty();
        auditServer.CapturedBodies[0].Should().Contain("FG-WS-REQ-001");
        auditServer.CapturedBodies[0].Should().Contain("corr-mw-001");
        auditServer.CapturedBodies[0].Should().Contain("KoreNet.Workspace.Host");
    }
}