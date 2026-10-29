using KoreNet.OmegaEngine.Capabilities;
using KoreNet.OmegaEngine.Cascades;
using KoreNet.OmegaEngine.Extensions;
using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.Mqsga;
using Microsoft.AspNetCore.Mvc;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddHealthChecks();

builder.Services.AddOmegaCapabilities();
builder.Services.AddOmegaSubsystems();

// Cascade durability: the host owns the store choice. InMemory is the
// development default — a SqlCascadeStore is wired here once the host has a
// DbConnection (Key Vault / Workload Identity; never inline credentials).
builder.Services.AddSingleton<ICascadeStore, InMemoryCascadeStore>();
builder.Services.AddSingleton<ICascadeStageHandler, AuditOnlyStageHandler>();
builder.Services.AddSingleton(new CascadeDefinitionRegistry(CascadeDefinitions.All()));
builder.Services.AddSingleton<CascadeEngine>();
builder.Services.AddSingleton<MqsgaAuditEngine>();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();
app.MapHealthChecks("/health");

// ---- Capability probes ----------------------------------------------------
app.MapGet("/omega/capabilities", (IEnumerable<IOmegaCapabilityService> caps) =>
    caps.Select(c => c.Descriptor).OrderBy(d => d.CapabilityId));

app.MapPost("/omega/capabilities/{capabilityId}/probe",
    async (string capabilityId, IEnumerable<IOmegaCapabilityService> caps, CancellationToken ct) =>
    {
        var cap = caps.FirstOrDefault(c =>
            string.Equals(c.Descriptor.CapabilityId, capabilityId, StringComparison.OrdinalIgnoreCase));
        return cap is null
            ? Results.NotFound(new { error = $"unknown capability {capabilityId}" })
            : Results.Ok(await cap.ProbeAsync(ct));
    });

// ---- Harmonic seals --------------------------------------------------------
app.MapPost("/omega/seals", (SealRequest req, HarmonicSealService seals) =>
{
    if (!Enum.TryParse<SealTier>(req.Tier, ignoreCase: true, out var tier))
        return Results.BadRequest(new { error = $"unknown tier {req.Tier}" });
    try
    {
        return Results.Ok(seals.Create(tier, req.Evidence, req.LedgerEntries, req.Dependencies,
            req.PolicyCommitment, req.AuthorityCommitment, req.Signatures, req.Scope,
            req.Limitations, req.PreviousSealId, DateTimeOffset.UtcNow));
    }
    catch (InvalidOperationException ex)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.MapPost("/omega/seals/verify", (HarmonicSeal seal, HarmonicSealService seals) =>
    Results.Ok(new { valid = seals.Verify(seal) }));

// ---- Cascades ---------------------------------------------------------------
app.MapPost("/omega/cascades/{family}/events",
    async (string family, CascadeEvent evt, CascadeDefinitionRegistry registry,
           CascadeEngine engine, CancellationToken ct) =>
    {
        if (!Enum.TryParse<CascadeFamily>(family, ignoreCase: true, out var fam))
            return Results.BadRequest(new { error = $"unknown family {family}" });
        try
        {
            var run = await engine.ExecuteAsync(registry.For(fam), evt with { Family = fam }, ct: ct);
            return Results.Accepted($"/omega/cascades/runs/{evt.EventId}", run);
        }
        catch (InvalidOperationException ex)
        {
            return Results.BadRequest(new { error = ex.Message });
        }
    });

app.MapGet("/omega/cascades/runs/{eventId}", async (string eventId, ICascadeStore store) =>
    await store.GetRunAsync(eventId) is { } run ? Results.Ok(run) : Results.NotFound());

app.MapGet("/omega/cascades/audit/{eventId}", async (string eventId, ICascadeStore store) =>
    Results.Ok(await store.AuditTrailAsync(eventId)));

// ---- MQSGA audits -----------------------------------------------------------
app.MapPost("/omega/mqsga/audits", (AuditRequest req, MqsgaAuditEngine engine) =>
{
    try
    {
        return Results.Ok(engine.RunAudit(req.Kind, req.Subject, req.Auditor, req.Gates,
            req.Exceptions, req.Limitations, DateTimeOffset.UtcNow, DateTimeOffset.UtcNow));
    }
    catch (InvalidOperationException ex)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.Run();

public sealed record SealRequest(
    string Tier,
    IReadOnlyList<string> Evidence,
    IReadOnlyList<string> LedgerEntries,
    IReadOnlyList<string> Dependencies,
    string PolicyCommitment,
    string AuthorityCommitment,
    IReadOnlyList<string> Signatures,
    string Scope,
    IReadOnlyList<string> Limitations,
    string? PreviousSealId);

public sealed record AuditRequest(
    MqsgaAuditKind Kind,
    MqsgaSubject Subject,
    MqsgaAuditor Auditor,
    IReadOnlyList<MqsgaGateResult> Gates,
    IReadOnlyList<string> Exceptions,
    IReadOnlyList<string> Limitations);
