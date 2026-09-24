using KoreNet.PostGenesisVerification.Host;
using KoreNet.Payments.SA.Application;
using KoreNet.Payments.SA.Infrastructure.Extensions;
using KoreNet.Payments.SA.Integration.Extensions;
using KoreNet.Bankserv.SA.Application;
using KoreNet.Bankserv.SA.Infrastructure;
using KoreNet.Clearing.SA.Infrastructure;
using KoreNet.GLControl.SA.Infrastructure;
using KoreNet.Compliance.SA.Application;
using KoreNet.Compliance.SA.Infrastructure;
using KoreNet.Treasury.SA.Infrastructure;
using KoreNet.Channel.SA.Application;
using KoreNet.Channel.SA.Infrastructure;
using KoreNet.VisibilityEngine.SA.Infrastructure;
using KoreNet.Cases.Application;
using KoreNet.Cases.Infrastructure;
using KoreNet.Approvals.Infrastructure;
using KoreNet.PreGenesisReadiness.Host;
using KoreNet.GenesisFinalization.Host;
using Common.Fabric.Auth;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddPaymentsSaApplication();
builder.Services.AddPaymentsSAInfrastructure(builder.Configuration);
builder.Services.AddPaymentsSAIntegration(builder.Configuration);
builder.Services.AddBankservSaApplication();
builder.Services.AddBankservSaInfrastructure(builder.Configuration);
builder.Services.AddClearingSaInfrastructure(builder.Configuration);
builder.Services.AddGLControlSaInfrastructure(builder.Configuration);
builder.Services.AddComplianceSaApplication();
builder.Services.AddComplianceSaInfrastructure(builder.Configuration);
builder.Services.AddTreasurySaInfrastructure(builder.Configuration);
builder.Services.AddChannelSaApplication();
builder.Services.AddChannelSaInfrastructure(builder.Configuration);
builder.Services.AddVisibilityEngineSaInfrastructure(builder.Configuration);
builder.Services.AddCasesApplication();
builder.Services.AddCasesInfrastructure(builder.Configuration);
builder.Services.AddApprovalsInfrastructure(builder.Configuration);

// Pre-Genesis Readiness Assessment
builder.Services.AddPreGenesisReadiness(builder.Configuration);
// Genesis Global Finalization
builder.Services.AddGenesisFinalization(builder.Configuration);
// Post-Genesis Verification
builder.Services.AddPostGenesisVerification(builder.Configuration);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

// JWT Authentication using centralized KoreNet HMAC-SHA256 validation
builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    });

builder.Services.AddAuthorization();

// OpenTelemetry tracing — only add OTLP exporter when endpoint is configured
var otlpEndpoint = builder.Configuration["OTEL_EXPORTER_OTLP_ENDPOINT"]
    ?? Environment.GetEnvironmentVariable("OTEL_EXPORTER_OTLP_ENDPOINT");

builder.Services.AddOpenTelemetry()
    .WithTracing(tracing =>
    {
        tracing
            .AddAspNetCoreInstrumentation()
            .AddHttpClientInstrumentation();

        if (!string.IsNullOrEmpty(otlpEndpoint))
        {
            tracing.AddOtlpExporter();
        }
    });

var app = builder.Build();

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "payments-sa", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "payments-sa", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "payments-sa", version = "7.7.7" }));

app.Run();
