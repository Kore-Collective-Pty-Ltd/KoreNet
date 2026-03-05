using GBCC.Core;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddHealthChecks();
builder.Services.AddSingleton<GBCCService>();

var app = builder.Build();
if (app.Environment.IsDevelopment()) { app.UseSwagger(); app.UseSwaggerUI(); }
app.MapHealthChecks("/health");

app.MapGet("/dashboard", (GBCCService svc) => Results.Ok(svc.GetDashboard()));
app.MapGet("/", () => new { Service = "GBCC", Version = "1.0.0" });
app.Run();
