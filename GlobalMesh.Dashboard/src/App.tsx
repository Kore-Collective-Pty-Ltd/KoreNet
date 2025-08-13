import React, { useEffect, useState } from "react";

type Flags = { enabled: boolean; initialized: boolean; synced: boolean; goLive: boolean };
type Region = { name: string; flags: Flags; nodes: any[]; pairings: any[]; recommendedPartners: string[] };
type Mesh = {
  branding: string;
  registeredName: string;
  flags: Flags;
  hub: any;
  regions: Region[];
  partners: { name: string; enabled: boolean; type: string }[];
  valeBridge: { name: string; enabled: boolean; endpoint: string };
  mirrors: { alphaOmegaEnabled: boolean; timelineEnabled: boolean };
};

function Badge({ ok, label }: { ok: boolean; label: string }) {
  const color = ok ? "#10b981" : "#ef4444";
  return <span style={{ background: color, color: "white", padding: "2px 8px", borderRadius: 6, marginRight: 6 }}>{label}</span>;
}

export default function App() {
  const [data, setData] = useState<Mesh | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/data/global_mesh.example.json")
      .then(r => r.json())
      .then(setData)
      .catch(e => setError(String(e)));
  }, []);

  if (error) return <div style={{ padding: 24 }}>Error loading data: {error}</div>;
  if (!data) return <div style={{ padding: 24 }}>Loading...</div>;

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", padding: 24 }}>
      <h1>Global Mesh Dashboard</h1>
      <div style={{ marginBottom: 12 }}>
        <strong>Branding:</strong> {data.branding} | <strong>Registered:</strong> {data.registeredName}
      </div>
      <div style={{ marginBottom: 12 }}>
        <Badge ok={data.flags.enabled} label="Enabled" />
        <Badge ok={data.flags.initialized} label="Initialized" />
        <Badge ok={data.flags.synced} label="Synced" />
        <Badge ok={data.flags.goLive} label="Go Live" />
      </div>
      <section style={{ marginTop: 16, marginBottom: 16 }}>
        <h2>Hub</h2>
        <div> {data.hub.name} • {data.hub.bankName} ({data.hub.swiftBic}) • Account {data.hub.sovereignAccountNumber}</div>
      </section>
      <section style={{ marginTop: 16, marginBottom: 16 }}>
        <h2>Vale Bridge</h2>
        <div>{data.valeBridge.name} • {data.valeBridge.endpoint} • {data.valeBridge.enabled ? "Enabled" : "Disabled"}</div>
      </section>
      <section style={{ marginTop: 16, marginBottom: 16 }}>
        <h2>Partners</h2>
        <ul>
          {data.partners.map(p => (
            <li key={p.name}>{p.name} ({p.type}) — {p.enabled ? "Enabled" : "Disabled"}</li>
          ))}
        </ul>
      </section>
      <section style={{ marginTop: 16 }}>
        <h2>Regions</h2>
        {data.regions.map(r => (
          <div key={r.name} style={{ border: "1px solid #e5e7eb", padding: 12, borderRadius: 8, marginBottom: 12 }}>
            <h3>{r.name}</h3>
            <div style={{ marginBottom: 8 }}>
              <Badge ok={r.flags.enabled} label="Enabled" />
              <Badge ok={r.flags.initialized} label="Initialized" />
              <Badge ok={r.flags.synced} label="Synced" />
              <Badge ok={r.flags.goLive} label="Go Live" />
            </div>
            <div>
              <strong>Nodes:</strong>
              <ul>
                {r.nodes.map(n => (
                  <li key={n.name}>{n.name} • {n.role} • {n.bankName} ({n.swiftBic})</li>
                ))}
              </ul>
            </div>
            <div>
              <strong>Pairings:</strong>
              <ul>
                {r.pairings.map((p: any, idx: number) => (
                  <li key={r.name + idx}>{p.from} → {p.to} [{p.type}] • {p.enabled ? "Enabled" : "Disabled"}</li>
                ))}
              </ul>
            </div>
            <div>
              <strong>Recommended Partners:</strong> {r.recommendedPartners.join(", ")}
            </div>
          </div>
        ))}
      </section>
      <footer style={{ marginTop: 24, color: "#6b7280" }}>
        Mirrors: AlphaOmega {data.mirrors.alphaOmegaEnabled ? "On" : "Off"} • Timeline {data.mirrors.timelineEnabled ? "On" : "Off"}
      </footer>
    </div>
  );
}
