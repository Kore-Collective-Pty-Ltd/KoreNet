// Display/session handling only. The API remains responsible for validating
// the bearer and authorising each operation.
const pendingKey = 'vip.m365.pending';
const lifetime = 15 * 60 * 1000;

export function beginSignIn(origin: string, storage: Storage): string {
  const state = crypto.randomUUID();
  storage.setItem(pendingKey, JSON.stringify({ state, started: Date.now() }));
  // AuthController.M365 appends its result to this fragment. /orchestrator
  // is guarded and would discard the fragment before VIPLogin could read it.
  return origin + '/login#m365_state=' + state;
}

export function isSignInReturn(location: Pick<Location, 'pathname' | 'hash'>): boolean {
  if (location.pathname !== '/login') return false;
  const params = new URLSearchParams(location.hash.slice(1));
  return ['m365_token', 'm365_error', 'm365_state'].some(key => params.has(key));
}

export function consumeSignIn(hash: string, storage: Storage) {
  const params = new URLSearchParams(hash.slice(1));
  const raw = storage.getItem(pendingKey);
  if (!raw) throw new Error('No pending sign-in');
  const { state, started } = JSON.parse(raw);
  if (!state || params.getAll('m365_state').length !== 1 || params.get('m365_state') !== state)
    throw new Error('Different sign-in');
  storage.removeItem(pendingKey);
  const age = Date.now() - started;
  if (!Number.isFinite(age) || age < 0 || age > lifetime || params.has('m365_error'))
    throw new Error('Expired or cancelled sign-in');

  const token = params.get('m365_token');
  const email = params.get('m365_email')?.trim();
  if (!token || !email || params.getAll('m365_token').length !== 1 || params.getAll('m365_email').length !== 1)
    throw new Error('Incomplete sign-in');
  return { token, email };
}

export interface SessionClaims {
  email: string;
  username?: string;
  role?: string;
  roles?: string[];
  permissions?: string[];
  exp?: number;
  iss?: string;
  aud?: string | string[];
  sub?: string;
  purpose?: string;
}

type WireClaims = Omit<SessionClaims, 'roles' | 'email'> & {
  roles?: string | string[];
  email?: string | string[];
};

// AuthController.GenerateSessionToken emits comma-separated roles. Already
// split claims stay separate and role names never become permissions.
export function sessionClaims(raw: WireClaims, account: string, incoming = false): SessionClaims {
  const roles = typeof raw.roles === 'string' ? raw.roles.split(',') : raw.roles ?? [];
  if (!Array.isArray(roles) || roles.some(role => typeof role !== 'string') ||
      (raw.role !== undefined && typeof raw.role !== 'string') ||
      (raw.permissions !== undefined && (!Array.isArray(raw.permissions) ||
        raw.permissions.some(permission => typeof permission !== 'string'))))
    throw new Error('Invalid session claims');
  const emails = Array.isArray(raw.email) ? raw.email : [raw.email];
  if (!account || !emails.length || emails.some(email => !email || email.toLowerCase() !== account.toLowerCase()))
    throw new Error('Account mismatch');
  if ((incoming && (raw.purpose !== 'session' || !raw.sub?.startsWith('M365-') || !raw.exp)) ||
      (raw.exp !== undefined && (!Number.isFinite(raw.exp) || raw.exp * 1000 <= Date.now())))
    throw new Error('Invalid or expired session');
  return { ...raw, email: account, roles: roles.map(role => role.trim()).filter(Boolean) };
}
