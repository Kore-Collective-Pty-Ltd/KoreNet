"""KoreNet Business Suite portal - server-rendered sovereign-themed HTML.

Pure-ASCII templates rendered via Flask render_template_string. The portal is a
thin presentation layer over the unified KoreNet API (/api/v1/suite + each
module dashboard); it holds no business state of its own.
"""

BRAND = "KoreNet Business Suite"

STYLE = """
*{margin:0;padding:0;box-sizing:border-box}
:root{
  --bg:#0a0f1e;--panel:#121a30;--panel2:#18223f;--line:#26315a;--muted:#8d9bc4;
  --text:#eef2ff;--accent:#6c5ce7;--accent2:#00d2a8;--gold:#ffd166;--danger:#ff6b6b;
  --green:#34d399;--amber:#fbbf24;--blue:#60a5fa;
}
a{color:inherit;text-decoration:none}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Roboto,sans-serif;
  background:radial-gradient(1200px 600px at 8% -10%,#1a2350 0%,transparent 60%),
  radial-gradient(1000px 500px at 110% 10%,#0e2a4a 0%,transparent 55%),var(--bg);
  color:var(--text);min-height:100vh}
.topbar{display:flex;justify-content:space-between;align-items:center;padding:16px 30px;
  background:rgba(18,26,48,.75);backdrop-filter:blur(8px);border-bottom:1px solid var(--line);
  position:sticky;top:0;z-index:20}
.logo{font-size:20px;font-weight:800;letter-spacing:.4px}
.logo b{color:var(--accent2)}
.dot{display:inline-block;width:13px;height:13px;border-radius:50%;
  background:linear-gradient(135deg,var(--accent),var(--accent2));margin-right:10px}
.right{display:flex;gap:16px;align-items:center;color:var(--muted);font-size:13px}
.tier{font-size:11px;border:1px solid var(--line);border-radius:20px;padding:4px 12px;color:var(--gold)}
.wrap{max-width:1240px;margin:0 auto;padding:34px 30px}
.hero h1{font-size:30px;font-weight:800;margin-bottom:6px}
.hero p{color:var(--muted);font-size:15px;margin-bottom:8px;max-width:760px}
.crumbs{color:var(--muted);font-size:13px;margin-bottom:22px}
.crumbs a{color:var(--accent2)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px;margin-top:24px}
.card{background:linear-gradient(160deg,var(--panel),var(--panel2));border:1px solid var(--line);
  border-radius:16px;padding:22px;transition:.15s;display:block}
.card:hover{transform:translateY(-3px);border-color:var(--accent)}
.card .badge{display:inline-flex;align-items:center;justify-content:center;width:46px;height:46px;
  border-radius:12px;background:rgba(108,92,231,.18);color:var(--accent2);font-weight:800;font-size:18px;margin-bottom:14px}
.card h3{font-size:17px;margin-bottom:4px}
.card .domain{color:var(--muted);font-size:12px;font-family:monospace}
.card p{color:var(--muted);font-size:13px;margin-top:10px;line-height:1.5}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:16px;margin:8px 0 26px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px}
.kpi .label{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:1px}
.kpi .value{font-size:26px;font-weight:800;margin-top:8px}
.kpi .value.green{color:var(--green)}.kpi .value.gold{color:var(--gold)}
.kpi .value.blue{color:var(--blue)}.kpi .value.amber{color:var(--amber)}
.kpi .value.danger{color:var(--danger)}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:22px;margin-bottom:22px}
.panel h2{font-size:15px;margin-bottom:14px;color:var(--muted);text-transform:uppercase;letter-spacing:1px}
.row{display:flex;justify-content:space-between;padding:10px 0;border-bottom:1px solid rgba(38,49,90,.5);font-size:14px}
.row:last-child{border-bottom:none}.row .k{color:var(--muted)}
.links{display:flex;flex-wrap:wrap;gap:10px;margin-top:8px}
.btn{padding:9px 16px;border-radius:10px;font-size:13px;font-weight:600;border:1px solid var(--line);color:var(--text)}
.btn.primary{background:linear-gradient(135deg,var(--accent),var(--accent2));border:none}
.btn:hover{opacity:.9}
.pill{display:inline-block;padding:3px 10px;border-radius:20px;font-size:11px;font-weight:700}
.pill.ok{background:rgba(52,211,153,.15);color:var(--green)}
.pill.degraded,.pill.offline{background:rgba(255,107,107,.15);color:var(--danger)}
.foot{color:var(--muted);font-size:12px;text-align:center;padding:30px;border-top:1px solid var(--line);margin-top:30px}
.note{background:rgba(96,165,250,.1);border:1px solid var(--line);border-radius:12px;padding:14px 16px;color:var(--muted);font-size:13px;margin-bottom:20px}
"""

HEAD = (
    "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"UTF-8\">"
    "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
    "<title>{{ title }} - KoreNet Business Suite</title><style>" + STYLE + "</style></head><body>"
)

TOPBAR = (
    "<div class=\"topbar\"><div class=\"logo\"><span class=\"dot\"></span>KoreNet "
    "<b>Business Suite</b></div><div class=\"right\">"
    "<span class=\"tier\">OMEGA777 / APEX SOVEREIGN</span>"
    "<span>{{ api_status_html|safe }}</span>"
    "<a class=\"btn\" href=\"{{ api_base }}/api/docs\" target=\"_blank\">Swagger</a>"
    "</div></div>"
)

TOPBAR += "<details data-omega-estate-profile=\"omega-supreme-estate-v1\" style=\"margin:12px 0;padding:10px 14px;border:1px solid #b89352;border-radius:8px;background:#111827;color:#f0e8d8;line-height:1.5;font-size:13px;max-width:100%;overflow-wrap:anywhere\"><summary style=\"cursor:pointer;color:#e6c487;font-weight:650\">Omega Supreme Quantum Nexus Totality / OmniFinal / Infinity Prime+++ — target profile</summary><p style=\"margin:8px 0\">Omega111 Apex Elite Supreme Totality · Omega777 Full Master Sovereign · Primeval Grandmaster · Omega Supreme Quantum Nexus Totality · OmniFinal</p><p style=\"margin:8px 0\">OneKore · KoreOne · Passport · Symbolic · Universal · Omniversal · World Expert · Advanced Enterprise · Eternal Supreme Celestial Quantum Transcendental</p><p style=\"margin:8px 0\">Assurance focus: Module-specific API availability, authorization and durable workflows.</p><p style=\"margin:8px 0\">Configured design scope only. GAPA, KIP, PCI DSS, ISO 27001, MQSGA and Full Sovereign Certified: not assessed. GT-0: gated target, not verified. Runtime, authority and finality require independent evidence.</p></details>"

FOOT = (
    "<div class=\"foot\">KoreNet Sovereign Business Suite v{{ version }} - unified API "
    "<code>{{ api_base }}</code> - event-sourced - Service Bus + Redis + Teams wired - "
    "fail-gated - Omega777 sealed</div></body></html>"
)

HUB_BODY = """
<div class="wrap">
  <div class="hero">
    <h1>Sovereign Business Suite</h1>
    <p>One unified, cross-integrated control plane for every KoreNet business
       domain. Each module is event-sourced on the sovereign fabric, fanned out
       to Azure Service Bus, cached in Redis, alerted through Teams/Graph, and
       fully exposed in the single API Swagger.</p>
  </div>
  <div class="kpis">
    <div class="kpi"><div class="label">Modules</div><div class="value gold">{{ module_count }}</div></div>
    <div class="kpi"><div class="label">Suite Health</div><div class="value {{ health_class }}">{{ health_label }}</div></div>
    <div class="kpi"><div class="label">API Endpoints</div><div class="value blue">{{ endpoint_count }}</div></div>
    <div class="kpi"><div class="label">Redis Cache</div><div class="value {{ cache_class }}">{{ cache_label }}</div></div>
    <div class="kpi"><div class="label">Sovereign Tier</div><div class="value green">APEX</div></div>
  </div>
  <div class="grid">
    {% for m in modules %}
    <a class="card" href="{{ m.home }}">
      <div class="badge">{{ m.abbr }}</div>
      <h3>{{ m.name }}</h3>
      <div class="domain">{{ m.domain }}</div>
      <p>{{ m.tagline }}</p>
    </a>
    {% endfor %}
  </div>
</div>
"""

MODULE_BODY = """
<div class="wrap">
  <div class="crumbs"><a href="/">Business Suite</a> / {{ module.name }}</div>
  <div class="hero">
    <h1>{{ module.name }}</h1>
    <p>{{ module.tagline }}</p>
  </div>
  {% if offline %}
  <div class="note">Live data unavailable - the unified API at <code>{{ api_base }}</code>
    could not be reached. Start it (uvicorn korenet_infrastructure.api.app:app) to populate KPIs.</div>
  {% endif %}
  <div class="kpis">
    {% for k in kpis %}
    <div class="kpi"><div class="label">{{ k.label }}</div><div class="value {{ k.cls }}">{{ k.value }}</div></div>
    {% endfor %}
  </div>
  <div class="panel">
    <h2>Live Dashboard ({{ module.dashboard }})</h2>
    {% for r in rows %}
    <div class="row"><span class="k">{{ r.k }}</span><span>{{ r.v }}</span></div>
    {% endfor %}
    {% if not rows %}<div class="row"><span class="k">No data yet</span><span>-</span></div>{% endif %}
  </div>
  <div class="panel">
    <h2>Module API</h2>
    <div class="links">
      <a class="btn primary" href="{{ api_base }}{{ module.dashboard }}" target="_blank">Dashboard JSON</a>
      <a class="btn" href="{{ api_base }}{{ module.health }}" target="_blank">Health</a>
      <a class="btn" href="{{ api_base }}/api/docs" target="_blank">Swagger</a>
      <a class="btn" href="{{ api_base }}/api/v1/suite" target="_blank">Suite Index</a>
    </div>
  </div>
</div>
"""
