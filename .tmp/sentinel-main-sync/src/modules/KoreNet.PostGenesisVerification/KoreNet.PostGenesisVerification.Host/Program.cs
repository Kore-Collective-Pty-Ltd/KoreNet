using KoreNet.PostGenesisVerification.Host;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddPostGenesisVerification(builder.Configuration);
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();

var app = builder.Build();

app.MapControllers();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "post-genesis-verification", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "post-genesis-verification", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "post-genesis-verification", version = "7.7.7" }));

Console.WriteLine("KoreNet v7.7.7 post-genesis-verification service starting...");

app.Run();
