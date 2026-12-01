import { useEffect, useState } from "react";
import { diagnosticState, subscribeDiagnostics, type ReportState } from "./diagnostics";

export function DiagnosticStatus() {
  const [report, setReport] = useState<ReportState>(diagnosticState());
  useEffect(() => subscribeDiagnostics(setReport), []);
  if (report.kind === "idle") return null;
  if (report.kind === "reported") {
    return (
      <p className="muted" role="status">
        Source failure "{report.source}" accepted by the telemetry endpoint (correlationId {report.correlationId}).
      </p>
    );
  }
  return (
    <p className="error-banner" role="alert">
      Could not report source failure "{report.source}" to operations
      {report.status ? ` (HTTP ${report.status})` : ""}; correlationId {report.correlationId}.
    </p>
  );
}
