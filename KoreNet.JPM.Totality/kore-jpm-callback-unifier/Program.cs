using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi;
using System.Text;
using KoreNet.JPM.CallbackUnifier.Services;
using StackExchange.Redis;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "KoreNet JPM Callback Unifier",
        Version = "7.7.7",
        Description = "JPMorgan Chase Callback Unifier - Unified webhook and callback management for payment notifications",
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

var jwtSecret = builder.Configuration["JWT:Secret"]
    ?? Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
    ?? throw new InvalidOperationException(
        "JWT:Secret (or KORENET_JWT_SECRET) must be supplied from Key Vault. "
        + "This service authenticates JPMorgan payment callbacks; a default signing key "
        + "would let anyone mint a valid token.");
// a short key still validates tokens, so reject it here rather than at first forged request
if (Encoding.UTF8.GetByteCount(jwtSecret) < 32)
    throw new InvalidOperationException(
        "JWT:Secret must be at least 32 bytes for HMAC-SHA256 signing.");

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet-jpm-callback",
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

builder.Services.AddSingleton<ICallbackUnifierService, CallbackUnifierService>();
builder.Services.AddSingleton<IWebhookService, WebhookService>();
builder.Services.AddSingleton<INotificationService, NotificationService>();
builder.Services.AddSingleton<ICallbackArchive>(sp =>
{
    var cs = KoreDb.ResolveConnectionString(sp.GetRequiredService<IConfiguration>(), "CallbackArchiveDb")
        ?? throw new InvalidOperationException("[KoreDb] No SQL Server connection string for callback archive.");
    return new SqlCallbackArchive(sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<SqlCallbackArchive>>(), cs);
});
builder.Services.AddSingleton<ICallbackRouterService, CallbackRouterService>();
builder.Services.AddSingleton<IRetryService, RetryService>();

builder.Services.AddHealthChecks();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapGrpcService<CallbackUnifierGrpcService>();
app.MapGrpcReflectionService();
app.MapHealthChecks("/health");

app.MapGet("/", () => Results.Json(new
{
    service = "KoreNet JPM Callback Unifier",
    version = "7.7.7",
    features = new[]
    {
        "Unified Webhook Management",
        "Multi-Channel Callback Routing",
        "Payment Status Notifications",
        "SWIFT gpi Tracker Integration",
        "Real-time Event Broadcasting",
        "Retry and Dead Letter Queue Management",
        "Callback Signature Verification",
        "Rate Limiting and Throttling"
    },
    status = "operational"
}));

app.Run();
