using System.Collections.Concurrent;
using KoreOps.PNR.Module.Models;

namespace KoreOps.PNR.Module.Services;

public interface IEmergencyPayrollStateStore
{
    void Save(EmergencyPayrollRelease release);
    EmergencyPayrollRelease? Get(string ticketId);
    IReadOnlyList<EmergencyPayrollRelease> ListAll();
}

public sealed class EmergencyPayrollStateStore : IEmergencyPayrollStateStore
{
    private readonly ConcurrentDictionary<string, EmergencyPayrollRelease> _tickets = new();

    public void Save(EmergencyPayrollRelease release) =>
        _tickets[release.TicketId] = release;

    public EmergencyPayrollRelease? Get(string ticketId) =>
        _tickets.TryGetValue(ticketId, out var r) ? r : null;

    public IReadOnlyList<EmergencyPayrollRelease> ListAll() =>
        _tickets.Values.OrderByDescending(r => r.CreatedAtUtc).ToList();
}
