using GBCC.Core;
using GBCC.Core.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
});

builder.Services.AddControllers();
builder.Services.AddHealthChecks();

// Core GBCC services
builder.Services.AddSingleton<GBCCService>();
builder.Services.AddSingleton<ApprovalService>();
builder.Services.AddSingleton<EscalationService>();
builder.Services.AddSingleton<RunbookService>();

var app = builder.Build();
if (app.Environment.IsDevelopment()) { app.UseSwagger(); app.UseSwaggerUI(); }

app.UseRouting();
app.MapHealthChecks("/health");
app.MapControllers();
app.MapGet("/", () => new { Service = "GBCC", Version = "1.0.0", Status = "Operational" });
app.Run();
