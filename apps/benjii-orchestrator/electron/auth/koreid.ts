import fs from 'node:fs';
import path from 'node:path';
import { app } from 'electron';

/**
 * KoreID — the operator's sovereign identity, entered UP FRONT on first run.
 *
 * Each client self-registers to the shared mesh (presence + memory sync) keyed
 * by this KoreID. Non-secret (it is an identity, not a credential) and persisted
 * per-user to userData so it survives restarts. Also exported to the environment
 * as `BENJII_KOREID` so the presence/sync layer and spawned MCP servers see it.
 *
 * FAIL-CLOSED: when a KoreID is REQUIRED (default) and none is present, the
 * client does NOT register presence or start memory sync — it stays observe-only
 * until the operator enters their KoreID. Set BENJII_KOREID_REQUIRED=false to
 * relax the gate (local dev).
 */

let runtimeKoreId: string | undefined;

function koreIdPath(): string {
  try {
    return path.join(app.getPath('userData'), 'benjii-koreid.json');
  } catch {
    return path.join(process.cwd(), 'benjii-koreid.json');
  }
}

/** Load any persisted KoreID at startup and expose it via BENJII_KOREID. */
export function loadPersistedKoreId(): void {
  try {
    const p = koreIdPath();
    if (fs.existsSync(p)) {
      const j = JSON.parse(fs.readFileSync(p, 'utf8')) as { koreId?: string };
      runtimeKoreId = j.koreId || runtimeKoreId;
    }
  } catch {
    /* ignore malformed persisted config */
  }
  const val = koreId();
  if (val) process.env.BENJII_KOREID = val;
}

/** Set (and persist) the operator's KoreID entered up front. */
export function setKoreId(id?: string): void {
  runtimeKoreId = id?.trim() || undefined;
  if (runtimeKoreId) process.env.BENJII_KOREID = runtimeKoreId;
  else delete process.env.BENJII_KOREID;
  try {
    fs.writeFileSync(koreIdPath(), JSON.stringify({ koreId: runtimeKoreId }), 'utf8');
  } catch {
    /* best-effort persistence */
  }
}

/** The resolved KoreID (runtime-entered, else env). */
export function koreId(): string | undefined {
  return runtimeKoreId || process.env.BENJII_KOREID || undefined;
}

/** Status for the renderer: whether a KoreID is present and whether it is required. */
export function koreIdStatus(): { koreId?: string; present: boolean; required: boolean } {
  const required = process.env.BENJII_KOREID_REQUIRED !== 'false';
  const id = koreId();
  return { koreId: id, present: Boolean(id), required };
}

/** True when the client is allowed to register/sync (KoreID present or not required). */
export function koreIdSatisfied(): boolean {
  const s = koreIdStatus();
  return s.present || !s.required;
}
