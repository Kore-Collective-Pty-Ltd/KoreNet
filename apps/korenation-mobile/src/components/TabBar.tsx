import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';

import { theme } from '../theme';

export type TabKey = 'command' | 'swarm' | 'desks' | 'orchestrate' | 'devin' | 'mesh';

const TABS: Array<{ key: TabKey; label: string; glyph: string }> = [
  { key: 'command', label: 'Command', glyph: '⬢' },
  { key: 'swarm', label: 'Swarm', glyph: '⬡' },
  { key: 'desks', label: 'Desks', glyph: '▤' },
  { key: 'orchestrate', label: 'Orchestrate', glyph: '◈' },
  { key: 'devin', label: 'Devin', glyph: '⌬' },
  { key: 'mesh', label: 'Mesh', glyph: '⧉' },
];

export function TabBar({
  active,
  onChange,
}: {
  active: TabKey;
  onChange: (k: TabKey) => void;
}): JSX.Element {
  return (
    <View style={styles.bar}>
      {TABS.map((t) => {
        const on = t.key === active;
        return (
          <TouchableOpacity
            key={t.key}
            style={styles.tab}
            activeOpacity={0.7}
            onPress={() => onChange(t.key)}
          >
            <Text style={[styles.glyph, on ? styles.glyphOn : null]}>{t.glyph}</Text>
            <Text style={[styles.label, on ? styles.labelOn : null]}>{t.label}</Text>
            {on ? <View style={styles.underline} /> : null}
          </TouchableOpacity>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: 'row',
    borderTopWidth: 1,
    borderTopColor: theme.color.border,
    backgroundColor: theme.color.bgElev,
    paddingBottom: 20,
    paddingTop: 8,
  },
  tab: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  glyph: { color: theme.color.muted, fontSize: 18, marginBottom: 2 },
  glyphOn: { color: theme.color.gold },
  label: { color: theme.color.muted, fontSize: 11, fontWeight: '600' },
  labelOn: { color: theme.color.text },
  underline: {
    marginTop: 4,
    width: 22,
    height: 2,
    borderRadius: 2,
    backgroundColor: theme.color.gold,
  },
});
