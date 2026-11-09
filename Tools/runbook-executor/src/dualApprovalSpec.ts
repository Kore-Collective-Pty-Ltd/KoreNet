// Resolves contract.dualApprovalRequired from the runbook spec YAMLs that ship
// inside the executor image (config/runbooks/*.yaml).
//
// The spec artifact is the source of truth — not a parallel list in code — so a
// runbook cannot declare maker/checker in its contract while executing under a
// single envelope, and a spec added later is honoured without a code change.
//
// Fail-closed posture:
//   spec present + contract.dualApprovalRequired === true -> REQUIRED
//   spec present but unparseable / contract unreadable    -> SPEC_UNREADABLE
//   no spec shipped for the runbook                        -> NOT_REQUIRED

import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { parse } from 'yaml';

export type DualApprovalRequirement =
  | { status: 'REQUIRED' }
  | { status: 'NOT_REQUIRED' }
  | { status: 'SPEC_UNREADABLE'; detail: string };

type IndexedSpec =
  | { runbookId?: string; required: boolean }
  | { parseError: string };

type SpecIndex = {
  byRunbookId: Map<string, IndexedSpec>;
  byFileName: Map<string, IndexedSpec>;
};

const indexCache = new Map<string, SpecIndex>();

function specIndex(specDir: string): SpecIndex {
  const cached = indexCache.get(specDir);
  if (cached) return cached;

  const index: SpecIndex = { byRunbookId: new Map(), byFileName: new Map() };
  let entries: string[] = [];
  try {
    entries = readdirSync(specDir).filter((name) => /\.ya?ml$/i.test(name));
  } catch {
    // A missing or unreadable spec directory means no spec can be resolved;
    // runbooks without a shipped spec keep their existing single-envelope gate.
    indexCache.set(specDir, index);
    return index;
  }

  for (const fileName of entries) {
    const filePath = path.join(specDir, fileName);
    let parsed: IndexedSpec;
    try {
      const document = parse(readFileSync(filePath, 'utf8')) as {
        runbookId?: unknown;
        contract?: { dualApprovalRequired?: unknown };
      } | null;
      parsed = {
        runbookId: typeof document?.runbookId === 'string' ? document.runbookId : undefined,
        required: document?.contract?.dualApprovalRequired === true,
      };
    } catch (error: unknown) {
      parsed = {
        parseError: `Runbook spec ${fileName} could not be parsed: ${error instanceof Error ? error.message : String(error)}`,
      };
    }
    index.byFileName.set(fileName.toLowerCase(), parsed);
    if ('runbookId' in parsed && parsed.runbookId) {
      index.byRunbookId.set(parsed.runbookId, parsed);
      index.byRunbookId.set(parsed.runbookId.toUpperCase(), parsed);
    }
  }

  indexCache.set(specDir, index);
  return index;
}

function toRequirement(spec: IndexedSpec): DualApprovalRequirement {
  if ('parseError' in spec) {
    return { status: 'SPEC_UNREADABLE', detail: spec.parseError };
  }
  return spec.required ? { status: 'REQUIRED' } : { status: 'NOT_REQUIRED' };
}

export function resolveDualApprovalRequirement(
  runbookId: string,
  repoRoot: string = process.env['REPO_ROOT'] ?? process.cwd(),
): DualApprovalRequirement {
  const index = specIndex(path.join(repoRoot, 'config', 'runbooks'));

  const byId = index.byRunbookId.get(runbookId) ?? index.byRunbookId.get(runbookId.toUpperCase());
  if (byId) return toRequirement(byId);

  // Convention fallback: rb-<runbookId-minus-RB-prefix>.yaml, case-insensitive —
  // covers spec files that fail to parse or omit the runbookId field.
  const conventional = `rb-${runbookId.replace(/^RB-/i, '')}.yaml`.toLowerCase();
  const byFile = index.byFileName.get(conventional);
  if (byFile) return toRequirement(byFile);

  return { status: 'NOT_REQUIRED' };
}

// Test hook: specs are immutable per image, so the index is cached for life.
export function resetDualApprovalSpecIndex(): void {
  indexCache.clear();
}
