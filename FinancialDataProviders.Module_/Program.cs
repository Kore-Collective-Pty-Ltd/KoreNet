using Common.Fabric;
using FinancialDataProviders.Module.Services;
using Common.Fabric.Messaging;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
// KoreID-enforcement Stage 1 - Warn (non-breaking): logs any event-bus publish lacking its own
// KoreID or a sender/predecessor KoreID but still emits. Advance to Enforce per
// docs/runbooks/koreid-enforcement-rollout.md once lineage coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddHealthChecks();
builder.Services.AddHttpClient();
builder.Services.AddScoped<IBloombergUetrSearchService, BloombergUetrSearchService>();
builder.Services.AddScoped<IClearstreamUetrSearchService, ClearstreamUetrSearchService>();
builder.Services.AddScoped<IEuroclearUetrSearchService, EuroclearUetrSearchService>();
builder.Services.AddScoped<IGPITrackerUetrSearchService, GPITrackerUetrSearchService>();
builder.Services.AddScoped<IFitchUetrSearchService, FitchUetrSearchService>();
builder.Services.AddScoped<IMoodysUetrSearchService, MoodysUetrSearchService>();
builder.Services.AddScoped<IStandardAndPoorsUetrSearchService, StandardAndPoorsUetrSearchService>();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();
app.UseRouting();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/live");
app.MapHealthChecks("/health/ready");
app.MapGet("/", () => Results.Redirect("/swagger"));

app.Run();
