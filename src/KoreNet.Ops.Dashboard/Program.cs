using KoreNet.PostGenesisVerification.Host;
using Azure.Messaging.ServiceBus;
using KoreNet.Ops.Domain;
using KoreNet.Ops.Dashboard.Services;
using KoreNet.PreGenesisReadiness.Host;
using KoreNet.GenesisFinalization.Host;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddKoreNetOpsDomain(builder.Configuration);
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(options =>
{
    options.SwaggerDoc("v1", new Microsoft.OpenApi.OpenApiInfo
    {
        Title = "KoreNet Ops Dashboard API",
        Version = "v1",
        Description = "Dashboard API for KoreNet Ops Superstack — KPIs, queue health, instruction listing, connector governance status."
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        options.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddSingleton(_ =>
{
    var connectionString = builder.Configuration["ServiceBus:ConnectionString"]
        ?? throw new InvalidOperationException("ServiceBus:ConnectionString is required.");
    return new ServiceBusClient(connectionString);
});

builder.Services.AddSingleton<QueueHealthService>();

// Pre-Genesis Readiness Assessment
builder.Services.AddPreGenesisReadiness(builder.Configuration);
// Genesis Global Finalization
builder.Services.AddGenesisFinalization(builder.Configuration);
// Post-Genesis Verification
builder.Services.AddPostGenesisVerification(builder.Configuration);
builder.Services.AddApplicationInsightsTelemetry(options =>
{
    options.ConnectionString = builder.Configuration["ApplicationInsights:ConnectionString"];
});

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI(c => c.SwaggerEndpoint("/swagger/v1/swagger.json", "KoreNet Ops Dashboard v1"));
app.MapControllers();
app.Run();
