using KoreNet.DeadManSwitch.Controllers;
using KoreNet.DeadManSwitch.Services;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new() { Title = "Dead Man Switch API", Version = "v77.7.7" 
    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});


    c.AddSecurityDefinition("Bearer", new Microsoft.OpenApi.Models.OpenApiSecurityScheme
    {
        Name = "Authorization",
        Type = Microsoft.OpenApi.Models.SecuritySchemeType.Http,
        Scheme = "bearer",
        BearerFormat = "JWT",
        In = Microsoft.OpenApi.Models.ParameterLocation.Header,
        Description = "JWT Bearer token"
    });
    c.AddSecurityRequirement(new Microsoft.OpenApi.Models.OpenApiSecurityRequirement
    {
        {
            new Microsoft.OpenApi.Models.OpenApiSecurityScheme
            {
                Reference = new Microsoft.OpenApi.Models.OpenApiReference
                {
                    Type = Microsoft.OpenApi.Models.ReferenceType.SecurityScheme,
                    Id = "Bearer"
                }
            },
            Array.Empty<string>()
        }
    });
});

// Add HttpClient for external API calls
builder.Services.AddHttpClient();

// Register Dead Man Switch services
builder.Services.AddSingleton<IDeadManSwitchService, DeadManSwitchService>();
builder.Services.AddSingleton<IDeadManSwitchWithdrawalService, DeadManSwitchWithdrawalService>();

// Add hosted service for monitoring
builder.Services.AddHostedService<KoreNet.DeadManSwitch.Workers.DeadManSwitchMonitorWorker>();

// Configure logging
builder.Services.AddLogging();

// Bind to all interfaces on port 8080 (Kubernetes-compatible)
builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080);
});

var app = builder.Build();

// Swagger always enabled (Nginx/ingress handles access control)
app.UseSwagger();
app.UseSwaggerUI();

app.UseRouting();
app.MapControllers();

// Health check endpoint
app.MapGet("/health", () => Results.Ok(new
{
    status = "healthy",
    timestamp = DateTime.UtcNow,
    service = "Dead-Man-Switch",
    version = "77.7.7"
}));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", service = "Dead-Man-Switch" }));
app.MapGet("/health/live",  () => Results.Ok(new { status = "live",  service = "Dead-Man-Switch" }));

var listenPort = 8080;
Console.WriteLine("======================================================================");
Console.WriteLine("DEAD MAN SWITCH API");
Console.WriteLine("======================================================================");
Console.WriteLine($"Started : {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC");
Console.WriteLine($"Port    : {listenPort}");
Console.WriteLine($"Version : 77.7.7");
Console.WriteLine("======================================================================");

app.Run();
