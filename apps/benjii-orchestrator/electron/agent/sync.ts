import { spawn } from 'node:child_process';
import https from 'node:https';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { URL } from 'node:url';
import { getFleetJwt, getMtlsHttpsAgent } from '../auth/credentials.js';
import { lickSign, lickKeyAvailable } from './lick.js';
import { getGithubToken, getSharePointUrl } from './config-store.js';

/**
 * Sync the shared korenet_root folder between the local machine, GitHub, and the
 * SharePoint KoreNet docs site.
 *
 *  - GitHub:     two-way git sync (fetch -> pull --rebase --autostash -> add -A ->
 *                commit -> push) inside korenet_root when it is a git working tree.
 *  - SharePoint: triggers the KoreNet docs-sync service (which fronts the docs
 *                SharePoint site) over HTTPS, authenticated with the provisioned
 *                fleet JWT + mTLS cert + LICK signature.
 *
 * Both are STATE-CHANGING and are operator-gated at the IPC layer. FAIL-CLOSED:
 * a missing folder / non-git tree / unreachable endpoint reports the failure and
 * never pretends a sync happened.
 *
 * Config (env):
 *   BENJII_DOCS_SYNC_URL   docs-sync endpoint  [default https://benjii-prime.korenet.cloud/api/v1/docs/sync]
 */

export interface SyncResult {
  ok: boolean;
  target: 'github' | 'sharepoint';
  log: string[];
}

function runGit(args: string[], cwd: string, timeoutMs = 60_000): Promise<{ code: number; out: string }> {
  return new Promise((resolve) => {
    const p = spawn('git', args, { cwd, windowsHide: true });
    let out = '';
    const to = setTimeout(() => p.kill(), timeoutMs);
    p.stdout.on('data', (d) => (out += d.toString()));
    p.stderr.on('data', (d) => (out += d.toString()));
    p.on('error', (e) => { clearTimeout(to); resolve({ code: -1, out: out + String(e) }); });
    p.on('close', (code) => { clearTimeout(to); resolve({ code: code ?? -1, out: out.trim() }); });
  });
}

/** Two-way git sync of korenet_root with its GitHub remote. */
export async function syncGitHub(cwd: string | undefined, message?: string): Promise<SyncResult> {
  const log: string[] = [];
  const push = (m: string) => log.push(m);

  if (!cwd || !fs.existsSync(cwd)) {
    return { ok: false, target: 'github', log: [`korenet_root path not found${cwd ? `: ${cwd}` : ' (not resolved / not connected)'} — cannot sync to GitHub.`] };
  }
  if (!fs.existsSync(path.join(cwd, '.git'))) {
    return { ok: false, target: 'github', log: [`'${cwd}' is not a git repository — cannot sync to GitHub. Initialise it (git init + add a remote) first.`] };
  }
  const remote = await runGit(['remote', 'get-url', 'origin'], cwd);
  if (remote.code !== 0) {
    return { ok: false, target: 'github', log: [`'${cwd}' has no git remote 'origin' — add one before syncing.`] };
  }
  push(`remote: ${remote.out}`);

  // Inject the configured GitHub token (from Settings / KoreConfigSA) as an HTTP
  // auth header so pushes to a private origin authenticate without embedding the
  // token in the remote URL. Held in memory only.
  const token = getGithubToken();
  const authArgs = token
    ? ['-c', `http.extraheader=AUTHORIZATION: basic ${Buffer.from(`x-access-token:${token}`).toString('base64')}`]
    : [];
  if (token) push('github: using configured token for auth');

  const branch = (await runGit(['rev-parse', '--abbrev-ref', 'HEAD'], cwd)).out || 'HEAD';
  push(`branch: ${branch}`);

  const fetch = await runGit([...authArgs, 'fetch', 'origin', '--prune'], cwd);
  push(`fetch: ${fetch.code === 0 ? 'ok' : 'FAILED\n' + fetch.out}`);
  if (fetch.code !== 0) return { ok: false, target: 'github', log };

  // Pull remote changes first (rebase, autostash local edits) so it's two-way.
  const pull = await runGit([...authArgs, 'pull', '--rebase', '--autostash', 'origin', branch], cwd);
  push(`pull --rebase: ${pull.code === 0 ? 'ok' : 'FAILED\n' + pull.out}`);
  if (pull.code !== 0) return { ok: false, target: 'github', log };

  const status = await runGit(['status', '--porcelain'], cwd);
  if (!status.out) {
    push('no local changes to push — already in sync.');
    return { ok: true, target: 'github', log };
  }
  push(`local changes:\n${status.out.split('\n').slice(0, 20).join('\n')}`);

  const add = await runGit(['add', '-A'], cwd);
  if (add.code !== 0) { push('git add FAILED\n' + add.out); return { ok: false, target: 'github', log }; }

  const msg = message || `sync(korenet_root): ${new Date().toISOString()}`;
  const commit = await runGit(['commit', '-m', msg], cwd);
  push(`commit: ${commit.code === 0 ? 'ok' : commit.out}`);

  const pushRes = await runGit([...authArgs, 'push', 'origin', branch], cwd);
  push(`push: ${pushRes.code === 0 ? 'ok' : 'FAILED\n' + pushRes.out}`);
  return { ok: pushRes.code === 0, target: 'github', log };
}

function postJson(
  url: string,
  body: unknown,
  timeoutMs = 30_000,
): Promise<{ status: number; text: string }> {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    const isHttp = u.protocol === 'http:';
    const transport = isHttp ? http : https;
    const data = Buffer.from(JSON.stringify(body));
    const p = u.pathname + u.search;
    const headers: Record<string, string> = {
      'content-type': 'application/json',
      'content-length': String(data.length),
      accept: 'application/json',
    };
    const jwt = getFleetJwt();
    if (jwt) headers.authorization = `Bearer ${jwt}`;
    if (lickKeyAvailable().available) {
      try {
        Object.assign(headers, lickSign({ method: 'POST', path: p, body: data.toString('utf8'), agent: 'benjii-prime' }).headers);
      } catch {
        /* server enforces */
      }
    }
    const req = transport.request(
      { method: 'POST', hostname: u.hostname, port: u.port || (isHttp ? 80 : 443), path: p, headers, agent: isHttp ? undefined : getMtlsHttpsAgent(), timeout: timeoutMs },
      (res) => {
        const chunks: Buffer[] = [];
        res.on('data', (c: Buffer) => chunks.push(c));
        res.on('end', () => resolve({ status: res.statusCode ?? 0, text: Buffer.concat(chunks).toString('utf8') }));
      },
    );
    req.on('error', reject);
    req.on('timeout', () => req.destroy(new Error('docs-sync request timed out')));
    req.write(data);
    req.end();
  });
}

/** Trigger the KoreNet docs-sync service to push korenet_root to the SharePoint docs site. */
export async function syncSharePoint(root: string | undefined): Promise<SyncResult> {
  const url = (process.env.BENJII_DOCS_SYNC_URL || 'https://benjii-prime.korenet.cloud/api/v1/docs/sync').replace(/\/$/, '');
  const log: string[] = [`endpoint: ${url}`];
  if (!root) {
    return { ok: false, target: 'sharepoint', log: ['korenet_root not resolved / not connected — nothing to sync to SharePoint.'] };
  }
  if (!getFleetJwt() && !getMtlsHttpsAgent()) {
    return { ok: false, target: 'sharepoint', log: [...log, 'no fleet JWT or mTLS credential provisioned — sign in first (fail-closed).'] };
  }
  try {
    const res = await postJson(url, { root, target: 'sharepoint', site: getSharePointUrl() || 'https://4one7.sharepoint.com/sites/Docs', ts: new Date().toISOString() });
    if (res.status < 200 || res.status >= 300) {
      return { ok: false, target: 'sharepoint', log: [...log, `docs-sync HTTP ${res.status} (fail-closed): ${res.text.slice(0, 300)}`] };
    }
    return { ok: true, target: 'sharepoint', log: [...log, `docs-sync accepted (HTTP ${res.status}). ${res.text.slice(0, 300)}`] };
  } catch (err) {
    return { ok: false, target: 'sharepoint', log: [...log, `docs-sync failed (fail-closed): ${err instanceof Error ? err.message : String(err)}`] };
  }
}

/** Run one or both syncs. */
export async function runSync(target: 'github' | 'sharepoint' | 'both', root: string | undefined): Promise<SyncResult[]> {
  const results: SyncResult[] = [];
  if (target === 'github' || target === 'both') results.push(await syncGitHub(root));
  if (target === 'sharepoint' || target === 'both') results.push(await syncSharePoint(root));
  return results;
}
