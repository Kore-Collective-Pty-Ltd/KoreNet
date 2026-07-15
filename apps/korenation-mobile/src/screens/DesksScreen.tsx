import { useState } from 'react';
import { Linking, ScrollView, StyleSheet, TouchableOpacity, View } from 'react-native';

import { api } from '../api/client';
import { Card, GoldButton, Label, Pill, Row, SectionTitle, Sub } from '../components/ui';
import { DESKS } from '../data/swarm';
import { theme } from '../theme';
import type { Desk } from '../types';

/**
 * Desks screen — parity with the desktop orchestrator's Documents panel + the 9
 * read/observe-only operational desks. Read-only + fail-closed: the SharePoint
 * link opens the sovereign docs site in the device browser, "Sync -> SharePoint"
 * triggers the KoreNet docs-sync service (honestly reporting failure), and each
 * desk "Brief" is a read-only situation report. Nothing here arms, approves or
 * moves money.
 */
export function DesksScreen(): JSX.Element {
  const [syncing, setSyncing] = useState(false);
  const [syncLog, setSyncLog] = useState<{ ok: boolean; detail: string } | null>(null);

  const openDocs = (): void => {
    void Linking.openURL(api.docs());
  };

  const runSharePointSync = async (): Promise<void> => {
    setSyncing(true);
    setSyncLog(null);
    const res = await api.syncSharePoint();
    setSyncLog(res);
    setSyncing(false);
  };

  return (
    <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
      <SectionTitle>Documents</SectionTitle>
      <Card accent={theme.color.gold}>
        <Label>KoreNet Docs (SharePoint)</Label>
        <View style={{ height: 4 }} />
        <Sub>
          Sovereign document store — pay packs, proof-packs, settlement records, vault
          docs, KIP/NCD, compliance, grants. Read-only from here.
        </Sub>
        <View style={{ height: 10 }} />
        <TouchableOpacity activeOpacity={0.8} onPress={openDocs} style={styles.linkBtn}>
          <Sub color={theme.color.gold}>Open KoreNet Docs (SharePoint) ↗</Sub>
        </TouchableOpacity>
        <View style={{ height: 12 }} />
        <GoldButton
          title={syncing ? 'Syncing…' : 'Sync → SharePoint'}
          onPress={() => void runSharePointSync()}
          disabled={syncing}
        />
        {syncLog ? (
          <>
            <View style={{ height: 8 }} />
            <Sub color={syncLog.ok ? theme.color.ok : theme.color.err}>
              {syncLog.ok ? '[OK] ' : '[FAIL] '}
              {syncLog.detail}
            </Sub>
          </>
        ) : null}
        <View style={{ height: 6 }} />
        <Sub color={theme.color.muted}>
          Local ↔ GitHub sync runs on the Windows orchestrator only (no shell/git on
          mobile).
        </Sub>
      </Card>

      <SectionTitle>Operational desks ({DESKS.length})</SectionTitle>
      <Card>
        <Sub>
          Read / observe only. Desks never arm, approve or move money — the GO-LIVE chain
          (PNR → GBCC → KORS.GoLive) is only observed; arming stays gated.
        </Sub>
      </Card>
      {DESKS.map((d) => (
        <DeskCard key={d.slug} desk={d} />
      ))}
      <View style={{ height: 24 }} />
    </ScrollView>
  );
}

function DeskCard({ desk }: { desk: Desk }): JSX.Element {
  const [loading, setLoading] = useState(false);
  const [brief, setBrief] = useState<{ ok: boolean; detail: string } | null>(null);

  const runBrief = async (): Promise<void> => {
    setLoading(true);
    setBrief(null);
    const res = await api.deskBrief(desk.slug);
    setBrief(res);
    setLoading(false);
  };

  return (
    <Card accent={theme.color.accent}>
      <Row>
        <Label>{desk.name}</Label>
        <Pill tone="emerald">read-only</Pill>
      </Row>
      <View style={{ height: 4 }} />
      <Sub>{desk.focus}</Sub>
      <View style={{ height: 6 }} />
      <View style={styles.chips}>
        {desk.toolsets.map((t) => (
          <View key={t} style={styles.chip}>
            <Sub color={theme.color.accent}>{t}</Sub>
          </View>
        ))}
      </View>
      <View style={{ height: 10 }} />
      <TouchableOpacity
        activeOpacity={0.8}
        onPress={() => void runBrief()}
        disabled={loading}
        style={[styles.briefBtn, loading ? styles.briefBtnDisabled : null]}
      >
        <Sub color={theme.color.text}>{loading ? 'Briefing…' : 'Brief desk (read-only)'}</Sub>
      </TouchableOpacity>
      {brief ? (
        <>
          <View style={{ height: 8 }} />
          <Sub color={brief.ok ? theme.color.text : theme.color.err}>
            {brief.ok ? '' : '[unavailable] '}
            {brief.detail}
          </Sub>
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
  linkBtn: {
    borderWidth: 1,
    borderColor: theme.color.goldDim,
    borderRadius: theme.radius.md,
    paddingHorizontal: 12,
    paddingVertical: 10,
    alignSelf: 'flex-start',
  },
  briefBtn: {
    backgroundColor: theme.color.panel2,
    borderColor: theme.color.border,
    borderWidth: 1,
    borderRadius: theme.radius.md,
    paddingHorizontal: 12,
    paddingVertical: 9,
    alignSelf: 'flex-start',
  },
  briefBtnDisabled: { opacity: 0.5 },
});
