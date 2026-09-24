/** Mask an account identifier for display: reveal at most the last 4 chars. */
export function maskAccount(value: string | null | undefined): string {
  if (!value) return '';
  const v = value.trim();
  if (v.length <= 4) return '*'.repeat(v.length);
  return '*'.repeat(v.length - 4) + v.slice(-4);
}
