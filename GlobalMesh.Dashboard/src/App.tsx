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
      <section style={{ marginTop: 24, marginBottom: 16 }}>
        <h2>Ecosystem Cross-Integration</h2>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 12 }}>
          {ecosystemServices.map(svc => (
            <EcosystemCard key={svc.name} service={svc} />
          ))}
        </div>
        <div style={{ marginTop: 16, display: "flex", gap: 8, flexWrap: "wrap" }}>
          <a href="https://cards.korenet.cloud/orchestration.html" style={{ padding: "6px 14px", background: "#1e3a5f", color: "white", borderRadius: 6, textDecoration: "none", fontSize: 13 }}>Orchestration Portal</a>
          <a href="https://gadget.korenet.cloud" style={{ padding: "6px 14px", background: "#2d3748", color: "white", borderRadius: 6, textDecoration: "none", fontSize: 13 }}>InspectorGadget</a>
          <a href="https://sentinel.korenet.cloud" style={{ padding: "6px 14px", background: "#e53e3e", color: "white", borderRadius: 6, textDecoration: "none", fontSize: 13 }}>Sentinel</a>
          <a href="https://kma.korenet.cloud" style={{ padding: "6px 14px", background: "#805ad5", color: "white", borderRadius: 6, textDecoration: "none", fontSize: 13 }}>KMA</a>
        </div>
      </section>
      <footer style={{ marginTop: 24, color: "#6b7280" }}>
        Mirrors: AlphaOmega {data.mirrors.alphaOmegaEnabled ? "On" : "Off"} • Timeline {data.mirrors.timelineEnabled ? "On" : "Off"}
      </footer>
    </div>
  );
}

const ecosystemServices = [
  { name: "Sentinel", url: "https://sentinel.korenet.cloud/health", color: "#e53e3e", desc: "Threat Detection" },
  { name: "KMA", url: "https://kma.korenet.cloud/health", color: "#805ad5", desc: "Kore Money Access" },
  { name: "KoreMesh", url: "https://koremesh.korenet.cloud/health", color: "#3182ce", desc: "Mesh Networking" },
  { name: "KoreRouter", url: "https://korerouter.korenet.cloud/health", color: "#dd6b20", desc: "Payment Routing" },
  { name: "KoreOracle", url: "https://koreoracle.korenet.cloud/health", color: "#38a169", desc: "Price Feeds" },
  { name: "KoreChain", url: "https://korechain.korenet.cloud/health", color: "#319795", desc: "Blockchain" },
  { name: "LICK", url: "https://lick.korenet.cloud/health", color: "#667eea", desc: "Liquidity & Keys" },
  { name: "Escrow", url: "https://escrow.korenet.cloud/health", color: "#d69e2e", desc: "Smart Contracts" },
  { name: "PayLockX", url: "https://paylockx.korenet.cloud/health", color: "#ed64a6", desc: "Vault Ops" },
  { name: "Stripe", url: "https://stripe.korenet.cloud/health", color: "#9f7aea", desc: "Payment Gateway" },
  { name: "Wise", url: "https://wise.korenet.cloud/health", color: "#48bb78", desc: "Intl Transfers" },
  { name: "SwiftBridge", url: "https://swift.korenet.cloud/health", color: "#4299e1", desc: "SWIFT Relay" },
  { name: "Treasury", url: "https://koreTreasury.korenet.cloud/health", color: "#b7791f", desc: "Treasury Mgmt" },
  { name: "Watchdog", url: "https://watchdog.korenet.cloud/health", color: "#c05621", desc: "Service Monitor" },
  { name: "InspectorGadget", url: "https://gadget.korenet.cloud/health", color: "#2d3748", desc: "Intelligence" },
];

function EcosystemCard({ service }: { service: { name: string; url: string; color: string; desc: string } }) {
  const [status, setStatus] = useState<string>("Checking...");
  const [ok, setOk] = useState<boolean | null>(null);

  useEffect(() => {
    const check = () => {
      fetch(service.url, { mode: "cors" })
        .then(r => { setStatus(r.ok ? "OPERATIONAL" : `HTTP ${r.status}`); setOk(r.ok); })
        .catch(() => { setStatus("OFFLINE"); setOk(false); });
    };
    check();
    const iv = setInterval(check, 30000);
    return () => clearInterval(iv);
  }, [service.url]);

  return (
    <div style={{ border: "1px solid #e5e7eb", borderLeft: `4px solid ${service.color}`, borderRadius: 8, padding: 12 }}>
      <div style={{ fontWeight: 600, fontSize: 14 }}>{service.name}</div>
      <div style={{ fontSize: 12, color: "#6b7280", marginBottom: 6 }}>{service.desc}</div>
      <span style={{
        fontSize: 12, padding: "2px 8px", borderRadius: 10,
        background: ok === true ? "#c6f6d5" : ok === false ? "#fed7d7" : "#e2e8f0",
        color: ok === true ? "#276749" : ok === false ? "#9b2c2c" : "#4a5568"
      }}>{status}</span>
    </div>
  );
}
