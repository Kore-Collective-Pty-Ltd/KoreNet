using System.Text.Json;
using GSSC.Module.Data;
using GSSC.Module.Entities;
using GSSC.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace GSSC.Module.Services;

public sealed class IncidentService : IIncidentService
{
    private readonly GSSCDbContext _db;
    private readonly IEvidencePacketService _evidence;
    private readonly ISimulationContext _simCtx;
    private readonly ILogger<IncidentService> _logger;

    public IncidentService(GSSCDbContext db, IEvidencePacketService evidence, ISimulationContext simCtx, ILogger<IncidentService> logger)
    {
        _db = db;
        _evidence = evidence;
        _simCtx = simCtx;
        _logger = logger;
    }

    public async Task<IncidentRecord> CreateIncidentAsync(string title, string description, string severity, string controlLoop, List<string>? relatedDecisionIds = null)
    {
        var prefix = _simCtx.IsSimulation ? "SIM-INC" : "GSSC-INC";
        var incidentId = $"{prefix}-{Guid.NewGuid():N}"[..30];

        var incident = new SystemicIncident
        {
            IncidentId = incidentId,
            Title = title,
            Description = description,
            Severity = severity,
            ControlLoop = controlLoop,
            RelatedDecisionIds = JsonSerializer.Serialize(relatedDecisionIds ?? new()),
            Status = "OPEN",
            IsSimulation = _simCtx.IsSimulation,
            OpenedAt = DateTime.UtcNow
        };

        _db.SystemicIncidents.Add(incident);
        await _db.SaveChangesAsync();

        await _evidence.GeneratePacketAsync("INCIDENT_OPENED",
            $"Incident {incidentId}: {title}",
            new Dictionary<string, object>
            {
                ["incident_id"] = incidentId,
                ["title"] = title,
                ["severity"] = severity,
                ["control_loop"] = controlLoop
            });

        _logger.LogWarning("GSSC Incident opened: {IncidentId} severity={Severity} title={Title}",
            incidentId, severity, title);

        return new IncidentRecord(incidentId, title, severity, controlLoop, "OPEN", DateTime.UtcNow, null);
    }

    public async Task<IncidentRecord?> GetIncidentAsync(string incidentId)
    {
        var incident = await _db.SystemicIncidents.FirstOrDefaultAsync(i => i.IncidentId == incidentId);
        if (incident is null) return null;
        return MapToRecord(incident);
    }

    public async Task<List<IncidentRecord>> GetOpenIncidentsAsync()
    {
        var incidents = await _db.SystemicIncidents
            .Where(i => i.Status == "OPEN" && !i.IsSimulation)
            .OrderByDescending(i => i.OpenedAt)
            .ToListAsync();
        return incidents.Select(MapToRecord).ToList();
    }

    public async Task<IncidentRecord> ResolveIncidentAsync(string incidentId, string resolutionNotes)
    {
        var incident = await _db.SystemicIncidents.FirstAsync(i => i.IncidentId == incidentId);
        incident.Status = "RESOLVED";
        incident.ResolutionNotes = resolutionNotes;
        incident.ResolvedAt = DateTime.UtcNow;
        await _db.SaveChangesAsync();

        await _evidence.GeneratePacketAsync("INCIDENT_RESOLVED",
            $"Incident {incidentId} resolved",
            new Dictionary<string, object>
            {
                ["incident_id"] = incidentId,
                ["resolution"] = resolutionNotes,
                ["resolved_at"] = DateTime.UtcNow.ToString("O")
            });

        _logger.LogInformation("GSSC Incident resolved: {IncidentId}", incidentId);
        return MapToRecord(incident);
    }

    private static IncidentRecord MapToRecord(SystemicIncident i) => new(
        i.IncidentId, i.Title, i.Severity, i.ControlLoop, i.Status, i.OpenedAt, i.ResolvedAt);
}
