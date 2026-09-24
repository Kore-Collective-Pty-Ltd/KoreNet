using UetrAnchorService.Core.Models;
using UetrAnchorService.Core.Services;
using System.Collections.Concurrent;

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
builder.Services.AddSingleton<UVStateMachine>();

var app = builder.Build();
if (app.Environment.IsDevelopment()) { app.UseSwagger(); app.UseSwaggerUI(); }
app.MapHealthChecks("/health");

var uetrStore = new ConcurrentDictionary<string, UetrRecord>();
var uetrLocks = new ConcurrentDictionary<string, object>();

app.MapPost("/uetr", (CreateUetrRequest req) =>
{
    var record = new UetrRecord
    {
        Uetr = Guid.NewGuid().ToString("N"),
        CorridorId = req.CorridorId,
        RailId = req.RailId,
        RailStatus = "Initiated"
    };
    uetrStore[record.Uetr] = record;
    return Results.Ok(record);
});

app.MapGet("/uetr/{uetr}", (string uetr) =>
    uetrStore.TryGetValue(uetr, out var r) ? Results.Ok(r) : Results.NotFound());

app.MapPost("/uetr/{uetr}/transition", (string uetr, TransitionRequest req, UVStateMachine sm) =>
{
    var keyLock = uetrLocks.GetOrAdd(uetr, _ => new object());
    lock (keyLock)
    {
        if (!uetrStore.TryGetValue(uetr, out var record))
            return Results.NotFound();
        try
        {
            var updated = sm.Transition(record, req.TargetState, req.Evidence, req.AuditEventId);
            uetrStore[uetr] = updated;
            return Results.Ok(updated);
        }
        catch (InvalidOperationException ex)
        {
            return Results.BadRequest(new { Error = ex.Message });
        }
    }
});

app.MapGet("/", () => new { Service = "UetrAnchorService", Version = "1.0.0" });
app.Run();

record CreateUetrRequest(string CorridorId, string RailId);
record TransitionRequest(UVState TargetState, string Evidence, string AuditEventId);
