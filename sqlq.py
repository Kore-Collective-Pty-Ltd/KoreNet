#!/usr/bin/env python
"""Ad-hoc Azure SQL query helper for KoreNetProd (AAD SPN auth, ODBC 17).

Usage:
  python sqlq.py "SELECT ..."            # run query, print rows
  python sqlq.py -f script.sql           # run script file
  echo "SELECT ..." | python sqlq.py     # stdin

Conn string is read from env KORENET_SQL_CS or fetched from k8s secret.
"""
import sys, os, re, time, subprocess, pyodbc

KUBE_SECRET = "korenet-sql-connection"
KEY = "ConnectionStrings__FabricSqlDb"


def get_cs():
    cs = os.environ.get("KORENET_SQL_CS")
    if not cs:
        raw = subprocess.check_output(
            ["kubectl", "get", "secret", KUBE_SECRET, "-o", f"jsonpath={{.data.{KEY}}}"],
            text=True).strip()
        import base64
        cs = base64.b64decode(raw).decode()
    cs = re.sub(r'Server=tcp:', 'Server=', cs)
    cs = cs.replace("Active Directory Service Principal", "ActiveDirectoryServicePrincipal")
    cs = cs.replace("User Id=", "UID=").replace("Password=", "PWD=")
    cs = cs.replace("Encrypt=True", "Encrypt=yes").replace("TrustServerCertificate=False", "TrustServerCertificate=no")
    cs = re.sub(r';\s*Min Pool Size=\d+', '', cs)
    return "DRIVER={ODBC Driver 17 for SQL Server};" + cs


def connect(retries=6):
    cs = get_cs()
    last = None
    for i in range(retries):
        try:
            return pyodbc.connect(cs, timeout=30, autocommit=True)
        except Exception as e:
            last = e
            wait = 5 * (i + 1)
            print(f"[connect retry {i+1}/{retries}] {str(e)[:120]}", file=sys.stderr)
            time.sleep(wait)
    raise last


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "-f":
        sql = open(sys.argv[2], encoding="utf-8").read()
    elif len(sys.argv) > 1:
        sql = sys.argv[1]
    else:
        sql = sys.stdin.read()
    cn = connect()
    cur = cn.cursor()
    for stmt in [s.strip() for s in re.split(r';\s*\n', sql) if s.strip()]:
        cur.execute(stmt)
        try:
            cols = [c[0] for c in cur.description]
            print("\t".join(cols))
            for row in cur.fetchall():
                print("\t".join("" if v is None else str(v) for v in row))
        except pyodbc.ProgrammingError:
            print(f"[{cur.rowcount} row(s) affected]")


if __name__ == "__main__":
    main()
