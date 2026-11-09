// SUPERSEDED POST-CUTOVER (2026-10-06): this was a one-off PG-era
// remediation job that ran inside the mcp-postgres pod against the
// legacy fabric Postgres store. Its work is complete and migrated;
// the MSSQL authority does not carry ledger.ledger_accounts.
// Retained for audit history — do NOT re-run against the
// post-cutover authority without a schema remap.
// KoreNet OMEGA777 US-estate nostro materialisation — ALLOC-178 (Joy Hughes, 2B USD).
// Runs inside the mcp-postgres pod (MCP data-source interface) using its own
// POSTGRES_CONNECTION_STRING. One transaction per unit of work; idempotent.
//
// Owner directive 2026-10-02:
//   * KoreNet corporate-treasury sovereign nostro at Citibank
//     (OMEGA777-NOSTRO-CITIUS33-USD, acct 10958274)
//   * Goldman Sachs nostro held at Citibank (OMEGA777-NOSTRO-CITIUS33-GS-USD)
//     — the nostro Joy's vault pairs against
//   * KoreNet sovereign nostro held at Goldman Sachs
//     (OMEGA777-NOSTRO-GSLTUS33-USD — Joy's receiving vault)
//   * GS nostro mirror on KoreNet books (OMEGA777-NOSTRO-GS-MIRROR-USD)
//   * Common-ledger merge legs consolidating to KORENET-MASTER-USD
//   * Disburse ALLOC-178 (restated 2,000,000,000 USD) to Joy's nostro vault
//   * Joint escrow vault CSRB-USD-ALLOC-178-ESCROW funded from Joy's vault,
//     escrow row + customer-visible subledger entry
// All balances are internal ledger positions — every row carries
// evidenceState UNVERIFIED_AT_BANK; escrow is INTERNAL (no bank credit).
throw new Error('RETIRED: PostgreSQL-era remediation job — do not re-run');

const { Client } = require("pg");
const crypto = require("crypto");

const TENANT = "00000000-0000-0000-0000-000000000001";
const ENDPOINT = "bank-node.korenet.svc.cluster.local:8080";
const CAPS_OBSERVE = ["OBSERVE_TRANSACTION","RETRIEVE_STATEMENT","RETRIEVE_BALANCE","ACKNOWLEDGE_EVENT","RECONCILE"];
const CAPS_POST    = CAPS_OBSERVE.concat(["POLL_SETTLEMENT_INBOX","SUBMIT_INSTRUCTION","SWIFT","AUTO_POST"]);
const PERMS        = ["READ_LEDGER","READ_BALANCE","RECONCILE","PUBLISH_LEDGER_EVENT"];

const ALLOC_VAULT   = "CSRB-USD-ALLOC-178";
const JOY_VAULT     = "OMEGA777-NOSTRO-GSLTUS33-USD";
const ESCROW_VAULT  = "CSRB-USD-ALLOC-178-ESCROW";
const DISBURSE_USD  = 2000000000;          // 2,000,000,000 USD (whole units, vaults.balance)
const DISBURSE_CENTS = 200000000000;       // cents for ledger.ledger_entries

const ESCROW_HASH = crypto
  .createHash("sha256")
  .update("JOINT-ESCROW-ALLOC-178-GSLTUS33-JOY-HUGHES-5066060-MANITOBA")
  .digest("hex");
const ESCROW_ID = "0x" + ESCROW_HASH;
const ESCROW_UUID = [
  ESCROW_HASH.slice(0, 8), ESCROW_HASH.slice(8, 12),
  ESCROW_HASH.slice(12, 16), ESCROW_HASH.slice(16, 20), ESCROW_HASH.slice(20, 32),
].join("-");

const NEW_VAULTS = [
  { id: "OMEGA777-NOSTRO-CITIUS33-USD",    name: "Omega777 Nostro Vault - KoreNet Corporate Treasury at Citibank USD", ccy: "USD", owner: "korenet-corporate-treasury", custodian: "KoreNet Custody", bal: 0 },
  { id: "OMEGA777-NOSTRO-CITIUS33-GS-USD", name: "Omega777 Nostro Vault - Goldman Sachs nostro held at Citibank USD", ccy: "USD", owner: "goldman-sachs-bank-usa", custodian: "KoreNet Custody", bal: 0 },
  { id: JOY_VAULT,                          name: "Omega777 Nostro Vault - KoreNet nostro at Goldman Sachs USD (ALLOC-178)", ccy: "USD", owner: "joy-hughes", custodian: "5066060 Manitoba Ltd.", bal: 0 },
  { id: "OMEGA777-NOSTRO-GS-MIRROR-USD",    name: "Omega777 Nostro Mirror - GS nostro on KoreNet books USD", ccy: "USD", owner: "goldman-sachs-bank-usa", custodian: "KoreNet Custody", bal: 0 },
  { id: ESCROW_VAULT,                       name: "Joint Escrow Vault - ALLOC-178 Joy Hughes x KoreNet Sovereign Treasury USD", ccy: "USD", owner: "joint-escrow-alloc-178", custodian: "KoreNet Custody", bal: 0 },
];

const NOSTRO_ROWS = [
  { id: "NOSTRO-CORPTREAS-AT-CITI-USD-001", vault: "OMEGA777-NOSTRO-CITIUS33-USD",    bank: "Citibank, N.A.",           bic: "CITIUS33", acct: "10958274",                        role: "OMEGA777_NOSTRO_VAULT" },
  { id: "NOSTRO-GS-AT-CITI-USD-001",        vault: "OMEGA777-NOSTRO-CITIUS33-GS-USD", bank: "Goldman Sachs Bank USA",   bic: "GSLTUS33", acct: "10958274",                        role: "OMEGA777_NOSTRO_VAULT" },
  { id: "NOSTRO-KORENET-AT-GS-USD-001",     vault: JOY_VAULT,                          bank: "Goldman Sachs Bank USA",   bic: "GSLTUS33", acct: "PENDING-NOSTRO-ACCOUNT-ISSUANCE",  role: "OMEGA777_NOSTRO_VAULT" },
  { id: "NOSTRO-GS-USD-001",                vault: "OMEGA777-NOSTRO-GS-MIRROR-USD",    bank: "Goldman Sachs Bank USA",   bic: "GSLTUS33", acct: "KORENET-VOSTRO-MIRROR",            role: "OMEGA777_NOSTRO_MIRROR" },
];

const PAIRING_ROWS = [
  { id: "PAIR-OMG777-CITI-TREAS-001", vault: "OMEGA777-NOSTRO-CITIUS33-USD",    bank: "Citibank, N.A.",         bic: "CITIUS33", acct: "10958274",                       nostro: "NOSTRO-CORPTREAS-AT-CITI-USD-001" },
  { id: "PAIR-OMG777-CITIXGS-001",             vault: "OMEGA777-NOSTRO-CITIUS33-GS-USD", bank: "Goldman Sachs Bank USA", bic: "GSLTUS33", acct: "10958274",                       nostro: "NOSTRO-GS-AT-CITI-USD-001" },
  { id: "PAIR-OMEGA777-GS-NOSTRO-001",         vault: JOY_VAULT,                          bank: "Goldman Sachs Bank USA", bic: "GSLTUS33", acct: "PENDING-NOSTRO-ACCOUNT-ISSUANCE", nostro: "NOSTRO-KORENET-AT-GS-USD-001" },
  { id: "PAIR-OMG777-GSXGS-MIRROR-001",        vault: "OMEGA777-NOSTRO-GS-MIRROR-USD",    bank: "Goldman Sachs Bank USA", bic: "GSLTUS33", acct: "KORENET-VOSTRO-MIRROR",           nostro: "NOSTRO-GS-USD-001" },
  { id: "PAIR-OMG777-JOYXGS-CITI-001",         vault: JOY_VAULT,                          bank: "Citibank, N.A.",         bic: "CITIUS33", acct: "10958274",                       nostro: "NOSTRO-GS-AT-CITI-USD-001" },
  { id: "PAIR-ESCROW-ALLOC-178-001",           vault: ESCROW_VAULT,                       bank: "Goldman Sachs Bank USA", bic: "GSLTUS33", acct: "JOINT-ESCROW",                    nostro: "" },
];

const LEDGER_LEGS = [
  { acct: "LEDGER-CITIUS33-CORPTREAS-NOSTRO-USD", name: "KoreNet corptreas nostro at Citibank leg (merged to common)", vault: "OMEGA777-NOSTRO-CITIUS33-USD",    bic: "CITIUS33" },
  { acct: "LEDGER-CITIUS33-GSNOSTRO-USD",         name: "GS nostro at Citibank leg (merged to common)",                vault: "OMEGA777-NOSTRO-CITIUS33-GS-USD", bic: "CITIUS33" },
  { acct: "LEDGER-GSLTUS33-NOSTRO-USD",           name: "KoreNet nostro at Goldman Sachs leg (merged to common)",      vault: JOY_VAULT,                          bic: "GSLTUS33" },
  { acct: "LEDGER-GS-MIRROR-NOSTRO-USD",          name: "GS nostro mirror on KoreNet books leg (merged to common)",    vault: "OMEGA777-NOSTRO-GS-MIRROR-USD",    bic: "GSLTUS33" },
  { acct: "LEDGER-ALLOC178-CSRB-USD",             name: "CSRB ALLOC-178 source leg (merged to common)",                vault: ALLOC_VAULT,                        bic: "GSLTUS33" },
  { acct: "LEDGER-ALLOC178-ESCROW-USD",           name: "Joint escrow ALLOC-178 leg (merged to common)",               vault: ESCROW_VAULT,                       bic: "GSLTUS33" },
];

const NODES = [
  { bic: "GSLTUS33", bank: "Goldman Sachs Bank USA", slug: "goldmansachs", nodes: ["rail", "bankface", "edge"] },
];

async function insertVault(c, v) {
  await c.query(
    `INSERT INTO public.vaults (id, vault_name, currency, balance, owner_id, custodian,
       vault_type, organization_type, is_pay_lockx_vault, multi_sig_threshold,
       authorized_signers, jurisdiction, regulatory_compliance_level,
       enable_infinity_features, enable_drawdown_management, enable_immediate_settlement,
       integration_tags, created_at, last_modified, audit_trail, is_locked)
     SELECT $1, $2, $3, $4, $5, $6, vault_type, organization_type,
       is_pay_lockx_vault, multi_sig_threshold, authorized_signers, jurisdiction,
       regulatory_compliance_level, enable_infinity_features, enable_drawdown_management,
       enable_immediate_settlement, integration_tags, now(), now(),
       'omega777-gs-nostro-estate 2026-10-02 UNVERIFIED_AT_BANK', is_locked
     FROM public.vaults WHERE id='CITIUS33_USD_CORRIDOR'
     ON CONFLICT (id) DO NOTHING`,
    [v.id, v.name, v.ccy, v.bal, v.owner, v.custodian]);
  await c.query(
    `INSERT INTO public.vault_balances (id, vault_id, currency, balance, available_balance,
       pending_credits, pending_debits, is_locked, last_updated, updated_at, as_of_utc, version)
     VALUES (gen_random_uuid(),$1,$2,$3,$3,0,0,false,now(),now(),now(),1)
     ON CONFLICT DO NOTHING`,
    [v.id, v.ccy, v.bal]);
}

async function insertPairing(c, p) {
  await c.query(
    `INSERT INTO public."BankAccountPairings"
       ("Id","VaultId","BankName","SwiftCode","AccountNumber","Jurisdiction","IsActive",
        "IsNostroAccount","NostroAccountReference","EscrowEnabled","LedgerSyncEnabled",
        "STPEnabled","IsClientFacing","CreatedAt","LastModified")
     VALUES ($1,$2,$3,$4,$5,'US',true,true,$6,true,true,true,true,now(),now())
     ON CONFLICT ("Id") DO NOTHING`,
    [p.id, p.vault, p.bank, p.bic, p.acct, p.nostro]);
}

async function insertNostro(c, n) {
  await c.query(
    `INSERT INTO nostro_accounts
       (nostro_account_id, vault_id, bank_name, swift_code, account_number,
        currency, jurisdiction, account_role, created_at, updated_at)
     VALUES ($1,$2,$3,$4,$5,'USD','US',$6,now(),now())
     ON CONFLICT (nostro_account_id) DO UPDATE
       SET vault_id=$2, account_role=$6, updated_at=now()`,
    [n.id, n.vault, n.bank, n.bic, n.acct, n.role]);
}

async function insertLedgerLeg(c, leg) {
  await c.query(
    `INSERT INTO ledger.ledger_accounts
       (account_id, account_type, account_name, currency, balance_cents,
        available_balance_cents, pending_balance_cents, status, owner_id, vault_id, metadata)
     SELECT $1::varchar,'NOSTRO',$2::varchar,'USD',0,0,0,'ACTIVE',$3::varchar,$4::varchar,$5::jsonb
     WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_accounts WHERE account_id=$1::varchar)`,
    [leg.acct, leg.name, leg.bic, leg.vault,
     JSON.stringify({ bic: leg.bic, consolidatesTo: "KORENET-MASTER-USD",
       commonMerge: true, evidenceState: "UNVERIFIED_AT_BANK",
       mergedBy: "devin-cli", mergedAt: "2026-10-02", wave: "omega777-gs-nostro" })]);
}

async function insertNode(c, nodeId, b, side, caps) {
  await c.query(
    `INSERT INTO railsync.bank_agent_node
       (node_id, bank_id, bank_name, bank_swift, node_side, environment, region, tenant_id,
        cluster, namespace, protocol, api_version, capabilities, schema_versions,
        endpoint_host, enabled, production_enabled)
     VALUES ($1::text,$2::text,$3::text,$4::text,$5::text,'production','northeurope',$6::uuid,
             'akskoreneet','korenet','https+json','v1',$7::jsonb,'[]'::jsonb,
             $8::text, true, false)
     ON CONFLICT DO NOTHING`,
    [nodeId, b.bic, b.bank, b.bic, side, TENANT, JSON.stringify(caps),
     side === "KORENET" ? ENDPOINT : null]);
}

async function ledgerEntry(c, entryId, acct, type, cents, balAfter, desc, ref, vault) {
  await c.query(
    `INSERT INTO ledger.ledger_entries
       (entry_id, account_id, entry_type, amount_cents, currency, balance_after_cents, description,
        reference_id, vault_id, metadata)
     VALUES ($1::varchar,$2::varchar,$3::varchar,$4::bigint,'USD',$5::bigint,$6::varchar,$7::varchar,$8::varchar,$9::jsonb)
     ON CONFLICT (entry_id) DO NOTHING`,
    [entryId, acct, type, cents, balAfter, desc, ref, vault,
     JSON.stringify({ evidenceState: "INTERNAL_LEDGER_ONLY", wave: "omega777-gs-nostro", directive: "2026-10-02" })]);
}

async function main() {
  const c = new Client({ connectionString: process.env.POSTGRES_CONNECTION_STRING });
  await c.connect();
  const results = [];

  // ── 1. New vaults + balances ──────────────────────────────────────────────
  for (const v of NEW_VAULTS) {
    await c.query("BEGIN");
    try {
      await insertVault(c, v);
      await c.query("COMMIT");
      results.push({ vault: v.id, ok: true });
    } catch (e) { await c.query("ROLLBACK"); results.push({ vault: v.id, ok: false, err: e.message }); }
  }

  // ── 2. Nostro registry + account pairings + ledger legs + nodes ───────────
  for (const n of NOSTRO_ROWS) {
    try { await insertNostro(c, n); results.push({ nostro: n.id, ok: true }); }
    catch (e) { results.push({ nostro: n.id, ok: false, err: e.message }); }
  }
  for (const p of PAIRING_ROWS) {
    try { await insertPairing(c, p); results.push({ pairing: p.id, ok: true }); }
    catch (e) { results.push({ pairing: p.id, ok: false, err: e.message }); }
  }
  for (const leg of LEDGER_LEGS) {
    try { await insertLedgerLeg(c, leg); results.push({ ledgerLeg: leg.acct, ok: true }); }
    catch (e) { results.push({ ledgerLeg: leg.acct, ok: false, err: e.message }); }
  }
  for (const b of NODES) {
    for (const kind of b.nodes) {
      const nodeId = kind === "rail"
        ? `korenet.bank-rail.${b.slug}.production.northeurope`
        : `${kind}.${b.slug}.production.northeurope`;
      const caps = kind === "bankface" ? CAPS_POST : CAPS_OBSERVE;
      try { await insertNode(c, nodeId, b, kind === "rail" ? "KORENET" : "BANK_FACING", caps); results.push({ node: nodeId, ok: true }); }
      catch (e) { results.push({ node: nodeId, ok: false, err: e.message }); }
    }
  }

  // ── 3. Restate ALLOC-178 to 2B USD + disburse to Joy's nostro vault ───────
  await c.query("BEGIN");
  try {
    await c.query(
      `UPDATE public.vaults
         SET balance=$2, owner_id='joy-hughes', custodian='5066060 Manitoba Ltd.',
             vault_name='CSRB USD Allocation 178 - Joy Hughes (2B USD, GS nostro delivery)',
             last_modified=now(),
             audit_trail=audit_trail || ' | restated 2B USD per register v1.12 + GS nostro delivery 2026-10-02'
       WHERE id=$1`, [ALLOC_VAULT, DISBURSE_USD]);
    const done = await c.query("SELECT 1 FROM ledger.ledger_entries WHERE entry_id='ALLOC178-DISB-001-D'");
    const src = await c.query("SELECT balance FROM public.vaults WHERE id=$1 FOR UPDATE", [ALLOC_VAULT]);
    if (!src.rows.length) throw new Error("ALLOC-178 vault missing");
    if (done.rows.length) {
      // Disbursement already posted — reconcile vault to ledger leg truth
      await c.query("UPDATE public.vaults SET balance=0, last_modified=now() WHERE id=$1", [ALLOC_VAULT]);
      await c.query("UPDATE public.vault_balances SET balance=0, available_balance=0, last_updated=now(), updated_at=now() WHERE vault_id=$1", [ALLOC_VAULT]);
      const leg = await c.query("SELECT balance_cents FROM ledger.ledger_accounts WHERE account_id='LEDGER-GSLTUS33-NOSTRO-USD'");
      const legBal = leg.rows.length ? Number(leg.rows[0].balance_cents)/100 : 0;
      await c.query("UPDATE public.vaults SET balance=$2, last_modified=now() WHERE id=$1", [JOY_VAULT, legBal]);
      await c.query("UPDATE public.vault_balances SET balance=$2, available_balance=$2, last_updated=now(), updated_at=now() WHERE vault_id=$1", [JOY_VAULT, legBal]);
      results.push({ disburse: "already posted - vault reconciled to ledger leg", joyVault: legBal, ok: true });
    } else if (Number(src.rows[0].balance) >= DISBURSE_USD) {
      await c.query("UPDATE public.vaults SET balance=balance-$2, last_modified=now() WHERE id=$1", [ALLOC_VAULT, DISBURSE_USD]);
      await c.query("UPDATE public.vaults SET balance=balance+$2, last_modified=now() WHERE id=$1", [JOY_VAULT, DISBURSE_USD]);
      await c.query("UPDATE public.vault_balances SET balance=balance-$2, available_balance=available_balance-$2, last_updated=now(), updated_at=now() WHERE vault_id=$1", [ALLOC_VAULT, DISBURSE_USD]);
      await c.query("UPDATE public.vault_balances SET balance=balance+$2, available_balance=available_balance+$2, last_updated=now(), updated_at=now() WHERE vault_id=$1", [JOY_VAULT, DISBURSE_USD]);
      await ledgerEntry(c, "ALLOC178-RESTATE-001", "LEDGER-ALLOC178-CSRB-USD", "CREDIT", DISBURSE_CENTS, DISBURSE_CENTS, "ALLOC-178 restated to 2B USD per CSRB register v1.12", "ALLOC-178", ALLOC_VAULT);
      await c.query("UPDATE ledger.ledger_accounts SET balance_cents=$2, available_balance_cents=$2, updated_at=now() WHERE account_id=$1", ["LEDGER-ALLOC178-CSRB-USD", DISBURSE_CENTS]);
      await ledgerEntry(c, "ALLOC178-DISB-001-D", "LEDGER-ALLOC178-CSRB-USD",   "DEBIT",  DISBURSE_CENTS, 0, "ALLOC-178 disbursement 2B USD -> OMEGA777-NOSTRO-GSLTUS33-USD (Joy Hughes vault)", "ALLOC-178", ALLOC_VAULT);
      await ledgerEntry(c, "ALLOC178-DISB-001-C", "LEDGER-GSLTUS33-NOSTRO-USD", "CREDIT", DISBURSE_CENTS, DISBURSE_CENTS, "ALLOC-178 disbursement 2B USD credit - KoreNet nostro at GS", "ALLOC-178", JOY_VAULT);
      await c.query("UPDATE ledger.ledger_accounts SET balance_cents=0, available_balance_cents=0, updated_at=now() WHERE account_id=$1", ["LEDGER-ALLOC178-CSRB-USD"]);
      await c.query("UPDATE ledger.ledger_accounts SET balance_cents=$2, available_balance_cents=$2, updated_at=now() WHERE account_id=$1", ["LEDGER-GSLTUS33-NOSTRO-USD", DISBURSE_CENTS]);
      results.push({ disburse: "2B ALLOC-178 -> Joy nostro vault", ok: true });
    } else {
      results.push({ disburse: "skipped - already disbursed", balance: src.rows[0].balance, ok: true });
    }
    await c.query("COMMIT");
  } catch (e) { await c.query("ROLLBACK"); results.push({ disburse: "FAILED", ok: false, err: e.message }); }

  // ── 4. Joint escrow: move 2B from Joy's vault into escrow vault ───────────
  await c.query("BEGIN");
  try {
    const jv = await c.query("SELECT balance FROM public.vaults WHERE id=$1 FOR UPDATE", [JOY_VAULT]);
    const jvBal = jv.rows.length ? Number(jv.rows[0].balance) : 0;
    if (jvBal >= DISBURSE_USD) {
      await c.query("UPDATE public.vaults SET balance=balance-$2, last_modified=now() WHERE id=$1", [JOY_VAULT, DISBURSE_USD]);
      await c.query("UPDATE public.vaults SET balance=balance+$2, last_modified=now() WHERE id=$1", [ESCROW_VAULT, DISBURSE_USD]);
      await c.query("UPDATE public.vault_balances SET balance=balance-$2, available_balance=available_balance-$2, last_updated=now(), updated_at=now() WHERE vault_id=$1", [JOY_VAULT, DISBURSE_USD]);
      await c.query("UPDATE public.vault_balances SET balance=balance+$2, available_balance=available_balance+$2, last_updated=now(), updated_at=now() WHERE vault_id=$1", [ESCROW_VAULT, DISBURSE_USD]);
      await ledgerEntry(c, "ALLOC178-ESCROW-001-D", "LEDGER-GSLTUS33-NOSTRO-USD",  "DEBIT",  DISBURSE_CENTS, 0, "Joint escrow: 2B USD moved from Joy nostro vault into CSRB-USD-ALLOC-178-ESCROW", "JOINT-ESCROW-ALLOC-178", JOY_VAULT);
      await ledgerEntry(c, "ALLOC178-ESCROW-001-C", "LEDGER-ALLOC178-ESCROW-USD", "CREDIT", DISBURSE_CENTS, DISBURSE_CENTS, "Joint escrow: 2B USD held in escrow vault - KoreNet x 5066060 Manitoba Ltd.", "JOINT-ESCROW-ALLOC-178", ESCROW_VAULT);
      await c.query("UPDATE ledger.ledger_accounts SET balance_cents=0, available_balance_cents=0, updated_at=now() WHERE account_id=$1", ["LEDGER-GSLTUS33-NOSTRO-USD"]);
      await c.query("UPDATE ledger.ledger_accounts SET balance_cents=$2, available_balance_cents=$2, updated_at=now() WHERE account_id=$1", ["LEDGER-ALLOC178-ESCROW-USD", DISBURSE_CENTS]);
      results.push({ escrowMove: "2B Joy vault -> escrow vault", ok: true });
    } else {
      results.push({ escrowMove: "skipped - already moved", balance: jvBal, ok: true });
    }

    await c.query(
      `INSERT INTO public."EscrowSettlements"
         ("EscrowId","Amount","Currency","Purpose","BeneficiaryAccountName",
          "BeneficiaryAccountNumber","BeneficiaryBankName","BeneficiaryRoutingNumber",
          "EscrowContractHash","TreasuryHoldId","Uetr","BankInstructionReference","ClientPortalRef","FinalStatus",
          "InitiatedAt","VaultDebitSucceeded","SwiftDispatchSucceeded","BankCreditConfirmed",
          "TreasurySignerName","TreasurySignature","TreasurySignedAt",
          "LegalSignerName","LegalSignature","LegalSignedAt",
          "CreatedAt","UpdatedAt")
       VALUES ($1,$2,'USD',$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,
               now(),true,false,false,
               $14,$15,now(),$16,$17,NULL,now(),now())
       ON CONFLICT ("EscrowId") DO NOTHING`,
      [ESCROW_ID, DISBURSE_USD,
       "JOINT-ESCROW ALLOC-178 USD 2,000,000,000 - Joy Hughes / 5066060 Manitoba Ltd. x KoreNet Sovereign Treasury (OMEGA777-NOSTRO-GSLTUS33-USD -> CSRB-USD-ALLOC-178-ESCROW)",
       "Joy Hughes / 5066060 Manitoba Ltd.", "PENDING-NOSTRO-ACCOUNT-ISSUANCE",
       "Goldman Sachs Bank USA", "GSLTUS33",
       "0x" + crypto.createHash("sha256").update("ESCROW-CONTRACT-ALLOC-178-DUAL-ACCOUNT-GS").digest("hex"),
       "HOLD-JOINT-ESCROW-ALLOC-178-2026-10-02",
       "KORE-INT-UETR-ALLOC178-ESCROW-20261002",
       "INTERNAL-JOINT-ESCROW-ALLOC-178",
       "CSRB-PORTAL-ALLOC-178",
       "ESCROWED_INTERNAL",
       "Bryan Maiden (Sovereign Treasury)", "OWNER-DIRECTIVE-2026-10-02",
       "Joy Hughes (5066060 Manitoba Ltd.)", "PENDING-JOINT-SIGNATORY"]);
    results.push({ escrowRow: ESCROW_ID, ok: true });
    await c.query("COMMIT");
  } catch (e) { await c.query("ROLLBACK"); results.push({ escrow: "FAILED", ok: false, err: e.message }); }

  // ── 5. Visible subledger: settlement.payment parent + customer-visible row ─
  try {
    await c.query(
      `INSERT INTO settlement.payment
         (id, kore_id, rail, amount, currency, created_at, updated_at,
          current_state, visibility_state, is_frozen, instruction_id,
          end_to_end_id, receiver_institution, beneficiary_name,
          beneficiary_account, source_vault_id, target_vault_id,
          description, metadata_json)
       VALUES ($1::uuid,$2,'INTERNAL',$3,'USD',now(),now(),
               'ESCROWED_INTERNAL','VISIBLE',false,$4,$5,$6,$7,$8,$9,$10,$11,$12::jsonb)
       ON CONFLICT (id) DO NOTHING`,
      [ESCROW_UUID, crypto.randomUUID(),
       DISBURSE_USD, "INTERNAL-JOINT-ESCROW-ALLOC-178",
       "KORE-INT-UETR-ALLOC178-ESCROW-20261002",
       "Goldman Sachs Bank USA", "Joy Hughes / 5066060 Manitoba Ltd.",
       "PENDING-NOSTRO-ACCOUNT-ISSUANCE", JOY_VAULT, ESCROW_VAULT,
       "JOINT-ESCROW ALLOC-178 USD 2B - Joy Hughes x KoreNet Sovereign Treasury (GS nostro delivery pending)",
       JSON.stringify({ escrowId: ESCROW_ID, allocationId: "ALLOC-178",
         escrowType: "JOINT", parties: ["KoreNet Sovereign Treasury","Joy Hughes / 5066060 Manitoba Ltd."],
         evidenceState: "INTERNAL_LEDGER_ONLY_UNVERIFIED_AT_BANK",
         nostroRef: "NOSTRO-KORENET-AT-GS-USD-001", bankCreditConfirmed: false })]);

    await c.query(
      `INSERT INTO settlement.posting_visibility
         (id, payment_id, is_customer_visible, available_balance_indicated, last_checked_at, hold_code,
          hold_reason, source, metadata_json, created_at, updated_at, updated_by)
       VALUES (gen_random_uuid(),$1,true,true,now(),'JOINT_ESCROW',
               'Joint escrow ALLOC-178: 2B USD held in CSRB-USD-ALLOC-178-ESCROW pending GS nostro issuance',
               'INTERNAL',$2::jsonb,now(),now(),'devin-cli')
       ON CONFLICT DO NOTHING`,
      [ESCROW_UUID, JSON.stringify({
        escrowId: ESCROW_ID, allocationId: "ALLOC-178",
        beneficiary: "Joy Hughes", custodian: "5066060 Manitoba Ltd.",
        vaultId: JOY_VAULT, escrowVaultId: ESCROW_VAULT,
        nostroRef: "NOSTRO-KORENET-AT-GS-USD-001",
        evidenceState: "INTERNAL_LEDGER_ONLY_UNVERIFIED_AT_BANK" })]);
    results.push({ visibleSubledger: ESCROW_ID, ok: true });
  } catch (e) { results.push({ visibleSubledger: "FAILED", ok: false, err: e.message }); }

  console.log(JSON.stringify(results, null, 1));
  await c.end();
}

main().catch(e => { console.error("FATAL", e.message); process.exit(1); });
