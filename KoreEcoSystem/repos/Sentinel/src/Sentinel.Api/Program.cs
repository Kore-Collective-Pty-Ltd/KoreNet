using Sentinel.Core;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddHealthChecks();

var app = builder.Build();
if (app.Environment.IsDevelopment()) { app.UseSwagger(); app.UseSwaggerUI(); }
app.MapHealthChecks("/health");

app.MapGet("/dashboard", () => Results.Ok(new SentinelDashboard()));
app.MapGet("/corridors", () => Results.Ok(Array.Empty<CorridorStatus>()));
app.MapPost("/corridors/{id}/freeze", (string id) => Results.Ok(new { CorridorId = id, Action = "Frozen" }));

app.MapGet("/", () => new { Service = "Sentinel", Version = "1.0.0" });
app.Run();
