"""KoreAcademy server-rendered sovereign-themed HTML templates.

Pure-ASCII Jinja templates rendered with Flask render_template_string. Visual
language is the "omega7777 supreme eternal" sovereign gold/obsidian palette and
matches the KoreNet Business Suite. Self-contained: all CSS is inline, no
external CDNs or fonts, so the portal renders correctly fully offline and under
a strict CSP.

Exported template strings (all consumed by app.py via render_template_string):
    HEAD, TOPBAR, FOOT      - page chrome concatenated around each body
    HOME_BODY               - catalogue / landing
    COURSE_BODY             - course detail
    EXAM_BODY               - certification exam
    RESULT_BODY             - exam result
    CERT_BODY               - verifiable certificate (print-friendly)
    MYCERTS_BODY            - learner credential list + progress visual
    DASHBOARD_BODY          - learner dashboard (wired by orchestrator)
    ADMIN_BODY              - platform admin
"""

BRAND = "KoreAcademy"

STYLE = """
*{margin:0;padding:0;box-sizing:border-box}
:root{
  /* Core surfaces - obsidian */
  --bg:#06080f;--panel:#0e1320;--panel2:#141b2d;--panel3:#1a2238;
  --line:#283157;--line-soft:#1d2540;--muted:#9aa4c8;--text:#f4f6ff;
  /* Sovereign accents - omega7777 gold + jewel teal */
  --accent:#d4af37;--accent2:#2fd6b0;--gold:#f2c75c;--gold-deep:#b8881f;
  --danger:#ff6b6b;--green:#34d399;--amber:#fbbf24;--blue:#60a5fa;
  /* Design tokens */
  --radius:16px;--radius-sm:10px;--radius-lg:22px;
  --shadow:0 18px 48px rgba(0,0,0,.5);--shadow-sm:0 8px 22px rgba(0,0,0,.35);
  --ring:0 0 0 3px rgba(47,214,176,.45);
  --grad-gold:linear-gradient(135deg,var(--gold),var(--accent));
  --grad-jewel:linear-gradient(135deg,var(--accent),var(--accent2));
  --hairline:1px solid var(--line);
}
html{scroll-behavior:smooth}
a{color:inherit;text-decoration:none}
::selection{background:rgba(242,199,92,.3);color:#fff}
:focus-visible{outline:none;box-shadow:var(--ring);border-radius:8px}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Roboto,Helvetica,Arial,sans-serif;
  background:
    radial-gradient(1200px 620px at 6% -12%,rgba(212,175,55,.12) 0%,transparent 60%),
    radial-gradient(1100px 560px at 112% 4%,rgba(47,214,176,.10) 0%,transparent 55%),
    radial-gradient(900px 700px at 50% 120%,rgba(96,165,250,.06) 0%,transparent 60%),
    var(--bg);
  color:var(--text);min-height:100vh;line-height:1.5;
  -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}

/* ------------------------------ Top bar -------------------------------- */
.topbar{display:flex;justify-content:space-between;align-items:center;
  padding:14px 30px;gap:18px;flex-wrap:wrap;
  background:linear-gradient(180deg,rgba(14,19,32,.92),rgba(14,19,32,.7));
  backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);
  border-bottom:1px solid var(--line);position:sticky;top:0;z-index:30;
  box-shadow:0 1px 0 rgba(242,199,92,.08)}
.brand{display:flex;align-items:center}
.logo{display:flex;align-items:center;gap:13px;font-size:20px;font-weight:800;letter-spacing:.3px}
.logo b{background:var(--grad-jewel);-webkit-background-clip:text;background-clip:text;
  -webkit-text-fill-color:transparent;color:var(--accent2)}
.wordmark{display:flex;flex-direction:column;line-height:1.05}
.tagline{font-size:9.5px;font-weight:700;letter-spacing:3px;text-transform:uppercase;
  color:var(--gold);margin-top:3px;opacity:.85}
.emblem{position:relative;width:34px;height:34px;border-radius:11px;flex:0 0 auto;
  background:var(--grad-gold);box-shadow:0 8px 22px rgba(212,175,55,.4),inset 0 0 0 1px rgba(255,255,255,.18);
  display:inline-flex;align-items:center;justify-content:center;transform:rotate(0deg)}
.emblem::before{content:'7';font-size:17px;font-weight:900;color:#06080f;
  text-shadow:0 1px 0 rgba(255,255,255,.35)}
.emblem::after{content:'';position:absolute;inset:5px;border-radius:7px;
  border:1.5px solid rgba(6,8,15,.5)}
.dot{display:inline-block;width:13px;height:13px;border-radius:50%;
  background:var(--grad-jewel);margin-right:10px}
.right{display:flex;gap:14px;align-items:center;color:var(--muted);font-size:13px;flex-wrap:wrap}
.right a{position:relative;padding:6px 2px;transition:color .15s}
.right a:hover{color:var(--text)}
.right a:not(.btn)::after{content:'';position:absolute;left:0;right:100%;bottom:-2px;height:2px;
  background:var(--grad-jewel);border-radius:2px;transition:right .18s ease}
.right a:not(.btn):hover::after{right:0}
.tier{font-size:10.5px;font-weight:700;letter-spacing:1.2px;border:1px solid rgba(242,199,92,.4);
  border-radius:20px;padding:5px 13px;color:var(--gold);
  background:rgba(242,199,92,.07)}
.who{font-size:12px;color:var(--accent2);font-weight:600}

/* ------------------------------ Layout --------------------------------- */
.wrap{max-width:1240px;margin:0 auto;padding:38px 30px}
.hero{position:relative;margin-bottom:10px}
.hero h1{font-size:32px;font-weight:800;margin-bottom:8px;letter-spacing:-.4px;
  background:linear-gradient(120deg,var(--text) 30%,var(--gold) 120%);
  -webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.hero p{color:var(--muted);font-size:15px;margin-bottom:8px;max-width:820px;line-height:1.65}
.eyebrow{display:inline-flex;align-items:center;gap:8px;font-size:11px;font-weight:700;
  letter-spacing:2px;text-transform:uppercase;color:var(--gold);margin-bottom:14px;
  padding:5px 13px;border:1px solid rgba(242,199,92,.32);border-radius:20px;
  background:rgba(242,199,92,.06)}
.eyebrow .spark{width:7px;height:7px;border-radius:50%;background:var(--gold);
  box-shadow:0 0 10px var(--gold)}
.crumbs{color:var(--muted);font-size:13px;margin-bottom:22px}
.crumbs a{color:var(--accent2)}
.crumbs a:hover{color:var(--text)}

/* ------------------------------- KPIs ---------------------------------- */
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin:20px 0 28px}
.kpi{position:relative;overflow:hidden;background:linear-gradient(160deg,var(--panel),var(--panel2));
  border:1px solid var(--line);border-radius:var(--radius);padding:20px;
  box-shadow:var(--shadow-sm);transition:transform .15s,border-color .15s}
.kpi::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:var(--grad-gold);opacity:.6}
.kpi:hover{transform:translateY(-2px);border-color:rgba(242,199,92,.4)}
.kpi .label{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:1px;font-weight:600}
.kpi .value{font-size:28px;font-weight:800;margin-top:10px;letter-spacing:-.5px}
.kpi .value.green{color:var(--green)}.kpi .value.gold{color:var(--gold)}
.kpi .value.blue{color:var(--blue)}.kpi .value.amber{color:var(--amber)}

/* ----------------------------- Sections -------------------------------- */
.section-title{font-size:13px;color:var(--muted);text-transform:uppercase;letter-spacing:1.4px;
  font-weight:700;margin:34px 0 16px;display:flex;align-items:center;gap:12px}
.section-title::after{content:'';flex:1;height:1px;
  background:linear-gradient(90deg,var(--line),transparent)}
.section-title .ab{font-size:11px;color:var(--accent2);border:1px solid var(--line);
  border-radius:8px;padding:3px 9px;font-weight:700;background:rgba(47,214,176,.08)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}

/* ------------------------------- Cards --------------------------------- */
.card{position:relative;display:block;background:linear-gradient(160deg,var(--panel),var(--panel2));
  border:1px solid var(--line);border-radius:var(--radius);padding:22px;
  transition:transform .16s ease,border-color .16s,box-shadow .16s;overflow:hidden}
.card::before{content:'';position:absolute;inset:0;border-radius:var(--radius);padding:1px;
  background:linear-gradient(160deg,rgba(242,199,92,.0),rgba(47,214,176,.0));
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);
  -webkit-mask-composite:xor;mask-composite:exclude;opacity:0;transition:opacity .16s}
.card:hover{transform:translateY(-3px);border-color:rgba(242,199,92,.45);box-shadow:var(--shadow)}
.card:hover::before{opacity:1;background:linear-gradient(160deg,rgba(242,199,92,.5),rgba(47,214,176,.4))}
.card h3{font-size:17px;margin-bottom:6px;line-height:1.32;font-weight:700}
.card p{color:var(--muted);font-size:13px;margin-top:8px;line-height:1.55}
.meta{display:flex;gap:8px;flex-wrap:wrap;margin-top:15px}
.tag{font-size:11px;font-weight:700;padding:3px 10px;border-radius:20px;
  background:rgba(212,175,55,.14);color:var(--gold);border:1px solid rgba(212,175,55,.18)}
.tag.level{background:rgba(96,165,250,.14);color:var(--blue);border-color:rgba(96,165,250,.18)}
.tag.time{background:rgba(47,214,176,.12);color:var(--accent2);border-color:rgba(47,214,176,.18)}
.pill{display:inline-block;padding:4px 11px;border-radius:20px;font-size:11px;font-weight:700}
.pill.done{background:rgba(52,211,153,.15);color:var(--green);border:1px solid rgba(52,211,153,.25)}
.pill.prog{background:rgba(96,165,250,.15);color:var(--blue);border:1px solid rgba(96,165,250,.25)}
.ribbon{position:absolute;top:14px;right:14px;font-size:10.5px;font-weight:800;letter-spacing:.6px;
  padding:5px 11px;border-radius:20px;background:var(--grad-gold);color:#06080f;
  box-shadow:0 6px 16px rgba(212,175,55,.4)}

/* ------------------------------- Panels -------------------------------- */
.panel{background:linear-gradient(165deg,var(--panel),rgba(20,27,45,.6));
  border:1px solid var(--line);border-radius:var(--radius);padding:26px;margin-bottom:22px;
  box-shadow:var(--shadow-sm)}
.panel h2{font-size:14px;margin-bottom:16px;color:var(--muted);text-transform:uppercase;
  letter-spacing:1.2px;font-weight:700}
.lesson{border-bottom:1px solid var(--line-soft);padding:16px 0}
.lesson:last-child{border-bottom:none}
.lesson h4{font-size:16px;margin-bottom:8px;color:var(--text);display:flex;align-items:center}
.lesson p{color:var(--muted);font-size:14px;line-height:1.7}
.lesson .num{display:inline-flex;width:28px;height:28px;border-radius:9px;align-items:center;
  justify-content:center;background:rgba(47,214,176,.14);color:var(--accent2);font-weight:800;
  font-size:13px;margin-right:12px;border:1px solid rgba(47,214,176,.2)}

/* ------------------------------- Buttons ------------------------------- */
.btn{display:inline-block;padding:11px 20px;border-radius:var(--radius-sm);font-size:14px;
  font-weight:700;border:1px solid var(--line);color:var(--text);cursor:pointer;
  background:rgba(255,255,255,.02);transition:transform .12s,border-color .12s,opacity .12s}
.btn:hover{border-color:rgba(242,199,92,.45);transform:translateY(-1px)}
.btn.primary{background:var(--grad-jewel);border:none;color:#06121f;
  box-shadow:0 10px 26px rgba(47,214,176,.28)}
.btn.gold{background:var(--grad-gold);border:none;color:#06080f;
  box-shadow:0 10px 26px rgba(212,175,55,.32)}
.btn.primary:hover,.btn.gold:hover{opacity:.94;transform:translateY(-1px)}
.btnrow{display:flex;gap:12px;flex-wrap:wrap;margin-top:18px}

/* -------------------------------- Exam --------------------------------- */
.q{border:1px solid var(--line);border-radius:14px;padding:18px;margin-bottom:16px;
  background:var(--panel2)}
.q .qt{font-size:15px;font-weight:700;margin-bottom:12px}
.opt{display:block;padding:11px 14px;border:1px solid var(--line);border-radius:var(--radius-sm);
  margin-bottom:8px;cursor:pointer;font-size:14px;color:var(--muted);transition:.12s}
.opt:hover{border-color:var(--accent);color:var(--text);background:rgba(212,175,55,.05)}
.opt input{margin-right:10px;accent-color:var(--accent2)}

/* ------------------------------- Footer -------------------------------- */
.foot{border-top:1px solid var(--line);margin-top:40px;
  background:linear-gradient(180deg,transparent,rgba(14,19,32,.5))}
.footgrid{max-width:1240px;margin:0 auto;padding:34px 30px 18px;
  display:grid;grid-template-columns:1.4fr 1fr 1fr;gap:28px}
.footcol h5{font-size:11px;text-transform:uppercase;letter-spacing:1.4px;color:var(--gold);
  margin-bottom:12px;font-weight:700}
.footcol p{color:var(--muted);font-size:13px;line-height:1.65;margin-bottom:6px}
.footcol a{color:var(--muted);font-size:13px;display:block;margin-bottom:8px;transition:color .12s}
.footcol a:hover{color:var(--accent2)}
.footbrand{display:flex;align-items:center;gap:11px;margin-bottom:12px;font-size:17px;font-weight:800}
.footbrand b{color:var(--accent2)}
.footnote{max-width:1240px;margin:0 auto;padding:14px 30px 30px;color:var(--muted);
  font-size:11.5px;border-top:1px solid var(--line-soft);
  display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap;align-items:center}
.footnote .sig{color:var(--gold);letter-spacing:1px;font-weight:700}

/* ------------------------------- Notes --------------------------------- */
.note{background:rgba(96,165,250,.08);border:1px solid var(--line);border-radius:12px;
  padding:14px 16px;color:var(--muted);font-size:13px;margin-bottom:20px;line-height:1.6}
.note.bad{background:rgba(255,107,107,.1);border-color:rgba(255,107,107,.3);color:#ffb3b3}
.note.good{background:rgba(52,211,153,.1);border-color:rgba(52,211,153,.3);color:#9af2cf}
.note a{color:var(--accent2);font-weight:600}

/* ------------------------------ Progress ------------------------------- */
.progress{height:9px;border-radius:9px;background:#0a0f1e;overflow:hidden;margin-top:12px;
  border:1px solid var(--line-soft)}
.progress > i{display:block;height:100%;background:var(--grad-jewel);
  box-shadow:0 0 12px rgba(47,214,176,.5)}
.ringwrap{display:flex;align-items:center;gap:24px;flex-wrap:wrap}
.ring{position:relative;width:128px;height:128px;border-radius:50%;flex:0 0 auto}
.ring::after{content:'';position:absolute;inset:11px;border-radius:50%;background:var(--panel);
  border:1px solid var(--line)}
.ring .rc{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;
  justify-content:center;z-index:1}
.ring .rc .rv{font-size:30px;font-weight:800;background:var(--grad-gold);
  -webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.ring .rc .rl{font-size:10px;text-transform:uppercase;letter-spacing:1.2px;color:var(--muted);margin-top:2px}
.ringmeta{flex:1;min-width:200px}
.ringmeta .rm-h{font-size:18px;font-weight:800;margin-bottom:6px}
.ringmeta p{color:var(--muted);font-size:13px;line-height:1.6}

/* --------------------------- Score bar list ---------------------------- */
.barlist{display:flex;flex-direction:column;gap:14px;margin-top:6px}
.barrow{display:grid;grid-template-columns:1fr auto;gap:6px;align-items:center}
.barrow .bl{font-size:13px;color:var(--text);font-weight:600}
.barrow .bv{font-size:12px;color:var(--green);font-weight:700}
.barrow .track{grid-column:1 / -1;height:8px;border-radius:8px;background:#0a0f1e;
  overflow:hidden;border:1px solid var(--line-soft)}
.barrow .track > i{display:block;height:100%;background:var(--grad-jewel)}

/* --------------------------- Recommendations --------------------------- */
.reco{display:block;background:var(--panel2);border:1px solid var(--line);
  border-radius:14px;padding:18px;transition:transform .15s,border-color .15s}
.reco:hover{transform:translateY(-2px);border-color:rgba(47,214,176,.4)}
.reco .rt{font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;
  color:var(--accent2);margin-bottom:8px}
.reco h4{font-size:16px;margin-bottom:6px;line-height:1.3}
.reco p{color:var(--muted);font-size:13px;line-height:1.55}

/* ------------------------------- Tables -------------------------------- */
.table{width:100%;border-collapse:collapse;font-size:13px}
.table th,.table td{text-align:left;padding:11px 12px;border-bottom:1px solid var(--line-soft)}
.table th{color:var(--muted);text-transform:uppercase;font-size:11px;letter-spacing:1px;font-weight:700}
.table tbody tr{transition:background .12s}
.table tbody tr:hover{background:rgba(242,199,92,.04)}
.score{font-size:44px;font-weight:800;letter-spacing:-1px}
.score.pass{color:var(--green)}.score.fail{color:var(--danger)}

/* ----------------------------- Certificate ----------------------------- */
.cert{position:relative;max-width:880px;margin:0 auto;text-align:center;overflow:hidden;
  background:
    radial-gradient(600px 240px at 50% -10%,rgba(242,199,92,.12),transparent 70%),
    linear-gradient(160deg,#0f1830,#0a1124);
  border:2px solid var(--gold);border-radius:var(--radius-lg);padding:50px 56px;
  box-shadow:0 28px 72px rgba(0,0,0,.6),inset 0 0 0 1px rgba(242,199,92,.12)}
.cert::before{content:'';position:absolute;inset:14px;border:1px solid rgba(242,199,92,.25);
  border-radius:16px;pointer-events:none}
.cert .seal{position:relative;font-size:12px;letter-spacing:5px;color:var(--gold);
  text-transform:uppercase;font-weight:700}
.cert .omega{position:relative;display:inline-flex;align-items:center;justify-content:center;
  width:58px;height:58px;border-radius:16px;margin:6px auto 4px;background:var(--grad-gold);
  color:#06080f;font-size:24px;font-weight:900;box-shadow:0 10px 28px rgba(212,175,55,.45)}
.cert h1{position:relative;font-size:36px;margin:14px 0 6px;font-weight:800;letter-spacing:-.5px;
  background:linear-gradient(135deg,var(--gold),var(--accent2));
  -webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.cert .sub{position:relative;color:var(--muted);font-size:14px;margin-bottom:4px}
.cert .name{position:relative;font-size:30px;font-weight:800;margin:14px 0 8px;letter-spacing:-.3px}
.cert .course{position:relative;font-size:19px;color:var(--accent2);font-weight:700;margin:6px 0 8px}
.cert .scoreline{position:relative;color:var(--muted);font-size:13px;margin-bottom:24px}
.cert .scoreline b{color:var(--gold)}
.cert .grid2{position:relative;display:grid;grid-template-columns:1fr 1fr;gap:18px 28px;
  margin-top:26px;border-top:1px solid var(--line);padding-top:22px;font-size:12px;
  color:var(--muted);text-align:left}
.cert .grid2 .k{font-size:10.5px;text-transform:uppercase;letter-spacing:1px}
.cert .grid2 b{display:block;color:var(--text);font-family:'Courier New',monospace;
  margin-top:5px;word-break:break-all;font-size:12.5px}
/* Verification panel */
.verify{position:relative;max-width:880px;margin:22px auto 0;background:var(--panel);
  border:1px solid var(--line);border-radius:var(--radius);padding:22px 26px}
.verify h3{font-size:12px;text-transform:uppercase;letter-spacing:1.4px;color:var(--gold);
  margin-bottom:16px;display:flex;align-items:center;gap:10px}
.verify h3 .vchk{display:inline-flex;width:20px;height:20px;border-radius:50%;
  background:rgba(52,211,153,.18);color:var(--green);align-items:center;justify-content:center;
  font-size:12px;font-weight:800}
.vgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}
.vrow{background:var(--panel2);border:1px solid var(--line-soft);border-radius:12px;padding:14px 16px}
.vrow .vk{font-size:10.5px;text-transform:uppercase;letter-spacing:1px;color:var(--muted)}
.vrow .vv{margin-top:6px;font-family:'Courier New',monospace;font-size:12.5px;color:var(--text);
  word-break:break-all}
.vrow .vv.glyph{font-family:inherit;font-size:22px}

/* ----------------------------- Responsive ------------------------------ */
@media (max-width:720px){
  .wrap{padding:26px 18px}
  .topbar{padding:12px 18px}
  .hero h1{font-size:26px}
  .footgrid{grid-template-columns:1fr;gap:20px}
  .cert{padding:36px 24px}
  .cert .grid2{grid-template-columns:1fr}
}

/* ------------------------------- Print --------------------------------- */
@media print{
  body{background:#fff;color:#111}
  .topbar,.foot,.btnrow,#kt-fab,#kt-panel,.crumbs{display:none !important}
  .wrap{padding:0}
  .cert{box-shadow:none;border:2px solid var(--gold-deep);background:#fff;color:#111;
    page-break-inside:avoid}
  .cert::before{border-color:rgba(184,136,31,.5)}
  .cert h1{-webkit-text-fill-color:#b8881f;color:#b8881f}
  .cert .name{color:#111}.cert .course{color:#0a7c63}
  .cert .seal{color:#b8881f}.cert .sub,.cert .scoreline,.cert .grid2{color:#333}
  .cert .grid2 b{color:#111}
  .verify{border-color:#ccc;background:#fff}
  .verify h3{color:#b8881f}.vrow{background:#f6f6f6;border-color:#ddd}
  .vrow .vk{color:#555}.vrow .vv{color:#111}
}
"""

HEAD = (
    '<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">'
    '<meta name="viewport" content="width=device-width,initial-scale=1">'
    '<meta name="theme-color" content="#06080f">'
    "<title>{{ title }} - KoreAcademy</title><style>" + STYLE + "</style></head><body>"
)

TOPBAR = (
    '<div class="topbar">'
    '<div class="brand"><a class="logo" href="/">'
    '<span class="emblem" aria-hidden="true"></span>'
    '<span class="wordmark"><span>Kore<b>Academy</b></span>'
    '<i class="tagline">Omega Sovereign</i></span>'
    "</a></div>"
    '<div class="right">'
    '<span class="tier">SOVEREIGN CERTIFICATION</span>'
    '<a href="/dashboard">Dashboard</a>'
    '<a href="/paths">Learning Paths</a>'
    '<a href="/catalogue/full">Full Catalogue</a>'
    '<a href="/tutor">AI Tutor</a>'
    '<a href="/my/certifications">My Certifications</a>'
    '{% if is_admin %}<a href="/admin">Admin</a>{% endif %}'
    '<span class="who">{{ user_email }}</span>'
    '<a class="btn" href="/auth/logout">Sign out</a>'
    "</div></div>"
)

FOOT = (
    '<div class="foot">'
    '<div class="footgrid">'
    '<div class="footcol">'
    '<div class="footbrand"><span class="emblem" aria-hidden="true"></span>'
    "Kore<b>Academy</b></div>"
    "<p>The sovereign certification academy of the KoreNet stack - settlement, "
    "ledger, compliance, banking, platform engineering, AI fleet operations, "
    "security and the business suite.</p>"
    "<p>Credentials are LICK-stamped and verifiable.</p>"
    "</div>"
    '<div class="footcol"><h5>Learn</h5>'
    '<a href="/">Catalogue</a>'
    '<a href="/catalogue/full">Full Catalogue</a>'
    '<a href="/tutor">AI Tutor</a>'
    '<a href="/my/certifications">My Certifications</a>'
    "</div>"
    '<div class="footcol"><h5>Platform</h5>'
    "<p>M365 single sign-on</p>"
    "<p>Credentials anchored with LICK</p>"
    "<p>Offline-capable - zero external CDNs</p>"
    "<p>Catalogue v{{ catalogue_version }}</p>"
    "</div>"
    "</div>"
    '<div class="footnote">'
    "<span>KoreAcademy - sovereign certification platform.</span>"
    '<span class="sig">OMEGA7777 SUPREME ETERNAL</span>'
    "</div>"
    "</div></body></html>"
)

# ----------------------------- Catalogue (home) ---------------------------- #
HOME_BODY = """
<div class="wrap">
  <div class="hero">
    <span class="eyebrow"><span class="spark"></span> KoreNet Sovereign Academy</span>
    <h1>KoreNet Certification Academy</h1>
    <p>Master the entire KoreNet sovereign stack - settlement, ledger, compliance,
       banking, platform engineering, AI fleet operations, security and the business
       suite. Complete a course, pass the exam, earn a verifiable KoreNet credential.</p>
    <div class="btnrow">
      <a class="btn gold" href="/dashboard">Your dashboard</a>
      <a class="btn" href="/catalogue/full">Browse full catalogue</a>
    </div>
  </div>
  <div class="kpis">
    <div class="kpi"><div class="label">Certification Tracks</div><div class="value gold">{{ track_count }}</div></div>
    <div class="kpi"><div class="label">Courses</div><div class="value blue">{{ course_count }}</div></div>
    <div class="kpi"><div class="label">Your Credentials</div><div class="value green">{{ earned_count }}</div></div>
    <div class="kpi"><div class="label">In Progress</div><div class="value amber">{{ in_progress_count }}</div></div>
  </div>
  {% for tr in tracks %}
  <div class="section-title"><span class="ab">{{ tr.abbr }}</span> {{ tr.name }}</div>
  <div class="grid">
    {% for c in tr.courses %}
    <a class="card" href="/course/{{ c.id }}">
      {% if c.id in earned_ids %}<div class="ribbon">CERTIFIED</div>{% endif %}
      <h3>{{ c.title }}</h3>
      <p>{{ c.summary }}</p>
      <div class="meta">
        <span class="tag level">{{ c.level }}</span>
        <span class="tag time">{{ c.minutes }} min</span>
        <span class="tag">{{ c.lessons|length }} lessons</span>
      </div>
    </a>
    {% endfor %}
  </div>
  {% endfor %}
</div>
"""

# ------------------------------ Course detail ------------------------------ #
COURSE_BODY = """
<div class="wrap">
  <div class="crumbs"><a href="/">Catalogue</a> / {{ course.track_name }} / {{ course.title }}</div>
  <div class="hero">
    <h1>{{ course.title }}</h1>
    <p>{{ course.summary }}</p>
    <div class="meta">
      <span class="tag level">{{ course.level }}</span>
      <span class="tag time">{{ course.minutes }} min</span>
      <span class="tag">{{ course.lessons|length }} lessons</span>
      <span class="tag">Pass mark {{ course.pass_mark }}%</span>
      {% if earned %}<span class="pill done">CERTIFIED</span>{% endif %}
    </div>
  </div>

  {% if earned %}
  <div class="note good">You are certified in this course. Credential
    <code>{{ earned.credential_id }}</code> issued {{ earned.issued }} - score {{ earned.score }}%.
    <a href="/certificate/{{ course.id }}">View certificate</a>.</div>
  {% endif %}

  <div class="panel">
    <h2>Curriculum</h2>
    {% for l in course.lessons %}
    <div class="lesson">
      <h4><span class="num">{{ loop.index }}</span>{{ l.title }}</h4>
      <p>{{ l.body }}</p>
    </div>
    {% endfor %}
  </div>

  <div class="panel">
    <h2>Certification Exam</h2>
    <p style="color:var(--muted);font-size:14px;line-height:1.6">
      {{ course.exam|length }} questions. Score {{ course.pass_mark }}% or higher to earn
      the <b style="color:var(--accent2)">{{ course.credential }}</b> credential.</p>
    <div class="btnrow">
      <a class="btn primary" href="/exam/{{ course.id }}">Take the exam</a>
      <a class="btn" href="/">Back to catalogue</a>
    </div>
  </div>
</div>
"""

# --------------------------------- Exam ------------------------------------ #
EXAM_BODY = """
<div class="wrap">
  <div class="crumbs"><a href="/">Catalogue</a> /
    <a href="/course/{{ course.id }}">{{ course.title }}</a> / Exam</div>
  <div class="hero">
    <h1>{{ course.title }} - Exam</h1>
    <p>Answer all {{ course.exam|length }} questions. You need {{ course.pass_mark }}% to pass.</p>
  </div>
  <form method="POST" action="/exam/{{ course.id }}">
    {% for q in course.exam %}
    {% set qi = loop.index0 %}
    <div class="q">
      <div class="qt">{{ loop.index }}. {{ q.q }}</div>
      {% for opt in q.options %}
      <label class="opt"><input type="radio" name="q{{ qi }}"
        value="{{ loop.index0 }}" required>{{ opt }}</label>
      {% endfor %}
    </div>
    {% endfor %}
    <div class="btnrow">
      <button class="btn primary" type="submit">Submit exam</button>
      <a class="btn" href="/course/{{ course.id }}">Cancel</a>
    </div>
  </form>
</div>
"""

# ------------------------------ Exam result -------------------------------- #
RESULT_BODY = """
<div class="wrap">
  <div class="crumbs"><a href="/">Catalogue</a> /
    <a href="/course/{{ course.id }}">{{ course.title }}</a> / Result</div>
  <div class="hero">
    <h1>Exam Result</h1>
    <p>{{ course.title }}</p>
  </div>
  <div class="panel" style="text-align:center">
    <div class="score {{ 'pass' if passed else 'fail' }}">{{ score }}%</div>
    <p style="color:var(--muted);margin-top:8px">{{ correct }} of {{ total }} correct -
      pass mark {{ course.pass_mark }}%</p>
    {% if passed %}
    <div class="note good" style="margin-top:18px">Congratulations - you earned the
      <b>{{ course.credential }}</b> credential.</div>
    <div class="btnrow" style="justify-content:center">
      <a class="btn gold" href="/certificate/{{ course.id }}">View your certificate</a>
      <a class="btn" href="/">Back to catalogue</a>
    </div>
    {% else %}
    <div class="note bad" style="margin-top:18px">Not quite - review the curriculum and try again.</div>
    <div class="btnrow" style="justify-content:center">
      <a class="btn primary" href="/exam/{{ course.id }}">Retake exam</a>
      <a class="btn" href="/course/{{ course.id }}">Review course</a>
    </div>
    {% endif %}
  </div>
</div>
"""

# ------------------------------ Certificate -------------------------------- #
CERT_BODY = """
<div class="wrap">
  <div class="crumbs"><a href="/my/certifications">My Certifications</a> / {{ course.title }}</div>
  <div class="cert">
    <div class="seal">KoreNet Sovereign Platform</div>
    <div class="omega" aria-hidden="true">7</div>
    <h1>Certificate of Achievement</h1>
    <div class="sub">This certifies that</div>
    <div class="name">{{ holder_name }}</div>
    <div class="sub">has successfully completed and passed</div>
    <div class="course">{{ course.credential }}</div>
    <div class="scoreline">{{ course.track_name }} - {{ course.level }} - score <b>{{ rec.score }}%</b></div>
    <div class="grid2">
      <div><span class="k">Credential ID</span><b>{{ rec.credential_id }}</b></div>
      <div><span class="k">Issued</span><b>{{ rec.issued }}</b></div>
      <div style="grid-column:1 / -1"><span class="k">Verification (LICK)</span><b>{{ rec.lick }}</b></div>
    </div>
  </div>

  {% if rec.anchor or rec.symbol or rec.passport_id %}
  <div class="verify">
    <h3><span class="vchk">+</span> Sovereign Verification</h3>
    <div class="vgrid">
      {% if rec.anchor and rec.anchor.anchor_id %}
      <div class="vrow"><div class="vk">KoreChain Anchor</div>
        <div class="vv">{{ rec.anchor.anchor_id }}</div></div>
      {% endif %}
      {% if rec.anchor and rec.anchor.ull_ref %}
      <div class="vrow"><div class="vk">ULL Reference</div>
        <div class="vv">{{ rec.anchor.ull_ref }}</div></div>
      {% endif %}
      {% if rec.symbol and rec.symbol.symbol_id %}
      <div class="vrow"><div class="vk">Sovereign Symbol</div>
        <div class="vv">{% if rec.symbol.glyph %}<span class="glyph">{{ rec.symbol.glyph }}</span> {% endif %}{{ rec.symbol.symbol_id }}</div></div>
      {% endif %}
      {% if rec.passport_id %}
      <div class="vrow"><div class="vk">KorePassport Credential</div>
        <div class="vv">{{ rec.passport_id }}</div></div>
      {% endif %}
    </div>
  </div>
  {% endif %}

  <div class="btnrow" style="justify-content:center;margin-top:22px">
    <a class="btn gold" href="javascript:window.print()">Print certificate</a>
    <a class="btn" href="/my/certifications">All certifications</a>
    <a class="btn" href="/">Catalogue</a>
  </div>
</div>
"""

# --------------------------- My certifications ----------------------------- #
MYCERTS_BODY = """
<div class="wrap">
  <div class="hero">
    <h1>My Certifications</h1>
    <p>Credentials you have earned on the KoreNet sovereign stack.</p>
  </div>
  {% if records %}
  {% set total_score = records|sum(attribute='score') %}
  {% set avg_score = (total_score // (records|length)) if records else 0 %}
  <div class="panel">
    <div class="ringwrap">
      <div class="ring" style="background:conic-gradient(var(--gold) {{ avg_score }}%, var(--line-soft) 0)">
        <div class="rc"><div class="rv">{{ records|length }}</div><div class="rl">Credentials</div></div>
      </div>
      <div class="ringmeta">
        <div class="rm-h">Average score {{ avg_score }}%</div>
        <p>You hold {{ records|length }} verifiable KoreNet credential{{ '' if records|length == 1 else 's' }},
           each LICK-stamped and anchored. Keep going to complete more tracks.</p>
        <div class="barlist">
          {% for r in records[:5] %}
          <div class="barrow">
            <span class="bl">{{ r.title }}</span>
            <span class="bv">{{ r.score }}%</span>
            <span class="track"><i style="width:{{ r.score }}%"></i></span>
          </div>
          {% endfor %}
        </div>
      </div>
    </div>
  </div>
  <div class="panel">
    <table class="table">
      <thead><tr><th>Credential</th><th>Track</th><th>Score</th><th>Issued</th><th>ID</th><th></th></tr></thead>
      <tbody>
        {% for r in records %}
        <tr>
          <td>{{ r.title }}</td>
          <td>{{ r.track_name }}</td>
          <td style="color:var(--green);font-weight:700">{{ r.score }}%</td>
          <td>{{ r.issued }}</td>
          <td style="font-family:monospace;color:var(--muted)">{{ r.credential_id }}</td>
          <td><a class="pill done" href="/certificate/{{ r.course_id }}">View</a></td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
  {% else %}
  <div class="note">No certifications yet. <a href="/">Browse the catalogue</a> and pass an exam to earn your first credential.</div>
  {% endif %}
</div>
"""

# ------------------------------- Dashboard --------------------------------- #
# Learner dashboard. Orchestrator wires a /dashboard route with context:
#   records (earned credentials), course_count, earned_count,
#   in_progress_count, recommendations (list of dicts: id/title/track_name/reason).
DASHBOARD_BODY = """
<div class="wrap">
  <div class="hero">
    <span class="eyebrow"><span class="spark"></span> Learner Dashboard</span>
    <h1>Your Sovereign Progress</h1>
    <p>Track your standing across the KoreNet certification stack, review your
       most recent credentials, and see what to study next.</p>
  </div>

  {% set pct = ((earned_count * 100) // course_count) if course_count else 0 %}
  <div class="panel">
    <div class="ringwrap">
      <div class="ring" style="background:conic-gradient(var(--gold) {{ pct }}%, var(--line-soft) 0)">
        <div class="rc"><div class="rv">{{ pct }}%</div><div class="rl">Complete</div></div>
      </div>
      <div class="ringmeta">
        <div class="rm-h">{{ earned_count }} of {{ course_count }} courses certified</div>
        <p>{{ in_progress_count }} course{{ '' if in_progress_count == 1 else 's' }} still in progress.
           Every passed exam mints a verifiable, LICK-stamped KoreNet credential.</p>
        <div class="progress"><i style="width:{{ pct }}%"></i></div>
      </div>
    </div>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="label">Credentials Earned</div><div class="value green">{{ earned_count }}</div></div>
    <div class="kpi"><div class="label">In Progress</div><div class="value amber">{{ in_progress_count }}</div></div>
    <div class="kpi"><div class="label">Courses Available</div><div class="value blue">{{ course_count }}</div></div>
    <div class="kpi"><div class="label">Completion</div><div class="value gold">{{ pct }}%</div></div>
  </div>

  <div class="section-title">Recent Credentials</div>
  {% if records %}
  <div class="grid">
    {% for r in records[:6] %}
    <a class="card" href="/certificate/{{ r.course_id }}">
      <div class="ribbon">CERTIFIED</div>
      <h3>{{ r.title }}</h3>
      <p>{{ r.track_name }}</p>
      <div class="meta">
        <span class="tag">{{ r.score }}%</span>
        <span class="tag time">{{ r.issued }}</span>
      </div>
    </a>
    {% endfor %}
  </div>
  {% else %}
  <div class="note">No credentials yet. <a href="/">Browse the catalogue</a> and pass an exam to earn your first KoreNet credential.</div>
  {% endif %}

  <div class="section-title">Recommended Next</div>
  {% if recommendations %}
  <div class="grid">
    {% for rec in recommendations %}
    {% if rec.id %}
    <a class="reco" href="/course/{{ rec.id }}">
      <div class="rt">Suggested track</div>
      <h4>{{ rec.title if rec.title else rec.id }}</h4>
      {% if rec.track_name %}<p>{{ rec.track_name }}</p>{% endif %}
      {% if rec.reason %}<p>{{ rec.reason }}</p>{% endif %}
    </a>
    {% else %}
    <div class="reco">
      <div class="rt">Suggested</div>
      <h4>{{ rec.title if rec.title else 'Continue learning' }}</h4>
      {% if rec.track_name %}<p>{{ rec.track_name }}</p>{% endif %}
      {% if rec.reason %}<p>{{ rec.reason }}</p>{% endif %}
    </div>
    {% endif %}
    {% endfor %}
  </div>
  {% else %}
  <div class="note">Pass more exams to unlock tailored recommendations.
    <a href="/catalogue/full">Explore the full catalogue</a> in the meantime.</div>
  {% endif %}
</div>
"""

# --------------------------------- Admin ----------------------------------- #
ADMIN_BODY = """
<div class="wrap">
  <div class="hero">
    <h1>Academy Admin</h1>
    <p>Platform-wide certification activity. Visible to portal admins and superadmins.</p>
  </div>
  <div class="kpis">
    <div class="kpi"><div class="label">Learners</div><div class="value blue">{{ learner_count }}</div></div>
    <div class="kpi"><div class="label">Credentials Issued</div><div class="value green">{{ issued_count }}</div></div>
    <div class="kpi"><div class="label">Exam Attempts</div><div class="value amber">{{ attempt_count }}</div></div>
    <div class="kpi"><div class="label">Courses</div><div class="value gold">{{ course_count }}</div></div>
  </div>
  <div class="panel">
    <h2>Recent Credentials</h2>
    <table class="table">
      <thead><tr><th>Learner</th><th>Credential</th><th>Score</th><th>Issued</th><th>ID</th></tr></thead>
      <tbody>
        {% for r in recent %}
        <tr>
          <td>{{ r.email }}</td>
          <td>{{ r.title }}</td>
          <td style="color:var(--green);font-weight:700">{{ r.score }}%</td>
          <td>{{ r.issued }}</td>
          <td style="font-family:monospace;color:var(--muted)">{{ r.credential_id }}</td>
        </tr>
        {% endfor %}
        {% if not recent %}<tr><td colspan="5" style="color:var(--muted)">No credentials issued yet.</td></tr>{% endif %}
      </tbody>
    </table>
  </div>
  {% if tutor_stats %}
  <div class="panel">
    <h2>AI Tutor Analytics</h2>
    <div class="kpis">
      <div class="kpi"><div class="label">Total Asks</div><div class="value blue">{{ tutor_stats.total|default(0) }}</div></div>
      <div class="kpi"><div class="label">LLM Mode</div><div class="value green">{{ tutor_stats.llm|default(0) }}</div></div>
      <div class="kpi"><div class="label">Offline Mode</div><div class="value amber">{{ tutor_stats.offline|default(0) }}</div></div>
      <div class="kpi"><div class="label">Last Mode</div><div class="value gold">{{ tutor_stats.last_mode|default('n/a') }}</div></div>
    </div>
  </div>
  {% endif %}
</div>
"""
