using GSSC.Module.Models;

namespace GSSC.Module.Services;

public interface IIncidentService
{
    Task<IncidentRecord> CreateIncidentAsync(string title, string description, string severity, string controlLoop, List<string>? relatedDecisionIds = null);
    Task<IncidentRecord?> GetIncidentAsync(string incidentId);
    Task<List<IncidentRecord>> GetOpenIncidentsAsync();
    Task<IncidentRecord> ResolveIncidentAsync(string incidentId, string resolutionNotes);
}
