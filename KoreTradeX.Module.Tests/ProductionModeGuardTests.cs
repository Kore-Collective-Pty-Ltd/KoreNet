using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Middleware;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreTradeX.Module.Tests;

public sealed class ProductionModeGuardTests
{
    [Fact]
    public async Task Guard_AllowsNormalRequest()
    {
        var nextCalled = false;
        var middleware = new SimulationGuardMiddleware(
            _ => { nextCalled = true; return Task.CompletedTask; },
            NullLogger<SimulationGuardMiddleware>.Instance);
        var context = new DefaultHttpContext();

        await middleware.InvokeAsync(context, new RecordingAuditTrail());

        Assert.True(nextCalled);
        Assert.Equal(StatusCodes.Status200OK, context.Response.StatusCode);
    }

    [Theory]
    [InlineData("header")]
    [InlineData("query")]
    [InlineData("body")]
    public async Task Guard_RejectsNonProductionModesAndAudits(string source)
    {
        var nextCalled = false;
        var middleware = new SimulationGuardMiddleware(
            _ => { nextCalled = true; return Task.CompletedTask; },
            NullLogger<SimulationGuardMiddleware>.Instance);
        var context = new DefaultHttpContext();
        context.Response.Body = new MemoryStream();
        if (source == "header") context.Request.Headers["X-Simulation-Mode"] = "true";
        if (source == "query") context.Request.QueryString = new QueryString("?simulate=true");
        if (source == "body")
        {
            context.Request.Method = HttpMethods.Post;
            context.Request.ContentType = "application/json";
            context.Request.Body = new MemoryStream(Encoding.UTF8.GetBytes("{\"simulate\":true}"));
        }
        var audit = new RecordingAuditTrail();

        await middleware.InvokeAsync(context, audit);

        Assert.False(nextCalled);
        Assert.Equal(StatusCodes.Status403Forbidden, context.Response.StatusCode);
        Assert.Equal("SimulationGuardViolation", audit.Action);
    }

    private sealed class RecordingAuditTrail : IAuditTrail
    {
        public string? Action { get; private set; }
        public Task LogAsync(string action, object data) { Action = action; return Task.CompletedTask; }
        public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
        public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
        public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
    }
}