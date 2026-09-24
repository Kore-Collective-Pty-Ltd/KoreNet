import { ScrollView, StyleSheet, View } from 'react-native';

import { SPECIALISTS, WORKERS } from '../data/swarm';
import { theme } from '../theme';
import type { SubAgent } from '../types';
import { Card, GatedTag, Label, Pill, Row, SectionTitle, Sub } from '../components/ui';

/**
 * Swarm screen — the 8 canonical orchestration workers + attached fleet
 * specialists Benjii Prime commands. Mirrors the desktop orchestrator's roster.
 */
export function SwarmScreen(): JSX.Element {
  return (
    <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
      <SectionTitle>Sub-agent swarm ({WORKERS.length})</SectionTitle>
      {WORKERS.map((a) => (
        <AgentCard key={a.slug} agent={a} accent={theme.color.gold} />
      ))}

      <SectionTitle>Fleet specialists ({SPECIALISTS.length})</SectionTitle>
      {SPECIALISTS.map((a) => (
        <AgentCard key={a.slug} agent={a} accent={theme.color.emerald} />
      ))}
      <View style={{ height: 24 }} />
    </ScrollView>
  );
}

function AgentCard({ agent, accent }: { agent: SubAgent; accent: string }): JSX.Element {
  return (
    <Card accent={accent}>
      <Row>
        <Label>
          {agent.name}
          {agent.devinCapable ? '  ⚡' : ''}
        </Label>
        {agent.gatedCommit ? <GatedTag /> : <Pill tone="emerald">read-only</Pill>}
      </Row>
      <View style={{ height: 4 }} />
      <Sub>{agent.role}</Sub>
      <View style={{ height: 6 }} />
      <View style={styles.chips}>
        {agent.toolsets.map((t) => (
          <View key={t} style={styles.chip}>
            <Sub color={theme.color.accent}>{t}</Sub>
          </View>
        ))}
      </View>
      {agent.capabilities?.length ? (
        <>
          <View style={{ height: 6 }} />
          <Sub>commands: {agent.capabilities.join(', ')}</Sub>
        </>
      ) : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  scroll: { flex: 1, backgroundColor: theme.color.bg },
  content: { padding: 16 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: {
    backgroundColor: theme.color.panel2,
    borderColor: theme.color.border,
    borderWidth: 1,
    borderRadius: theme.radius.sm,
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
});
