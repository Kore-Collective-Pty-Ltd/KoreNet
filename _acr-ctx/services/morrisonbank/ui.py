"""MorrisonBank — server-rendered HTML templates (Jinja via render_template_string)."""

BRAND = "MorrisonBank"

_STYLE = """
*{margin:0;padding:0;box-sizing:border-box}
:root{
  --bg:#0b1020;--panel:#141b32;--panel2:#1b2444;--line:#26315a;--muted:#8d9bc4;
  --text:#eef2ff;--accent:#6c5ce7;--accent2:#00d2a8;--gold:#ffd166;--danger:#ff6b6b;
  --green:#34d399;--amber:#fbbf24;--blue:#60a5fa;
}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Roboto,sans-serif;background:
  radial-gradient(1200px 600px at 10% -10%,#1a2350 0%,transparent 60%),
  radial-gradient(1000px 500px at 110% 10%,#0e2a4a 0%,transparent 55%),var(--bg);
  color:var(--text);min-height:100vh}
a{color:var(--accent2);text-decoration:none}
.brand-dot{display:inline-block;width:14px;height:14px;border-radius:50%;
  background:linear-gradient(135deg,var(--accent),var(--accent2));margin-right:10px;vertical-align:middle}
.topbar{display:flex;justify-content:space-between;align-items:center;padding:16px 28px;
  background:rgba(20,27,50,.7);backdrop-filter:blur(8px);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:20}
.topbar .logo{font-size:20px;font-weight:700;letter-spacing:.5px}
.topbar .logo span{color:var(--accent2)}
.topbar .right{display:flex;align-items:center;gap:18px;font-size:14px;color:var(--muted)}
.layout{display:flex;min-height:calc(100vh - 65px)}
.side{width:230px;border-right:1px solid var(--line);padding:22px 14px;background:rgba(20,27,50,.45)}
.side a{display:flex;align-items:center;gap:10px;padding:11px 14px;border-radius:10px;color:var(--muted);
  font-size:14px;font-weight:500;margin-bottom:4px}
.side a:hover{background:var(--panel2);color:var(--text)}
.side a.active{background:linear-gradient(135deg,rgba(108,92,231,.25),rgba(0,210,168,.15));color:#fff;border:1px solid var(--line)}
.main{flex:1;padding:30px 36px;max-width:1200px}
.h1{font-size:24px;font-weight:700;margin-bottom:4px}
.sub{color:var(--muted);font-size:14px;margin-bottom:24px}
.cards-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:18px;margin-bottom:26px}
.kpi{background:linear-gradient(160deg,var(--panel),var(--panel2));border:1px solid var(--line);
  border-radius:16px;padding:22px}
.kpi .label{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:1px}
.kpi .value{font-size:26px;font-weight:700;margin-top:10px}
.kpi .value.green{color:var(--green)}.kpi .value.gold{color:var(--gold)}.kpi .value.blue{color:var(--blue)}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:22px;margin-bottom:22px}
.panel h2{font-size:16px;margin-bottom:16px;display:flex;justify-content:space-between;align-items:center}
table{width:100%;border-collapse:collapse}
th{text-align:left;padding:10px;font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:1px;border-bottom:1px solid var(--line)}
td{padding:12px 10px;font-size:14px;border-bottom:1px solid rgba(38,49,90,.5)}
tr:last-child td{border-bottom:none}
.pill{display:inline-block;padding:3px 10px;border-radius:20px;font-size:11px;font-weight:600}
.pill.active{background:rgba(52,211,153,.15);color:var(--green)}
.pill.frozen{background:rgba(251,191,36,.15);color:var(--amber)}
.pill.closed,.pill.cancelled,.pill.rejected{background:rgba(255,107,107,.15);color:var(--danger)}
.pill.pending{background:rgba(96,165,250,.15);color:var(--blue)}
.pill.credit{background:rgba(52,211,153,.15);color:var(--green)}
.pill.debit{background:rgba(255,107,107,.12);color:var(--danger)}
.btn{padding:10px 18px;border:none;border-radius:10px;font-size:14px;font-weight:600;cursor:pointer}
.btn-primary{background:linear-gradient(135deg,var(--accent),var(--accent2));color:#fff}
.btn-ghost{background:transparent;border:1px solid var(--line);color:var(--muted)}
.btn-danger{background:rgba(255,107,107,.15);color:var(--danger)}
.btn-sm{padding:6px 12px;font-size:12px}
.btn:hover{opacity:.9}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:22px}
@media(max-width:880px){.grid2{grid-template-columns:1fr}.side{display:none}}
label{display:block;font-size:12px;color:var(--muted);margin:14px 0 6px;text-transform:uppercase;letter-spacing:.5px}
input,select{width:100%;padding:12px 14px;background:var(--bg);border:1px solid var(--line);border-radius:10px;color:var(--text);font-size:15px;outline:none}
input:focus,select:focus{border-color:var(--accent)}
.amount{font-variant-numeric:tabular-nums;font-weight:600}
.pos{color:var(--green)}.neg{color:var(--danger)}
.bankcard{position:relative;border-radius:18px;padding:22px;height:180px;color:#fff;
  background:linear-gradient(135deg,#3a2f7a,#1b2444 60%,#0e3a52);border:1px solid var(--line);overflow:hidden}
.bankcard.frozen{filter:grayscale(.7) brightness(.8)}
.bankcard .net{position:absolute;top:18px;right:22px;font-weight:700;letter-spacing:1px}
.bankcard .pan{position:absolute;bottom:54px;left:22px;font-size:19px;letter-spacing:3px;font-family:monospace}
.bankcard .nm{position:absolute;bottom:20px;left:22px;font-size:13px;text-transform:uppercase;letter-spacing:1px}
.bankcard .exp{position:absolute;bottom:20px;right:22px;font-size:13px}
.bankcard .chip{position:absolute;top:60px;left:22px;width:42px;height:30px;border-radius:6px;background:linear-gradient(135deg,var(--gold),#b8860b)}
.toast{position:fixed;bottom:24px;right:24px;background:var(--panel2);border:1px solid var(--line);padding:14px 18px;border-radius:12px;font-size:14px;display:none;z-index:50}
.toast.show{display:block}
.toast.ok{border-color:var(--green)}.toast.err{border-color:var(--danger)}
.empty{text-align:center;color:var(--muted);padding:36px}
.flex{display:flex;gap:12px;align-items:center}
.flex-between{display:flex;justify-content:space-between;align-items:center}
.muted{color:var(--muted)}
.hero{max-width:480px;margin:0 auto;padding:60px 24px}
.hero .card{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:36px}
.hero h1{font-size:30px;margin-bottom:6px}
.hero p.tag{color:var(--muted);margin-bottom:24px}
.err-msg{background:rgba(255,107,107,.12);border:1px solid var(--danger);color:#ffb4b4;padding:12px;border-radius:10px;margin-bottom:16px;font-size:14px}
.switch{display:inline-flex;border:1px solid var(--line);border-radius:10px;overflow:hidden;margin-bottom:20px}
.switch a{padding:10px 20px;color:var(--muted);font-weight:600}
.switch a.on{background:var(--accent);color:#fff}
"""

_TOAST_JS = """
function toast(msg, ok){var t=document.getElementById('toast');t.textContent=msg;
t.className='toast show '+(ok?'ok':'err');setTimeout(function(){t.className='toast';},3200);}
async function api(method,path,body){
  var opt={method:method,headers:{'Content-Type':'application/json'},credentials:'same-origin'};
  if(body)opt.body=JSON.stringify(body);
  var r=await fetch(path,opt);var j={};try{j=await r.json();}catch(e){}
  if(!r.ok){throw new Error(j.error||('HTTP '+r.status));}return j;}
"""

_SIDEBAR = """
<div class="side">
  <a href="/app" class="{{ 'active' if active=='dashboard' }}">?? Dashboard</a>
  <a href="/app/accounts" class="{{ 'active' if active=='accounts' }}">?? Accounts</a>
  <a href="/app/cards" class="{{ 'active' if active=='cards' }}">?? Cards</a>
  <a href="/app/move" class="{{ 'active' if active=='move' }}">?? Move Money</a>
  <a href="/app/payees" class="{{ 'active' if active=='payees' }}">?? Payees</a>
  <a href="/app/transactions" class="{{ 'active' if active=='transactions' }}">?? Transactions</a>
</div>
"""

_TOPBAR = """
<div class="topbar">
  <div class="logo"><span class="brand-dot"></span>Morrison<span>Bank</span></div>
  <div class="right">
    <span>{{ customer.full_name }} · <span class="muted">{{ customer.email }}</span></span>
    <a href="/logout" class="btn btn-ghost btn-sm">Logout</a>
  </div>
</div>
"""

_HEAD = (
    """<!DOCTYPE html><html lang="en"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{ title }} · MorrisonBank</title><style>"""
    + _STYLE
    + """</style></head><body>"""
)

_FOOT = """<div id="toast" class="toast"></div></body></html>"""


def _shell(inner: str) -> str:
    return (
        _HEAD
        + _TOPBAR
        + '<div class="layout">'
        + _SIDEBAR
        + '<div class="main">'
        + inner
        + "</div></div>"
        + _FOOT
    )


# ?? Auth pages ???????????????????????????????????????????????????????????????

LANDING = (
    _HEAD
    + """
<div class="topbar"><div class="logo"><span class="brand-dot"></span>Morrison<span>Bank</span></div>
<div class="right"><a href="/login" class="btn btn-ghost btn-sm">Login</a></div></div>
<div class="hero">
  <div class="card">
    <h1>The sovereign neobank.</h1>
    <p class="tag">Multi-currency accounts, instant virtual cards, and real-time
    transfers on the KoreNet sovereign stack.</p>
    <div class="switch">
      <a href="/login" class="{{ 'on' if mode=='login' }}">Login</a>
      <a href="/register" class="{{ 'on' if mode=='register' }}">Open account</a>
    </div>
    {% if error %}<div class="err-msg">{{ error }}</div>{% endif %}
    {% if mode=='register' %}
    <form method="POST" action="/register">
      <label>Full name</label><input name="full_name" required autocomplete="name" value="{{ form.full_name or '' }}">
      <label>Email</label><input type="email" name="email" required autocomplete="email" value="{{ form.email or '' }}">
      <label>Phone</label><input name="phone" autocomplete="tel" value="{{ form.phone or '' }}">
      <label>Base currency</label>
      <select name="currency">
        {% for c in currencies %}<option value="{{ c }}" {{ 'selected' if c=='ZAR' }}>{{ c }}</option>{% endfor %}
      </select>
      <label>Password (min 8 chars)</label><input type="password" name="password" required autocomplete="new-password">
      <button class="btn btn-primary" style="width:100%;margin-top:22px">Open my account</button>
    </form>
    {% else %}
    <form method="POST" action="/login">
      <label>Email</label><input type="email" name="email" required autocomplete="email" value="{{ form.email or '' }}">
      <label>Password</label><input type="password" name="password" required autocomplete="current-password">
      <button class="btn btn-primary" style="width:100%;margin-top:22px">Login</button>
    </form>
    {% endif %}
    <p class="muted" style="margin-top:20px;font-size:13px">Secured with JWT · PBKDF2 · double-entry ledger</p>
  </div>
</div>"""
    + _FOOT
)


# ?? Dashboard ????????????????????????????????????????????????????????????????

DASHBOARD = _shell(
    """
<div class="h1">Welcome back, {{ customer.full_name.split(' ')[0] }}</div>
<div class="sub">Here's your money at a glance.</div>
<div class="cards-row">
  {% for cur, t in networth.by_currency.items() %}
  <div class="kpi"><div class="label">{{ cur }} balance</div><div class="value green">{{ t.display }}</div></div>
  {% endfor %}
  <div class="kpi"><div class="label">Accounts</div><div class="value blue">{{ accounts|length }}</div></div>
  <div class="kpi"><div class="label">Active cards</div><div class="value gold">{{ cards|selectattr('status','equalto','active')|list|length }}</div></div>
</div>
<div class="grid2">
  <div class="panel">
    <h2>Accounts <a href="/app/accounts" class="muted" style="font-size:13px">Manage ?</a></h2>
    <table><tbody>
      {% for a in accounts %}
      <tr>
        <td><strong>{{ a.name }}</strong><br><span class="muted" style="font-size:12px">{{ a.type|title }} · {{ a.account_number }}</span></td>
        <td style="text-align:right"><span class="amount">{{ a.balance_display }}</span><br><span class="pill {{ a.status }}">{{ a.status }}</span></td>
      </tr>
      {% else %}<tr><td class="empty">No accounts yet</td></tr>{% endfor %}
    </tbody></table>
  </div>
  <div class="panel">
    <h2>Recent activity <a href="/app/transactions" class="muted" style="font-size:13px">View all ?</a></h2>
    <table><tbody>
      {% for t in transactions %}
      <tr>
        <td><strong>{{ t.counterparty }}</strong><br><span class="muted" style="font-size:12px">{{ t.description }}</span></td>
        <td style="text-align:right"><span class="amount {{ 'pos' if t.direction=='credit' else 'neg' }}">{{ t.signed_amount_display }}</span></td>
      </tr>
      {% else %}<tr><td class="empty">No transactions yet — add money to get started</td></tr>{% endfor %}
    </tbody></table>
  </div>
</div>
<div class="panel">
  <h2>Add money <span class="muted" style="font-size:12px">Simulated inbound funding</span></h2>
  <div class="grid2">
    <div>
      <label>To account</label>
      <select id="dep_acct">{% for a in accounts %}<option value="{{ a.id }}">{{ a.name }} · {{ a.currency }} ({{ a.account_number }})</option>{% endfor %}</select>
    </div>
    <div>
      <label>Amount</label><input id="dep_amt" type="text" inputmode="decimal" placeholder="1000.00">
    </div>
  </div>
  <button class="btn btn-primary" style="margin-top:18px" onclick="addMoney()">Add money</button>
</div>
<script>"""
    + _TOAST_JS
    + """
async function addMoney(){
  try{var j=await api('POST','/api/v1/deposits',{account_id:document.getElementById('dep_acct').value,amount:document.getElementById('dep_amt').value});
  toast('Added '+j.transaction.amount_display,true);setTimeout(function(){location.reload();},900);}catch(e){toast(e.message,false);}
}
</script>"""
)


# ?? Accounts ?????????????????????????????????????????????????????????????????

ACCOUNTS = _shell(
    """
<div class="flex-between"><div><div class="h1">Accounts</div><div class="sub">Open and manage your accounts.</div></div>
<button class="btn btn-primary" onclick="document.getElementById('newacct').scrollIntoView()">+ New account</button></div>
<div class="panel">
  <table>
    <thead><tr><th>Name</th><th>Type</th><th>Number</th><th>Currency</th><th style="text-align:right">Balance</th><th>Status</th><th></th></tr></thead>
    <tbody>
      {% for a in accounts %}
      <tr>
        <td><strong>{{ a.name }}</strong></td><td>{{ a.type|title }}</td>
        <td class="muted">{{ a.account_number }}</td><td>{{ a.currency }}</td>
        <td style="text-align:right"><span class="amount">{{ a.balance_display }}</span></td>
        <td><span class="pill {{ a.status }}">{{ a.status }}</span></td>
        <td style="text-align:right">
          {% if a.status=='active' %}<button class="btn btn-ghost btn-sm" onclick="acctStatus('{{ a.id }}','frozen')">Freeze</button>
          {% elif a.status=='frozen' %}<button class="btn btn-ghost btn-sm" onclick="acctStatus('{{ a.id }}','active')">Unfreeze</button>{% endif %}
        </td>
      </tr>
      {% endfor %}
    </tbody>
  </table>
</div>
<div class="panel" id="newacct">
  <h2>Open a new account</h2>
  <div class="grid2">
    <div><label>Name</label><input id="na_name" placeholder="Holiday fund"></div>
    <div><label>Type</label><select id="na_type"><option value="current">Current</option><option value="savings">Savings</option></select></div>
    <div><label>Currency</label><select id="na_cur">{% for c in currencies %}<option value="{{ c }}">{{ c }}</option>{% endfor %}</select></div>
  </div>
  <button class="btn btn-primary" style="margin-top:18px" onclick="openAcct()">Open account</button>
</div>
<script>"""
    + _TOAST_JS
    + """
async function openAcct(){try{await api('POST','/api/v1/accounts',{name:document.getElementById('na_name').value,type:document.getElementById('na_type').value,currency:document.getElementById('na_cur').value});toast('Account opened',true);setTimeout(function(){location.reload();},800);}catch(e){toast(e.message,false);}}
async function acctStatus(id,s){try{await api('PATCH','/api/v1/accounts/'+id,{status:s});toast('Updated',true);setTimeout(function(){location.reload();},700);}catch(e){toast(e.message,false);}}
</script>"""
)


# ?? Cards ????????????????????????????????????????????????????????????????????

CARDS = _shell(
    """
<div class="flex-between"><div><div class="h1">Cards</div><div class="sub">Issue virtual cards and control them instantly.</div></div></div>
<div class="cards-row">
  {% for c in cards %}
  <div>
    <div class="bankcard {{ 'frozen' if c.status!='active' }}">
      <div class="net">{{ c.network }}</div><div class="chip"></div>
      <div class="pan">{{ c.masked_pan }}</div>
      <div class="nm">{{ c.cardholder }}</div><div class="exp">{{ c.expiry }}</div>
    </div>
    <div class="flex-between" style="margin-top:10px">
      <span class="pill {{ c.status }}">{{ c.status }}</span>
      <div class="flex">
        {% if c.status=='active' %}<button class="btn btn-ghost btn-sm" onclick="cardStatus('{{ c.id }}','frozen')">Freeze</button>
        {% elif c.status=='frozen' %}<button class="btn btn-ghost btn-sm" onclick="cardStatus('{{ c.id }}','active')">Unfreeze</button>{% endif %}
        {% if c.status!='cancelled' %}<button class="btn btn-danger btn-sm" onclick="cardStatus('{{ c.id }}','cancelled')">Cancel</button>{% endif %}
      </div>
    </div>
  </div>
  {% else %}<div class="empty">No cards yet</div>{% endfor %}
</div>
<div class="panel">
  <h2>Issue a new virtual card</h2>
  <div class="grid2">
    <div><label>Linked account</label><select id="ci_acct">{% for a in accounts %}<option value="{{ a.id }}">{{ a.name }} · {{ a.currency }}</option>{% endfor %}</select></div>
    <div><label>Type</label><select id="ci_type"><option value="virtual">Virtual</option><option value="physical">Physical</option></select></div>
  </div>
  <button class="btn btn-primary" style="margin-top:18px" onclick="issueCard()">Issue card</button>
</div>
<script>"""
    + _TOAST_JS
    + """
async function issueCard(){try{await api('POST','/api/v1/cards',{account_id:document.getElementById('ci_acct').value,type:document.getElementById('ci_type').value});toast('Card issued',true);setTimeout(function(){location.reload();},800);}catch(e){toast(e.message,false);}}
async function cardStatus(id,s){try{await api('PATCH','/api/v1/cards/'+id,{status:s});toast('Card '+s,true);setTimeout(function(){location.reload();},700);}catch(e){toast(e.message,false);}}
</script>"""
)


# ?? Move money (transfer + pay payee) ????????????????????????????????????????

MOVE = _shell(
    """
<div class="h1">Move money</div><div class="sub">Transfer between your accounts or pay a saved payee.</div>
<div class="grid2">
  <div class="panel">
    <h2>Transfer between accounts</h2>
    <label>From</label><select id="tf_from">{% for a in accounts %}<option value="{{ a.id }}">{{ a.name }} · {{ a.balance_display }}</option>{% endfor %}</select>
    <label>To</label><select id="tf_to">{% for a in accounts %}<option value="{{ a.id }}">{{ a.name }} · {{ a.currency }}</option>{% endfor %}</select>
    <label>Amount</label><input id="tf_amt" type="text" inputmode="decimal" placeholder="250.00">
    <label>Reference</label><input id="tf_desc" placeholder="Savings top-up">
    <button class="btn btn-primary" style="margin-top:18px" onclick="doTransfer()">Transfer</button>
  </div>
  <div class="panel">
    <h2>Pay a payee</h2>
    {% if payees %}
    <label>From account</label><select id="pp_from">{% for a in accounts %}<option value="{{ a.id }}">{{ a.name }} · {{ a.balance_display }}</option>{% endfor %}</select>
    <label>Payee</label><select id="pp_payee">{% for p in payees %}<option value="{{ p.id }}">{{ p.name }} · {{ p.account_number }} ({{ p.currency }})</option>{% endfor %}</select>
    <label>Amount</label><input id="pp_amt" type="text" inputmode="decimal" placeholder="500.00">
    <label>Reference</label><input id="pp_desc" placeholder="Invoice 0042">
    <button class="btn btn-primary" style="margin-top:18px" onclick="payPayee()">Pay</button>
    {% else %}<div class="empty">No payees yet. <a href="/app/payees">Add one ?</a></div>{% endif %}
  </div>
</div>
<script>"""
    + _TOAST_JS
    + """
async function doTransfer(){try{var j=await api('POST','/api/v1/transfers',{from_account_id:document.getElementById('tf_from').value,to_account_id:document.getElementById('tf_to').value,amount:document.getElementById('tf_amt').value,description:document.getElementById('tf_desc').value});toast('Transferred · '+j.reference,true);setTimeout(function(){location.reload();},1000);}catch(e){toast(e.message,false);}}
async function payPayee(){try{var j=await api('POST','/api/v1/payments',{from_account_id:document.getElementById('pp_from').value,payee_id:document.getElementById('pp_payee').value,amount:document.getElementById('pp_amt').value,description:document.getElementById('pp_desc').value});toast('Paid · '+j.reference,true);setTimeout(function(){location.reload();},1000);}catch(e){toast(e.message,false);}}
</script>"""
)


# ?? Payees ???????????????????????????????????????????????????????????????????

PAYEES = _shell(
    """
<div class="h1">Payees</div><div class="sub">Manage your saved beneficiaries.</div>
<div class="panel">
  <table>
    <thead><tr><th>Name</th><th>Account</th><th>Bank</th><th>Branch</th><th>Currency</th><th></th></tr></thead>
    <tbody>
      {% for p in payees %}
      <tr><td><strong>{{ p.name }}</strong></td><td class="muted">{{ p.account_number }}</td><td>{{ p.bank_name }}</td>
      <td class="muted">{{ p.branch_code }}</td><td>{{ p.currency }}</td>
      <td style="text-align:right"><button class="btn btn-danger btn-sm" onclick="delPayee('{{ p.id }}')">Remove</button></td></tr>
      {% else %}<tr><td colspan="6" class="empty">No payees yet</td></tr>{% endfor %}
    </tbody>
  </table>
</div>
<div class="panel">
  <h2>Add a payee</h2>
  <div class="grid2">
    <div><label>Name</label><input id="pa_name" placeholder="Acme Suppliers"></div>
    <div><label>Account number</label><input id="pa_acct" placeholder="1234567890"></div>
    <div><label>Bank</label><input id="pa_bank" placeholder="First National Bank"></div>
    <div><label>Branch code</label><input id="pa_branch" placeholder="250655"></div>
    <div><label>Currency</label><select id="pa_cur">{% for c in currencies %}<option value="{{ c }}">{{ c }}</option>{% endfor %}</select></div>
    <div><label>Reference</label><input id="pa_ref" placeholder="optional"></div>
  </div>
  <button class="btn btn-primary" style="margin-top:18px" onclick="addPayee()">Add payee</button>
</div>
<script>"""
    + _TOAST_JS
    + """
async function addPayee(){try{await api('POST','/api/v1/payees',{name:document.getElementById('pa_name').value,account_number:document.getElementById('pa_acct').value,bank_name:document.getElementById('pa_bank').value,branch_code:document.getElementById('pa_branch').value,currency:document.getElementById('pa_cur').value,reference:document.getElementById('pa_ref').value});toast('Payee added',true);setTimeout(function(){location.reload();},800);}catch(e){toast(e.message,false);}}
async function delPayee(id){if(!confirm('Remove this payee?'))return;try{await api('DELETE','/api/v1/payees/'+id);toast('Removed',true);setTimeout(function(){location.reload();},700);}catch(e){toast(e.message,false);}}
</script>"""
)


# ?? Transactions ?????????????????????????????????????????????????????????????

TRANSACTIONS = _shell(
    """
<div class="h1">Transactions</div><div class="sub">Every posting on your accounts.</div>
<div class="panel">
  <table>
    <thead><tr><th>Date</th><th>Counterparty</th><th>Category</th><th>Reference</th><th style="text-align:right">Amount</th><th style="text-align:right">Balance</th></tr></thead>
    <tbody>
      {% for t in transactions %}
      <tr>
        <td class="muted" style="font-size:12px">{{ t.created_at[:19].replace('T',' ') }}</td>
        <td><strong>{{ t.counterparty }}</strong><br><span class="muted" style="font-size:12px">{{ t.description }}</span></td>
        <td><span class="pill {{ t.direction }}">{{ t.category }}</span></td>
        <td class="muted" style="font-size:12px">{{ t.reference }}</td>
        <td style="text-align:right"><span class="amount {{ 'pos' if t.direction=='credit' else 'neg' }}">{{ t.signed_amount_display }}</span></td>
        <td style="text-align:right" class="muted">{{ t.balance_after }}</td>
      </tr>
      {% else %}<tr><td colspan="6" class="empty">No transactions yet</td></tr>{% endfor %}
    </tbody>
  </table>
</div>"""
)
