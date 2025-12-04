using JPMPrimevalSource.Module.Services;
using Common.Fabric;
using Fabric.Data;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);

builder.Services.AddGrpc();
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { Title = "JPM Primeval Source API", Version = "v7.7.7" });
});

builder.Services.AddScoped<IPrimevalFieldEngine, PrimevalFieldEngine>();
builder.Services.AddScoped<IDistinctionRenderer, DistinctionRenderer>();
builder.Services.AddScoped<IImpulseOrganizer, ImpulseOrganizer>();
builder.Services.AddScoped<IContinuityHarmonic, ContinuityHarmonic>();
builder.Services.AddScoped<IDirectionLattice, DirectionLattice>();
builder.Services.AddScoped<IValuePrecursorEngine, ValuePrecursorEngine>();
builder.Services.AddScoped<IPrimevalFlowEngine, PrimevalFlowEngine>();
builder.Services.AddScoped<IPrimevalBinderService, PrimevalBinderService>();
builder.Services.AddScoped<IPrimevalRegulatorPackService, PrimevalRegulatorPackService>();
builder.Services.AddScoped<IOmniViewPrimevalService, OmniViewPrimevalService>();
builder.Services.AddScoped<IUVLickPrimevalAuthority, UVLickPrimevalAuthority>();
builder.Services.AddScoped<IKRPTPrimevalEvents, KRPTPrimevalEvents>();
builder.Services.AddScoped<ISentinelPrimevalGovernance, SentinelPrimevalGovernance>();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "JPMPrimevalSource", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "JPMPrimevalSource", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "JPMPrimevalSource", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new
{
    status = "omniversal",
    module = "JPMPrimevalSource",
    version = "7.7.7",
    primevalEngines = 6,
    primevalFlowSteps = 3003,
    primevalVolumes = 144,
    regulatorPacks = 5,
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.Run();
