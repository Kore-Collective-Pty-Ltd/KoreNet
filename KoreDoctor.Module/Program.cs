<<<<<<< HEAD
using KoreDoctor.Module.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using KoreChain.Validators.Services;
using KorePulse.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

builder.Services.AddScoped<ITreatmentProtocolService, TreatmentProtocolService>();
builder.Services.AddScoped<IKoreDoctorDiagnosticService, KoreDoctorDiagnosticService>();
builder.Services.AddScoped<KoreChain.Validators.Services.IValidatorCoordinatorService, KoreChain.Validators.Services.ValidatorCoordinatorService>();
builder.Services.AddScoped<IAuditTrail, AuditTrail>();
builder.Services.AddScoped<IEncryptionService, EncryptionService>();
builder.Services.AddGrpc();

builder.Services.Configure<Microsoft.AspNetCore.Server.Kestrel.Core.KestrelServerOptions>(options =>
{
    options.ListenAnyIP(5008, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => new
{
    Status = "Healthy",
    Service = "KoreDoctor.Module",
    Timestamp = DateTime.UtcNow,
    Version = "2.0.0",
    Components = new
    {
        DiagnosticEngine = "Online",
        TreatmentProtocol = "Online",
        PharmacyVault = "Connected",
        ImmuneSystem = "Active",
        SurgicalAutofixer = "Ready",
        RecoveryICU = "Standby",
        GlobalCompliance = "Monitoring"
    }
});

app.Run();
||||||| merged common ancestors
=======
using KoreDoctor.Module.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using KoreChain.Validators.Services;
using KorePulse.Module.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

builder.Services.AddScoped<ITreatmentProtocolService, TreatmentProtocolService>();
builder.Services.AddScoped<IKoreDoctorDiagnosticService, KoreDoctorDiagnosticService>();
builder.Services.AddScoped<IValidatorCoordinatorService, ValidatorCoordinatorService>();
builder.Services.AddScoped<IAuditTrail, AuditTrail>();
builder.Services.AddScoped<IEncryptionService, EncryptionService>();
builder.Services.AddGrpc();

builder.Services.Configure<Microsoft.AspNetCore.Server.Kestrel.Core.KestrelServerOptions>(options =>
{
    options.ListenAnyIP(5008, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => new
{
    Status = "Healthy",
    Service = "KoreDoctor.Module",
    Timestamp = DateTime.UtcNow,
    Version = "2.0.0",
    Components = new
    {
        DiagnosticEngine = "Online",
        TreatmentProtocol = "Online",
        PharmacyVault = "Connected",
        ImmuneSystem = "Active",
        SurgicalAutofixer = "Ready",
        RecoveryICU = "Standby",
        GlobalCompliance = "Monitoring"
    }
});

app.Run();
>>>>>>> origin/main
