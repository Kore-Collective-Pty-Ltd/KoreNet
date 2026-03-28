using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric.Auth;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new Microsoft.OpenApi.Models.OpenApiInfo
    {
        Title = "Omega Omega Portal API",
        Version = "777777.7.7",
        Description = "Military-Grade Omniversal Escrow Orchestration Portal - Production Ready"
    });
});

builder.Services.AddCors(options =>
{
    options.AddPolicy("OmegaPortalPolicy", policy =>
    {
        policy.WithOrigins(
                "https://omega.korenet.cloud",
                "https://api.korenet.cloud",
                "https://cards.korenet.cloud"
            )
            .AllowAnyMethod()
            .AllowAnyHeader()
            .AllowCredentials();
    });
});

// JWT Authentication with centralized HMAC validation
builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddAuthentication(options =>
{
    options.DefaultAuthenticateScheme = JwtBearerDefaults.AuthenticationScheme;
    options.DefaultChallengeScheme = JwtBearerDefaults.AuthenticationScheme;
})
.AddJwtBearer(options =>
{
    var jwtSection = builder.Configuration.GetSection("JwtValidation");
    var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
    options.RequireHttpsMetadata = false;
    options.SaveToken = true;
    options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);

    options.Events = new JwtBearerEvents
    {
        OnMessageReceived = context =>
        {
            if (string.IsNullOrEmpty(context.Token))
            {
                context.Token = context.Request.Cookies["korenet_auth"];
            }
            return Task.CompletedTask;
        }
    };
});

builder.Services.AddHttpContextAccessor();
builder.Services.AddTransient<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("KoreNetAPI", client =>
{
    var baseUrl = builder.Configuration["KORENET_API_URL"] ?? "http://korenet-api.korenet-prod.svc.cluster.local:8080/api";
    if (!baseUrl.EndsWith("/")) baseUrl += "/";
    client.BaseAddress = new Uri(baseUrl);
    client.DefaultRequestHeaders.Add("X-KoreNet-Client", "OmegaPortal/777777.7.7");
})
.AddHttpMessageHandler<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("KoreOrchestratorAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREORCHESTRATOR_API_URL"] ?? "https://koreorchestrator.korenet.cloud");
    client.DefaultRequestHeaders.Add("X-KoreNet-Client", "OmegaPortal/777777.7.7");
})
.AddHttpMessageHandler<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("EscrowAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["ESCROW_API_URL"] ?? "https://escrow.korenet.cloud");
    client.DefaultRequestHeaders.Add("X-KoreNet-Client", "OmegaPortal/777777.7.7");
})
.AddHttpMessageHandler<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("KoreNationAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KORENATION_API_URL"] ?? "https://korenation.korenet.cloud");
    client.DefaultRequestHeaders.Add("X-KoreNet-Client", "OmegaPortal/777777.7.7");
})
.AddHttpMessageHandler<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("KorePulseAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREPULSE_API_URL"] ?? "https://korepulse.korenet.cloud");
    client.DefaultRequestHeaders.Add("X-KoreNet-Client", "OmegaPortal/777777.7.7");
})
.AddHttpMessageHandler<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("ComplianceAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["COMPLIANCE_API_URL"] ?? "https://compliance.korenet.cloud");
    client.DefaultRequestHeaders.Add("X-KoreNet-Client", "OmegaPortal/777777.7.7");
})
.AddHttpMessageHandler<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("TreasuryAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["TREASURY_API_URL"] ?? "https://treasury.korenet.cloud");
    client.DefaultRequestHeaders.Add("X-KoreNet-Client", "OmegaPortal/777777.7.7");
})
.AddHttpMessageHandler<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("BlockchainAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["BLOCKCHAIN_API_URL"] ?? "https://korechain.korenet.cloud");
    client.DefaultRequestHeaders.Add("X-KoreNet-Client", "OmegaPortal/777777.7.7");
})
.AddHttpMessageHandler<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("KoreVaultAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["KOREVAULT_API_URL"] ?? "https://vault.korenet.cloud");
    client.DefaultRequestHeaders.Add("X-KoreNet-Client", "OmegaPortal/777777.7.7");
})
.AddHttpMessageHandler<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("ULLAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["ULL_API_URL"] ?? "https://ull.korenet.cloud");
    client.DefaultRequestHeaders.Add("X-KoreNet-Client", "OmegaPortal/777777.7.7");
})
.AddHttpMessageHandler<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

builder.Services.AddHttpClient("LICKAPI", client =>
{
    client.BaseAddress = new Uri(builder.Configuration["LICK_API_URL"] ?? "https://lick.korenet.cloud");
    client.DefaultRequestHeaders.Add("X-KoreNet-Client", "OmegaPortal/777777.7.7");
})
.AddHttpMessageHandler<OmegaPortal.Module.Handlers.AuthorizationHeaderHandler>();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseCors("OmegaPortalPolicy");
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapFallbackToFile("index.html");

app.Run();
