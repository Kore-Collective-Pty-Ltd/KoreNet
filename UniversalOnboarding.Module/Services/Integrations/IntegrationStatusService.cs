using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services.Integrations;

/// <summary>
/// Integration health + call journal surface (§57). Reports configured/unconfigured
/// per gateway (fail-closed declared — no fake "healthy"), plus recent journal rows.
/// </summary>
public class IntegrationStatusService : IScopedService
{
    private readonly OnboardingDbContext _db;
    private readonly IConfiguration _config;
    private readonly IServiceProvider _sp;

    private static readonly string[] Gateways = ["koreid", "korecrm", "academy"];

    public IntegrationStatusService(OnboardingDbContext db, IConfiguration config, IServiceProvider sp)
    {
        _db = db; _config = config; _sp = sp;
    }

    public object Status()
    {
        var gateways = Gateways.Select(name =>
        {
            var baseUrl = _config[$"Integrations:{name}:BaseUrl"];
            return new
            {
                gateway = name,
                configured = !string.IsNullOrWhiteSpace(baseUrl),
                baseUrl,
                behavior = string.IsNullOrWhiteSpace(baseUrl)
                    ? "fail-closed (unconfigured — resolution throws)"
                    : "live HTTP (all calls journaled to audit.integration_calls)"
            };
        }).ToList();
        return new { estate = "korenet", gateways };
    }

    public async Task<object> CallsAsync(int limit, string? gateway, string? outcome, CancellationToken ct)
    {
        var q = _db.Set<IntegrationCallEntity>().AsNoTracking().AsQueryable();
        if (!string.IsNullOrWhiteSpace(gateway)) q = q.Where(c => c.Gateway == gateway);
        if (!string.IsNullOrWhiteSpace(outcome)) q = q.Where(c => c.Outcome == outcome);
        var rows = await q.OrderByDescending(c => c.OccurredAt)
            .Take(Math.Clamp(limit, 1, 500)).ToListAsync(ct);
        var stats = await _db.Set<IntegrationCallEntity>().AsNoTracking()
            .GroupBy(c => c.Outcome).Select(g => new { outcome = g.Key, count = g.Count() })
            .ToListAsync(ct);
        return new { stats, rows };
    }
}
