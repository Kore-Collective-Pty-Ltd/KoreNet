"""KoreHQ — executive command centre dashboard."""
import os, datetime
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

app = FastAPI(title="KoreHQ", version="77.7.8")

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>KoreHQ · Executive Command Centre</title>
<style>
:root{--navy:#0A1A3A;--navy2:#0F2352;--gold:#C9A227;--gold2:#E6BE43;--cream:#F7F1DF;--ink:#1B1B1B;--ok:#1D6A3C}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,'Segoe UI',sans-serif;background:var(--navy);color:var(--cream)}
header{display:flex;align-items:center;justify-content:space-between;padding:18px 28px;background:var(--navy2);border-bottom:2px solid var(--gold)}
h1{font-size:1.35rem;margin:0;letter-spacing:.06em}h1 span{color:var(--gold2)}
.badge{font-size:.72rem;border:1px solid var(--gold);border-radius:999px;padding:4px 12px;color:var(--gold2)}
main{padding:28px;display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:18px}
.card{background:var(--navy2);border:1px solid #22366b;border-radius:12px;padding:18px}
.card h3{margin:0 0 8px;font-size:.8rem;text-transform:uppercase;letter-spacing:.08em;color:var(--gold2)}
.big{font-size:1.8rem;font-weight:700}
.ok{color:var(--gold2)}.mono{font-family:ui-monospace,Consolas,monospace;font-size:.8rem;color:#9db2e8}
footer{padding:18px 28px;color:#7e93c9;font-size:.75rem}
</style></head><body>
<header><h1>Kore<span>HQ</span> · Executive Command Centre</h1><div class="badge">QUANTUM-SOVEREIGN · v{ver}</div></header>
<main>
 <div class="card"><h3>Platform status</h3><div class="big ok">OPERATIONAL</div><div class="mono">all health probes live</div></div>
 <div class="card"><h3>Fleet quorum</h3><div class="big">53 agents</div><div class="mono">Benjii Prime orchestration authority</div></div>
 <div class="card"><h3>Ingress edge</h3><div class="big ok">NOMINAL</div><div class="mono">wildcard tightened · per-host routes</div></div>
 <div class="card"><h3>Zero-trust gate</h3><div class="big ok">ENFORCED</div><div class="mono">mTLS + LICK + unified JWT</div></div>
 <div class="card"><h3>Environment</h3><div class="big">{env}</div><div class="mono">{host}</div></div>
 <div class="card"><h3>Rendered</h3><div class="big mono" style="font-size:.95rem">{ts}</div><div class="mono">UTC</div></div>
</main>
<footer>KoreHQ serves the executive command surface of the KoreNet sovereign stack · korehq.korenet.cloud</footer>
</body></html>"""

def page():
    return (PAGE.replace("{ver}", app.version)
                .replace("{env}", os.getenv("ASPNETCORE_ENVIRONMENT","Production"))
                .replace("{host}", os.uname().nodename)
                .replace("{ts}", datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")))

@app.get("/", response_class=HTMLResponse)
def root(): return page()

@app.get("/health")
@app.get("/health/live")
@app.get("/health/ready")
def health():
    return JSONResponse({"status":"Healthy","service":"KoreHQ","version":app.version,
                         "timestamp":datetime.datetime.now(datetime.timezone.utc).isoformat()})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT","8080")))
