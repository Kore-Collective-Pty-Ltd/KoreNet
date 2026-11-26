import type { BankRecord } from "../types";

interface Props {
  bank: BankRecord;
  balance?: string;
  status?: "ACTIVE" | "DEGRADED" | "OFFLINE";
}

export function BankCard({ bank, balance, status = "ACTIVE" }: Props) {
  return (
    <div className="bank-card">
      <div className="bank-card-header">
        <span className="bank-name">{bank.name}</span>
        <span className={`status status-${status.toLowerCase()}`}>{status}</span>
      </div>
      <div className="bank-card-body">
        <div className="kv"><span>SWIFT</span><code>{bank.swift}</code></div>
        <div className="kv"><span>KoreVault</span><code>{bank.koreVaultId}</code></div>
        {bank.rails.map((r) => (
          <div className="kv" key={r.type}>
            <span>{r.type}</span>
            <code>{r.code}</code>
          </div>
        ))}
        {balance && <div className="kv"><span>Balance</span><code>{balance}</code></div>}
      </div>
    </div>
  );
}
