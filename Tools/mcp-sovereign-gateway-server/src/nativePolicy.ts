import { createHash } from 'node:crypto';

type Definition = {
  id: string; kind: string; aliases: string[]; binding: string; scope: string; enabled: boolean;
};

// Installed adapters only. Never load code, bank rails or permissions from the policy.
const adapters = new Map<string, [string, string, string[]]>([
  ['USETTL', ['network', 'USETTL', ['USETTLE']]],
  ['UNIVERSAL_SETTLEMENT', ['pipeline', 'universal-settlement', []]],
  ['UNIFIED_SETTLEMENT', ['engine', 'unified', ['UNIFIED']]],
]);

export function nativePolicy() {
  const raw = process.env.KORENET_NATIVE_POLICY ?? '';
  try {
    const doc = JSON.parse(raw);
    const definitions: Definition[] = doc.definitions;
    if (doc.version !== 1 || Object.keys(doc).length !== 3 || !Array.isArray(definitions)) throw Error();
    const seen = new Set<string>();
    for (const d of definitions) {
      const adapter = adapters.get(d.id);
      if (!adapter || seen.has(d.id) || Object.keys(d).length !== 6 ||
          d.kind !== adapter[0] || d.binding !== adapter[1] || d.scope !== 'MEMBER_LEDGER_ONLY' ||
          typeof d.enabled !== 'boolean' || !Array.isArray(d.aliases) ||
          new Set(d.aliases).size !== d.aliases.length || d.aliases.some(a => !adapter[2].includes(a))) throw Error();
      seen.add(d.id);
    }
    if (seen.size !== adapters.size) throw Error();
    const allowedCombinations: Array<Record<string, string>> = doc.allowedCombinations;
    if (!Array.isArray(allowedCombinations)) throw Error();
    const modes = new Set<string>();
    for (const row of allowedCombinations) {
      if (Object.keys(row).length !== 4 || row.network !== 'USETTL' ||
          row.pipeline !== 'UNIVERSAL_SETTLEMENT' || row.engine !== 'UNIFIED_SETTLEMENT' ||
          !['unified', 'slt', 'dlt-broadcast'].includes(row.mode) || modes.has(row.mode)) throw Error();
      modes.add(row.mode);
    }
    const revision = createHash('sha256').update(raw).digest('hex').slice(0, 12);
    return { version: 1, revision, definitions, allowedCombinations };
  } catch {
    throw new Error('NATIVE_POLICY_INVALID');
  }
}

export function nativePolicyStatus() {
  try {
    const policy = nativePolicy();
    return { ...policy, enabled: policy.allowedCombinations.length > 0 && policy.definitions.every(d => d.enabled) };
  } catch {
    return { enabled: false, error: 'NATIVE_POLICY_INVALID' };
  }
}

export function nativeCrossingArgs(args: Record<string, unknown>): Record<string, unknown> {
  const { definitions, revision, allowedCombinations } = nativePolicy();
  if (!definitions.every(d => d.enabled)) throw new Error('NATIVE_PATH_DISABLED');
  if (args.policyRevision !== undefined && args.policyRevision !== revision) {
    throw new Error('NATIVE_POLICY_REVISION_MISMATCH');
  }
  const resolve = (name: unknown) => {
    if (typeof name !== 'string') throw new Error('UNKNOWN_NATIVE_ROUTE');
    const key = name.trim().toUpperCase().replace(/[ _-]+/g, '_');
    const d = definitions.find(item => item.id === key || item.aliases.includes(key));
    if (!d) throw new Error('UNKNOWN_NATIVE_ROUTE');
    return d;
  };
  if (args.rail !== undefined) resolve(args.rail);
  const combination: Record<string, string> = {};
  for (const d of definitions) {
    const selected = args[d.kind] === undefined ? d : resolve(args[d.kind]);
    if (selected.kind !== d.kind) throw new Error('UNKNOWN_NATIVE_ROUTE');
    combination[d.kind] = selected.id;
  }
  const engine = definitions.find(d => d.kind === 'engine')!;
  if (args.mode !== undefined && args.settlementMode !== undefined) throw new Error('NATIVE_MODE_CONFLICT');
  const mode = args.settlementMode !== undefined ? args.settlementMode :
    args.mode !== undefined ? args.mode : engine.binding;
  if (typeof mode !== 'string') throw new Error('UNKNOWN_NATIVE_ROUTE');
  const normalized = mode.trim().toLowerCase();
  if (['slt', 'dlt-broadcast', 'unified'].includes(normalized)) {
    combination.mode = normalized;
  } else {
    if (resolve(mode).kind !== 'engine') throw new Error('UNKNOWN_NATIVE_ROUTE');
    combination.mode = engine.binding;
  }
  if (!allowedCombinations.some(row => Object.keys(combination).every(k => row[k] === combination[k]))) {
    throw new Error('NATIVE_COMBINATION_DENIED');
  }
  return { ...args, ...combination, settlementMode: combination.mode, policyRevision: revision };
}

// Use the existing mandate-bound reference. Never mint a second settlement
// identifier or reinterpret an STL reference as proof of posting.
export function stlTracking(reference: string) {
  if (!/^STL-/i.test(reference)) return {};
  if (!/^STL-[A-Za-z0-9][A-Za-z0-9._-]{0,155}$/.test(reference)) {
    throw new Error('INVALID_STL_REFERENCE');
  }
  return { settlementReference: reference };
}

// A transition often carries just a crossing reference. Authorize it against
// the stored mode, not the default. Never discard an explicit conflicting mode.
export function pinnedTransition(args: Record<string, unknown>, crossing: Record<string, unknown>) {
  if (!crossing.policyRevision || !crossing.settlementMode) throw new Error('NODEDESK_UNPINNED_CROSSING');
  const stored = nativeCrossingArgs(crossing);
  const requested = nativeCrossingArgs(args.mode === undefined && args.settlementMode === undefined
    ? { ...args, settlementMode: stored.settlementMode } : args);
  if (requested.settlementMode !== stored.settlementMode) throw new Error('NATIVE_MODE_CONFLICT');
  return stored;
}
