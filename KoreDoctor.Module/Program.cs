using KoreDoctor.Module.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using KoreChain.Validators.Services;
using KorePulse.Module.Services;
<<<<<<< HEAD
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Common.Fabric.Security;

var builder = WebApplication.CreateBuilder(args);
builder.Services.Configure<Common.Fabric.Auth.JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
=======

var builder = WebApplication.CreateBuilder(args);
>>>>>>> origin/devin/1751987623-production-blockchain-transfers

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

builder.Services.AddScoped<ITreatmentProtocolService, TreatmentProtocolService>();
builder.Services.AddScoped<IKoreDoctorDiagnosticService, KoreDoctorDiagnosticService>();
<<<<<<< HEAD
builder.Services.AddScoped<KoreChain.Validators.Services.IValidatorCoordinatorService, KoreChain.Validators.Services.ValidatorCoordinatorService>();
builder.Services.AddScoped<IAuditTrail, AuditTrail>();
builder.Services.AddScoped<IEncryptionService, EncryptionService>();
builder.Services.AddGrpc();
builder.Services.AddSingleton<LickSigner>();

builder.Services.Configure<Microsoft.AspNetCore.Server.Kestrel.Core.KestrelServerOptions>(options =>
{
    options.ListenAnyIP(5008, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

builder.Services
    .AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<Common.Fabric.Auth.JwtValidationOptions>() ?? new Common.Fabric.Auth.JwtValidationOptions();
        options.RequireHttpsMetadata = true;
        options.TokenValidationParameters = Common.Fabric.Auth.JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    });
builder.Services.AddAuthorization();
=======
builder.Services.AddScoped<IValidatorCoordinatorService, ValidatorCoordinatorService>();
builder.Services.AddScoped<IAuditTrail, AuditTrail>();
builder.Services.AddScoped<IEncryptionService, EncryptionService>();
>>>>>>> origin/devin/1751987623-production-blockchain-transfers

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
<<<<<<< HEAD
app.UseAuthentication();
=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
app.UseAuthorization();
app.MapControllers();

app.MapGet("/health", () => new
{
    Status = "Healthy",
    Service = "KoreDoctor.Module",
    Timestamp = DateTime.UtcNow,
<<<<<<< HEAD
    Version = "2.0.0",
=======
    Version = "1.0.0",
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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
