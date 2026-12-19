// SUPERSEDED POST-CUTOVER (2026-10-06): this was a one-off PG-era
// remediation job that ran inside the mcp-postgres pod against the
// legacy fabric Postgres store. Its work is complete and migrated;
// the MSSQL authority does not carry ledger.ledger_accounts.
// Retained for audit history — do NOT re-run against the
// post-cutover authority without a schema remap.
// KoreNet OMEGA777 payment instructions — 3 x R100,000 ZAR.
<<<<<<< origin/main
// Runs inside the mcp-postgres pod (POSTGRES_CONNECTION_STRING). Idempotent via
// deterministic instruction_id (uuid v5-style: fixed ids below, ON CONFLICT skip).
=======
// Persistence: Azure SQL (KoreNetProd) via the 'mssql' driver, connection string
// from env KORENET_SQL_CONNECTION_STRING (PostgreSQL retired — epic #7978).
// Idempotent via deterministic instruction_id (fixed ids below, NOT EXISTS skip).
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
//
// Debtor: OMEGA777-NOSTRO-IVESZAJJ-ZAR — Citi nostro held at Investec (acct
// 50023258486, owner CITIUS33, venue IVESZAJJ). Status 'Initiated' = entered the
// payments_sa pipeline; downstream bank execution is rail-gated and will refuse
// closed until the bank rail credentials are live.
throw new Error('RETIRED: PostgreSQL-era remediation job — do not re-run');

<<<<<<< origin/main
const { Client } = require("pg");
=======
const sql = require("mssql");

// Azure SQL connection source — fail closed when absent or when a PostgreSQL DSN
// is supplied (PostgreSQL is retired).
function sqlConnectionString() {
  const raw = process.env.KORENET_SQL_CONNECTION_STRING || "";
  if (!raw) throw new Error("KORENET_SQL_CONNECTION_STRING not set — fail closed");
  if (/^postgres(ql)?:\/\//i.test(raw)) throw new Error("PostgreSQL DSN rejected — Azure SQL only");
  return raw;
}

// Exact decimal(19,4) binding — refuse any value that cannot be represented at
// the column's scale without rounding (never silently round money).
function decimal19_4(v) {
  const scaled = v * 10000;
  if (typeof v !== "number" || !Number.isFinite(v) || !Number.isSafeInteger(scaled) || Math.round(scaled) !== scaled) {
    throw new Error(`amount ${v} not exactly representable as decimal(19,4) — fail closed`);
  }
  return v;
}
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

const TENANT = "c44685be-fd01-4433-a3b6-c46d3e11b82c";
const DEBTOR = {
  holder: "Kore Collective (Pty) Ltd",
  bank: "Investec Bank Limited",
  account: "50023258486",
  branch: "580105",
  bic: "IVESZAJJ",
  vault: "OMEGA777-NOSTRO-IVESZAJJ-ZAR",
};

const PAYMENTS = [
  {
    instructionId: "OMEGA777-PAY-20260928-FNB-001",
    creditor: { holder: "Bryan Wayne Maiden", bank: "First National Bank", account: "63143136273", branch: "250655", bic: "FIRNZAJJ" },
    amount: 100000.00,
    remittance: "FURTHER CREDIT TO BENEFICIARY BW MAIDEN",
  },
  {
    instructionId: "OMEGA777-PAY-20260928-SB-001",
    creditor: { holder: "Bryan Wayne Maiden", bank: "Standard Bank of South Africa", account: "10277185279", branch: "051001", bic: "SBZAZAJJXXX" },
    amount: 100000.00,
    remittance: "FURTHER CREDIT TO BENEFICIARY BW MAIDEN",
  },
  {
    instructionId: "OMEGA777-PAY-20260928-CAPBIZ-001",
    creditor: { holder: "Kore Collective (Pty) Ltd", bank: "Capitec Business", account: "4700051203134905", branch: "450105", bic: "CABLZAJJ" },
    amount: 100000.00,
    remittance: "FURTHER CREDIT TO BENEFICIARY KORE COLLECTIVE",
  },
];

function uuid() { return require("crypto").randomUUID(); }

async function main() {
<<<<<<< origin/main
  const c = new Client({ connectionString: process.env.POSTGRES_CONNECTION_STRING });
  await c.connect();
=======
  const pool = await new sql.ConnectionPool(sqlConnectionString()).connect();
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
  const out = [];
  for (const p of PAYMENTS) {
    const id = uuid(), uetr = uuid();
    try {
<<<<<<< origin/main
      const r = await c.query(
        `INSERT INTO payments_sa.transactions
           (id, amount, currency, status, transaction_type, clearing_rail,
            debtor_account_holder, debtor_account_number, debtor_bank_name, debtor_branch_code,
            creditor_account_holder, creditor_account_number, creditor_bank_name,
            creditor_branch_code, creditor_swift_bic,
            end_to_end_id, external_reference, instruction_id, kore_id,
            remittance_information, settlement_amount, settlement_currency,
            tenant_id, uetr, visibility_state, hold_state,
            created_at, created_by, updated_at, updated_by, value_date)
         SELECT $1::uuid,$2::numeric,'ZAR','Initiated','CreditTransfer','Eft',
            $3::varchar,$4::varchar,$5::varchar,$6::varchar, $7::varchar,$8::varchar,$9::varchar,$10::varchar,$11::varchar,
            $12::varchar,$13::varchar,$14::varchar,$15::varchar, $16::varchar,$2,'ZAR',
            $17::uuid,$18::varchar,'Spendable','LedgerPremerge',
            now(),'devin-cli:omega777-estate',now(),'devin-cli:omega777-estate', CURRENT_DATE
         WHERE NOT EXISTS (SELECT 1 FROM payments_sa.transactions WHERE instruction_id=$13::varchar)
         RETURNING id`,
        [id, p.amount, DEBTOR.holder, DEBTOR.account, DEBTOR.bank, DEBTOR.branch,
         p.creditor.holder, p.creditor.account, p.creditor.bank, p.creditor.branch, p.creditor.bic,
         p.instructionId, p.instructionId, p.instructionId, `KORE-${p.instructionId}`,
         p.remittance, TENANT, uetr]);
      out.push({ instruction: p.instructionId, inserted: r.rowCount === 1, id: r.rowCount ? id : null, uetr });
    } catch (e) { out.push({ instruction: p.instructionId, ok: false, err: e.message }); }
  }
  console.log(JSON.stringify(out, null, 1));
  await c.end();
=======
      // Positional params p1..p18 map 1:1 to the former $1..$18. String params
      // are bound NVARCHAR(MAX) so an over-length value fails the INSERT rather
      // than being silently truncated at parameter binding.
      const params = [id, decimal19_4(p.amount), DEBTOR.holder, DEBTOR.account, DEBTOR.bank, DEBTOR.branch,
         p.creditor.holder, p.creditor.account, p.creditor.bank, p.creditor.branch, p.creditor.bic,
         p.instructionId, p.instructionId, p.instructionId, `KORE-${p.instructionId}`,
         p.remittance, TENANT, uetr];
      const req = pool.request();
      params.forEach((v, i) => {
        const n = i + 1;
        const type = (n === 1 || n === 17) ? sql.UniqueIdentifier
                   : n === 2 ? sql.Decimal(19, 4)
                   : sql.NVarChar(sql.MAX);
        req.input(`p${n}`, type, v);
      });
      const r = await req.query(
        `INSERT INTO [payments_sa].[transactions]
           ([id], [amount], [currency], [status], [transaction_type], [clearing_rail],
            [debtor_account_holder], [debtor_account_number], [debtor_bank_name], [debtor_branch_code],
            [creditor_account_holder], [creditor_account_number], [creditor_bank_name],
            [creditor_branch_code], [creditor_swift_bic],
            [end_to_end_id], [external_reference], [instruction_id], [kore_id],
            [remittance_information], [settlement_amount], [settlement_currency],
            [tenant_id], [uetr], [visibility_state], [hold_state],
            [created_at], [created_by], [updated_at], [updated_by], [value_date])
         OUTPUT INSERTED.[id]
         SELECT @p1, @p2, N'ZAR', N'Initiated', N'CreditTransfer', N'Eft',
            @p3, @p4, @p5, @p6, @p7, @p8, @p9, @p10, @p11,
            @p12, @p13, @p14, @p15, @p16, @p2, N'ZAR',
            @p17, @p18, N'Spendable', N'LedgerPremerge',
            SYSUTCDATETIME(), N'devin-cli:omega777-estate', SYSUTCDATETIME(), N'devin-cli:omega777-estate',
            CAST(SYSUTCDATETIME() AS date)
         WHERE NOT EXISTS (SELECT 1 FROM [payments_sa].[transactions] WHERE [instruction_id] = @p13)`);
      const rowCount = r.rowsAffected[0] || 0;
      out.push({ instruction: p.instructionId, inserted: rowCount === 1, id: rowCount ? id : null, uetr });
    } catch (e) { out.push({ instruction: p.instructionId, ok: false, err: e.message }); }
  }
  console.log(JSON.stringify(out, null, 1));
  await pool.close();
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
}
main().catch(e => { console.log("FATAL", e.message); process.exit(1); });
