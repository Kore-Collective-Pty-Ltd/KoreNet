using KoreNet.VisibilityEngine.SA.Application;
using KoreNet.VisibilityEngine.SA.Infrastructure;
using Common.Fabric.Auth;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddVisibilityEngineSaInfrastructure(builder.Configuration);
builder.Services.AddVisibilityEngineSaApplication();
builder.Services.AddHttpClient();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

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

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "visibility-engine-sa", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "visibility-engine-sa", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "visibility-engine-sa", version = "7.7.7" }));

Console.WriteLine("KoreNet v7.7.7 visibility-engine-sa service starting...");

app.Run();
