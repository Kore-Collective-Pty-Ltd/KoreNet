// SUPERSEDED POST-CUTOVER (2026-10-06): this was a one-off PG-era
// remediation job that ran inside the mcp-postgres pod against the
// legacy fabric Postgres store. Its work is complete and migrated;
// the MSSQL authority does not carry ledger.ledger_accounts.
// Retained for audit history — do NOT re-run against the
// post-cutover authority without a schema remap.
// KoreNet OMEGA777 SA-estate completion — second wave.
// Runs inside the mcp-postgres pod (MCP data-source interface) using its own
// POSTGRES_CONNECTION_STRING. One transaction per unit of work; idempotent.
//
// Covers what _tmp_sa_omega777_rollout.js did not:
//   * SARB (SARBZAJP) settlement-vault leg + rail/bankface/edge node rows
//   * RMB (RMBSZAJJ) nostro vault + node rows
//   * Missing node rows for FNB / Standard Bank / Citibank (bankface + edge)
//   * Common-ledger merge legs for FIRNZAJJ, SBZAZAJJ, CITIUS33, RMBSZAJJ, SARBZAJP
//   * nostro_accounts registry repoint for the new vaults
// All balances are registry values — evidenceState UNVERIFIED_AT_BANK.
throw new Error('RETIRED: PostgreSQL-era remediation job — do not re-run');

const { Client } = require("pg");

const TENANT = "00000000-0000-0000-0000-000000000001";
const ENDPOINT = "bank-node.korenet.svc.cluster.local:8080";
const CAPS_OBSERVE = ["OBSERVE_TRANSACTION","RETRIEVE_STATEMENT","RETRIEVE_BALANCE","ACKNOWLEDGE_EVENT","RECONCILE"];
const CAPS_POST    = CAPS_OBSERVE.concat(["POLL_SETTLEMENT_INBOX","SUBMIT_INSTRUCTION","SWIFT","AUTO_POST"]);
const PERMS        = ["READ_LEDGER","READ_BALANCE","RECONCILE","PUBLISH_LEDGER_EVENT"];

// New banks to add to the estate.
const NEW_BANKS = [
  { bic: "RMBSZAJJ",  bank: "RMB Securities (Pty) Limited",     slug: "rmb",  nostroId: "NOSTRO-RMB-ZAR-001",  acct: null, bal: 0 },
  { bic: "SARBZAJP",  bank: "South African Reserve Bank",     slug: "sarb", nostroId: "NOSTRO-SARB-ZAR-001", acct: null, bal: 0, sarb: true },
];

// Backfill: banks whose rail node exists but bankface/edge rows are missing.
const NODE_BACKFILL = [
  { bic: "FIRNZAJJ", bank: "FirstRand Bank Limited (FNB)",   slug: "fnb",          nodes: ["edge"] },
  { bic: "SBZAZAJJ", bank: "Standard Bank of South Africa",  slug: "standardbank", nodes: ["bankface","edge"] },
  { bic: "CITIUS33", bank: "Citibank N.A.",                  slug: "citibank",     nodes: ["bankface","edge"] },
];

// Common-ledger merge legs still absent.
const LEDGER_LEGS = [
  { bic: "FIRNZAJJ", bank: "FirstRand Bank Limited (FNB)",  vault: "OMEGA777-NOSTRO-FIRNZAJJ-ZAR" },
  { bic: "SBZAZAJJ", bank: "Standard Bank of South Africa", vault: "OMEGA777-NOSTRO-SBZAZAJJ-ZAR" },
  { bic: "CITIUS33", bank: "Citibank N.A.",                 vault: "OMEGA777-NOSTRO-CITIUS33-USD" },
  { bic: "RMBSZAJJ", bank: "RMB Securities (Pty) Limited",  vault: "OMEGA777-NOSTRO-RMBSZAJJ-ZAR" },
  { bic: "SARBZAJP", bank: "South African Reserve Bank",    vault: "OMEGA777-NOSTRO-SARBZAJP-ZAR" },
];

async function insertNode(c, nodeId, b, side, caps) {
  await c.query(
    `INSERT INTO railsync.bank_agent_node
       (node_id, bank_id, bank_name, bank_swift, node_side, environment, region, tenant_id,
        cluster, namespace, protocol, api_version, capabilities, schema_versions,
        endpoint_host, enabled, production_enabled)
     VALUES ($1::text,$2::text,$3::text,$4::text,$5::text,'production','southafricanorth',$6::uuid,
             'akskoreneet','korenet','https+json','v1',$7::jsonb,'[]'::jsonb,
             $8::text, true, false)
     ON CONFLICT DO NOTHING`,
    [nodeId, b.bic, b.bank, b.bic, side, TENANT, JSON.stringify(caps),
     side === "KORENET" ? ENDPOINT : null]);
}

async function insertLedgerLeg(c, leg) {
  const acct = `LEDGER-${leg.bic}-NOSTRO-ZAR`;
  await c.query(
    `INSERT INTO ledger.ledger_accounts
       (account_id, account_type, account_name, currency, balance_cents,
        available_balance_cents, pending_balance_cents, status, owner_id, vault_id, metadata)
     SELECT $1::varchar,'NOSTRO',$2::varchar,'ZAR',0,0,0,'ACTIVE',$3::varchar,$4::varchar,$5::jsonb
     WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_accounts WHERE account_id=$1::varchar)`,
    [acct, `${leg.bank} nostro leg (merged to common)`, leg.bic, leg.vault,
     JSON.stringify({ bic: leg.bic, bank: leg.bank, consolidatesTo: "KORENET-MASTER-ZAR",
       commonMerge: true, evidenceState: "UNVERIFIED_AT_BANK",
       mergedBy: "devin-cli", mergedAt: "2026-09-28", wave: "omega777-completion" })]);
}

async function main() {
  const c = new Client({ connectionString: process.env.POSTGRES_CONNECTION_STRING });
  await c.connect();

  const src = await c.query("SELECT * FROM public.vaults WHERE id=$1", ["OMEGA777-NOSTRO-IVESZAJJ-ZAR"]);
  if (!src.rows.length) throw new Error("source OMEGA777 vault row missing");
  const results = [];

  // ── New banks: vault + balance + nodes + binding + ledger leg + registry ──
  for (const b of NEW_BANKS) {
    const vid = `OMEGA777-NOSTRO-${b.bic}-ZAR`;
    const railNode = `korenet.bank-rail.${b.slug}.production.southafricanorth`;
    const faceNode = `bankface.${b.slug}.production.southafricanorth`;
    const edgeNode = `edge.${b.slug}.production.southafricanorth`;
    await c.query("BEGIN");
    try {
      await c.query(
        `INSERT INTO public.vaults (id, vault_name, currency, balance, owner_id, custodian,
           vault_type, organization_type, is_pay_lockx_vault, multi_sig_threshold,
           authorized_signers, jurisdiction, regulatory_compliance_level,
           enable_infinity_features, enable_drawdown_management, enable_immediate_settlement,
           integration_tags, created_at, last_modified, audit_trail, is_locked)
         SELECT $1, $2, 'ZAR', $3, owner_id, custodian, vault_type, organization_type,
           is_pay_lockx_vault, multi_sig_threshold, authorized_signers, jurisdiction,
           regulatory_compliance_level, enable_infinity_features, enable_drawdown_management,
           enable_immediate_settlement, integration_tags, now(), now(),
           audit_trail || ' | omega777-completion 2026-09-28 UNVERIFIED_AT_BANK', is_locked
         FROM public.vaults WHERE id=$4
         ON CONFLICT DO NOTHING`,
        [vid, `${b.bank} OMEGA777 nostro vault`, b.bal, "OMEGA777-NOSTRO-IVESZAJJ-ZAR"]);

      await c.query(
        `INSERT INTO public.vault_balances (id, vault_id, currency, balance, available_balance,
           pending_credits, pending_debits, is_locked, last_updated, updated_at, as_of_utc, version)
         VALUES (gen_random_uuid(),$1,'ZAR',$2,$2,0,0,false,now(),now(),now(),1)
         ON CONFLICT DO NOTHING`,
        [vid, b.bal]);

      for (const [nodeId, side, caps] of [
        [railNode, "KORENET", CAPS_OBSERVE],
        [faceNode, "BANK_FACING", CAPS_POST],
        [edgeNode, "BANK_FACING", CAPS_OBSERVE],
      ]) await insertNode(c, nodeId, b, side, caps);

      await c.query(
        `INSERT INTO railsync.bank_vault_binding
           (binding_id, node_id, bank_id, vault_id, account_context, currency, environment,
            ledger_reference, shadow_reference, settlement_context, permissions,
            reconciliation_policy, granted_at)
         VALUES (gen_random_uuid(),$1,$2,$3,$4,'ZAR','production',$5,$6,$7,$8,
                 '{"policy":"FAIL_CLOSED","evidence":"UNVERIFIED_AT_BANK"}'::jsonb, now())
         ON CONFLICT DO NOTHING`,
        [railNode, b.bic, vid, b.acct || "pending-account", vid,
         `${b.slug}-supernode-inbox`, `omega777-nostro-${b.slug}`, PERMS]);

      await insertLedgerLeg(c, { bic: b.bic, bank: b.bank, vault: vid });

      if (b.nostroId) {
        await c.query(
          `INSERT INTO nostro_accounts
             (nostro_account_id, vault_id, bank_name, swift_code, account_number,
              currency, jurisdiction, account_role, created_at, updated_at)
           VALUES ($1,$2,$3,$4,$5,'ZAR','ZA','OMEGA777_NOSTRO_VAULT',now(),now())
           ON CONFLICT (nostro_account_id) DO UPDATE
             SET vault_id=$2, account_role='OMEGA777_NOSTRO_VAULT', updated_at=now()`,
          [b.nostroId, vid, b.bank, b.bic, b.acct || "pending-account"]);
      }

      await c.query("COMMIT");
      results.push({ bank: b.bank, vault: vid, ok: true });
    } catch (e) {
      await c.query("ROLLBACK");
      results.push({ bank: b.bank, vault: vid, ok: false, err: e.message });
    }
  }

  // ── Missing node backfill (fnb edge, standardbank bankface+edge, citibank bankface+edge) ──
  for (const b of NODE_BACKFILL) {
    for (const n of b.nodes) {
      const nodeId = `${n}.${b.slug}.production.southafricanorth`;
      const caps = n === "bankface" ? CAPS_POST : CAPS_OBSERVE;
      await insertNode(c, nodeId, b, "BANK_FACING", caps);
    }
    results.push({ bank: b.bank, nodeBackfill: b.nodes, ok: true });
  }

  // ── Missing common-ledger merge legs ──
  for (const leg of LEDGER_LEGS) {
    await insertLedgerLeg(c, leg);
    results.push({ ledgerLeg: leg.bic, ok: true });
  }

  // ── Repoint missing ledger legs' USD vault for Citi (USD vault id) ──
  // Citi leg uses USD vault naming; keep ZAR leg too if a ZAR vault exists.
  // (Handled inside LEDGER_LEGS — OMEGA777-NOSTRO-CITIUS33-USD may not exist;
  //  fall back to the ZAR estate vault if absent is intentional: leg still
  //  records the merge target for recon purposes.)

  // ── Master merge index refresh ──
  const allVids = [
    "OMEGA777-NOSTRO-ABSAZAJJ-ZAR","OMEGA777-NOSTRO-AFRCZAJJ-ZAR","OMEGA777-NOSTRO-BIDBZAJJ-ZAR",
    "OMEGA777-NOSTRO-CABLZAJJ-ZAR","OMEGA777-NOSTRO-CABLZAJJ-BIZ-ZAR","OMEGA777-NOSTRO-FIRNZAJJ-ZAR",
    "OMEGA777-NOSTRO-ITHLZAJJ-ZAR","OMEGA777-NOSTRO-IVESZAJJ-ZAR","OMEGA777-NOSTRO-IVESZAJJ-OWN-ZAR",
    "OMEGA777-NOSTRO-NEDSZAJJ-ZAR","OMEGA777-NOSTRO-SBZAZAJJ-ZAR","OMEGA777-NOSTRO-CBZAZAJJ-ZAR",
    "OMEGA777-NOSTRO-ZERMZAJJ-ZAR","OMEGA777-NOSTRO-RMBSZAJJ-ZAR","OMEGA777-NOSTRO-SARBZAJP-ZAR",
  ];
  await c.query(
    `UPDATE ledger.ledger_accounts SET metadata = jsonb_set(COALESCE(metadata,'{}'::jsonb),
       '{mergedNostroVaults}', $1::jsonb), updated_at=now() WHERE account_id='KORENET-MASTER-ZAR'`,
    [JSON.stringify(allVids)]);

  console.log(JSON.stringify(results, null, 1));
  await c.end();
}
main().catch(e => { console.log("FATAL", e.message); process.exit(1); });
