using UAL.Module.Services;
using UAL.Module.Controllers;
using Common.Fabric;
using Fabric.Data;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);

// Add gRPC with reflection
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new Microsoft.OpenApi.Models.OpenApiInfo
    {
        Title = "UAL - Universal Abstraction Layer API",
        Version = "7.7.7",
        Description = "Universal Abstraction Layer (UAL) - Unified facade to all KoreNet Universal services. Military-Sovereign Omniversal Universal Integration."
    });
});

// Add module services
builder.Services.AddScoped<IUALModuleService, UALModuleService>();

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

// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "UAL", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "UAL", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "UAL", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "UAL", 
    version = "7.7.7",
    description = "Universal Abstraction Layer - Unified facade to all KoreNet Universal services",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true,
    supportedOperations = new[] 
    { 
        "Payment", 
        "Settlement", 
        "Escrow", 
        "Compliance", 
        "Reconciliation", 
        "Visibility", 
        "ULLBroadcast", 
        "Authentication", 
        "Orchestration" 
    }
}));

app.Run();
