import type { ReactNode } from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';

import { theme } from '../theme';

export function Card({
  children,
  accent,
  style,
}: {
  children: ReactNode;
  accent?: string;
  style?: object;
}): JSX.Element {
  return (
    <View
      style={[
        styles.card,
        accent ? { borderLeftWidth: 3, borderLeftColor: accent } : null,
        style,
      ]}
    >
      {children}
    </View>
  );
}

export function SectionTitle({ children }: { children: ReactNode }): JSX.Element {
  return <Text style={styles.sectionTitle}>{children}</Text>;
}

export function Row({ children, style }: { children: ReactNode; style?: object }): JSX.Element {
  return <View style={[styles.row, style]}>{children}</View>;
}

export function Label({ children }: { children: ReactNode }): JSX.Element {
  return <Text style={styles.label}>{children}</Text>;
}

export function Sub({ children, color }: { children: ReactNode; color?: string }): JSX.Element {
  return <Text style={[styles.sub, color ? { color } : null]}>{children}</Text>;
}

export function Pill({
  children,
  tone = 'neutral',
}: {
  children: ReactNode;
  tone?: 'neutral' | 'ok' | 'err' | 'warn' | 'gold' | 'emerald';
}): JSX.Element {
  const map: Record<string, { c: string; b: string }> = {
    neutral: { c: theme.color.muted, b: theme.color.border },
    ok: { c: theme.color.ok, b: '#1c3d30' },
    err: { c: theme.color.err, b: '#3d1c22' },
    warn: { c: theme.color.warn, b: '#3d3320' },
    gold: { c: theme.color.gold, b: theme.color.goldDim },
    emerald: { c: theme.color.emerald, b: '#1c3d30' },
  };
  const t = map[tone] ?? map.neutral;
  return (
    <View style={[styles.pill, { borderColor: t.b }]}>
      <Text style={[styles.pillText, { color: t.c }]}>{children}</Text>
    </View>
  );
}

export function GatedTag(): JSX.Element {
  return (
    <View style={styles.gatedTag}>
      <Text style={styles.gatedTagText}>GATED</Text>
    </View>
  );
}

export function Dot({ tone }: { tone: 'ok' | 'err' | 'muted' | 'gold' }): JSX.Element {
  const c =
    tone === 'ok'
      ? theme.color.ok
      : tone === 'err'
        ? theme.color.err
        : tone === 'gold'
          ? theme.color.gold
          : theme.color.muted;
  return <View style={[styles.dot, { backgroundColor: c }]} />;
}

export function GoldButton({
  title,
  onPress,
  disabled,
}: {
  title: string;
  onPress: () => void;
  disabled?: boolean;
}): JSX.Element {
  return (
    <TouchableOpacity
      activeOpacity={0.85}
      onPress={onPress}
      disabled={disabled}
      style={[styles.goldBtn, disabled ? styles.goldBtnDisabled : null]}
    >
      <Text style={styles.goldBtnText}>{title}</Text>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: theme.color.panel,
    borderColor: theme.color.border,
    borderWidth: 1,
    borderRadius: theme.radius.md,
    padding: 12,
    marginBottom: 8,
  },
  sectionTitle: {
    color: theme.color.gold,
    fontSize: 12,
    fontWeight: '700',
    letterSpacing: 1.1,
    textTransform: 'uppercase',
    marginTop: 14,
    marginBottom: 8,
  },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  label: { color: theme.color.text, fontSize: 14, fontWeight: '600' },
  sub: { color: theme.color.muted, fontSize: 12, lineHeight: 17 },
  pill: {
    borderWidth: 1,
    borderRadius: theme.radius.pill,
    paddingHorizontal: 10,
    paddingVertical: 3,
    alignSelf: 'flex-start',
  },
  pillText: { fontSize: 11, fontWeight: '600' },
  gatedTag: {
    backgroundColor: '#3d3320',
    borderColor: theme.color.gated,
    borderWidth: 1,
    borderRadius: theme.radius.sm,
    paddingHorizontal: 6,
    paddingVertical: 2,
    alignSelf: 'flex-start',
  },
  gatedTagText: { color: theme.color.gated, fontSize: 10, fontWeight: '700', letterSpacing: 0.5 },
  dot: { width: 9, height: 9, borderRadius: 5, marginRight: 6 },
  goldBtn: {
    backgroundColor: theme.color.gold,
    borderRadius: theme.radius.md,
    paddingHorizontal: 18,
    paddingVertical: 12,
    alignItems: 'center',
    justifyContent: 'center',
  },
  goldBtnDisabled: { opacity: 0.45 },
  goldBtnText: { color: '#0A0F1E', fontWeight: '700', fontSize: 15 },
});
