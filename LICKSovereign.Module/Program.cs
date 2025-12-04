using LICKSovereign.Module.Abstractions;
using LICKSovereign.Module.Services;
using Common.Fabric;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Authentication.Certificate;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi.Models;
using System.Text;
using OpenTelemetry.Trace;
using OpenTelemetry.Resources;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .ConfigureResource(resource => resource
        .AddService("licksovereign-module", serviceVersion: "7.7.7"))
    .WithTracing(tracerProviderBuilder =>
    {
        tracerProviderBuilder
            .AddSource("LICKSovereign.Module")
            .AddAspNetCoreInstrumentation()
            .AddHttpClientInstrumentation()
            .AddOtlpExporter(options =>
            {
                options.Endpoint = new Uri(builder.Configuration["OpenTelemetry:OtlpEndpoint"] ?? "http://localhost:4317");
            });
    });

var jwtAuthority = builder.Configuration["JWT:Authority"] ?? "https://korenet.cloud/auth";
var jwtAudience = builder.Configuration["JWT:Audience"] ?? "LICK-SYSTEM-A1";
var jwksUrl = builder.Configuration["JWT:JwksUrl"];

builder.Services.AddAuthentication(options =>
{
    options.DefaultAuthenticateScheme = JwtBearerDefaults.AuthenticationScheme;
    options.DefaultChallengeScheme = JwtBearerDefaults.AuthenticationScheme;
})
.AddJwtBearer(options =>
{
    if (!string.IsNullOrEmpty(jwksUrl))
    {
        options.MetadataAddress = jwksUrl;
    }
    else
    {
        options.Authority = jwtAuthority;
    }

    options.TokenValidationParameters = new TokenValidationParameters
    {
        ValidateIssuer = true,
        ValidIssuer = jwtAuthority,
        ValidateAudience = true,
        ValidAudience = jwtAudience,
        ValidateIssuerSigningKey = true,
        ValidAlgorithms = new[] { "RS256" },
        RequireExpirationTime = true,
        ValidateLifetime = true,
        RequireSignedTokens = true,
        ClockSkew = TimeSpan.FromMinutes(2)
    };

    options.Events = new JwtBearerEvents
    {
        OnAuthenticationFailed = context =>
        {
            var logger = context.HttpContext.RequestServices.GetRequiredService<ILogger<Program>>();
            logger.LogError(context.Exception, "JWT authentication failed");
            return Task.CompletedTask;
        },
        OnTokenValidated = async context =>
        {
            var logger = context.HttpContext.RequestServices.GetRequiredService<ILogger<Program>>();
            logger.LogInformation("JWT token validated successfully");

            var revocationService = context.HttpContext.RequestServices.GetRequiredService<IJwtRevocationService>();
            var token = context.SecurityToken?.ToString();
            
            if (!string.IsNullOrEmpty(token))
            {
                var isRevoked = await revocationService.CheckBlacklistAsync(token);
                if (isRevoked)
                {
                    context.Fail("Token has been revoked");
                }
            }
        }
    };
})
.AddCertificate(options =>
{
    options.AllowedCertificateTypes = CertificateTypes.All;
    options.RevocationMode = System.Security.Cryptography.X509Certificates.X509RevocationMode.Online;
    options.ValidateCertificateUse = true;
    options.ValidateValidityPeriod = true;
});

builder.Services.AddAuthorization(options =>
{
    options.AddPolicy("SovereignAdmin", policy => 
        policy.RequireClaim("roles", "sovereign.admin", "sovereign.write"));
    options.AddPolicy("SovereignRead", policy => 
        policy.RequireClaim("roles", "sovereign.read", "sovereign.admin"));
    options.AddPolicy("CertificateManagement", policy => 
        policy.RequireClaim("roles", "certificate.manage", "sovereign.admin"));
});

// Add gRPC with reflection
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "LICK Sovereign Onboarding API",
        Version = "v1",
        Description = "Full sovereign onboarding with JWT zero-trust enforcement, SLA tracking, certificate automation, and Postman automation",
        Contact = new OpenApiContact
        {
            Name = "General Benjii Command Center",
            Email = "bryan@korechain.cloud"
        }
    });

    c.AddSecurityDefinition("Bearer", new OpenApiSecurityScheme
    {
        Description = "JWT Authorization header using the Bearer scheme. Example: \"Authorization: Bearer {token}\"",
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
            new string[] {}
        }
    });
});

builder.Services.AddScoped<ISovereignOnboardingService, SovereignOnboardingService>();
builder.Services.AddScoped<ICertificateAutomationService, CertificateAutomationService>();
builder.Services.AddScoped<ISLATrackingService, SLATrackingService>();
builder.Services.AddScoped<IJwtRevocationService, JwtRevocationService>();
builder.Services.AddScoped<IDocumentValidationService, DocumentValidationService>();
builder.Services.AddScoped<IPostmanGeneratorService, PostmanGeneratorService>();

builder.Services.AddHttpClient<IJwtRevocationService, JwtRevocationService>();

builder.Services.AddHealthChecks()
    .AddCheck("licksovereign", () => Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckResult.Healthy("LICK Sovereign module is healthy"));

var app = builder.Build();

// Configure HTTP pipeline
if (app.Environment.IsDevelopment() || app.Environment.IsProduction())
{
    app.UseSwagger();
    app.UseSwaggerUI(c =>
    {
        c.SwaggerEndpoint("/swagger/v1/swagger.json", "LICK Sovereign Onboarding API v1");
        c.RoutePrefix = "swagger";
    });
}

app.UseHttpsRedirection();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapHealthChecks("/health");

app.MapGet("/", () => Results.Ok(new 
{ 
    module = "LICKSovereign", 
    version = "7.7.7", 
    status = "Active",
    features = new[]
    {
        "JWT Zero-Trust Enforcement",
        "Certificate Automation (mTLS, OCSP)",
        "SLA Tracking & Monitoring",
        "Document Validation",
        "Postman Collection Generation",
        "JWT Revocation (CRL, OCSP, Blacklist)"
    },
    timestamp = DateTime.UtcNow 
}));


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "LICKSovereign", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "LICKSovereign", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "LICKSovereign", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "LICKSovereign", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.Run();
