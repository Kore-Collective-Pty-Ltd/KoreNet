import { useEffect, useMemo, useState } from "react";
import { BANKS, KNOWN_ACCOUNTS, KNOWN_VAULTS } from "../data/registry";
import {
  LIVE_API_DEFAULT,
  fetchTransactions,
  fetchVaults,
  liveExecutePayment,
  simulateSettlement,
  type LivePaymentResponse,
  type LiveTransaction,
  type VaultInfo,
} from "../engine";
import {
  clearM365Session,
  consumeM365Callback,
  m365LoginUrl,
  type M365Session,
} from "../auth";
import type { SettlementResult } from "../types";

const STEPS = ["ROUTE_RESOLVED", "COMPLIANCE_SCREENED", "VAULT_LOCKED", "SETTLED"];
const CUSTOM = "__custom__";
const NONE = "none";

interface Props {
  defaultFrom?: string;
  defaultTo?: string;
  protocol?: string;
}

type Mode = "new" | "reference" | "live";

interface SearchFilters {
  reference: string;
  koreId: string;
  paymentId: string;
  trn: string;
  bank: string;
  fromBank: string;
  value: string;
  date: string;
}

const EMPTY_FILTERS: SearchFilters = {
  reference: "",
  koreId: "",
  paymentId: "",
  trn: "",
  bank: "",
  fromBank: "",
  value: "",
  date: "",
};

const match = (haystack: string | undefined, needle: string) =>
  !needle || (haystack ?? "").toLowerCase().includes(needle.toLowerCase());

function filterTransactions(txs: LiveTransaction[], f: SearchFilters) {
  return txs.filter(
    (t) =>
      (!f.reference ||
        match(t.paymentId, f.reference) ||
        match(t.trn, f.reference) ||
        match(t.uetr, f.reference)) &&
      match(t.id, f.koreId) &&
      match(t.paymentId, f.paymentId) &&
      match(t.trn, f.trn) &&
      (!f.bank || match(t.bankName, f.bank) || match(t.bankSwift, f.bank)) &&
      match(t.sendingBankCode, f.fromBank) &&
      (!f.value || String(t.amount ?? "") === f.value) &&
      (!f.date || (t.createdAt ?? "").startsWith(f.date)),
  );
}

export function RoutingMap({ defaultFrom = "CHASUS33", defaultTo = "EBILAEAD", protocol }: Props) {
  const [mode, setMode] = useState<Mode>("new");
  const [from, setFrom] = useState(defaultFrom);
  const [to, setTo] = useState(defaultTo);
  const [accountPick, setAccountPick] = useState(KNOWN_ACCOUNTS[0].id);
  const [customAccount, setCustomAccount] = useState("");
  const [reference, setReference] = useState("");
  const [amount, setAmount] = useState("50000000");
  const [collateral, setCollateral] = useState("52500000");
  const [result, setResult] = useState<SettlementResult | null>(null);
  // Simulation is dev/opt-in only — production must never render KORE-SIM-* tx.
  const SIM_ENABLED =
    import.meta.env.DEV || import.meta.env.VITE_ENABLE_SIM === "1";
  const [running, setRunning] = useState(false);

  // Production session + inventory
  const [apiBase, setApiBase] = useState(LIVE_API_DEFAULT);
  const [session, setSession] = useState<M365Session | null>(() => consumeM365Callback());
  const [manualToken, setManualToken] = useState("");
  const token = session?.token ?? manualToken;
  const [vaults, setVaults] = useState<VaultInfo[]>([]);
  const [vaultError, setVaultError] = useState("");

  // Live-execution fields
  const [sourceVault, setSourceVault] = useState(KNOWN_VAULTS[0].id);
  const [customVault, setCustomVault] = useState("");
  const [currency, setCurrency] = useState("ZAR");
  const [paymentType, setPaymentType] = useState("RTGS");
  const [signers, setSigners] = useState("");
  const [liveResult, setLiveResult] = useState<LivePaymentResponse | null>(null);

  // Settle-by-reference: ledger search
  const [filters, setFilters] = useState<SearchFilters>(EMPTY_FILTERS);
  const [transactions, setTransactions] = useState<LiveTransaction[]>([]);
  const [searched, setSearched] = useState(false);
  const [selectedTx, setSelectedTx] = useState<LiveTransaction | null>(null);

  // Live vault inventory — production sources only; non-zero balances plus
  // infinity accounts always listed.
  useEffect(() => {
    if (!token.trim() || (mode !== "live" && mode !== "reference")) return;
    let cancelled = false;
    fetchVaults(apiBase, token)
      .then(({ status, vaults: v }) => {
        if (cancelled) return;
        if (status >= 200 && status < 300) {
          setVaults(v);
          setVaultError("");
        } else {
          setVaultError(`vault list HTTP ${status}`);
        }
      })
      .catch((e) => !cancelled && setVaultError(String(e)));
    return () => {
      cancelled = true;
    };
  }, [token, apiBase, mode]);

  const productionVaults = useMemo(() => {
    const seen = new Set<string>();
    const list: { id: string; label: string }[] = [];
    for (const v of vaults) {
      const funded = (v.balance ?? 0) !== 0;
      const infinity = `${v.vaultId} ${v.vaultName ?? ""}`
        .toLowerCase()
        .includes("infinity");
      if (!funded && !infinity) continue;
      if (seen.has(v.vaultId)) continue;
      seen.add(v.vaultId);
      list.push({
        id: v.vaultId,
        label: `${v.vaultName || v.vaultId} — ${v.balance ?? "?"} ${v.currency ?? ""}`.trim(),
      });
    }
    for (const v of KNOWN_VAULTS) {
      if (seen.has(v.id)) continue;
      seen.add(v.id);
      list.push(v);
    }
    return list;
  }, [vaults]);

  const destinationOptions = useMemo(
    () => ({
      accounts: KNOWN_ACCOUNTS,
      vaults: productionVaults,
    }),
    [productionVaults],
  );

  const beneficiary =
    accountPick === CUSTOM
      ? customAccount.trim() || undefined
      : accountPick === NONE
        ? undefined
        : accountPick;

  const effectiveVault =
    sourceVault === CUSTOM ? customVault.trim() : sourceVault;

  const runLive = async () => {
    setRunning(true);
    setLiveResult(null);
    try {
      setLiveResult(
        await liveExecutePayment(apiBase, token, {
          sourceVaultId: effectiveVault,
          beneficiaryName:
            KNOWN_ACCOUNTS.find((a) => a.id === beneficiary)?.label ??
            productionVaults.find((v) => v.id === beneficiary)?.label ??
            beneficiary ??
            "",
          beneficiaryAccount: beneficiary ?? "",
          amount: Number(amount),
          currency,
          paymentType,
          reference: reference || undefined,
          signers: signers.split(",").map((s) => s.trim()).filter(Boolean),
        }),
      );
    } catch (err) {
      setLiveResult({
        status: 0,
        body: err instanceof Error ? err.message : String(err),
      });
    }
    setRunning(false);
  };

  const runSearch = async () => {
    setRunning(true);
    setSelectedTx(null);
    setLiveResult(null);
    try {
      const { transactions: txs } = await fetchTransactions(apiBase, token);
      setTransactions(txs);
      setSearched(true);
    } catch {
      setTransactions([]);
      setSearched(true);
    }
    setRunning(false);
  };

  const searchResults = useMemo(
    () => filterTransactions(transactions, filters),
    [transactions, filters],
  );

  const runSettle = async () => {
    if (!selectedTx?.paymentId) return;
    setRunning(true);
    setLiveResult(null);
    try {
      setLiveResult(
        await liveExecutePayment(apiBase, token, {
          sourceVaultId: effectiveVault,
          beneficiaryName:
            KNOWN_ACCOUNTS.find((a) => a.id === beneficiary)?.label ??
            productionVaults.find((v) => v.id === beneficiary)?.label ??
            selectedTx.bankName ??
            beneficiary ??
            "",
          beneficiaryAccount: beneficiary ?? selectedTx.accountNumber ?? "",
          amount: selectedTx.amount ?? 0,
          currency: selectedTx.currency ?? currency,
          paymentType,
          reference: selectedTx.paymentId,
          signers: signers.split(",").map((s) => s.trim()).filter(Boolean),
        }),
      );
    } catch (err) {
      setLiveResult({
        status: 0,
        body: err instanceof Error ? err.message : String(err),
      });
    }
    setRunning(false);
  };

  const run = async () => {
    setRunning(true);
    setResult(
      await simulateSettlement(
        from,
        to,
        Number(amount),
        Number(collateral),
        beneficiary,
        undefined,
      ),
    );
    setRunning(false);
  };

  const completedSteps = new Set(result?.events.map((e) => e.step) ?? []);
  const beneficiaryLabel =
    beneficiary &&
    (KNOWN_ACCOUNTS.find((a) => a.id === beneficiary)?.label ??
      productionVaults.find((v) => v.id === beneficiary)?.label ??
      beneficiary);

  const authBlock = session ? (
    <div className="m365-session">
      <span>
        Signed in as <strong>{session.email || "M365 user"}</strong>
      </span>
      <button onClick={() => { clearM365Session(); setSession(null); }}>
        Sign out
      </button>
    </div>
  ) : (
    <>
      <button
        className="m365-login"
        onClick={() => {
          window.location.href = m365LoginUrl(apiBase, window.location.href.split("#")[0]);
        }}
      >
        Sign in with Microsoft 365
      </button>
      <label>
        Or paste bearer token (TransfersWrite)
        <input
          type="password"
          value={manualToken}
          onChange={(e) => setManualToken(e.target.value)}
          placeholder="eyJhbGciOi…"
        />
      </label>
    </>
  );

  const vaultSelect = (
    <label>
      Source vault (production)
      <select
        value={sourceVault}
        onChange={(e) => {
          if (e.target.value !== CUSTOM) setCustomVault("");
          setSourceVault(e.target.value);
        }}
      >
        {productionVaults.map((v) => (
          <option key={v.id} value={v.id}>{v.label}</option>
        ))}
        <option value={CUSTOM}>Custom vault id…</option>
      </select>
      {sourceVault === CUSTOM && (
        <input
          value={customVault}
          onChange={(e) => setCustomVault(e.target.value)}
          placeholder="KORE-VLT-…"
        />
      )}
      {vaultError && <span className="vault-error">inventory: {vaultError} — presets shown</span>}
    </label>
  );

  const beneficiarySelect = (
    <label>
      Beneficiary
      <select value={accountPick} onChange={(e) => setAccountPick(e.target.value)}>
        <optgroup label="Accounts">
          {destinationOptions.accounts.map((a) => (
            <option key={a.id} value={a.id}>{a.label}</option>
          ))}
        </optgroup>
        <optgroup label="Vaults">
          {destinationOptions.vaults.map((v) => (
            <option key={v.id} value={v.id}>{v.label}</option>
          ))}
        </optgroup>
        <option value={CUSTOM}>Custom…</option>
      </select>
      {accountPick === CUSTOM && (
        <input
          value={customAccount}
          onChange={(e) => setCustomAccount(e.target.value)}
          placeholder="account name/number or vault id"
        />
      )}
    </label>
  );

  const filterField = (
    key: keyof SearchFilters,
    label: string,
    placeholder = "",
    type = "text",
  ) => (
    <label key={key}>
      {label}
      <input
        type={type}
        value={filters[key]}
        onChange={(e) => setFilters({ ...filters, [key]: e.target.value })}
        placeholder={placeholder}
      />
    </label>
  );

  return (
    <div className="routing-map">
      <div className="mode-toggle">
        <button
          className={mode === "new" ? "active" : ""}
          onClick={() => setMode("new")}
        >
          Simulate Route
        </button>
        <button
          className={mode === "reference" ? "active" : ""}
          onClick={() => setMode("reference")}
        >
          Settle by Reference
        </button>
        <button
          className={mode === "live" ? "active live" : "live"}
          onClick={() => setMode("live")}
        >
          New Payment — LIVE
        </button>
      </div>

      {mode === "live" && (
        <div className="routing-controls">
          <label>
            API base
            <input value={apiBase} onChange={(e) => setApiBase(e.target.value)} />
          </label>
          {authBlock}
          {vaultSelect}
          {beneficiarySelect}
          <label>
            Amount
            <input value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" />
          </label>
          <label>
            Currency
            <input value={currency} onChange={(e) => setCurrency(e.target.value)} />
          </label>
          <label>
            Payment type
            <select value={paymentType} onChange={(e) => setPaymentType(e.target.value)}>
              <option>RTGS</option>
              <option>EFT</option>
              <option>RTC</option>
            </select>
          </label>
          <label>
            Reference
            <input
              value={reference}
              onChange={(e) => setReference(e.target.value)}
              placeholder="optional"
            />
          </label>
          <label>
            Signers (comma-separated)
            <input
              value={signers}
              onChange={(e) => setSigners(e.target.value)}
              placeholder="optional"
            />
          </label>
          <button
            className="live-exec"
            onClick={runLive}
            disabled={running || !token.trim() || !beneficiary || Number(amount) <= 0 || !effectiveVault}
          >
            {running ? "Executing…" : "EXECUTE PAYMENT"}
          </button>
        </div>
      )}

      {mode === "reference" && (
        <div className="routing-controls">
          <label>
            API base
            <input value={apiBase} onChange={(e) => setApiBase(e.target.value)} />
          </label>
          {authBlock}
          <fieldset className="tx-search">
            <legend>Find payment — all fields optional</legend>
            <div className="search-grid">
              {filterField("reference", "Reference", "payment ref / trn / uetr")}
              {filterField("koreId", "Kore ID", "transaction id")}
              {filterField("paymentId", "Payment ID", "KORE-TXN-…")}
              {filterField("trn", "TRN", "STTL-…")}
              {filterField("bank", "Bank", "name or SWIFT")}
              {filterField("fromBank", "From bank", "sending bank code")}
              {filterField("value", "Value", "exact amount")}
              {filterField("date", "Date", "", "date")}
            </div>
            <button onClick={runSearch} disabled={running || !token.trim()}>
              {running ? "Searching…" : "Search ledger"}
            </button>
          </fieldset>

          {searched && (
            <div className="tx-results">
              <div className="tx-results-head">
                {searchResults.length} match{searchResults.length === 1 ? "" : "es"}
                {transactions.length > 0 && ` of ${transactions.length} ledger rows`}
              </div>
              <table className="tx-table">
                <thead>
                  <tr>
                    <th>Payment ID</th><th>TRN</th><th>Amount</th>
                    <th>Bank</th><th>Status</th><th>Created</th>
                  </tr>
                </thead>
                <tbody>
                  {searchResults.slice(0, 50).map((t) => (
                    <tr
                      key={t.id}
                      className={selectedTx?.id === t.id ? "selected" : ""}
                      onClick={() => setSelectedTx(t)}
                    >
                      <td><code>{t.paymentId ?? t.id.slice(0, 8)}</code></td>
                      <td><code>{t.trn ?? "—"}</code></td>
                      <td>{t.amount?.toLocaleString()} {t.currency}</td>
                      <td>{t.bankName ?? t.bankSwift ?? "—"}</td>
                      <td>{t.status}</td>
                      <td>{t.createdAt?.slice(0, 10)}</td>
                    </tr>
                  ))}
                  {searchResults.length === 0 && (
                    <tr><td colSpan={6}>no matching transactions</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          )}

          {selectedTx && (
            <fieldset className="tx-settle">
              <legend>
                Settle <code>{selectedTx.paymentId}</code>
                {selectedTrailer(selectedTx)}
              </legend>
              {vaultSelect}
              {beneficiarySelect}
              <label>
                Payment type
                <select value={paymentType} onChange={(e) => setPaymentType(e.target.value)}>
                  <option>RTGS</option>
                  <option>EFT</option>
                  <option>RTC</option>
                </select>
              </label>
              <label>
                Signers (comma-separated)
                <input
                  value={signers}
                  onChange={(e) => setSigners(e.target.value)}
                  placeholder="optional"
                />
              </label>
              <button
                className="live-exec"
                onClick={runSettle}
                disabled={running || !token.trim() || !effectiveVault || (selectedTx.amount ?? 0) <= 0}
              >
                {running ? "Settling…" : "SETTLE PAYMENT"}
              </button>
            </fieldset>
          )}
        </div>
      )}

      {mode === "new" && (
        <div className="routing-controls">
          <label>
            From
            <select value={from} onChange={(e) => setFrom(e.target.value)}>
              {BANKS.map((b) => (
                <option key={b.swift} value={b.swift}>{b.swift} — {b.name}</option>
              ))}
            </select>
          </label>
          <label>
            To
            <select value={to} onChange={(e) => setTo(e.target.value)}>
              {BANKS.map((b) => (
                <option key={b.swift} value={b.swift}>{b.swift} — {b.name}</option>
              ))}
            </select>
          </label>
          <label>
            Destination account
            <select value={accountPick} onChange={(e) => setAccountPick(e.target.value)}>
              {KNOWN_ACCOUNTS.map((a) => (
                <option key={a.id} value={a.id}>{a.label}</option>
              ))}
              <option value={NONE}>— none —</option>
              <option value={CUSTOM}>Custom…</option>
            </select>
          </label>
          {accountPick === CUSTOM && (
            <label>
              Account name/number
              <input
                value={customAccount}
                onChange={(e) => setCustomAccount(e.target.value)}
                placeholder="e.g. ACME-LLC-001"
              />
            </label>
          )}
          <label>
            Amount
            <input value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" />
          </label>
          <label>
            Collateral (USDC)
            <input value={collateral} onChange={(e) => setCollateral(e.target.value)} inputMode="decimal" />
          </label>
          <button onClick={run} disabled={running} hidden={!SIM_ENABLED}>
            {running ? "Settling…" : "Simulate Settlement"}
          </button>
        </div>
      )}

      {liveResult && (
        <div className={`tx-result ${liveResult.status >= 200 && liveResult.status < 300 ? "ok" : "fail"}`}>
          <div className="kv"><span>live response</span><code>HTTP {liveResult.status}</code></div>
          <pre className="live-body">{JSON.stringify(liveResult.body, null, 2)}</pre>
        </div>
      )}
      {protocol && <div className="routing-protocol">Protocol: {protocol}</div>}

      <div className="route-path">
        <span className="route-node">{from}</span>
        <span className="route-arrow">→</span>
        <span className="route-node route-router">KoreNet Router</span>
        <span className="route-arrow">→</span>
        <span className="route-node">{to}</span>
        {beneficiaryLabel && (
          <>
            <span className="route-arrow">→</span>
            <span className="route-node route-account">{beneficiaryLabel}</span>
          </>
        )}
      </div>

      <div className="pipeline">
        {STEPS.map((step) => (
          <div
            key={step}
            className={`pipeline-step ${completedSteps.has(step) ? "done" : ""} ${
              result?.state === "FAILED" && !completedSteps.has(step) ? "skipped" : ""
            }`}
          >
            {step}
          </div>
        ))}
      </div>

      {result && (
        <div className={`tx-result ${result.state === "SETTLED" ? "ok" : "fail"}`}>
          <div className="kv"><span>tx_id</span><code>{result.txId}</code></div>
          {result.paymentReference && (
            <div className="kv"><span>reference</span><code>{result.paymentReference}</code></div>
          )}
          {result.beneficiaryAccount && (
            <div className="kv"><span>account</span><code>{result.beneficiaryAccount}</code></div>
          )}
          <div className="kv"><span>state</span><code>{result.state}</code></div>
          <div className="kv"><span>fee</span><code>{result.fee}</code></div>
          <div className="kv"><span>latency</span><code>{result.latencyMs.toFixed(3)} ms</code></div>
          {result.failureReason && (
            <div className="kv"><span>failure</span><code>{result.failureReason}</code></div>
          )}
          <ul className="event-log">
            {result.events.map((e, i) => (
              <li key={i}><code>{e.step}</code>{e.detail ? ` — ${e.detail}` : ""}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function selectedTrailer(t: LiveTransaction) {
  const bits = [
    t.amount != null ? `${t.amount.toLocaleString()} ${t.currency ?? ""}` : null,
    t.status,
  ].filter(Boolean);
  return bits.length ? ` — ${bits.join(" · ")}` : "";
}
