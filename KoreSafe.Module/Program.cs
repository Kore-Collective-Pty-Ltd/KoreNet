using KoreSafe.Module.Services;
using Common.Fabric;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddGrpc();
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddScoped<IKoreSafeService, KoreSafeService>();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<KoreSafeGrpcService>();
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreSafe", version = "7.7.7" }));

app.Run();
