using KoreOrch.Module.Services;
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
builder.Services.AddScoped<IKoreOrchService, KoreOrchService>();

// Add HttpClient for service communication
builder.Services.AddHttpClient("KoreQuantum", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KQ_SVC"] ?? "http://korequantum:8080");
});
builder.Services.AddHttpClient("KoreGlobal", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KG_SVC"] ?? "http://koreglobal:8081");
});
builder.Services.AddHttpClient("KoreAudit", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KA_SVC"] ?? "http://koreaudit:8082");
});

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
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreOrch", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KoreOrch", version = "7.7.7" }));
app.MapGet("/health/readiness", () => Results.Ok(new { status = "ready", module = "KoreOrch", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreOrch", version = "7.7.7" }));
app.MapGet("/health/liveness", () => Results.Ok(new { status = "live", module = "KoreOrch", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreOrch", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

// KoreOrch API endpoints - Orchestration controller
app.MapPost("/api/v1/convert", async (OrchConvertRequest request, IKoreOrchService service) =>
{
    var result = await service.ConvertAsync(request.ValuationId);
    return Results.Ok(result);
});

app.MapPost("/api/v1/audit", async (OrchAuditRequest request, IKoreOrchService service) =>
{
    var result = await service.AuditAsync(request.Token, request.Profile);
    return Results.Ok(result);
});

app.MapPost("/api/v1/post", async (OrchPostRequest request, IKoreOrchService service) =>
{
    var result = await service.PostAsync(request.Token, request.AuditId, request.Flows, request.Release);
    return Results.Ok(result);
});

app.MapPost("/api/v1/revoke", async (RevokeRequest request, IKoreOrchService service) =>
{
    var result = await service.RevokeAsync(request.PostId, request.Reason, request.Operator);
    return Results.Ok(result);
});

app.MapPost("/api/v1/recursive-mirror", async (RecursiveMirrorRequest request, IKoreOrchService service) =>
{
    var result = await service.RecursiveMirrorAsync(request.PostId, request.MaxAttempts, request.BackoffMs);
    return Results.Ok(result);
});

app.Run();

public record OrchConvertRequest(string ValuationId);
public record OrchAuditRequest(string Token, string Profile);
public record OrchPostRequest(string Token, string AuditId, string[] Flows, string Release);
public record RevokeRequest(string PostId, string Reason, string Operator);
public record RecursiveMirrorRequest(string PostId, int MaxAttempts, int BackoffMs);
