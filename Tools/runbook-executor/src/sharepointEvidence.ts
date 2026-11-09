/**
 * SharePointEvidenceSync — durable evidence sink for the runbook executor.
 *
 * Owner directive: runbook/payroll evidence is authoritative in SharePoint
 * (https://4one7.sharepoint.com/sites/Docs, docs.korenet.cloud), not on the
 * Azure Files PVC and never only on the container image filesystem.
 *
 * Local directories remain scratch space for detached-run locks, marker files
 * and dispatch logs; this module periodically mirrors every evidence file to
 * the sovereign Docs drive under `07 - Operations/Runbooks/Evidence`. The
 * SharePoint copy is the durable record.
 *
 * Auth: DefaultAzureCredential (Workload Identity in-cluster) → Graph scope.
 * Fail-soft by design: a sync failure logs MEDIUM and retries next cycle —
 * evidence shipping must never break a runbook execution path.
 *
 * Event-loop safety: every filesystem call is async AND individually
 * time-bounded, each cycle has a wall-clock budget, and the first cycle is
 * deferred past startup. The evidence root is a CIFS/Azure Files mount that
 * has been observed to stall readdir indefinitely; a synchronous walk there
 * blocked the readiness probe and took the executor out of service.
 */
import { access, readdir, readFile, stat } from 'node:fs/promises';
import { join, relative, sep } from 'node:path';
import { DefaultAzureCredential } from '@azure/identity';

const GRAPH = 'https://graph.microsoft.com/v1.0';
const GRAPH_SCOPE = 'https://graph.microsoft.com/.default';
const DEFAULT_DRIVE_ID = 'b!B1K151hwgEqC3t9-nygmFrwAbwhQWIpGggNgta5O8S7_jxULDnAuTK8x1sA9QtDX';
const DEFAULT_SP_FOLDER = '07 - Operations/Runbooks/Evidence';
const DEFAULT_INTERVAL_MS = 60_000;
const FIRST_CYCLE_DELAY_MS = 15_000;
// Simple PUT /content upload limit; evidence artifacts are JSON/log sized.
const MAX_UPLOAD_BYTES = 4 * 1024 * 1024;
const MAX_UPLOADS_PER_CYCLE = 200;
// Bound each cycle so a stalled directory can never wedge the loop for long.
const DEFAULT_CYCLE_BUDGET_MS = 45_000;
const FS_OP_TIMEOUT_MS = 10_000;
const SKIP_SUFFIXES = new Set(['.lock', '.tmp', '.part']);
// Never mirror credential/runtime material that happens to live under the
// evidence mount (the deployment points KUBECONFIG / PYTHONPATH there).
const SKIP_NAMES = new Set(['kubeconfig', 'pylibs', 'node_modules', '__pycache__', '.git']);
const SECRET_SUFFIXES = new Set(['.pem', '.key', '.pfx', '.p12', '.crt', '.env']);

export type EvidenceSyncLogger = (severity: 'LOW' | 'MEDIUM' | 'HIGH', message: string, data?: unknown) => void;

type SyncRoot = { local: string; remotePrefix: string };
export type SyncResult = { uploaded: number; skipped: number; errors: number; stalled: number };

function isEnabled(): boolean {
  return (process.env['KORENET_EVIDENCE_SP_SYNC'] ?? 'true').toLowerCase() !== 'false';
}

function driveId(): string {
  return process.env['KORENET_EVIDENCE_SP_DRIVE_ID'] ?? DEFAULT_DRIVE_ID;
}

function spFolder(): string {
  return process.env['KORENET_EVIDENCE_SP_FOLDER'] ?? DEFAULT_SP_FOLDER;
}

function suffixOf(name: string): string {
  const i = name.lastIndexOf('.');
  return i < 0 ? '' : name.slice(i).toLowerCase();
}

function withTimeout<T>(p: Promise<T>, ms: number, label: string): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const t = setTimeout(() => reject(new Error(`${label} timed out after ${ms}ms`)), ms);
    p.then(v => { clearTimeout(t); resolve(v); }, e => { clearTimeout(t); reject(e); });
  });
}

export async function sharepointEvidenceRoots(repoRoot: string): Promise<SyncRoot[]> {
  const candidates: SyncRoot[] = [];
  const envDir = process.env['KORENET_SOVEREIGN_EVIDENCE_DIR'];
  if (envDir) candidates.push({ local: envDir, remotePrefix: 'evidence' });
  // Legacy writers (payroll dispatch / signoff scripts) resolve evidence under
  // REPO_ROOT/deployments — on the pod that is the image filesystem, so these
  // files only reach durable storage through this sync.
  candidates.push({ local: join(repoRoot, 'deployments'), remotePrefix: 'deployments' });
  const roots: SyncRoot[] = [];
  for (const c of candidates) {
    try {
      await withTimeout(access(c.local), 5_000, `access ${c.local}`);
      roots.push(c);
    } catch {
      // Missing or stalled root — skipped this cycle.
    }
  }
  return roots;
}

export class SharePointEvidenceSync {
  private credential: DefaultAzureCredential | undefined;
  private token: { value: string; expiresOn: number } | undefined;
  private readonly seen = new Map<string, string>();
  private readonly foldersEnsured = new Set<string>();
  private running = false;

  constructor(private readonly logger: EvidenceSyncLogger) {}

  private async accessToken(forceRefresh = false): Promise<string> {
    const now = Date.now();
    if (!forceRefresh && this.token && this.token.expiresOn - 60_000 > now) {
      return this.token.value;
    }
    this.credential ??= new DefaultAzureCredential();
    const token = await this.credential.getToken(GRAPH_SCOPE);
    this.token = { value: token.token, expiresOn: token.expiresOnTimestamp };
    return this.token.value;
  }

  private async ensureFolder(remotePath: string, token: string): Promise<void> {
    const segments = remotePath.split('/').filter(Boolean);
    let current = '';
    for (const segment of segments) {
      current = current ? `${current}/${segment}` : segment;
      if (this.foldersEnsured.has(current)) continue;
      const encoded = current.split('/').map(encodeURIComponent).join('/');
      const check = await fetch(`${GRAPH}/drives/${driveId()}/root:/${encoded}`, {
        headers: { Authorization: `Bearer ${token}` },
        signal: AbortSignal.timeout(15_000),
      });
      if (check.ok) {
        this.foldersEnsured.add(current);
        continue;
      }
      if (check.status !== 404) {
        throw new Error(`SharePoint folder check failed (${check.status}) for ${current}`);
      }
      const parent = current.includes('/') ? current.slice(0, current.lastIndexOf('/')) : '';
      const parentUrl = parent
        ? `${GRAPH}/drives/${driveId()}/root:/${parent.split('/').map(encodeURIComponent).join('/')}:/children`
        : `${GRAPH}/drives/${driveId()}/root/children`;
      const create = await fetch(parentUrl, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: segment,
          folder: {},
          '@microsoft.graph.conflictBehavior': 'fail',
        }),
        signal: AbortSignal.timeout(15_000),
      });
      // 409 = already exists (concurrent creator) — treat as ensured.
      if (!create.ok && create.status !== 409) {
        throw new Error(`SharePoint folder create failed (${create.status}) for ${current}`);
      }
      this.foldersEnsured.add(current);
    }
  }

  async uploadFile(localPath: string, remoteRelPath: string): Promise<void> {
    const fileStat = await withTimeout(stat(localPath), FS_OP_TIMEOUT_MS, `stat ${localPath}`);
    if (fileStat.size > MAX_UPLOAD_BYTES) {
      this.logger('MEDIUM', `Evidence file exceeds simple-upload limit; skipped`, { localPath, size: fileStat.size });
      return;
    }
    const body = await withTimeout(readFile(localPath), 2 * FS_OP_TIMEOUT_MS, `read ${localPath}`);
    const remotePath = `${spFolder()}/${remoteRelPath.split(sep).join('/')}`;
    let token = await this.accessToken();
    const attempt = async (): Promise<Response> => {
      const encoded = remotePath.split('/').map(encodeURIComponent).join('/');
      return fetch(`${GRAPH}/drives/${driveId()}/root:/${encoded}:/content`, {
        method: 'PUT',
        headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/octet-stream' },
        body,
        signal: AbortSignal.timeout(30_000),
      });
    };
    let response = await attempt();
    if (response.status === 401) {
      token = await this.accessToken(true);
      response = await attempt();
    }
    if (response.status === 404) {
      const parent = remotePath.slice(0, remotePath.lastIndexOf('/'));
      await this.ensureFolder(parent, token);
      response = await attempt();
    }
    if (!response.ok) {
      throw new Error(`SharePoint evidence upload failed (${response.status}) for ${remotePath}`);
    }
    this.logger('LOW', `Evidence mirrored to SharePoint`, { localPath, remotePath });
  }

  async syncOnce(roots: SyncRoot[], budgetMs = DEFAULT_CYCLE_BUDGET_MS): Promise<SyncResult> {
    const result: SyncResult = { uploaded: 0, skipped: 0, errors: 0, stalled: 0 };
    const deadline = Date.now() + budgetMs;
    const overBudget = (): boolean => Date.now() > deadline;
    for (const root of roots) {
      const pending: Array<{ local: string; remote: string; signature: string }> = [];
      const walk = async (dir: string): Promise<void> => {
        if (overBudget()) return;
        let entries;
        try {
          entries = await withTimeout(readdir(dir, { withFileTypes: true }), FS_OP_TIMEOUT_MS, `readdir ${dir}`);
        } catch {
          result.stalled += 1;
          return;
        }
        for (const entry of entries) {
          if (overBudget()) return;
          if (SKIP_NAMES.has(entry.name)) continue;
          const full = join(dir, entry.name);
          try {
            if (entry.isDirectory()) {
              await walk(full);
            } else if (entry.isFile()) {
              const suffix = suffixOf(entry.name);
              if (SKIP_SUFFIXES.has(suffix) || SECRET_SUFFIXES.has(suffix)) continue;
              const fileStat = await withTimeout(stat(full), FS_OP_TIMEOUT_MS, `stat ${full}`);
              const rel = `${root.remotePrefix}/${relative(root.local, full).split(sep).join('/')}`;
              pending.push({ local: full, remote: rel, signature: `${fileStat.size}:${fileStat.mtimeMs}` });
            }
          } catch {
            // File vanished, unreadable, or stalled mid-walk — next cycle retries.
          }
        }
      };
      await walk(root.local);
      for (const item of pending) {
        if (overBudget() || result.uploaded >= MAX_UPLOADS_PER_CYCLE) break;
        if (this.seen.get(item.remote) === item.signature) {
          result.skipped += 1;
          continue;
        }
        try {
          await this.uploadFile(item.local, item.remote);
          this.seen.set(item.remote, item.signature);
          result.uploaded += 1;
        } catch (err) {
          result.errors += 1;
          this.logger('MEDIUM', `Evidence SharePoint sync failed for ${item.remote}: ${err instanceof Error ? err.message : String(err)}`);
        }
      }
    }
    return result;
  }

  async runCycle(roots: SyncRoot[]): Promise<void> {
    if (this.running) return; // reentrancy guard
    this.running = true;
    try {
      if (roots.length === 0) return;
      const result = await this.syncOnce(roots);
      if (result.uploaded > 0 || result.errors > 0 || result.stalled > 0) {
        this.logger(result.errors > 0 ? 'MEDIUM' : 'LOW', `SharePoint evidence sync cycle`, result);
      }
    } catch (err) {
      this.logger('MEDIUM', `SharePoint evidence sync cycle failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      this.running = false;
    }
  }
}

/**
 * Starts a periodic evidence sync loop. Returns a stop function.
 * Never throws — all errors are logged and retried on the next cycle.
 */
export function startEvidenceSharePointSync(
  repoRoot: string,
  logger: EvidenceSyncLogger,
): () => void {
  if (!isEnabled()) {
    logger('LOW', 'SharePoint evidence sync disabled via KORENET_EVIDENCE_SP_SYNC');
    return () => undefined;
  }
  const intervalMs = Number.parseInt(process.env['KORENET_EVIDENCE_SP_INTERVAL_MS'] ?? '', 10);
  const sync = new SharePointEvidenceSync(logger);

  const cycle = async (): Promise<void> => sync.runCycle(await sharepointEvidenceRoots(repoRoot));

  // Defer the first cycle so startup / readiness is never contended by the walk.
  const first = setTimeout(() => void cycle(), FIRST_CYCLE_DELAY_MS);
  first.unref();
  const timer = setInterval(() => void cycle(), Number.isFinite(intervalMs) && intervalMs >= 5_000 ? intervalMs : DEFAULT_INTERVAL_MS);
  timer.unref();
  logger('LOW', `SharePoint evidence sync started`, { folder: spFolder(), driveId: driveId() });
  return () => {
    clearTimeout(first);
    clearInterval(timer);
  };
}
