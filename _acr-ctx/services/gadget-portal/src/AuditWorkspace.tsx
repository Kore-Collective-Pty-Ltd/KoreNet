import { useCallback, useEffect, useState } from "react";
import { errorMessage, listAudit, listMissions, type AuditEvent, type Mission } from "./audit";
import { reportClientError } from "./diagnostics";

// Read-only OmegaPrime mission + audit trail view. No mission transitions,
// assignments or dispatches are exposed here.
export function AuditWorkspace() {
  const [missions, setMissions] = useState<Mission[] | null>(null);
  const [events, setEvents] = useState<AuditEvent[] | null>(null);
  const [missionId, setMissionId] = useState("");
  const [correlationId, setCorrelationId] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [m, a] = await Promise.all([
        listMissions(),
        listAudit({ missionId: missionId.trim() || undefined, correlationId: correlationId.trim() || undefined }),
      ]);
      setMissions(m);
      setEvents(a);
      setError(null);
    } catch (reason) {
      setError(errorMessage(reason));
      void reportClientError("omega-audit");
    }
  }, [missionId, correlationId]);

  useEffect(() => {
    void load();
    // Initial load only; filters apply on "Apply".
  }, []);

  return (
    <section className="panel">
      <h2>OmegaPrime missions and audit trail (read-only)</h2>
      <div>
        <input placeholder="missionId" value={missionId} onChange={(e) => setMissionId(e.target.value)} />
        <input placeholder="correlationId" value={correlationId} onChange={(e) => setCorrelationId(e.target.value)} />
        <button className="btn" onClick={() => void load()}>Apply</button>
      </div>
      {error && (
        <p className="error-banner" role="alert">
          OmegaPrime unavailable: {error}
          {(missions || events) && " — rows below are from the last successful load and may be stale."}
        </p>
      )}
      {missions && (
        <p className="muted">
          {missions.length} mission(s)
          {missions.length > 0 && `: ${missions.slice(0, 5).map((m) => `${m.missionId} (${m.executionStatus ?? m.status ?? "unknown"})`).join(", ")}`}
        </p>
      )}
      {events && events.length === 0 && <p className="muted">No audit events match.</p>}
      {events && events.length > 0 && (
        <table>
          <thead>
            <tr><th>Event</th><th>Mission</th><th>Actor</th><th>Correlation ID</th><th>At</th></tr>
          </thead>
          <tbody>
            {events.slice(0, 50).map((e) => (
              <tr key={String(e.auditEventId)}>
                <td>{e.eventType}</td>
                <td>{e.missionId ?? "—"}</td>
                <td>{e.actor}</td>
                <td>{e.correlationId}</td>
                <td>{e.recordedAt ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
