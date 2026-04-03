using KoreMessages.Core.Pipeline;
using KoreMessages.Core.SchemaRegistry;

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
builder.Services.AddSingleton<IngestPipeline>();

var app = builder.Build();
if (app.Environment.IsDevelopment()) { app.UseSwagger(); app.UseSwaggerUI(); }
app.MapHealthChecks("/health");

app.MapPost("/ingest", (IngestRequest req, IngestPipeline pipeline) =>
{
    try
    {
        var envelope = pipeline.Process(req.Payload, req.SchemaType, req.CorrelationId);
        return Results.Ok(envelope);
    }
    catch (Exception ex)
    {
        return Results.BadRequest(new { Error = ex.Message });
    }
});

app.MapGet("/schemas", () => Results.Ok(KnownSchemas.All));
app.MapGet("/schemas/{schemaType}", (string schemaType) =>
    KnownSchemas.All.TryGetValue(schemaType, out var schema) ? Results.Ok(schema) : Results.NotFound());

app.MapGet("/", () => new { Service = "KoreMessages", Version = "1.0.0" });
app.Run();

record IngestRequest(string Payload, string SchemaType, string? CorrelationId);
