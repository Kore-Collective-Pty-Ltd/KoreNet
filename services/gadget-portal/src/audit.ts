import { ApiError, getJson } from "./api";

export interface Mission {
  missionId: string;
  missionName?: string;
  missionType?: string;
  executionStatus?: string;
  status?: string;
  assignedAgent?: string | null;
  riskClassification?: string;
}

export interface AuditEvent {
  auditEventId: string | number;
  eventType: string;
  correlationId: string;
  actor: string;
  missionId?: string | null;
  recordedAt?: string;
}

export function errorMessage(reason: unknown): string {
  if (reason instanceof ApiError) return `${reason.message} (${reason.status}, correlationId ${reason.correlationId})`;
  if (reason instanceof Error) return reason.message;
  return String(reason);
}

export async function listMissions(): Promise<Mission[]> {
  const body = await getJson<{ missions?: Mission[] }>("/omega/api/v1/missions");
  return Array.isArray(body.missions) ? body.missions : [];
}

export async function listAudit(filter: { missionId?: string; correlationId?: string } = {}): Promise<AuditEvent[]> {
  const params = new URLSearchParams();
  if (filter.missionId) params.set("missionId", filter.missionId);
  if (filter.correlationId) params.set("correlationId", filter.correlationId);
  const qs = params.toString();
  const body = await getJson<{ audit?: AuditEvent[] }>(`/omega/api/v1/audit${qs ? `?${qs}` : ""}`);
  return Array.isArray(body.audit) ? body.audit : [];
}
