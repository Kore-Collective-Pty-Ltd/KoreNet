using Common.Fabric.Audit;
using Common.Fabric.Auth;
using EmiratesIslamicBank.Module.Services;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

var builder = WebApplication.CreateBuilder(args);

// Add services to the container
builder.Services.AddControllers();
builder.Services.AddKoreNetJwtAuthentication(builder.Configuration);
builder.Services.AddAuthorization();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new Microsoft.OpenApi.OpenApiInfo
    {
        Title = "Emirates Islamic Bank Module API",
        Version = "v1",
        Description = "Direct settlement API for Emirates Islamic Bank - NO Universal Settlement support"
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

// Add HTTP client factory
builder.Services.AddHttpClient("EmiratesIslamicBank", client =>
{
    client.Timeout = TimeSpan.FromSeconds(30);
    client.DefaultRequestHeaders.Add("Accept", "application/json");
}).ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false });

// Add Common.Fabric services
builder.Services.AddScoped<IAuditTrail, AuditTrail>();
builder.Services.AddHttpContextAccessor();
builder.Services.AddSingleton<IEIBIntegrationEvents, EIBIntegrationEvents>();
builder.Services.AddSingleton<IEIBWebhookReplayStore, EIBWebhookReplayStore>();

// Add EIB services - Direct settlement only, NO universal settlement
builder.Services.AddScoped<IEIBDirectSettlementService, EIBDirectSettlementService>();
builder.Services.AddScoped<IEIBWebhookService, EIBWebhookService>();

// Add health checks
builder.Services.AddHealthChecks();

var app = builder.Build();

// Configure the HTTP request pipeline
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health");

// Log startup message
app.Logger.LogInformation("Emirates Islamic Bank Module started - Direct Settlement ONLY (Universal Settlement NOT supported)");

app.Run();
