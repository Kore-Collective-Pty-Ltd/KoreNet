import { useCallback, useEffect, useState } from 'react';
import { FlatList, RefreshControl, StyleSheet, Text, View } from 'react-native';

import { api } from '../api/client';
import { theme } from '../theme';
import type { MeshEvent } from '../types';
import { Card, Row, SectionTitle, Sub } from '../components/ui';

/**
 * Mesh screen — live EventBus / VectorMesh feed peeked from benjii-prime, with
 * pull-to-refresh. Read-only visibility of the sovereign event topics.
 */
export function MeshScreen(): JSX.Element {
  const [events, setEvents] = useState<MeshEvent[]>([]);
  const [refreshing, setRefreshing] = useState(false);
  const [loaded, setLoaded] = useState(false);

  const load = useCallback(async () => {
    setRefreshing(true);
    const evts = await api.meshEvents();
    setEvents(evts);
    setRefreshing(false);
    setLoaded(true);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <View style={styles.wrap}>
      <FlatList
        data={events}
        keyExtractor={(_, i) => String(i)}
        contentContainerStyle={styles.content}
        refreshControl={
          <RefreshControl refreshing={refreshing} onRefresh={load} tintColor={theme.color.gold} />
        }
        ListHeaderComponent={<SectionTitle>Live mesh events</SectionTitle>}
        ListEmptyComponent={
          <Card>
            <Sub>
              {loaded
                ? 'No mesh records available. Pull to refresh — or the benjii-prime mesh endpoint is unreachable.'
                : 'Peeking EventBus / VectorMesh…'}
            </Sub>
          </Card>
        }
        renderItem={({ item }) => (
          <Card>
            <Row>
              <Text style={styles.topic}>{item.topic}</Text>
              <Sub>{item.ts ? new Date(item.ts).toLocaleTimeString() : ''}</Sub>
            </Row>
            <View style={{ height: 4 }} />
            <Sub color={severityColor(item.severity)}>{item.summary}</Sub>
            {item.correlationId ? <Sub>cid: {item.correlationId}</Sub> : null}
          </Card>
        )}
      />
    </View>
  );
}

function severityColor(sev?: string): string {
  switch ((sev ?? '').toUpperCase()) {
    case 'CRITICAL':
    case 'HIGH':
      return theme.color.err;
    case 'MEDIUM':
      return theme.color.warn;
    default:
      return theme.color.text;
  }
}

const styles = StyleSheet.create({
  wrap: { flex: 1, backgroundColor: theme.color.bg },
  content: { padding: 16, paddingBottom: 32 },
  topic: { color: theme.color.gold, fontSize: 12, fontWeight: '700' },
});
