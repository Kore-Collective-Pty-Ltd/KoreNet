/**
 * Structured JSON logger — every line carries correlationId, severity, timestamp, source.
 * No console.log of bare strings in production paths (KoreNet copilot-instructions §8).
 */

export type Severity = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

const SOURCE = "jwt-issuance-service";

interface LogFields {
  correlationId: string;
  severity?: Severity;
  [key: string]: unknown;
}

function emit(level: "info" | "warn" | "error", message: string, fields: LogFields): void {
  const line = JSON.stringify({
    timestamp: new Date().toISOString(),
    source: SOURCE,
    level,
    message,
    severity: fields.severity ?? (level === "error" ? "HIGH" : "LOW"),
    ...fields,
  });
  // Route through the correct stream; never swallow.
  if (level === "error") {
    process.stderr.write(line + "\n");
  } else {
    process.stdout.write(line + "\n");
  }
}

export const logger = {
  info: (message: string, fields: LogFields): void => emit("info", message, fields),
  warn: (message: string, fields: LogFields): void => emit("warn", message, fields),
  error: (message: string, fields: LogFields): void => emit("error", message, fields),
};
