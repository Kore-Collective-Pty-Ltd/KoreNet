using KoreSettlement.Module.Services;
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
builder.Services.AddScoped<IKoreSettlementService, KoreSettlementService>();

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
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
// app.MapGrpcService<KoreSettlementGrpcService>(); // Removed - using enhanced proto service

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreSettlement", version = "7.7.7" }));

app.Run();
