using KoreNet.Approvals.Application;
using KoreNet.Approvals.Infrastructure;
using KoreNet.Approvals.Host.Services;
using Common.Fabric.Auth;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using OpenTelemetry.Trace;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddApprovalsInfrastructure(builder.Configuration);
builder.Services.AddApprovalsApplication();

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.Configure<SearchabilityOptions>(builder.Configuration.GetSection("Searchability"));
builder.Services.AddHttpClient<IInstrumentSearchabilityService, InstrumentSearchabilityService>(client =>
{
    client.Timeout = TimeSpan.FromSeconds(8);
});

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

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "approvals", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "approvals", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "approvals", version = "7.7.7" }));

Console.WriteLine("KoreNet v7.7.7 approvals service starting...");

app.Run();
