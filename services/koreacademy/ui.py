"""KoreAcademy server-rendered sovereign-themed HTML templates.

Pure-ASCII Jinja templates rendered with Flask render_template_string. Visual
language matches the KoreNet Business Suite (dark sovereign palette).
"""

BRAND = "KoreAcademy"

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
.right{display:flex;gap:14px;align-items:center;color:var(--muted);font-size:13px}
.tier{font-size:11px;border:1px solid var(--line);border-radius:20px;padding:4px 12px;color:var(--gold)}
.who{font-size:12px;color:var(--accent2)}
.wrap{max-width:1240px;margin:0 auto;padding:34px 30px}
.hero h1{font-size:30px;font-weight:800;margin-bottom:6px}
.hero p{color:var(--muted);font-size:15px;margin-bottom:8px;max-width:780px}
.crumbs{color:var(--muted);font-size:13px;margin-bottom:22px}
.crumbs a{color:var(--accent2)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:16px;margin:18px 0 26px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px}
.kpi .label{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:1px}
.kpi .value{font-size:26px;font-weight:800;margin-top:8px}
.kpi .value.green{color:var(--green)}.kpi .value.gold{color:var(--gold)}
.kpi .value.blue{color:var(--blue)}.kpi .value.amber{color:var(--amber)}
.section-title{font-size:14px;color:var(--muted);text-transform:uppercase;letter-spacing:1px;
  margin:30px 0 14px;display:flex;align-items:center;gap:10px}
.section-title .ab{font-size:11px;color:var(--accent2);border:1px solid var(--line);
  border-radius:8px;padding:2px 8px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}
.card{background:linear-gradient(160deg,var(--panel),var(--panel2));border:1px solid var(--line);
  border-radius:16px;padding:22px;transition:.15s;display:block;position:relative}
.card:hover{transform:translateY(-3px);border-color:var(--accent)}
.card h3{font-size:17px;margin-bottom:6px;line-height:1.3}
.card p{color:var(--muted);font-size:13px;margin-top:8px;line-height:1.5}
.meta{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}
.tag{font-size:11px;font-weight:700;padding:3px 10px;border-radius:20px;
  background:rgba(108,92,231,.16);color:#b9aef6}
.tag.level{background:rgba(96,165,250,.14);color:var(--blue)}
.tag.time{background:rgba(255,209,102,.12);color:var(--gold)}
.pill{display:inline-block;padding:3px 10px;border-radius:20px;font-size:11px;font-weight:700}
.pill.done{background:rgba(52,211,153,.15);color:var(--green)}
.pill.prog{background:rgba(96,165,250,.15);color:var(--blue)}
.ribbon{position:absolute;top:14px;right:14px;font-size:11px;font-weight:800;
  padding:4px 10px;border-radius:20px;background:rgba(52,211,153,.15);color:var(--green)}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:24px;margin-bottom:22px}
.panel h2{font-size:15px;margin-bottom:14px;color:var(--muted);text-transform:uppercase;letter-spacing:1px}
.lesson{border-bottom:1px solid rgba(38,49,90,.5);padding:16px 0}
.lesson:last-child{border-bottom:none}
.lesson h4{font-size:16px;margin-bottom:8px;color:var(--text)}
.lesson p{color:var(--muted);font-size:14px;line-height:1.65}
.lesson .num{display:inline-flex;width:26px;height:26px;border-radius:8px;align-items:center;
  justify-content:center;background:rgba(0,210,168,.14);color:var(--accent2);font-weight:800;
  font-size:13px;margin-right:10px}
.btn{display:inline-block;padding:11px 20px;border-radius:10px;font-size:14px;font-weight:700;
  border:1px solid var(--line);color:var(--text);cursor:pointer;background:transparent}
.btn.primary{background:linear-gradient(135deg,var(--accent),var(--accent2));border:none;color:#06121f}
.btn:hover{opacity:.92}
.btnrow{display:flex;gap:12px;flex-wrap:wrap;margin-top:18px}
.q{border:1px solid var(--line);border-radius:14px;padding:18px;margin-bottom:16px;background:var(--panel2)}
.q .qt{font-size:15px;font-weight:700;margin-bottom:12px}
.opt{display:block;padding:10px 14px;border:1px solid var(--line);border-radius:10px;margin-bottom:8px;
  cursor:pointer;font-size:14px;color:var(--muted);transition:.12s}
.opt:hover{border-color:var(--accent);color:var(--text)}
.opt input{margin-right:10px}
.foot{color:var(--muted);font-size:12px;text-align:center;padding:30px;border-top:1px solid var(--line);margin-top:30px}
.note{background:rgba(96,165,250,.1);border:1px solid var(--line);border-radius:12px;
  padding:14px 16px;color:var(--muted);font-size:13px;margin-bottom:20px}
.note.bad{background:rgba(255,107,107,.1);color:#ffb3b3}
.note.good{background:rgba(52,211,153,.1);color:#9af2cf}
.progress{height:8px;border-radius:8px;background:#0c1428;overflow:hidden;margin-top:12px}
.progress > i{display:block;height:100%;background:linear-gradient(90deg,var(--accent),var(--accent2))}
/* Certificate */
.cert{max-width:860px;margin:0 auto;background:linear-gradient(160deg,#0f1830,#0b1326);
  border:2px solid var(--gold);border-radius:18px;padding:48px 54px;text-align:center;
  box-shadow:0 24px 64px rgba(0,0,0,.55);position:relative}
.cert .seal{font-size:13px;letter-spacing:5px;color:var(--gold);text-transform:uppercase}
.cert h1{font-size:34px;margin:18px 0 6px;background:linear-gradient(135deg,#ffd166,#00d2a8);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent}
.cert .sub{color:var(--muted);font-size:14px;margin-bottom:26px}
.cert .name{font-size:28px;font-weight:800;margin:10px 0}
.cert .course{font-size:18px;color:var(--accent2);font-weight:700;margin:6px 0 22px}
.cert .grid2{display:flex;justify-content:space-between;gap:20px;margin-top:28px;
  border-top:1px solid var(--line);padding-top:20px;font-size:12px;color:var(--muted);text-align:left}
.cert .grid2 b{display:block;color:var(--text);font-family:monospace;margin-top:4px;word-break:break-all}
.table{width:100%;border-collapse:collapse;font-size:13px}
.table th,.table td{text-align:left;padding:10px 12px;border-bottom:1px solid rgba(38,49,90,.5)}
.table th{color:var(--muted);text-transform:uppercase;font-size:11px;letter-spacing:1px}
.score{font-size:42px;font-weight:800}
.score.pass{color:var(--green)}.score.fail{color:var(--danger)}
"""

HEAD = (
    '<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">'
    '<meta name="viewport" content="width=device-width,initial-scale=1">'
    "<title>{{ title }} - KoreAcademy</title><style>" + STYLE + "</style></head><body>"
)

TOPBAR = (
    '<div class="topbar"><div class="logo"><a href="/"><span class="dot"></span>'
    'Kore<b>Academy</b></a></div><div class="right">'
    '<span class="tier">SOVEREIGN CERTIFICATION</span>'
    '<a href="/catalogue/full">Full Catalogue</a>'
    '<a href="/tutor">AI Tutor</a>'
    '<a href="/my/certifications">My Certifications</a>'
    '{% if is_admin %}<a href="/admin">Admin</a>{% endif %}'
    '<span class="who">{{ user_email }}</span>'
    '<a class="btn" href="/auth/logout">Sign out</a>'
    "</div></div>"
)

FOOT = (
    '<div class="foot">KoreAcademy - sovereign certification platform - '
    "M365 single sign-on - credentials anchored with LICK - catalogue v{{ catalogue_version }}"
    "</div></body></html>"
)

# ----------------------------- Catalogue (home) ---------------------------- #
HOME_BODY = """
<div class="wrap">
  <div class="hero">
    <h1>KoreNet Certification Academy</h1>
    <p>Master the entire KoreNet sovereign stack - settlement, ledger, compliance,
       banking, platform engineering, AI fleet operations, security and the business
       suite. Complete a course, pass the exam, earn a verifiable KoreNet credential.</p>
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
      <a class="btn primary" href="/certificate/{{ course.id }}">View your certificate</a>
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
    <h1>Certificate of Achievement</h1>
    <div class="sub">This certifies that</div>
    <div class="name">{{ holder_name }}</div>
    <div class="sub">has successfully completed and passed</div>
    <div class="course">{{ course.credential }}</div>
    <div class="sub">{{ course.track_name }} - {{ course.level }} - score {{ rec.score }}%</div>
    <div class="grid2">
      <div>Credential ID<b>{{ rec.credential_id }}</b></div>
      <div>Issued<b>{{ rec.issued }}</b></div>
      <div>Verification (LICK)<b>{{ rec.lick }}</b></div>
    </div>
  </div>
  <div class="btnrow" style="justify-content:center;margin-top:22px">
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
</div>
"""
