using KoreNet.Workspace.Application;
using KoreNet.Workspace.Core.Interfaces;
using KoreNet.Workspace.Host.Middleware;
using KoreNet.Workspace.Host.Services;
using KoreNet.Workspace.Infrastructure;

var builder = WebApplication.CreateBuilder(args);

var envMappings = new Dictionary<string, string?>
{
	["Workspace:LiveDependencies:DashboardEndpoint"] = Environment.GetEnvironmentVariable("KORENET_WORKSPACE_DASHBOARD_ENDPOINT"),
	["Workspace:LiveDependencies:WorkflowEndpoint"] = Environment.GetEnvironmentVariable("KORENET_WORKSPACE_WORKFLOW_ENDPOINT"),
	["Workspace:LiveDependencies:AccountingEndpoint"] = Environment.GetEnvironmentVariable("KORENET_WORKSPACE_ACCOUNTING_ENDPOINT"),
	["Workspace:LiveDependencies:SignatureEndpoint"] = Environment.GetEnvironmentVariable("KORENET_WORKSPACE_SIGNATURE_ENDPOINT"),
	["Workspace:LiveDependencies:AuditEndpoint"] = Environment.GetEnvironmentVariable("KORENET_WORKSPACE_AUDIT_ENDPOINT"),
};

builder.Configuration.AddInMemoryCollection(
	envMappings
		.Where(kv => !string.IsNullOrWhiteSpace(kv.Value))
		.ToDictionary(k => k.Key, v => v.Value));

builder.Services.AddWorkspaceInfrastructure(builder.Configuration);
builder.Services.AddWorkspaceApplication();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddHostedService<WorkspaceStartupFailGateHostedService>();

var app = builder.Build();

app.UseMiddleware<WorkspaceFailGateMiddleware>();

app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "workspace", version = "7.7.7" }));
app.MapGet("/health/ready", async (HttpContext httpContext, IWorkspaceDependencyLivenessService liveness, CancellationToken ct) =>
{
	var correlationId = httpContext.Request.Headers.TryGetValue("x-correlation-id", out var header) && !string.IsNullOrWhiteSpace(header)
		? header.ToString()
		: $"workspace-ready-{Guid.CreateVersion7():N}";

	await liveness.EnsureDependenciesReachableAsync(correlationId, ct);
	return Results.Ok(new { status = "ready", module = "workspace", version = "7.7.7", correlationId });
});
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "workspace", version = "7.7.7" }));

app.Run();
