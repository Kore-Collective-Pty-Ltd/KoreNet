import { useEffect, useState } from 'react';
import { SafeAreaView, StatusBar, StyleSheet, View } from 'react-native';

import { api } from './src/api/client';
import { BrandHeader } from './src/components/BrandHeader';
import { TabBar, type TabKey } from './src/components/TabBar';
import { CommandScreen } from './src/screens/CommandScreen';
import { DesksScreen } from './src/screens/DesksScreen';
import { DevinScreen } from './src/screens/DevinScreen';
import { MeshScreen } from './src/screens/MeshScreen';
import { OrchestrateScreen } from './src/screens/OrchestrateScreen';
import { SwarmScreen } from './src/screens/SwarmScreen';
import { theme } from './src/theme';
import type { PrimeStatus } from './src/types';

/**
 * KoreNation — sovereign mobile client for the Benjii Prime Quantum Sovereign
 * Orchestrator. Command / Swarm / Orchestrate / Mesh, backed by the benjii-prime
 * API. Read-only + shadow; commit and arm stay gated.
 */
export default function App(): JSX.Element {
  const [tab, setTab] = useState<TabKey>('command');
  const [status, setStatus] = useState<PrimeStatus | null>(null);

  useEffect(() => {
    let alive = true;
    const poll = async (): Promise<void> => {
      const s = await api.status();
      if (alive) setStatus(s);
    };
    void poll();
    const timer = setInterval(() => void poll(), 30000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle="light-content" backgroundColor={theme.color.bgElev} />
      <BrandHeader status={status} />
      <View style={styles.body}>
        {tab === 'command' && <CommandScreen status={status} />}
        {tab === 'swarm' && <SwarmScreen />}
        {tab === 'desks' && <DesksScreen />}
        {tab === 'orchestrate' && <OrchestrateScreen />}
        {tab === 'devin' && <DevinScreen />}
        {tab === 'mesh' && <MeshScreen />}
      </View>
      <TabBar active={tab} onChange={setTab} />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: theme.color.bg },
  body: { flex: 1 },
});
