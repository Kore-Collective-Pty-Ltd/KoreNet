using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi.Models;
using System.Text;
using KoreNet.JPM.Gateway.Services;
using KoreNet.JPM.Gateway.Handlers;
using KoreNet.JPM.Gateway.Configuration;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using OpenTelemetry.Trace;
using OpenTelemetry.Resources;
using OpenTelemetry.Exporter;
using StackExchange.Redis;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v2", new OpenApiInfo
    {
        Title = "KoreNet JPM Gateway V2 - Totality Edition",
        Version = "7.7.7",
        Description = "JPMorgan Chase Integration Gateway with OmniView God Mode and UV-LICK Sovereign Enforcement",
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

    c.AddSecurityDefinition("Bearer", new OpenApiSecurityScheme
    {
        Description = "JWT Authorization header using the Bearer scheme",
        Name = "Authorization",
        In = ParameterLocation.Header,
        Type = SecuritySchemeType.ApiKey,
        Scheme = "Bearer"
    });
    c.AddSecurityRequirement(new OpenApiSecurityRequirement
    {
        {
            new OpenApiSecurityScheme
            {
                Reference = new OpenApiReference
                {
                    Type = ReferenceType.SecurityScheme,
                    Id = "Bearer"
                }
            },
            Array.Empty<string>()
        }
    });
});

builder.Services.AddGrpc(options =>
{
    options.EnableDetailedErrors = true;
    options.MaxReceiveMessageSize = 16 * 1024 * 1024;
    options.MaxSendMessageSize = 16 * 1024 * 1024;
});
builder.Services.AddGrpcReflection();

var jwtSecret = builder.Configuration["JWT:Secret"] ?? "KoreNet-JPM-Totality-Gateway-Secret-Key-2024-Production-Grade-Sovereign";
var jwtIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet-jpm-gateway";
var jwtAudience = builder.Configuration["JWT:Audience"] ?? "korenet-jpm-services";

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = jwtIssuer,
            ValidAudience = jwtAudience,
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret))
        };
    });

builder.Services.AddAuthorization(options =>
{
    options.AddPolicy("JPMSovereign", policy =>
        policy.RequireClaim("jpm_sovereign_access", "true"));
    options.AddPolicy("OmniViewGodMode", policy =>
        policy.RequireClaim("omniview_godmode", "true"));
    options.AddPolicy("UVLICKEnforcement", policy =>
        policy.RequireClaim("uvlick_enforcement", "true"));
    options.AddPolicy("RegulatorAccess", policy =>
        policy.RequireClaim("regulator_access", "true"));
});

var redisConnection = builder.Configuration["Redis:ConnectionString"]
    ?? builder.Configuration.GetConnectionString("Redis")
    ?? throw new InvalidOperationException(
        "Redis:ConnectionString must be set to Azure Cache for Redis (*.redis.cache.windows.net).");
if (!redisConnection.Contains(".redis.cache.windows.net", StringComparison.OrdinalIgnoreCase))
    throw new InvalidOperationException("In-cluster Redis endpoints are forbidden; use Azure Cache for Redis.");
builder.Services.AddSingleton<IConnectionMultiplexer>(sp =>
    ConnectionMultiplexer.Connect(redisConnection));

builder.Services.Configure<JPMGatewayConfiguration>(builder.Configuration.GetSection("JPMGateway"));
builder.Services.Configure<OmniViewConfiguration>(builder.Configuration.GetSection("OmniView"));
builder.Services.Configure<UVLICKConfiguration>(builder.Configuration.GetSection("UVLICK"));
builder.Services.Configure<RegulatorConfiguration>(builder.Configuration.GetSection("Regulators"));

builder.Services.AddSingleton<IJPMPaymentGatewayService, JPMPaymentGatewayService>();
builder.Services.AddSingleton<IJPMSettlementService, JPMSettlementService>();
builder.Services.AddSingleton<IJPMComplianceService, JPMComplianceService>();
builder.Services.AddSingleton<IJPMLiquidityService, JPMLiquidityService>();
builder.Services.AddSingleton<IJPMCallbackService, JPMCallbackService>();
builder.Services.AddSingleton<IOmniViewGodModeService, OmniViewGodModeService>();
builder.Services.AddSingleton<IUVLICKEnforcementService, UVLICKEnforcementService>();
builder.Services.AddSingleton<IRegulatorHologramService, RegulatorHologramService>();
builder.Services.AddSingleton<IJPMSwiftService, JPMSwiftService>();
builder.Services.AddSingleton<IJPMFedwireService, JPMFedwireService>();
builder.Services.AddSingleton<IJPMACHService, JPMACHService>();
builder.Services.AddSingleton<IJPMRTPService, JPMRTPService>();

builder.Services.AddScoped<IJPMPaymentHandler, JPMPaymentHandler>();
builder.Services.AddScoped<IJPMSettlementHandler, JPMSettlementHandler>();
builder.Services.AddScoped<IJPMVisibilityHandler, JPMVisibilityHandler>();
builder.Services.AddScoped<IJPMRegulatorHandler, JPMRegulatorHandler>();

builder.Services.AddHttpClient("JPMChase", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["JPMGateway:BaseUrl"] ?? "https://api.jpmorgan.com");
    client.DefaultRequestHeaders.Add("Accept", "application/json");
    client.Timeout = TimeSpan.FromSeconds(120);
});

builder.Services.AddHttpClient("OmniView", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["OmniView:BaseUrl"] ?? "https://omniview.korenet.cloud");
    client.DefaultRequestHeaders.Add("Accept", "application/json");
});

builder.Services.AddHttpClient("UVLICK", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["UVLICK:BaseUrl"] ?? "https://lick.korenet.cloud");
    client.DefaultRequestHeaders.Add("Accept", "application/json");
});

builder.Services.AddOpenTelemetry()
    .WithTracing(tracerProviderBuilder =>
    {
        tracerProviderBuilder
            .SetResourceBuilder(ResourceBuilder.CreateDefault().AddService("kore-jpm-gateway-v2"))
            .AddAspNetCoreInstrumentation()
            .AddHttpClientInstrumentation()
            .AddGrpcClientInstrumentation()
            .AddOtlpExporter(options =>
            {
                var host = builder.Configuration["Jaeger:Host"] ?? "jaeger-collector.monitoring.svc.cluster.local";
                var otlpPort = builder.Configuration["Jaeger:OtlpPort"] ?? "4317";
                options.Endpoint = new Uri($"http://{host}:{otlpPort}");
            });
    });

builder.Services.AddHealthChecks()
    .AddCheck<JPMGatewayHealthCheck>("jpm_gateway")
    .AddCheck<OmniViewHealthCheck>("omniview")
    .AddCheck<UVLICKHealthCheck>("uvlick");

builder.Services.AddCors(options =>
{
    options.AddPolicy("JPMTotalityPolicy", policy =>
    {
        policy.WithOrigins(
            "https://admin.korenet.cloud",
            "https://omniview.korenet.cloud",
            "https://jpm.korenet.cloud",
            "https://totality.korenet.cloud"
        )
        .AllowAnyMethod()
        .AllowAnyHeader()
        .AllowCredentials();
    });
});

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI(c =>
{
    c.SwaggerEndpoint("/swagger/v2/swagger.json", "KoreNet JPM Gateway V2 - Totality Edition");
    c.RoutePrefix = "swagger";
});

app.UseHttpsRedirection();
app.UseCors("JPMTotalityPolicy");
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapGrpcService<JPMGatewayGrpcService>();
app.MapGrpcReflectionService();

app.MapHealthChecks("/health");
app.MapHealthChecks("/health/ready");
app.MapHealthChecks("/health/live");

app.MapGet("/", () => Results.Json(new
{
    service = "KoreNet JPM Gateway V2 - Totality Edition",
    version = "7.7.7",
    edition = "Omega Ultra Sovereign",
    features = new[]
    {
        "OmniView God Mode Integration",
        "UV-LICK Sovereign Enforcement",
        "Regulator Hologram Matrix",
        "Multi-Rail Payment Processing (SWIFT, Fedwire, ACH, RTP)",
        "Real-Time Liquidity Turbine",
        "Callback Unifier System",
        "Simulator Multiverse Support"
    },
    status = "operational",
    timestamp = DateTime.UtcNow
}));

app.Run();
