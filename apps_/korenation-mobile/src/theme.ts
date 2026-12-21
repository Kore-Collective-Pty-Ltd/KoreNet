/**
 * KoreNation brand tokens.
 *
 * Sovereign midnight base with KoreNation gold (primary) + emerald (secondary),
 * distinct from the Benjii desktop orchestrator's blue/purple while staying in the
 * same premium sovereign family. Consumed by every screen so branding is central.
 */
export const theme = {
  color: {
    bg: '#0A0F1E',
    bgElev: '#0E1630',
    panel: '#111A33',
    panel2: '#0D1428',
    border: '#1E2A48',
    text: '#E6ECF7',
    muted: '#8394B8',
    gold: '#F4C430', // KoreNation primary
    goldDim: '#B8912A',
    emerald: '#2FBF71', // KoreNation secondary
    accent: '#6EA8FF',
    ok: '#3FCE8F',
    warn: '#F5B041',
    err: '#FF5D6C',
    gated: '#F5B041',
  },
  radius: { sm: 8, md: 12, lg: 16, pill: 999 },
  space: (n: number): number => n * 4,
  font: {
    brand: '700' as const,
    label: '600' as const,
    body: '400' as const,
  },
} as const;

export type Theme = typeof theme;
