"""Read-only probe of the Postgres estate for executor persistence + SAMOS finality correlation."""
import subprocess
import psycopg2

val = subprocess.check_output(
    ['az.cmd', 'keyvault', 'secret', 'show', '--vault-name', 'koreconfigsa',
     '--name', 'korenet-pg-connection-string', '--query', 'value', '-o', 'tsv']).decode().strip()
kv = {k.strip().lower(): v for k, _, v in (s.partition('=') for s in val.split(';') if '=' in s)}


def con(db):
    return psycopg2.connect(host=kv['server'], dbname=db, user=kv['user id'],
                            password=kv['password'], port=kv.get('port', '5432'),
                            sslmode='require', connect_timeout=10)


def main():
    c = con('postgres')
    cur = c.cursor()
    cur.execute("SELECT count(*), count(*) FILTER (WHERE current_state='FINAL') FROM settlement.payment")
    print('settlement.payment total/FINAL:', cur.fetchone())
    cur.execute("SELECT current_state, count(*) FROM settlement.payment GROUP BY 1 ORDER BY 2 DESC")
    print('states:', cur.fetchall())
    cur.execute('SELECT count(*) FROM ledger_finality.transactions')
    print('lf.transactions:', cur.fetchone())
    cur.execute("SELECT \"CurrentState\", count(*) FROM ledger_finality.transactions GROUP BY 1 ORDER BY 2 DESC")
    print('lf states:', cur.fetchall())
    cur.execute('SELECT count(*) FROM settlement.bank_ack')
    print('bank_ack:', cur.fetchone())

    print('=== korenet_persistence.dispatch_history ===')
    c2 = con('korenet_persistence')
    cur2 = c2.cursor()
    cur2.execute("SELECT column_name, data_type FROM information_schema.columns "
                 "WHERE table_name='dispatch_history' ORDER BY ordinal_position")
    cols = [r[0] for r in cur2.fetchall()]
    print('cols:', cols)
    cur2.execute("SELECT * FROM dispatch_history ORDER BY 1 DESC LIMIT 3")
    dcols = [d[0] for d in cur2.description]
    for r in cur2.fetchall():
        print(dict(zip(dcols, [str(v)[:300] for v in r])))
    c.close()
    c2.close()


if __name__ == '__main__':
    main()
