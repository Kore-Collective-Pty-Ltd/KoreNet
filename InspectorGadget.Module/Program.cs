using InspectorGadget.Module.Services;
using Common.Fabric;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { 
        Title = "Inspector Gadget Intelligence API", 
        Version = "7.7.7",
        Description = "Intelligence Investigator & Forensics Specialist - SS7 Exploitation, Cellular Geolocation, OSINT Profiling, Multi-Blockchain Tracking"
    });
});

builder.Services.AddCors(options =>
{
    options.AddPolicy("AllowGadgetFrontend", policy =>
    {
        policy.WithOrigins("https://gadget.korenet.cloud", "http://localhost:5173")
              .AllowAnyMethod()
              .AllowAnyHeader()
              .AllowCredentials();
    });
});

// Add module services
builder.Services.AddScoped<IInspectorGadgetService, InspectorGadgetService>();
builder.Services.AddScoped<ISS7ExploitationService, SS7ExploitationService>();
builder.Services.AddScoped<ICellularGeolocationService, CellularGeolocationService>();
builder.Services.AddScoped<IOSINTProfilingService, OSINTProfilingService>();
builder.Services.AddScoped<IBlockchainTrackingService, BlockchainTrackingService>();

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
        .AddOtlpExporter());

var app = builder.Build();

// Configure HTTP pipeline
app.UseSwagger();
app.UseSwaggerUI(c =>
{
    c.SwaggerEndpoint("/swagger/v1/swagger.json", "Inspector Gadget Intelligence API v7.7.7");
});

app.UseCors("AllowGadgetFrontend");
app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<InspectorGadgetGrpcService>();
app.MapGrpcReflectionService();

app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    module = "InspectorGadget", 
    version = "7.7.7",
    capabilities = new[] { 
        "SS7 Exploitation", 
        "Cellular Geolocation", 
        "OSINT Profiling", 
        "Multi-Blockchain Tracking",
        "Network Penetration",
        "Advanced Forensics"
    }
}));

app.Run();
