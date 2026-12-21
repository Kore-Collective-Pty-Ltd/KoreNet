export function buildPortalHandoffUrl(
  url: string,
  token: string | null | undefined,
  requiresAuth?: boolean,
): string {
  if (!token || !requiresAuth) return url;

  try {
    const parsed = new URL(url);
    const next = `${parsed.pathname}${parsed.search}` || '/';
    return `${parsed.origin}/auth/portal-handoff?token=${encodeURIComponent(token)}&next=${encodeURIComponent(next)}`;
  } catch {
    return url;
  }
}
