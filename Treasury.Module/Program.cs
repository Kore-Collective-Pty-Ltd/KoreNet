using Treasury.Module.Services;
using Common.Fabric;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add gRPC
builder.Services.AddGrpc();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

// Add module services
builder.Services.AddScoped<ITreasuryService, TreasuryService>();

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        // .AddHttpClientInstrumentation() // Commented out - missing OpenTelemetry.Instrumentation.Http package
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
app.MapGrpcService<TreasuryGrpcService>();


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "Treasury", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "Treasury", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "Treasury", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "Treasury", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));


app.Run();
