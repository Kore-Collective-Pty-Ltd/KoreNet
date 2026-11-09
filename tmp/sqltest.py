import sys, time
sys.path.insert(0, "/app/Scripts")
from _sql_env import connect, sql_connection_string
cs = sql_connection_string("KORENET_SQL_CONNECTION_STRING")
print("parts:", [p.split("=")[0] for p in cs.split(";")])
t=time.time()
try:
    c = connect(cs, timeout=25)
    print("connect OK", round(time.time()-t,1))
    cur = c.dict_cursor()
    cur.execute("SELECT 1 AS one")
    print("query:", cur.fetchall())
    c.close()
except Exception as e:
    print("connect FAIL", round(time.time()-t,1), type(e).__name__, str(e)[:300])
