import { ScrollView, StyleSheet, Text, View } from 'react-native';

import { PERSONA, SPECIALISTS, WORKERS } from '../data/swarm';
import { theme } from '../theme';
import type { PrimeStatus } from '../types';
import { Card, Label, Pill, Row, SectionTitle, Sub } from '../components/ui';

/**
 * Command screen — Benjii Prime persona under KoreNation, live backend state,
 * and the sovereign posture (fail-closed, shadow-only, gated commit/arm).
 */
export function CommandScreen({ status }: { status: PrimeStatus | null }): JSX.Element {
  const gatedWorkers = WORKERS.filter((w) => w.gatedCommit).length;
  return (
    <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
      <SectionTitle>Persona</SectionTitle>
      <Card accent={theme.color.gold}>
        <Row>
          <Label>{PERSONA.name}</Label>
          <Pill tone="gold">{PERSONA.sovereigntyTier}</Pill>
        </Row>
        <Sub>{PERSONA.title}</Sub>
        <View style={{ height: 6 }} />
        <Sub>{PERSONA.description}</Sub>
      </Card>

      <SectionTitle>Control plane</SectionTitle>
      <Card>
        <Row>
          <Label>benjii-prime backend</Label>
          <Pill tone={status?.reachable ? 'ok' : 'err'}>
            {status?.reachable ? (status.status ?? 'healthy') : 'unreachable'}
          </Pill>
        </Row>
        {status?.detail ? (
          <>
            <View style={{ height: 6 }} />
            <Sub>state: {status.detail}</Sub>
          </>
        ) : null}
        {status && !status.reachable ? (
          <>
            <View style={{ height: 6 }} />
            <Sub color={theme.color.err}>{status.detail ?? 'no connection'}</Sub>
          </>
        ) : null}
      </Card>

      <SectionTitle>Roster</SectionTitle>
      <View style={styles.statRow}>
        <Stat value={WORKERS.length} label="workers" tone={theme.color.gold} />
        <Stat value={SPECIALISTS.length} label="specialists" tone={theme.color.emerald} />
        <Stat value={gatedWorkers} label="gated" tone={theme.color.gated} />
      </View>

      <SectionTitle>Sovereign posture</SectionTitle>
      <Card>
        <PostureLine text="Shadow-only — reads and plans; never executes payments or settlements." />
        <PostureLine text="Fail-closed — every commit / arm is a gated proposal." />
        <PostureLine text="State-change gate — confirmation phrase + PNR preflight, never bypassed." />
        <PostureLine text="arm ≠ launch — arming needs sovereign signer + quorum + KORS GoLive." />
        <PostureLine text="SQGA — every authoritative act is LICK-signed + KoreChain-anchored in the Sovereign Quantum Global Audit; unauditable acts are refused." />
      </Card>
      <View style={{ height: 24 }} />
    </ScrollView>
  );
}

function Stat({ value, label, tone }: { value: number; label: string; tone: string }): JSX.Element {
  return (
    <View style={styles.stat}>
      <Text style={[styles.statValue, { color: tone }]}>{value}</Text>
      <Text style={styles.statLabel}>{label}</Text>
    </View>
  );
}

function PostureLine({ text }: { text: string }): JSX.Element {
  return (
    <View style={styles.postureLine}>
      <Text style={styles.postureDot}>◆</Text>
      <Text style={styles.postureText}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  scroll: { flex: 1, backgroundColor: theme.color.bg },
  content: { padding: 16 },
  statRow: { flexDirection: 'row', gap: 8 },
  stat: {
    flex: 1,
    backgroundColor: theme.color.panel,
    borderColor: theme.color.border,
    borderWidth: 1,
    borderRadius: theme.radius.md,
    paddingVertical: 14,
    alignItems: 'center',
  },
  statValue: { fontSize: 24, fontWeight: '700' },
  statLabel: { color: theme.color.muted, fontSize: 11, marginTop: 2 },
  postureLine: { flexDirection: 'row', alignItems: 'flex-start', marginBottom: 8 },
  postureDot: { color: theme.color.gold, fontSize: 11, marginRight: 8, marginTop: 2 },
  postureText: { color: theme.color.text, fontSize: 13, flex: 1, lineHeight: 18 },
});
