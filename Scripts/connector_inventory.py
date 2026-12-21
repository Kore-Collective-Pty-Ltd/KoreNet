"""Heuristic connector/adapter fabricated-success signal scan (WI3, CAMPAIGN-NO-STUBS-COMPLETION-001).

Columns: score path simulated-words guid-references random success-literals delays upstream-calls.
A high score is a review lead, not a verdict; verdicts live in docs/campaigns/no-stubs/WI3-connector-inventory.md.
"""
import os,re,sys
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX=re.compile(r"/(bin|obj|node_modules|retired|archive|_archive|\.acr-context|\.git)/|Tests?/|\.Tests/|Test\.cs$|Tests\.cs$")
KW=re.compile(r"connector|adapter|edge|rail|swift|h2h|ebics|crypto|oracle|bank|iso20022|pacs|sftp",re.I)
rows=[]
for d,ds,fs in os.walk(ROOT):
    ds[:]=[x for x in ds if x not in('bin','obj','node_modules','.git','retired','.acr-context') and not x.startswith('.')]
    for f in fs:
        if not f.endswith('.cs'): continue
        p=os.path.relpath(os.path.join(d,f),ROOT)
        if EX.search('/'+p) or not KW.search(p): continue
        s=open(os.path.join(ROOT,p),errors="ignore").read()
        if not re.search(r"class \w+",s): continue
        sim=len(re.findall(r"simulat|mock|fake|dummy|placeholder",s,re.I))
        guidref=len(re.findall(r"(Reference|Confirmation|TransactionId|MessageId|Uetr|TxHash|Hash|Id)\w*\s*=\s*(\$\"[^\"]*\{)?\s*Guid\.NewGuid",s))
        rnd=len(re.findall(r"new Random\(|Random\.Shared",s))
        succ=len(re.findall(r"(Success|IsSuccess|Succeeded|Accepted)\s*=\s*true",s))
        delay=len(re.findall(r"Task\.Delay\(",s))
        http=len(re.findall(r"HttpClient|SendAsync|PostAsync|GetAsync|SftpClient|SslStream|TcpClient|ServiceBus",s))
        score=sim*2+guidref*3+rnd*3+(succ if not http else 0)+delay
        if score>=4: rows.append((score,p,sim,guidref,rnd,succ,delay,http))
rows.sort(reverse=True)
print(len(rows))
for r in rows[:80]: print(*r)
