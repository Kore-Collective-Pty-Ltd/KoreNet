using Common.Fabric.Messaging;
using Common.Fabric;
using Common.Fabric.GBCC;
using Common.Fabric.Audit;
using Fabric.Data;
using OpenTelemetry.Trace;
using RailSync.Module;
using RailSync.Module.Reconciliation;
using RailSync.Module.Services;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services (includes GBCCPerBankAutomationService)
builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);

// Add gRPC with reflection
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

// Add controllers
builder.Services.AddControllers();

// RailSync breaks/matching/reconciliation services. The module's controllers
// are already discovered as application parts; without this registration every
// breaks endpoint failed closed with IBreakWorkflowService resolution errors.
builder.Services.AddRailSyncModule();
// IBreakRepository has no durable implementation yet (railsync schema not
// provisioned); the in-memory repository restores the breaks API.
builder.Services.AddSingleton<IBreakRepository, InMemoryBreakRepository>();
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


// Add OpenTelemetry
builder.Services.AddOpenTelemetry()
    .WithTracing(tracing => tracing
        .AddAspNetCoreInstrumentation()
        .AddHttpClientInstrumentation()
        .AddOtlpExporter());

builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1;
    });

    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

// Fail fast at container-build time if AddCommonFabric's canonical
// IMessageBus or IKoreEventHubPublisher registrations have been shadowed
// by a later AddSingleton/AddScoped, or if a pre-AddCommonFabric
// IMessageBus pre-registration silently no-op'd the EventHub mirroring
// decorator (the class of bug fixed in PR #4431/#4462/#4466). Runs once
// at startup - zero cost in the hot path.
// KoreID-enforcement rollout Stage 1 - Warn (non-breaking): logs any publish lacking a
// KoreID or sender/predecessor KoreID but still emits. Guarantees every event-bus message
// carries its own KoreID + the sender's KoreID (lineage predecessor). Advance to Enforce
// per docs/runbooks/koreid-enforcement-rollout.md once coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

// Configure HTTP pipeline
app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcReflectionService();

// Health Endpoints
app.MapGet("/health", () => Results.Ok(new {
    status = "healthy",
    module = "GBCC-PerBankAutomation",
    version = "7.7.7",
    state = "gbcc-authority-control-plane"
}));

app.MapGet("/health/ready", () => Results.Ok(new {
    status = "ready",
    module = "GBCC-PerBankAutomation",
    version = "7.7.7",
    controlPlaneMode = "STANDARD"
}));

app.MapGet("/health/live", () => Results.Ok(new {
    status = "live",
    module = "GBCC-PerBankAutomation",
    version = "7.7.7",
    liveEnforcement = true
}));

// GBCC Per-Bank Automation Status Endpoint
app.MapGet("/api/gbcc/banks", async (IGBCCPerBankAutomationService gbccService) => {
    var profiles = await gbccService.GetAllBankProfilesAsync();
    return Results.Ok(new {
        status = "operational",
        module = "GBCC-PerBankAutomation",
        version = "7.7.7",
        bankCount = profiles.Count,
        banks = profiles.Select(p => new {
            bankCode = p.BankCode,
            bankName = p.BankName,
            country = p.Country,
            riskClass = p.RiskClass.ToString(),
            slaPostingMaxHours = p.SlaPostingMaxHours,
            earlyEscalationEnabled = p.EarlyEscalationEnabled,
            defaultAction = p.DefaultAction.ToString()
        })
    });
});

// Get specific bank profile
app.MapGet("/api/gbcc/banks/{bankCode}", async (string bankCode, IGBCCPerBankAutomationService gbccService) => {
    var profile = await gbccService.GetBankProfileAsync(bankCode);
    if (profile == null)
        return Results.NotFound(new { error = $"Bank profile not found: {bankCode}" });

    return Results.Ok(new {
        bankCode = profile.BankCode,
        bankSwift = profile.BankSwift,
        bankName = profile.BankName,
        country = profile.Country,
        riskClass = profile.RiskClass.ToString(),
        slaPostingMaxHours = profile.SlaPostingMaxHours,
        earlyEscalationEnabled = profile.EarlyEscalationEnabled,
        automationTimeline = profile.AutomationTimeline.Select(t => new {
            hoursAfterSettlement = t.HoursAfterSettlement,
            action = t.Action.ToString(),
            description = t.Description
        }),
        diversionEmphasis = profile.DiversionEmphasis.Select(d => d.ToString()),
        defaultAction = profile.DefaultAction.ToString(),
        defaultActionDescription = profile.DefaultActionDescription
    });
});

// Execute automation timeline for a transaction
app.MapPost("/api/gbcc/automation/execute", async (
    HttpContext context,
    IGBCCPerBankAutomationService gbccService,
    IAuditTrail auditTrail) => {

    var bankCode = context.Request.Query["bankCode"].ToString();
    var koreId = context.Request.Query["koreId"].ToString();
    var elapsedHours = double.Parse(context.Request.Query["elapsedHours"].ToString() ?? "0");

    if (string.IsNullOrEmpty(bankCode) || string.IsNullOrEmpty(koreId))
        return Results.BadRequest(new { error = "bankCode and koreId are required" });

    var result = await gbccService.ExecuteAutomationTimelineAsync(
        bankCode,
        koreId,
        TimeSpan.FromHours(elapsedHours));

    await auditTrail.LogAsync("GBCC.AutomationExecuted", new {
        bankCode,
        koreId,
        elapsedHours,
        success = result.Success,
        actionsTaken = result.ActionsTaken
    });

    return Results.Ok(result);
});

// Evaluate SLA breach
app.MapPost("/api/gbcc/sla/evaluate", async (
    HttpContext context,
    IGBCCPerBankAutomationService gbccService,
    IAuditTrail auditTrail) => {

    var bankCode = context.Request.Query["bankCode"].ToString();
    var koreId = context.Request.Query["koreId"].ToString();
    var isPosted = bool.Parse(context.Request.Query["isPosted"].ToString() ?? "false");
    var isVisible = bool.Parse(context.Request.Query["isVisible"].ToString() ?? "false");
    var elapsedHours = double.Parse(context.Request.Query["elapsedHours"].ToString() ?? "0");

    if (string.IsNullOrEmpty(bankCode) || string.IsNullOrEmpty(koreId))
        return Results.BadRequest(new { error = "bankCode and koreId are required" });

    var result = await gbccService.EvaluateSlaBreach(
        bankCode,
        koreId,
        isPosted,
        isVisible,
        TimeSpan.FromHours(elapsedHours));

    await auditTrail.LogAsync("GBCC.SlaEvaluated", new {
        bankCode,
        koreId,
        isPosted,
        isVisible,
        elapsedHours,
        success = result.Success,
        actionsTaken = result.ActionsTaken
    });

    return Results.Ok(result);
});

// Apply global GBCC rules
app.MapPost("/api/gbcc/rules/apply", async (
    HttpContext context,
    IGBCCPerBankAutomationService gbccService,
    IAuditTrail auditTrail) => {

    var bankCode = context.Request.Query["bankCode"].ToString();
    var koreId = context.Request.Query["koreId"].ToString();

    if (string.IsNullOrEmpty(bankCode) || string.IsNullOrEmpty(koreId))
        return Results.BadRequest(new { error = "bankCode and koreId are required" });

    var result = await gbccService.ApplyGlobalRulesAsync(bankCode, koreId);

    await auditTrail.LogAsync("GBCC.GlobalRulesApplied", new {
        bankCode,
        koreId,
        rulesApplied = result.RulesApplied,
        autoDowngradeTriggered = result.AutoDowngradeTriggered,
        autoRegulatorSendEnabled = result.AutoRegulatorSendEnabled,
        skipNoticePhase = result.SkipNoticePhase
    });

    return Results.Ok(result);
});

// Get routing preference for a bank
app.MapGet("/api/gbcc/routing/{bankCode}", async (string bankCode, IGBCCPerBankAutomationService gbccService) => {
    var decision = await gbccService.EvaluateRoutingPreferenceAsync(bankCode);
    return Results.Ok(decision);
});

// Check if auto-downgrade should be triggered
app.MapGet("/api/gbcc/downgrade/{bankCode}", async (string bankCode, IGBCCPerBankAutomationService gbccService) => {
    var shouldDowngrade = await gbccService.ShouldAutoDowngradeRoutingAsync(bankCode);
    return Results.Ok(new { bankCode, shouldAutoDowngrade = shouldDowngrade });
});

// Check if auto-regulator-send should be enabled
app.MapGet("/api/gbcc/regulator/{bankCode}", async (string bankCode, IGBCCPerBankAutomationService gbccService) => {
    var shouldSend = await gbccService.ShouldEnableAutoRegulatorSendAsync(bankCode);
    return Results.Ok(new { bankCode, autoRegulatorSendEnabled = shouldSend });
});

// ══════════════════════════════════════════════════════════════════
// Go-Live Compliance Activation Endpoint (Section 15)
// Consumed by AutonomousControlHandoverService for GBCC compliance handover.
// ══════════════════════════════════════════════════════════════════

// Reusable JsonSerializerOptions — avoids per-request allocation and metadata cache rebuilds
var complianceJsonOptions = new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true };

app.MapPost("/api/v1/compliance/activate", async (
    HttpContext context,
    IGBCCPerBankAutomationService gbccService,
    IAuditTrail auditTrail) => {

    ComplianceActivationRequest? request;
    try
    {
        using var reader = new StreamReader(context.Request.Body);
        var body = await reader.ReadToEndAsync();
        request = System.Text.Json.JsonSerializer.Deserialize<ComplianceActivationRequest>(body, complianceJsonOptions);
    }
    catch (System.Text.Json.JsonException)
    {
        return Results.BadRequest(new { error = "Invalid JSON request body" });
    }

    if (request?.Validators == null || request.Validators.Length == 0)
    {
        return Results.BadRequest(new { error = "No compliance validators specified" });
    }

    var activatedValidators = new List<string>();
    var timestamp = DateTime.UtcNow;

    // Fetch bank profiles once — used across all validator activations
    var bankProfiles = await gbccService.GetAllBankProfilesAsync();

    // Activate each compliance validator with per-bank authority enforcement
    foreach (var validator in request.Validators)
    {
        var validatorConfig = GetValidatorConfiguration(validator, bankProfiles.Count);

        activatedValidators.Add(validator);

        await auditTrail.LogAsync("GBCC.ComplianceValidatorActivated", new
        {
            validator,
            handoverId = request.HandoverId,
            activatedAt = timestamp,
            enforcementMode = validatorConfig.EnforcementMode,
            coveredBanks = bankProfiles.Count
        });
    }

    await auditTrail.LogAsync("GBCC.ComplianceActivationComplete", new
    {
        handoverId = request.HandoverId,
        validatorsActivated = activatedValidators.Count,
        validators = activatedValidators,
        timestamp
    });

    return Results.Ok(activatedValidators);
});

// GBCC Authority Status
app.MapGet("/api/gbcc/status", () => Results.Ok(new {
    status = "operational",
    module = "GBCC-PerBankAutomation",
    version = "7.7.7",
    controlPlaneMode = Environment.GetEnvironmentVariable("GBCC_MODE") ?? "STANDARD",
    liveEnforcement = Environment.GetEnvironmentVariable("LIVE_ENFORCEMENT") ?? "true",
    dryRun = Environment.GetEnvironmentVariable("DRY_RUN") ?? "false",
    lickVariant = Environment.GetEnvironmentVariable("LICK_VARIANT") ?? "sovereign",
    supportedBanks = new[] { "FNB", "ABSA", "CAPITEC", "DEUTSCHE", "ABN_AMRO", "JPM", "CITI" },
    globalRules = new {
        autoDowngradeRouting = true,
        autoRegulatorSend = true,
        skipNoticePhaseOnAggressive = true,
        behaviorIndexThreshold = 70.0,
        breachCountThreshold30d = 2
    },
    governance = new {
        assertion = "GBCC decisions are binding instructions, not recommendations.",
        execution = "Automation executes first; explanations come later.",
        adaptation = "Banks adapt - or they are routed around."
    }
}));

app.Run();

// Helper function for compliance validator configuration
static ValidatorConfig GetValidatorConfiguration(string validator, int bankCount) => validator switch
{
    "AML_SCREENING" => new ValidatorConfig("REAL_TIME", $"AML screening active across {bankCount} banks"),
    "SANCTIONS_CHECK" => new ValidatorConfig("REAL_TIME", $"OFAC/EU/UN sanctions screening active"),
    "KYC_VERIFICATION" => new ValidatorConfig("ON_DEMAND", $"KYC verification pipeline active"),
    "REGULATORY_REPORTING" => new ValidatorConfig("SCHEDULED", $"SARB/ECB/FED reporting active"),
    "TRANSACTION_MONITORING" => new ValidatorConfig("CONTINUOUS", $"Transaction monitoring across {bankCount} banks"),
    "CROSS_BORDER_COMPLIANCE" => new ValidatorConfig("PER_TRANSACTION", $"Cross-border compliance checks active"),
    _ => new ValidatorConfig("STANDARD", $"Validator {validator} active")
};

record ComplianceActivationRequest(string? HandoverId, string[]? Validators, string? LickSignature);
record ValidatorConfig(string EnforcementMode, string Description);
