using Common.Fabric.Audit;
using Common.Fabric.KoreChain;
using Common.Fabric.Logging;
using KoreNation.Genesis.Module;
using KoreNation.Genesis.Module.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath)) c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    c.SwaggerDoc("v1", new() { Title = "KoreNation Genesis API", Version = "7.7.7" });
});

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.RequireHttpsMetadata = true;
        options.SaveToken = true;
    });

builder.Services.AddCors(options =>
    options.AddDefaultPolicy(p => p.AllowAnyOrigin().AllowAnyMethod().AllowAnyHeader()));

// Common.Fabric services — injected from the container (registered by infrastructure bootstrap)
builder.Services.AddSingleton<IKoreChainClient>(sp =>
    sp.GetRequiredService<IKoreChainClient>());

// KoreNation Genesis + S.A.T.O.S.H.I. + KoreNet Connectivity
builder.Services.AddKoreNationGenesis();

builder.Services.AddHealthChecks();

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8082, listenOptions =>
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1);

    options.ListenAnyIP(50053, listenOptions =>
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2);
});

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();
app.UseCors();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapHealthChecks("/health/ready");
app.MapHealthChecks("/health/live");

app.MapGet("/", () => new
{
    service = "KoreNation.Genesis.Module",
    version = "7.7.7",
    status = "SOVEREIGN",
    description = "KoreNation Genesis + S.A.T.O.S.H.I. Settlement + KoreNet Connectivity"
});

app.Run();
