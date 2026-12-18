/**
 * Role-based permission mapping.
 *
 * Authority model (per Bryan orchestration directive):
 *   - orchestration_lead : Bryan — full authority over all task orchestration.
 *   - execution_agent    : Devin — restricted; executes defined tasks only, cannot self-direct.
 *   - assist             : Copilot — assist-only; can read/suggest, cannot execute or command.
 *
 * Permissions are deliberately enumerated (no wildcards baked into tokens) so that
 * every minted token states exactly what the bearer may do.
 */

export type Role = "orchestration_lead" | "execution_agent" | "assist";

export const ROLE_PERMISSIONS: Readonly<Record<Role, readonly string[]>> = Object.freeze({
  orchestration_lead: Object.freeze([
    "task:define",
    "task:approve",
    "task:lock",
    "task:release",
    "task:execute",
    "runbook:propose",
    "runbook:execute",
    "audit:read",
    "audit:write",
  ]),
  execution_agent: Object.freeze([
    "task:read",
    "task:execute",
    "task:report",
    "runbook:propose",
    "audit:write",
  ]),
  assist: Object.freeze([
    "task:read",
    "task:suggest",
    "audit:read",
  ]),
});

export function isRole(value: unknown): value is Role {
  return typeof value === "string" && value in ROLE_PERMISSIONS;
}

export function permissionsForRole(role: Role): readonly string[] {
  return ROLE_PERMISSIONS[role];
}
