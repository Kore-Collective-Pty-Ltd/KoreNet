import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';

export interface ResolvedWorkspace {
  id: string;
  label: string;
  path: string;
  writable: boolean;
  exists: boolean;
  collaborators?: string[];
}

/** Expand ${ENV} and ${ENV:default} placeholders + a few well-known tokens. */
function expand(input: string): string {
  return input.replace(/\$\{([^}:]+)(?::([^}]*))?\}/g, (_, name: string, def?: string) => {
    if (name === 'OneDrive') return process.env.OneDrive || process.env.OneDriveConsumer || '';
    if (name === 'USERPROFILE') return process.env.USERPROFILE || os.homedir();
    return process.env[name] ?? def ?? '';
  });
}

/** Find the KoreNet repo root by walking up until we see the Benjii persona file. */
export function detectRepoRoot(startDir: string): string {
  let dir = startDir;
  for (let i = 0; i < 12; i++) {
    if (
      fs.existsSync(path.join(dir, '.github', 'agents', 'benjii-prime.agent.md')) ||
      fs.existsSync(path.join(dir, '.github', 'agents', 'benjii.agent.md'))
    )
      return dir;
    const parent = path.dirname(dir);
    if (parent === dir) break;
    dir = parent;
  }
  return startDir;
}

/**
 * Resolve the shared `korenet_root` folder (the one 'guy' works in).
 * Order: BENJII_KORENET_ROOT env -> config path -> fallbackPaths -> first existing.
 */
export function resolveSharedRoot(
  cfgPath: string,
  fallbackPaths: string[],
): { path: string; exists: boolean } {
  const candidates: string[] = [];
  const envPath = process.env.BENJII_KORENET_ROOT;
  if (envPath) candidates.push(envPath);
  const expandedCfg = expand(cfgPath);
  if (expandedCfg && !expandedCfg.startsWith('${')) candidates.push(expandedCfg);
  for (const fb of fallbackPaths) {
    const e = expand(fb);
    if (e) candidates.push(e);
  }
  for (const c of candidates) {
    try {
      if (fs.existsSync(c) && fs.statSync(c).isDirectory()) return { path: path.resolve(c), exists: true };
    } catch {
      /* ignore */
    }
  }
  // Not found yet — return the best candidate so the UI can show a "connect" prompt.
  const best = candidates[0] ? path.resolve(candidates[0]) : '';
  return { path: best, exists: false };
}

export interface WorkspaceConfig {
  workspaces: {
    primary: { id: string; label: string; path: string; writable: boolean };
    shared: Array<{
      id: string;
      label: string;
      path: string;
      fallbackPaths?: string[];
      writable: boolean;
      collaborators?: string[];
    }>;
  };
}

export function resolveWorkspaces(repoRoot: string, cfg: WorkspaceConfig): ResolvedWorkspace[] {
  const list: ResolvedWorkspace[] = [];
  const p = cfg.workspaces.primary;
  list.push({
    id: p.id,
    label: p.label,
    path: p.path === 'AUTO' ? repoRoot : path.resolve(expand(p.path)),
    writable: p.writable,
    exists: true,
  });
  for (const s of cfg.workspaces.shared ?? []) {
    const resolved = resolveSharedRoot(s.path, s.fallbackPaths ?? []);
    list.push({
      id: s.id,
      label: s.label,
      path: resolved.path,
      writable: s.writable,
      exists: resolved.exists,
      collaborators: s.collaborators,
    });
  }
  return list;
}

/** Guard: is `target` inside one of the allowed (existing) workspace roots? */
export function isWithinWorkspaces(target: string, workspaces: ResolvedWorkspace[]): ResolvedWorkspace | undefined {
  const resolved = path.resolve(target);
  return workspaces.find((w) => {
    if (!w.path) return false;
    const root = path.resolve(w.path);
    return resolved === root || resolved.startsWith(root + path.sep);
  });
}
