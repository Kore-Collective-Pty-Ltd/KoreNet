// SUPERSEDED POST-CUTOVER (2026-10-06): this was a one-off PG-era
// remediation job that ran inside the mcp-postgres pod against the
// legacy fabric Postgres store. Its work is complete and migrated;
// the MSSQL authority does not carry ledger.ledger_accounts.
// Retained for audit history — do NOT re-run against the
// post-cutover authority without a schema remap.
// Repair: post REAL internal ledger movement for the two 7.777M owner-settle
// escrows (and the R50 PayShap leg) whose VaultDebitSucceeded=true was a flag
// with no ledger posting behind it.
//
// For each escrow:
//   DEBIT  source nostro leg   (vault balance actually reduced)
//   CREDIT escrow-pending leg  (funds held pending external dispatch)
//   persist the TreasuryReservation the hold-id claims to reference
//
// Honesty invariant: money sits in LEDGER-ESCROW-PENDING-* — it has NOT
// reached any bank. BankCreditConfirmed stays false; rows stay
// SETTLED_INTERNAL until bank-originated evidence exists.
// Idempotent — entry_id-gated; safe to re-run.
throw new Error('RETIRED: PostgreSQL-era remediation job — do not re-run');

const { Client } = require("pg");
const crypto = require("crypto");

const PAYMENTS = [
  {
    escrowId: "0x6cd70ba9707207991a5ea4f613f7c196f628ebc581384f5aaae5ba8392ebe678",
    amount: 7777000, ccy: "ZAR",
    sourceVault: "OMEGA777-NOSTRO-SBZAZAJJ-ZAR",
    sourceLeg: "LEDGER-SBZAZAJJ-NOSTRO-ZAR",
    sourceHydrate: 215750000,          // registry balance of the source vault
    escrowLeg: "LEDGER-ESCROW-PENDING-ZAR",
    holdId: "HOLD-01102602/01140001-3483-1ad0-0f4f-a8c7de34f75d-20261001164827",
    uetr: "KORE-INT-UETR-9867D533-202610011648223803",
    purpose: "OWNER-SETTLE-7.777M ZAR -> Bryan Wayne Maiden (Standard Bank 10277185279)",
    beneficiary: "Bryan Wayne Maiden", benAcct: "10277185279", benBank: "Standard Bank of South Africa Limited",
  },
  {
    escrowId: "0x6175d3aa7002f7abde93287f02b8e97ab29b03fba32b61562fab2fbdf9f17550",
    amount: 7777000, ccy: "USD",
    sourceVault: "VAULT-KORE-TREASURY-USD",
    sourceLeg: "LEDGER-CHASUS33-NOSTRO-USD",
    sourceHydrate: 45000000,           // NOSTRO-JPMC-USD-001 registry balance
    sourceVaultCreate: { name: "KoreNet Treasury USD Vault — JPM nostro (066012345)", owner: "korenet-treasury", custodian: "KoreNet Custody", bal: 45000000 },
    escrowLeg: "LEDGER-ESCROW-PENDING-USD",
    holdId: "HOLD-01102602/01140001-3482-7b6b-1b1e-fa0142f27b2b-20261001164554",
    uetr: "KORE-INT-UETR-69CB964B-202610011645512380",
    purpose: "OWNER-SETTLE-7.777M USD -> Lara Lavi (JPMorgan Chase 825097931)",
    beneficiary: "Lara Lavi", benAcct: "825097931", benBank: "JPMorgan Chase",
  },
  {
    escrowId: "0x38f477259ee38fee8671ee13d595bb8760944bf3cc97b70b8eeb06ea37eb00de",
    amount: 50, ccy: "ZAR",
    sourceVault: "OMEGA777-NOSTRO-SBZAZAJJ-ZAR",
    sourceLeg: "LEDGER-SBZAZAJJ-NOSTRO-ZAR",
    sourceHydrate: null,               // hydration handled by first ZAR leg
    escrowLeg: "LEDGER-ESCROW-PENDING-ZAR",
    holdId: "HOLD-30092602/01140001-348d-1156-d4be-b947e243bd3b-20260930215826",
    uetr: "KORE-INT-UETR-2A5C1D74-202609302158219106",
    purpose: "PayShap R50 StdBank BW Maiden UETR 5710ef03-f731-4958-bd50-8417e82d5eff",
    beneficiary: "Bryan Wayne Maiden", benAcct: "10277185279", benBank: "Standard Bank of South Africa Limited",
  },
];

async function ensureLeg(c, acct, name, ccy, vaultId) {
  await c.query(
    `INSERT INTO ledger.ledger_accounts
       (account_id, account_type, account_name, currency, balance_cents,
        available_balance_cents, pending_balance_cents, status, owner_id, vault_id, metadata)
     SELECT $1::varchar,'ESCROW_PENDING',$2::varchar,$3::varchar,0,0,0,'ACTIVE','KORENET',$4::varchar,$5::jsonb
     WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_accounts WHERE account_id=$1::varchar)`,
    [acct, name, ccy, vaultId,
     JSON.stringify({ consolidatesTo: `KORENET-MASTER-${ccy}`, commonMerge: true,
       evidenceState: "INTERNAL_LEDGER_ONLY", wave: "7777m-ledger-repair", directive: "2026-10-02" })]);
}

async function entry(c, e) {
  await c.query(
    `INSERT INTO ledger.ledger_entries
       (entry_id, account_id, entry_type, amount_cents, currency, balance_after_cents,
        description, reference_id, vault_id, metadata)
     VALUES ($1::varchar,$2::varchar,$3::varchar,$4::bigint,$5::varchar,$6::bigint,
             $7::varchar,$8::varchar,$9::varchar,$10::jsonb)
     ON CONFLICT (entry_id) DO NOTHING`,
    [e.id, e.acct, e.type, e.cents, e.ccy, e.bal, e.desc, e.ref, e.vault,
     JSON.stringify({ evidenceState: "INTERNAL_LEDGER_ONLY", escrowId: e.escrowId,
       wave: "7777m-ledger-repair", note: "internal vault debit - NOT bank delivery" })]);
}

async function main() {
  const c = new Client({ connectionString: process.env.POSTGRES_CONNECTION_STRING });
  await c.connect();
  const results = [];

  // Escrow-pending legs (funds awaiting external dispatch)
  for (const [acct, ccy] of [["LEDGER-ESCROW-PENDING-ZAR","ZAR"],["LEDGER-ESCROW-PENDING-USD","USD"]]) {
    await ensureLeg(c, acct, `Escrow-pending dispatch leg ${ccy} (internal hold, not at bank)`, ccy, null);
    results.push({ escrowLeg: acct, ok: true });
  }

  // Source legs
  await ensureLeg(c, "LEDGER-CHASUS33-NOSTRO-USD", "KoreNet nostro at JPMorgan Chase leg (merged to common)", "USD", "VAULT-KORE-TREASURY-USD");

  for (const p of PAYMENTS) {
    await c.query("BEGIN");
    try {
      const cents = Math.round(p.amount * 100);
      const tag = p.escrowId.slice(2, 10).toUpperCase();

      // Create JPM treasury source vault row if needed
      if (p.sourceVaultCreate) {
        await c.query(
          `INSERT INTO public.vaults (id, vault_name, currency, balance, owner_id, custodian,
             vault_type, organization_type, is_pay_lockx_vault, multi_sig_threshold,
             authorized_signers, jurisdiction, regulatory_compliance_level,
             enable_infinity_features, enable_drawdown_management, enable_immediate_settlement,
             integration_tags, created_at, last_modified, audit_trail, is_locked)
           SELECT $1,$2,'USD',$3,$4,$5,vault_type,organization_type,is_pay_lockx_vault,
             multi_sig_threshold,authorized_signers,jurisdiction,regulatory_compliance_level,
             enable_infinity_features,enable_drawdown_management,enable_immediate_settlement,
             integration_tags,now(),now(),'7777m-ledger-repair 2026-10-02 UNVERIFIED_AT_BANK',is_locked
           FROM public.vaults WHERE id='CITIUS33_USD_CORRIDOR'
           ON CONFLICT (id) DO NOTHING`,
          [p.sourceVault, p.sourceVaultCreate.name, p.sourceVaultCreate.bal,
           p.sourceVaultCreate.owner, p.sourceVaultCreate.custodian]);
        await c.query(
          `INSERT INTO public.vault_balances (id, vault_id, currency, balance, available_balance,
             pending_credits, pending_debits, is_locked, last_updated, updated_at, as_of_utc, version)
           VALUES (gen_random_uuid(),$1,'USD',$2,$2,0,0,false,now(),now(),now(),1)
           ON CONFLICT DO NOTHING`, [p.sourceVault, p.sourceVaultCreate.bal]);
      }

      // Hydrate source leg to vault balance once (registry value)
      if (p.sourceHydrate) {
        const done = await c.query(
          "SELECT 1 FROM ledger.ledger_entries WHERE entry_id=$1", [`HYDRATE-${tag}-SRC`]);
        if (!done.rows.length) {
          await c.query("UPDATE ledger.ledger_accounts SET balance_cents=$2, available_balance_cents=$2, updated_at=now() WHERE account_id=$1",
            [p.sourceLeg, Math.round(p.sourceHydrate * 100)]);
          await entry(c, { id: `HYDRATE-${tag}-SRC`, acct: p.sourceLeg, type: "CREDIT",
            cents: Math.round(p.sourceHydrate * 100), ccy: p.ccy,
            bal: Math.round(p.sourceHydrate * 100),
            desc: `Hydrate ${p.sourceLeg} to vault registry balance (${p.sourceHydrate} ${p.ccy})`,
            ref: p.escrowId, vault: p.sourceVault, escrowId: p.escrowId });
        }
      }

      // The actual movement — guarded by the debit entry existing
      const posted = await c.query("SELECT 1 FROM ledger.ledger_entries WHERE entry_id=$1", [`DEBIT-${tag}`]);
      if (posted.rows.length) {
        results.push({ escrow: p.escrowId, movement: "already posted", ok: true });
      } else {
        // vault debit
        await c.query("UPDATE public.vaults SET balance=balance-$2, last_modified=now() WHERE id=$1", [p.sourceVault, p.amount]);
        await c.query("UPDATE public.vault_balances SET balance=balance-$2, available_balance=available_balance-$2, last_updated=now(), updated_at=now() WHERE vault_id=$1", [p.sourceVault, p.amount]);
        // nostro registry mirror
        const nUpd = await c.query(
          "UPDATE public.nostro_accounts SET current_balance=current_balance-$2, updated_at=now() WHERE vault_id=$1 AND currency=$3",
          [p.sourceVault, p.amount, p.ccy]);

        const legBals = {};
        for (const leg of [p.sourceLeg, p.escrowLeg]) {
          const r = await c.query("SELECT balance_cents FROM ledger.ledger_accounts WHERE account_id=$1", [leg]);
          legBals[leg] = r.rows.length ? Number(r.rows[0].balance_cents) : 0;
        }
        await entry(c, { id: `DEBIT-${tag}`, acct: p.sourceLeg, type: "DEBIT", cents, ccy: p.ccy,
          bal: legBals[p.sourceLeg] - cents,
          desc: `Internal vault debit — ${p.purpose} (escrow-pending, NOT bank delivery)`,
          ref: p.escrowId, vault: p.sourceVault, escrowId: p.escrowId });
        await c.query("UPDATE ledger.ledger_accounts SET balance_cents=balance_cents-$2, available_balance_cents=available_balance_cents-$2, updated_at=now() WHERE account_id=$1",
          [p.sourceLeg, cents]);
        await entry(c, { id: `CREDIT-${tag}`, acct: p.escrowLeg, type: "CREDIT", cents, ccy: p.ccy,
          bal: legBals[p.escrowLeg] + cents,
          desc: `Escrow-pending credit — funds held awaiting external dispatch — ${p.beneficiary} (${p.benBank} ${p.benAcct})`,
          ref: p.escrowId, vault: null, escrowId: p.escrowId });
        await c.query("UPDATE ledger.ledger_accounts SET balance_cents=balance_cents+$2, available_balance_cents=available_balance_cents+$2, updated_at=now() WHERE account_id=$1",
          [p.escrowLeg, cents]);
        results.push({ escrow: p.escrowId, movement: "posted", nostroRows: nUpd.rowCount, ok: true });
      }

      // Persist the treasury reservation the hold-id claims to reference
      await c.query(
        `INSERT INTO public."TreasuryReservations"
           ("ReservationId","VaultId","Amount","Currency","Purpose","Status","ExpiresAt",
            "CreatedAt","IdempotencyKey","RequestHash","CommittedAt","CorrelationId",
            "CompletedAt","Reference","InitiatedBy","ReservedAt","Metadata")
         VALUES (gen_random_uuid(),$1,$2,$3,'owner-settle escrow hold','COMMITTED',now()+interval '30 days',
                 now(),$4,$5,now(),gen_random_uuid(),now(),$6,'rb_owner_settlement_dispatch_001',now(),$7::jsonb)
         ON CONFLICT DO NOTHING`,
        [p.sourceVault, p.amount, p.ccy, p.escrowId,
         crypto.createHash("sha256").update(p.holdId + p.escrowId).digest("hex"),
         p.holdId,
         JSON.stringify({ uetr: p.uetr, holdId: p.holdId, escrowId: p.escrowId,
           beneficiary: p.beneficiary, beneficiaryAccount: p.benAcct, beneficiaryBank: p.benBank,
           backfill: "hold-id persisted retroactively — original run minted id without row",
           evidenceState: "INTERNAL_LEDGER_ONLY_UNVERIFIED_AT_BANK" })]);

      await c.query("COMMIT");
      results.push({ escrow: p.escrowId, hold: p.holdId, ok: true });
    } catch (e) {
      await c.query("ROLLBACK");
      results.push({ escrow: p.escrowId, ok: false, err: e.message });
    }
  }

  console.log(JSON.stringify(results, null, 1));
  await c.end();
}

main().catch(e => { console.error("FATAL", e.message); process.exit(1); });
