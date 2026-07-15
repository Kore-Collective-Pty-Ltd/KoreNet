import { StyleSheet, Text, View } from 'react-native';

import { theme } from '../theme';
import type { PrimeStatus } from '../types';
import { Dot } from './ui';

/**
 * KoreNation branded top bar — sovereign crest wordmark + live benjii-prime
 * connectivity + sovereignty tier.
 */
export function BrandHeader({ status }: { status: PrimeStatus | null }): JSX.Element {
  const reachable = status?.reachable === true;
  return (
    <View style={styles.wrap}>
      <View style={styles.crestRow}>
        <View style={styles.crest}>
          <Text style={styles.crestGlyph}>◆</Text>
        </View>
        <View>
          <Text style={styles.word}>
            Kore<Text style={styles.wordGold}>Nation</Text>
          </Text>
          <Text style={styles.tag}>Quantum Sovereign · Benjii Prime</Text>
        </View>
        <View style={styles.spacer} />
        <View style={styles.statusPill}>
          <Dot tone={reachable ? 'ok' : 'err'} />
          <Text style={[styles.statusText, { color: reachable ? theme.color.ok : theme.color.err }]}>
            {reachable ? (status?.status ?? 'online') : 'offline'}
          </Text>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    paddingHorizontal: 16,
    paddingTop: 8,
    paddingBottom: 12,
    borderBottomWidth: 1,
    borderBottomColor: theme.color.border,
    backgroundColor: theme.color.bgElev,
  },
  crestRow: { flexDirection: 'row', alignItems: 'center' },
  crest: {
    width: 34,
    height: 34,
    borderRadius: 10,
    borderWidth: 1.5,
    borderColor: theme.color.gold,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 10,
    backgroundColor: theme.color.panel2,
  },
  crestGlyph: { color: theme.color.gold, fontSize: 16, fontWeight: '700' },
  word: { color: theme.color.text, fontSize: 20, fontWeight: '700', letterSpacing: 0.3 },
  wordGold: { color: theme.color.gold },
  tag: { color: theme.color.muted, fontSize: 11, marginTop: 1 },
  spacer: { flex: 1 },
  statusPill: {
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 1,
    borderColor: theme.color.border,
    borderRadius: theme.radius.pill,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  statusText: { fontSize: 11, fontWeight: '600' },
});
