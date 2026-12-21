import { BANKS, DECLARED_STATS, REGION_LABELS } from "../data/registry";
import { BankCard } from "./BankCard";
import { RoutingMap } from "./RoutingMap";

export function BankIntegrationDashboard() {
  const regions = [...new Set(BANKS.map((b) => b.region))];

  return (
    <div className="dashboard">
      <header className="dashboard-header">
        <h1>KoreNet Quantum — Bank Integration</h1>
      </header>

      <section className="stats-bar">
        <div className="stat"><span>Declared banks</span><strong>{DECLARED_STATS.integratedBanks.toLocaleString()}</strong></div>
        <div className="stat"><span>Declared TVL</span><strong>{DECLARED_STATS.totalValueLocked}</strong></div>
        <div className="stat"><span>Protocol</span><strong>{DECLARED_STATS.protocol}</strong></div>
        <div className="stat"><span>Min collateral</span><strong>{DECLARED_STATS.collateralRatio}</strong></div>
        <div className="stat"><span>Fee</span><strong>{DECLARED_STATS.feeBps}</strong></div>
      </section>

      <section>
        <h2>Route & Settlement</h2>
        <RoutingMap
          defaultFrom="BOFAUS3N"
          defaultTo="EBILAEAD"
          protocol={DECLARED_STATS.protocol}
        />
      </section>

      {regions.map((region) => (
        <section key={region}>
          <h2>{REGION_LABELS[region] ?? region}</h2>
          <div className="bank-grid">
            {BANKS.filter((b) => b.region === region).map((b) => (
              <BankCard key={b.swift} bank={b} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
