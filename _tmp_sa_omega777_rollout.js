// KoreNet SA-bank OMEGA777 nostro estate rollout.
// Runs inside the mcp-postgres pod (the MCP data-source interface) using its
// own POSTGRES_CONNECTION_STRING. One transaction per bank; idempotent.
const { Client } = require("pg");

// Per-bank nostro inventory (registry values — UNVERIFIED_AT_BANK).
const BANKS = [
  { bic: "ABSAZAJJ", bank: "Absa Bank Limited",      slug: "absa",          nostroId: "NOSTRO-ABSA-ZAR-001",      acct: "4078012345",       bal: 125000000 },
  { bic: "AFRCZAJJ", bank: "African Bank Limited",   slug: "africanbank",   nostroId: "KORE-ENT-96865321-516D",   acct: "43000727501",      bal: 1000000000 },
  { bic: "BIDBZAJJ", bank: "Bidvest Bank Limited",   slug: "bidvest",       nostroId: "KORE-ENT-0093639A-F488",   acct: "46200751291",      bal: 1000000000 },
  { bic: "CABLZAJJ", bank: "Capitec Bank Limited",   slug: "capitec",       nostroId: "KORE-ENT-3B192BA0-3D81",   acct: "1560706447",       bal: 1000000000 },
  { bic: "CABLZAJJ", bank: "Capitec Business",       slug: "capitec-biz",   nostroId: null,                       acct: "4700051203134905", bal: 0, vidSuffix: "-BIZ" },
  { bic: "ITHLZAJJ", bank: "Ithala SOC Limited",     slug: "ithala",        nostroId: "KORE-ENT-64D24289-0F63",   acct: "9500000762490666", bal: 1000000000 },
  { bic: "NEDSZAJJ", bank: "Nedbank Limited",        slug: "nedbank",       nostroId: "NOSTRO-NEDBANK-ZAR-001",   acct: "1980012345",       bal: 87250000 },
  { bic: "IVESZAJJ", bank: "Investec Bank Limited",  slug: "investec-own",  nostroId: "NOSTRO-INVESTEC-ZAR-001",  acct: "1000112345",       bal: 175000000, vidSuffix: "-OWN" },
  { bic: "TYMEZAJJ", bank: "TymeBank",               slug: "tymebank",      nostroId: null,                       acct: null,               bal: 0 },
  { bic: "ZERBZAJJ", bank: "Bank Zero",              slug: "bankzero",      nostroId: null,                       acct: null,               bal: 0 },
];

const CAPS_OBSERVE = ["OBSERVE_TRANSACTION","RETRIEVE_STATEMENT","RETRIEVE_BALANCE","ACKNOWLEDGE_EVENT","RECONCILE"];
const CAPS_POST    = CAPS_OBSERVE.concat(["POLL_SETTLEMENT_INBOX","SUBMIT_INSTRUCTION","SWIFT","AUTO_POST"]);
const PERMS        = ["READ_LEDGER","READ_BALANCE","RECONCILE","PUBLISH_LEDGER_EVENT"];
const TENANT       = "00000000-0000-0000-0000-000000000001";
const ENDPOINT     = "bank-node.korenet.svc.cluster.local:8080";

async function main() {
  const c = new Client({ connectionString: process.env.POSTGRES_CONNECTION_STRING });
  await c.connect();

  // Clone-source vault row for column-faithful inserts.
  const src = await c.query("SELECT * FROM public.vaults WHERE id=$1", ["OMEGA777-NOSTRO-IVESZAJJ-ZAR"]);
  if (!src.rows.length) throw new Error("source OMEGA777 vault row missing");
  const v0 = src.rows[0];

  const results = [];
  for (const b of BANKS) {
    const vid = `OMEGA777-NOSTRO-${b.bic}${b.vidSuffix || ""}-ZAR`;
    const railNode = `korenet.bank-rail.${b.slug}.production.southafricanorth`;
    const faceNode = `bankface.${b.slug}.production.southafricanorth`;
    const edgeNode = `edge.${b.slug}.production.southafricanorth`;
    const ledgerAcct = `LEDGER-${b.bic}${b.vidSuffix || ""}-NOSTRO-ZAR`;
    const pairId = (`PAIR-OMG777-${b.bic.slice(0,6)}-${(b.acct||"PENDING").slice(-5)}`).slice(0, 60);

    await c.query("BEGIN");
    try {
      // 1. Vault row (clone shape of existing OMEGA777 vault)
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
           audit_trail || ' | omega777-sa-rollout 2026-09-28 UNVERIFIED_AT_BANK', is_locked
         FROM public.vaults WHERE id=$4
         ON CONFLICT DO NOTHING`,
        [vid, `${b.bank} OMEGA777 nostro vault`, b.bal, "OMEGA777-NOSTRO-IVESZAJJ-ZAR"]);

      // 2. Balance row
      await c.query(
        `INSERT INTO public.vault_balances (id, vault_id, currency, balance, available_balance,
           pending_credits, pending_debits, is_locked, last_updated, updated_at, as_of_utc, version)
         VALUES (gen_random_uuid(),$1,'ZAR',$2,$2,0,0,false,now(),now(),now(),1)
         ON CONFLICT DO NOTHING`,
        [vid, b.bal]);

      // 3. Pairing (only when an account number is on file)
      if (b.acct) {
        await c.query(
          `INSERT INTO public."BankAccountPairings"
             ("Id","VaultId","BankName","SwiftCode","AccountNumber","IsActive","IsNostroAccount",
              "LedgerSyncEnabled","STPEnabled","Jurisdiction","CreatedAt","LastModified","NostroAccountReference")
           VALUES ($1,$2,$3,$4,$5,true,true,true,false,'ZA',now(),now(),$6)
           ON CONFLICT DO NOTHING`,
          [pairId, vid, b.bank, b.bic, b.acct, b.nostroId || "registry-pending"]);
      }

      // 4. Rail node (KORENET side), BANK_FACING supernode, EDGE node
      for (const [nodeId, side, caps] of [
        [railNode, "KORENET", CAPS_OBSERVE],
        [faceNode, "BANK_FACING", CAPS_POST],
        [edgeNode, "BANK_FACING", CAPS_OBSERVE],
      ]) {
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

      // 5. Vault binding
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

      // 6. Common-ledger merge row (0 balance — registry value stays provisional)
      await c.query(
        `INSERT INTO ledger.ledger_accounts
           (account_id, account_type, account_name, currency, balance_cents,
            available_balance_cents, pending_balance_cents, status, owner_id, vault_id, metadata)
         SELECT $1::varchar,'NOSTRO',$2::varchar,'ZAR',0,0,0,'ACTIVE',$3::varchar,$4::varchar,$5::jsonb
         WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_accounts WHERE account_id=$1::varchar)`,
        [ledgerAcct, `${b.bank} nostro leg (merged to common)`, b.bic, vid,
         JSON.stringify({ bic: b.bic, bank: b.bank, consolidatesTo: "KORENET-MASTER-ZAR",
           commonMerge: true, registryBalanceZar: b.bal, evidenceState: "UNVERIFIED_AT_BANK",
           mergedBy: "devin-cli", mergedAt: "2026-09-28" })]);

      // 7. Repoint the nostro registry row to the OMEGA777 vault
      if (b.nostroId) {
        await c.query(
          `UPDATE nostro_accounts SET vault_id=$1, account_role='OMEGA777_NOSTRO_VAULT',
             updated_at=now() WHERE nostro_account_id=$2`,
          [vid, b.nostroId]);
      }

      await c.query("COMMIT");
      results.push({ bank: b.bank, vault: vid, acct: b.acct || "PENDING", bal: b.bal, ok: true });
    } catch (e) {
      await c.query("ROLLBACK");
      results.push({ bank: b.bank, vault: vid, ok: false, err: e.message });
    }
  }

  // Master merge index
  const vids = BANKS.map(b => `OMEGA777-NOSTRO-${b.bic}${b.vidSuffix || ""}-ZAR`)
    .concat(["OMEGA777-NOSTRO-IVESZAJJ-ZAR","OMEGA777-NOSTRO-FIRNZAJJ-ZAR","OMEGA777-NOSTRO-SBZAZAJJ-ZAR"]);
  await c.query(
    `UPDATE ledger.ledger_accounts SET metadata = jsonb_set(COALESCE(metadata,'{}'::jsonb),
       '{mergedNostroVaults}', $1::jsonb), updated_at=now() WHERE account_id='KORENET-MASTER-ZAR'`,
    [JSON.stringify(vids)]);

  console.log(JSON.stringify(results, null, 1));
  await c.end();
}
main().catch(e => { console.log("FATAL", e.message); process.exit(1); });
