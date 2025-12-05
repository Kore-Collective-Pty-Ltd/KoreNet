using KoreGlobal.Module.Services;
using Common.Fabric;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add gRPC with reflection
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

// Add module services
builder.Services.AddScoped<IKoreGlobalService, KoreGlobalService>();

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddOtlpExporter());

var app = builder.Build();

// Configure HTTP pipeline
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();

// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreGlobal", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KoreGlobal", version = "7.7.7" }));
app.MapGet("/health/readiness", () => Results.Ok(new { status = "ready", module = "KoreGlobal", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreGlobal", version = "7.7.7" }));
app.MapGet("/health/liveness", () => Results.Ok(new { status = "live", module = "KoreGlobal", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreGlobal", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

// KoreGlobal API endpoints
app.MapPost("/api/v1/route", async (RouteRequest request, IKoreGlobalService service) =>
{
    var result = await service.RouteAndBroadcastAsync(request.Token, request.AuditId, request.Flows);
    return Results.Ok(result);
});

app.MapPost("/api/v1/broadcast", async (BroadcastRequest request, IKoreGlobalService service) =>
{
    var result = await service.BroadcastAsync(request.Token, request.AuditSignature, request.Flows, request.Priority, request.MirrorRetry);
    return Results.Ok(result);
});

app.MapGet("/routes", async (IKoreGlobalService service) =>
{
    var routes = await service.GetRoutesAsync();
    return Results.Ok(routes);
});

app.Run();

public record RouteRequest(string Token, string AuditId, string[] Flows);
public record BroadcastRequest(string Token, string AuditSignature, string[] Flows, string Priority, int MirrorRetry);
