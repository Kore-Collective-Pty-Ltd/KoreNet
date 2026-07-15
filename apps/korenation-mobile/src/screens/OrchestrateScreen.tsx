import { useRef, useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { api } from '../api/client';
import { theme } from '../theme';
import type { ChatEntry, OrchestratePlan, PlanStep } from '../types';
import { Card, GatedTag, GoldButton, Label, Pill, Row, Sub } from '../components/ui';

const SUGGESTIONS = [
  'Summarize settlement SLA and pending exceptions',
  'Scan corridors for liquidity risk (read-only)',
  'Draft a runbook to retry stuck settlements (dry-run)',
  'Reconcile nostro breaks and report',
];

/**
 * Orchestrate screen — direct Benjii Prime. The free-text objective is sent to
 * POST /api/v1/prime/orchestrate; the returned SHADOW plan is rendered step by
 * step, with commit / arm steps shown as GATED proposals (confirmation phrase +
 * PNR preflight). The app never sends a confirmation phrase or executes a runbook.
 */
export function OrchestrateScreen(): JSX.Element {
  const [chat, setChat] = useState<ChatEntry[]>([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const scrollRef = useRef<ScrollView>(null);

  async function send(objective?: string): Promise<void> {
    const message = (objective ?? input).trim();
    if (!message || busy) return;
    setChat((c) => [...c, { kind: 'user', text: message }]);
    setInput('');
    setBusy(true);
    try {
      const res = await api.orchestrate(message);
      if (res.ok) {
        setChat((c) => [...c, { kind: 'plan', plan: res.plan }]);
      } else {
        setChat((c) => [
          ...c,
          {
            kind: 'error',
            text: `benjii-prime unreachable (${res.error}). Set the API base in app.json → expo.extra.apiBaseUrl, or ensure benjii-prime.korenet.cloud is reachable.`,
          },
        ]);
      }
    } finally {
      setBusy(false);
      requestAnimationFrame(() => scrollRef.current?.scrollToEnd({ animated: true }));
    }
  }

  return (
    <KeyboardAvoidingView
      style={styles.wrap}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      keyboardVerticalOffset={90}
    >
      <ScrollView
        ref={scrollRef}
        style={styles.stream}
        contentContainerStyle={styles.streamContent}
        onContentSizeChange={() => scrollRef.current?.scrollToEnd({ animated: true })}
      >
        {chat.length === 0 ? (
          <View>
            <Sub>
              Direct Benjii Prime to orchestrate across KoreNet. Read and shadow steps run
              autonomously; anything that would commit or arm returns as a gated proposal.
            </Sub>
            <View style={{ height: 12 }} />
            {SUGGESTIONS.map((s) => (
              <View key={s} style={styles.suggest}>
                <Text style={styles.suggestText} onPress={() => void send(s)}>
                  ◆ {s}
                </Text>
              </View>
            ))}
          </View>
        ) : null}

        {chat.map((entry, i) => {
          if (entry.kind === 'user') {
            return (
              <View key={i} style={[styles.bubble, styles.user]}>
                <Text style={styles.userText}>{entry.text}</Text>
              </View>
            );
          }
          if (entry.kind === 'error') {
            return (
              <View key={i} style={styles.errorBox}>
                <Text style={styles.errorText}>{entry.text}</Text>
              </View>
            );
          }
          return <PlanView key={i} plan={entry.plan} />;
        })}

        {busy ? (
          <View style={styles.working}>
            <ActivityIndicator color={theme.color.gold} />
            <Text style={styles.workingText}>Benjii Prime is planning…</Text>
          </View>
        ) : null}
      </ScrollView>

      <View style={styles.composer}>
        <TextInput
          style={styles.input}
          value={input}
          onChangeText={setInput}
          placeholder="Direct Benjii Prime…"
          placeholderTextColor={theme.color.muted}
          multiline
          onSubmitEditing={() => void send()}
        />
        <GoldButton title={busy ? '…' : 'Send'} onPress={() => void send()} disabled={busy} />
      </View>
    </KeyboardAvoidingView>
  );
}

function PlanView({ plan }: { plan: OrchestratePlan }): JSX.Element {
  return (
    <Card accent={plan.requiresHumanConfirmation ? theme.color.gated : theme.color.emerald}>
      <Row>
        <Label>Shadow plan · {plan.planId}</Label>
        <Pill tone={plan.requiresHumanConfirmation ? 'warn' : 'emerald'}>{plan.mode}</Pill>
      </Row>
      <View style={{ height: 4 }} />
      <Sub>{plan.objective}</Sub>
      <View style={{ height: 4 }} />
      <Sub>
        {plan.stepCount} step{plan.stepCount === 1 ? '' : 's'} · {plan.gatedStepCount} gated ·
        correlation {plan.correlationId}
      </Sub>
      <View style={{ height: 8 }} />
      {plan.plan.map((s) => (
        <StepView key={s.index} step={s} />
      ))}
    </Card>
  );
}

function StepView({ step }: { step: PlanStep }): JSX.Element {
  const gated = step.kind === 'commit' || step.kind === 'arm';
  return (
    <View style={[styles.step, gated ? styles.stepGated : styles.stepShadow]}>
      <Row>
        <Text style={styles.stepAction}>
          {step.index + 1}. {step.action}
        </Text>
        {gated ? <GatedTag /> : <Pill tone="emerald">shadow</Pill>}
      </Row>
      {step.agent ? <Sub>agent: {step.agent}</Sub> : null}
      {step.requiredConfirmationPhrase ? (
        <>
          <View style={{ height: 4 }} />
          <Sub color={theme.color.gated}>{step.requiredConfirmationPhrase}</Sub>
          {step.pnrPreflightRequired ? <Sub color={theme.color.gated}>+ PNR preflight required</Sub> : null}
        </>
      ) : null}
      {step.note ? <Sub color={theme.color.warn}>{step.note}</Sub> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flex: 1, backgroundColor: theme.color.bg },
  stream: { flex: 1 },
  streamContent: { padding: 16 },
  bubble: { borderRadius: theme.radius.md, padding: 12, marginBottom: 10, maxWidth: '88%' },
  user: { alignSelf: 'flex-end', backgroundColor: '#1c2d50' },
  userText: { color: theme.color.text, fontSize: 14 },
  suggest: {
    borderWidth: 1,
    borderColor: theme.color.border,
    borderRadius: theme.radius.md,
    padding: 12,
    marginBottom: 8,
    backgroundColor: theme.color.panel2,
  },
  suggestText: { color: theme.color.gold, fontSize: 13 },
  errorBox: {
    borderWidth: 1,
    borderColor: '#3d1c22',
    backgroundColor: '#2a1620',
    borderRadius: theme.radius.md,
    padding: 12,
    marginBottom: 10,
  },
  errorText: { color: theme.color.err, fontSize: 13 },
  working: { flexDirection: 'row', alignItems: 'center', padding: 8 },
  workingText: { color: theme.color.muted, marginLeft: 8, fontStyle: 'italic' },
  composer: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    padding: 12,
    gap: 8,
    borderTopWidth: 1,
    borderTopColor: theme.color.border,
    backgroundColor: theme.color.bgElev,
  },
  input: {
    flex: 1,
    minHeight: 44,
    maxHeight: 120,
    color: theme.color.text,
    backgroundColor: theme.color.panel,
    borderColor: theme.color.border,
    borderWidth: 1,
    borderRadius: theme.radius.md,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
  },
  step: { borderRadius: theme.radius.sm, padding: 10, marginBottom: 6, borderLeftWidth: 2 },
  stepShadow: { backgroundColor: theme.color.panel2, borderLeftColor: theme.color.emerald },
  stepGated: { backgroundColor: '#241d10', borderLeftColor: theme.color.gated },
  stepAction: { color: theme.color.text, fontSize: 13, fontWeight: '600', flex: 1, marginRight: 8 },
});
