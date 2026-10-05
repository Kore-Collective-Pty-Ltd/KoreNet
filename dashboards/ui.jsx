import React, { useMemo } from "react";
import { useControlPlaneData } from "./controlPlaneClient";

const palette = {
  bgA: "#f2efe8",
  bgB: "#d7e6f6",
  panel: "#fffaf1",
  ink: "#1f2b3d",
  accent: "#007a5a",
  warn: "#b54708",
  bad: "#b42318",
};

function badgeTone(status) {
  const s = String(status || "").toUpperCase();
  if (s.includes("REJECT") || s.includes("FAIL")) return palette.bad;
  if (s.includes("WARN") || s.includes("FLAG")) return palette.warn;
  return palette.accent;
}

export default function SovereignControlPlaneDashboard({
  title = "RB-MASTER-SOVEREIGN-FULL-STACK-V1",
  mode = "SHADOW_ONLY",
  correlationId,
  cards = [],
  controls = [],
  // Connectivity: when `endpoint` is provided the dashboard polls the
  // KoreNet control-plane API (dashboards/controlPlaneClient.js) and
  // renders live state; props act as the pre-connect fallback.
  endpoint,
  token,
  refreshMs = 30000,
}) {
  const live = useControlPlaneData({
    endpoint,
    token,
    correlationId,
    refreshMs,
    enabled: Boolean(endpoint),
  });

  const effectiveTitle = live.title || title;
  const effectiveMode = live.mode || mode;
  const effectiveCorrelationId = live.correlationId || correlationId;
  const effectiveCards = live.cards || cards;
  const effectiveControls = live.controls || controls;

  const renderedCards = useMemo(
    () =>
      effectiveCards.map((card, index) => ({
        id: card.id || `card-${index}`,
        label: card.label || "Unnamed Card",
        status: card.status || "UNKNOWN",
        detail: card.detail || "",
      })),
    [cards]
  );

  return (
    <div style={styles.page}>
      <div style={styles.backdrop} />
      <header style={styles.header}>
        <h1 style={styles.title}>{effectiveTitle}</h1>
        <p style={styles.subtitle}>Control Plane Visibility and Operator Actions</p>
        <div style={styles.metaRow}>
          <span style={styles.modePill}>{effectiveMode}</span>
          <span style={styles.correlation}>Correlation: {effectiveCorrelationId || "N/A"}</span>
          {endpoint ? (
            <span
              style={{
                ...styles.modePill,
                color: live.state === "LIVE" ? palette.accent : palette.warn,
                borderColor: live.state === "LIVE" ? palette.accent : palette.warn,
              }}
              title={live.lastError || live.lastFetchedAt || "connecting"}
            >
              {live.state === "LIVE" ? "CONNECTED" : live.state}
            </span>
          ) : (
            <span style={styles.correlation}>STATIC PROPS</span>
          )}
        </div>
      </header>

      <main style={styles.grid}>
        <section style={styles.panel}>
          <h2 style={styles.h2}>Control Toggles</h2>
          <div style={styles.list}>
            {effectiveControls.length === 0 ? (
              <p style={styles.empty}>No toggles provided.</p>
            ) : (
              effectiveControls.map((control) => (
                <div key={control.key} style={styles.controlRow}>
                  <div>
                    <div style={styles.controlName}>{control.label}</div>
                    <div style={styles.controlHelp}>{control.help || ""}</div>
                  </div>
                  <div
                    style={{
                      ...styles.controlState,
                      color: control.enabled ? palette.accent : palette.bad,
                      borderColor: control.enabled ? palette.accent : palette.bad,
                    }}
                  >
                    {control.enabled ? "ON" : "OFF"}
                  </div>
                </div>
              ))
            )}
          </div>
        </section>

        <section style={styles.panel}>
          <h2 style={styles.h2}>Cards and Notifications</h2>
          <div style={styles.list}>
            {renderedCards.length === 0 ? (
              <p style={styles.empty}>No card activity.</p>
            ) : (
              renderedCards.map((card) => (
                <article key={card.id} style={styles.cardRow}>
                  <div style={styles.cardTop}>
                    <strong style={styles.cardLabel}>{card.label}</strong>
                    <span
                      style={{
                        ...styles.cardStatus,
                        color: badgeTone(card.status),
                        borderColor: badgeTone(card.status),
                      }}
                    >
                      {card.status}
                    </span>
                  </div>
                  <p style={styles.cardDetail}>{card.detail}</p>
                </article>
              ))
            )}
          </div>
        </section>
      </main>
    </div>
  );
}

const styles = {
  page: {
    minHeight: "100vh",
    position: "relative",
    overflow: "hidden",
    padding: "24px",
    color: palette.ink,
    background: `linear-gradient(130deg, ${palette.bgA}, ${palette.bgB})`,
    fontFamily: '"Trebuchet MS", "Segoe UI", sans-serif',
  },
  backdrop: {
    position: "absolute",
    inset: -120,
    background:
      "radial-gradient(circle at 15% 20%, rgba(0,122,90,0.14), transparent 40%), radial-gradient(circle at 85% 80%, rgba(0,74,173,0.12), transparent 42%)",
    pointerEvents: "none",
  },
  header: {
    position: "relative",
    margin: "0 auto 20px auto",
    maxWidth: 1120,
  },
  title: {
    margin: 0,
    letterSpacing: 0.6,
  },
  subtitle: {
    margin: "8px 0 14px",
    opacity: 0.85,
  },
  metaRow: {
    display: "flex",
    gap: 12,
    flexWrap: "wrap",
  },
  modePill: {
    padding: "6px 10px",
    border: `1px solid ${palette.accent}`,
    borderRadius: 999,
    color: palette.accent,
    fontWeight: 700,
    background: "rgba(255,255,255,0.65)",
  },
  correlation: {
    padding: "6px 10px",
    border: "1px dashed #5f6b7b",
    borderRadius: 999,
    background: "rgba(255,255,255,0.65)",
  },
  grid: {
    position: "relative",
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
    gap: 14,
    maxWidth: 1120,
    margin: "0 auto",
  },
  panel: {
    background: palette.panel,
    border: "1px solid rgba(31,43,61,0.12)",
    borderRadius: 16,
    boxShadow: "0 8px 24px rgba(31,43,61,0.08)",
    padding: 16,
  },
  h2: {
    margin: "0 0 12px 0",
    fontSize: "1.05rem",
  },
  list: {
    display: "grid",
    gap: 10,
  },
  empty: {
    margin: 0,
    opacity: 0.75,
  },
  controlRow: {
    display: "flex",
    justifyContent: "space-between",
    gap: 10,
    border: "1px solid rgba(31,43,61,0.12)",
    borderRadius: 12,
    padding: "10px 12px",
    alignItems: "center",
  },
  controlName: {
    fontWeight: 700,
  },
  controlHelp: {
    fontSize: 12,
    opacity: 0.8,
  },
  controlState: {
    borderWidth: 1,
    borderStyle: "solid",
    borderRadius: 999,
    padding: "4px 9px",
    fontWeight: 700,
    minWidth: 46,
    textAlign: "center",
  },
  cardRow: {
    border: "1px solid rgba(31,43,61,0.12)",
    borderRadius: 12,
    padding: "10px 12px",
  },
  cardTop: {
    display: "flex",
    justifyContent: "space-between",
    gap: 8,
    alignItems: "center",
  },
  cardLabel: {
    fontSize: 14,
  },
  cardStatus: {
    fontSize: 12,
    borderWidth: 1,
    borderStyle: "solid",
    borderRadius: 999,
    padding: "3px 8px",
    fontWeight: 700,
  },
  cardDetail: {
    margin: "8px 0 0",
    opacity: 0.85,
    fontSize: 13,
  },
};
