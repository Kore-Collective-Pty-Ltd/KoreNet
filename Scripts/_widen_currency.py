import subprocess, struct, pyodbc, json, datetime

tok = subprocess.run(['az', 'account', 'get-access-token', '--resource', 'https://database.windows.net/',
                      '--query', 'accessToken', '-o', 'tsv'], capture_output=True, shell=True)
blob = tok.stdout.decode().strip().encode('utf-16-le')
packed = struct.pack(f'<I{len(blob)}s', len(blob), blob)
cs = ('Driver={ODBC Driver 17 for SQL Server};Server=tcp:korenet-sql-san-prod.database.windows.net,1433;'
      'Database=KoreNetProd;Encrypt=yes;TrustServerCertificate=no;Connection Timeout=60;')
c = pyodbc.connect(cs, attrs_before={1256: packed})
c.autocommit = True
cur = c.cursor()

plan = [
    ('krpt', 'trigger_runs', 'CK_krpt_runs_currency_iso', False),
    ('ledger', 'journal_entries', 'CK_journal_entries_currency_iso', False),
    ('ledger', 'journal_lines', 'CK_journal_lines_currency_iso', False),
    ('settlement', 'bank_acknowledgements', 'CK_bank_acks_currency_iso', True),
    ('reconciliation', 'breaks', 'CK_breaks_currency_iso', True),
    ('payments', 'payment_instructions', 'CK_payment_instructions_currency_iso', False),
    ('settlement', 'settlements', 'CK_settlements_currency_iso', False),
    ('settlement', 'bank_statements', 'CK_bank_statements_currency_iso', False),
    ('settlement', 'bank_statement_entries', 'CK_bank_statement_entries_currency_iso', False),
]
done = []
for s, t, ck, nul in plan:
    cur.execute(f"if exists(select 1 from sys.check_constraints where name='{ck}') "
                f"alter table [{s}].[{t}] drop constraint [{ck}]")
    nullspec = 'NULL' if nul else 'NOT NULL'
    cur.execute(f"alter table [{s}].[{t}] alter column [currency] varchar(8) {nullspec}")
    body = "len([currency])>=3 AND len([currency])<=8 AND [currency] NOT LIKE '%[^A-Z0-9]%'"
    if nul:
        body = "[currency] IS NULL OR (" + body + ")"
    cur.execute(f"alter table [{s}].[{t}] add constraint [{ck}] check ({body})")
    done.append(f"{s}.{t}")
    print("widened", f"{s}.{t}")

cur.execute("select table_schema,table_name,data_type,character_maximum_length "
            "from information_schema.columns where column_name='currency' order by 1,2")
res = cur.fetchall()
for r in res:
    print(r)
assert all(r[2] == 'varchar' and r[3] == 8 for r in res), 'not all widened'

ev = {'action': 'widen all remaining currency columns char(3)->varchar(8); ISO check relaxed to 3-8 upper-alnum',
      'at': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'tables': done,
      'note': 'reconciliation.breaks gained CK_breaks_currency_iso (previously unconstrained); '
              'all other checks rewritten in place; no indexes touched'}
json.dump(ev, open('deployments/sovereign_evidence/currency-widen-remaining.json', 'w'), indent=1)
print('ALL 10 CURRENCY COLUMNS NOW varchar(8) - evidence written')
