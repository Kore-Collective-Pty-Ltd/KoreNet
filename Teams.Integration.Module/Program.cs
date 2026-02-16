using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using System.Text;
using KoreNet.Teams.Extensions;
using KoreNet.Config.Options;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Teams.Integration.Module.Services;
using Teams.Integration.Module.Grpc;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1AndHttp2;
    });
    
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

var keyVaultUrl = builder.Configuration["KeyVault:Url"] ?? "https://koreconfigsa.vault.azure.net";
try
{
    var credential = new DefaultAzureCredential();
    var secretClient = new SecretClient(new Uri(keyVaultUrl), credential);
    
    var teamsSecrets = new Dictionary<string, string>
    {
        { "teams-tenant-id", "Teams:Graph:TenantId" },
        { "teams-client-id", "Teams:Graph:ClientId" },
        { "teams-client-secret", "Teams:Graph:ClientSecret" },
        { "teams-team-id", "Teams:Graph:TeamId" },
        { "teams-ops-channel-id", "Teams:ChannelRouting:OpsChannelId" },
        { "teams-treasury-channel-id", "Teams:ChannelRouting:TreasuryChannelId" },
        { "teams-compliance-channel-id", "Teams:ChannelRouting:ComplianceChannelId" },
        { "teams-bank-escalations-channel-id", "Teams:ChannelRouting:BankEscalationsChannelId" },
        { "teams-card-hmac-secret", "Teams:CardSecurity:HmacSecret" },
        { "JWT-API-KEY", "JWT:SecretKey" },
        { "servicebus-connection", "Teams:ServiceBus:ConnectionString" },
        { "storage-connection", "Teams:Storage:ConnectionString" }
    };
    
    foreach (var (secretName, configKey) in teamsSecrets)
    {
        try
        {
            var secret = await secretClient.GetSecretAsync(secretName);
            builder.Configuration[configKey] = secret.Value.Value;
        }
        catch (Exception ex)
        {
            Console.WriteLine($"Warning: Could not fetch secret {secretName}: {ex.Message}");
        }
    }
}
catch (Exception ex)
{
    Console.WriteLine($"Warning: Could not connect to Key Vault: {ex.Message}");
}

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { Title = "KoreNet Teams Integration API", Version = "v7.7.7" });
});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

var jwtSecretKey = builder.Configuration["JWT:SecretKey"]
    ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: JWT:SecretKey must be configured via Key Vault or environment. No default keys allowed.");
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet.cloud",
            ValidAudience = builder.Configuration["JWT:Audience"] ?? "teams.korenet.cloud",
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecretKey))
        };
    });

builder.Services.AddAuthorization();

builder.Services.AddTeamsIntegration(builder.Configuration);

builder.Services.AddScoped<IProactiveMessagingService, ProactiveMessagingService>();
builder.Services.AddScoped<TeamsGrpcService>();

builder.Services.AddHealthChecks();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapGrpcReflectionService();

app.MapGet("/health", () => Results.Ok(new
{
    status = "healthy",
    module = "Teams.Integration",
    version = "7.7.7",
    timestamp = DateTime.UtcNow
}));

app.MapGet("/health/ready", () => Results.Ok(new
{
    status = "ready",
    module = "Teams.Integration",
    version = "7.7.7",
    teamsIntegration = true
}));

app.MapGet("/health/live", () => Results.Ok(new
{
    status = "live",
    module = "Teams.Integration",
    version = "7.7.7"
}));

app.MapPost("/api/teams/test-message", async (HttpContext context, KoreNet.Shared.Teams.Interfaces.ITeamsClient teamsClient) =>
{
    var teamId = context.Request.Query["teamId"].ToString();
    var channelId = context.Request.Query["channelId"].ToString();
    var message = context.Request.Query["message"].ToString();
    
    if (string.IsNullOrEmpty(teamId) || string.IsNullOrEmpty(channelId))
    {
        return Results.BadRequest(new { error = "teamId and channelId are required" });
    }
    
    var result = await teamsClient.PostMessageAsync(
        teamId,
        channelId,
        message ?? "Test message from KoreNet Teams Integration",
        "normal",
        context.RequestAborted);
    
    return Results.Ok(new
    {
        success = result.Success,
        messageId = result.MessageId,
        error = result.Error
    });
});

app.MapGet("/api/teams/health-check", async (KoreNet.Shared.Teams.Interfaces.ITeamsClient teamsClient) =>
{
    var isHealthy = await teamsClient.IsHealthyAsync();
    return Results.Ok(new
    {
        teamsClientHealthy = isHealthy,
        timestamp = DateTime.UtcNow
    });
});

Console.WriteLine("KoreNet Teams Integration Service starting...");
Console.WriteLine($"HTTP Port: 8080");
Console.WriteLine($"gRPC Port: 50051");
Console.WriteLine($"Environment: {app.Environment.EnvironmentName}");

app.Run();
