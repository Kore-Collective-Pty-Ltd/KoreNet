using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi.Models;
using System.Text;
using KoreNet.JPM.RegulatorHologram.Services;
using StackExchange.Redis;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "KoreNet JPM Regulator Hologram",
        Version = "7.7.7",
        Description = "JPMorgan Chase Regulator Hologram - Comprehensive regulatory compliance, reporting, and multi-jurisdiction support",
        Contact = new OpenApiContact
        {
            Name = "Kore Collective",
            Email = "sovereign@korenet.cloud"
        }
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

var jwtSecret = builder.Configuration["JWT:Secret"] ?? "KoreNet-JPM-Regulator-Hologram-Secret-Key-2024";
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet-jpm-regulator",
            ValidAudience = builder.Configuration["JWT:Audience"] ?? "korenet-jpm-services",
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret))
        };
    });

var redisConnection = builder.Configuration["Redis:ConnectionString"]
    ?? builder.Configuration.GetConnectionString("Redis")
    ?? throw new InvalidOperationException(
        "Redis:ConnectionString must be set to Azure Cache for Redis (*.redis.cache.windows.net).");
if (!redisConnection.Contains(".redis.cache.windows.net", StringComparison.OrdinalIgnoreCase))
    throw new InvalidOperationException("In-cluster Redis endpoints are forbidden; use Azure Cache for Redis.");
builder.Services.AddSingleton<IConnectionMultiplexer>(sp =>
    ConnectionMultiplexer.Connect(redisConnection));

builder.Services.AddSingleton<IRegulatorHologramService, RegulatorHologramService>();
builder.Services.AddSingleton<IComplianceValidationService, ComplianceValidationService>();
builder.Services.AddSingleton<IRegulatoryReportingService, RegulatoryReportingService>();
builder.Services.AddSingleton<IJurisdictionService, JurisdictionService>();
builder.Services.AddSingleton<ISanctionsScreeningService, SanctionsScreeningService>();

builder.Services.AddHealthChecks();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapGrpcService<RegulatorHologramGrpcService>();
app.MapGrpcReflectionService();
app.MapHealthChecks("/health");

app.MapGet("/", () => Results.Json(new
{
    service = "KoreNet JPM Regulator Hologram",
    version = "7.7.7",
    features = new[]
    {
        "Multi-Jurisdiction Compliance (SARB, BoA, AFRA, ACB, BIS, FED, ECB, BOE, HKMA, MAS)",
        "Basel III LCR/NSFR Compliance",
        "FATF Travel Rule Compliance",
        "OFAC Sanctions Screening",
        "Regulatory Report Generation",
        "Real-time Compliance Validation",
        "Hologram Visualization",
        "Audit Trail Management"
    },
    status = "operational"
}));

app.Run();
