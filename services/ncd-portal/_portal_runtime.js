
async function handleCisUpload(input) {
  const file = input.files[0];
  if (!file) return;
  const statusEl = document.getElementById('cis-status');
  statusEl.textContent = 'Uploading...';
  statusEl.style.color = '#d29922';
  const fd = new FormData();
  fd.append('file', file);
  try {
    const resp = await fetch('/api/upload-cis', { method: 'POST', body: fd });
    const result = await resp.json();
    if (result.success) {
      document.getElementById('cisRefInput').value = result.cis_ref;
      statusEl.textContent = '✓ ' + result.original_name;
      statusEl.style.color = '#3fb950';
    } else {
      statusEl.textContent = 'Upload failed';
      statusEl.style.color = '#f85149';
    }
  } catch (err) {
    statusEl.textContent = 'Upload error';
    statusEl.style.color = '#f85149';
  }
}

async function submitNCD(e) {
  e.preventDefault();
  const form = document.getElementById('ncdForm');
  const fd = new FormData(form);
  const data = {};
  fd.forEach((v, k) => { data[k] = v; });
  // Handle checkboxes (they only appear in FormData if checked)
  ['callable','puttable','long_form','include_isin','include_clearstream','include_euroclear',
   'include_binance','include_bloomberg','include_pacs','transmit_intrabank',
   'immediate_put','register_okx','tokenise_beneficiary','retain_isin','change_isin','settle_standard_bank',
   'isin_immutable','cusip_immutable','cins_immutable'].forEach(cb => {
    var el = form.querySelector('[name="'+cb+'"]');
    if (el) data[cb] = el.checked;
  });
  data.cis_ref = (form.querySelector('[name="cis_ref"]') || {}).value || '';
  data.include_isin = true;
  data.amount = parseFloat(data.amount);
  data.period_years = parseInt(data.period_years);
  data.coupon_rate = parseFloat(data.coupon_rate);

  document.getElementById('submitBtn').disabled = true;
  document.getElementById('loading').classList.add('visible');
  document.getElementById('resultPanel').classList.remove('visible');

  try {
    const resp = await fetch('/api/generate', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    });
    const result = await resp.json();
    if (result.success) {
      document.getElementById('res-ncd-id').textContent = result.ncd_id;
      document.getElementById('res-instr-type').textContent = result.instrument_type_label || result.instrument_type;
      document.getElementById('res-isin').textContent = result.isin;
      document.getElementById('res-cusip').textContent = result.cusip;
      if (result.cins) {
        document.getElementById('res-cins-wrap').style.display = '';
        document.getElementById('res-cins').textContent = result.cins;
      }
      document.getElementById('res-uetr').textContent = result.uetr;
      document.getElementById('res-delivery').textContent = result.delivery_method || 'SWIFT';
      document.getElementById('res-koreid').textContent = result.instrument_kore_id;
      document.getElementById('res-count').textContent = result.documents.length + ' documents';
      const dl = document.getElementById('docList');
      dl.innerHTML = '';
      result.documents.forEach(d => {
        const li = document.createElement('li');
        li.textContent = d;
        dl.appendChild(li);
      });
      var finalPdf = result.final_pack_pdf || result.files.find(function(f) {
        return /^Kore_Nation_Final_[A-Za-z_]+_Pack_.*_Full_Pack\.pdf$/.test(f);
      });
      if (result.instrument_kore_id) {
        var kidInp = document.getElementById('instrumentKoreIdInput');
        if (kidInp) kidInp.value = result.instrument_kore_id;
      }
      var pdfUrl = '/api/download/' + encodeURIComponent(finalPdf || result.zip_filename);
      var zipUrl = '/api/download/' + encodeURIComponent(result.zip_filename);
      document.getElementById('downloadPdfLink').href = pdfUrl;
      document.getElementById('downloadLink').href = zipUrl;
      document.getElementById('resultPanel').classList.add('visible');
      // Immediately trigger download of the final PDF pack
      _triggerDownload(pdfUrl, finalPdf || result.zip_filename);
    } else {
      alert('Error: ' + (result.error || 'Unknown error'));
    }
  } catch (err) {
    alert('Error: ' + err.message);
  } finally {
    document.getElementById('loading').classList.remove('visible');
    document.getElementById('submitBtn').disabled = false;
  }
}
function _triggerDownload(url, filename) {
  try {
    var a = document.createElement('a');
    a.href = url;
    a.download = filename || '';
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    setTimeout(function() { document.body.removeChild(a); }, 1000);
  } catch(e) { /* best-effort */ }
}
function showTab(tab) {
  var issue = document.getElementById('tab-issue');
  var registry = document.getElementById('tab-registry');
  var analytics = document.getElementById('tab-analytics');
  var issueBtn = document.getElementById('tab-issue-btn');
  var regBtn = document.getElementById('tab-registry-btn');
  var analyticsBtn = document.getElementById('tab-analytics-btn');
  if (issue) issue.style.display = 'none';
  if (registry) registry.style.display = 'none';
  if (analytics) analytics.style.display = 'none';
  if (issueBtn) issueBtn.classList.remove('active');
  if (regBtn) regBtn.classList.remove('active');
  if (analyticsBtn) analyticsBtn.classList.remove('active');
  if (tab === 'issue') {
    if (issue) issue.style.display = '';
    if (issueBtn) issueBtn.classList.add('active');
  } else if (tab === 'analytics') {
    if (analytics) analytics.style.display = '';
    if (analyticsBtn) analyticsBtn.classList.add('active');
    loadAnalytics();
  } else {
    if (registry) registry.style.display = '';
    if (regBtn) regBtn.classList.add('active');
    loadRegistry();
  }
}
function toggleCINS(val) {
  var wrapper = document.getElementById('cinsFieldWrapper');
  if (!wrapper) return;
  var nonus = val && !/(^|\s)(us|usa|united states|ca|canada)(\s|$)/i.test(val.trim());
  wrapper.style.opacity = nonus ? '1' : '0.45';
}
var _instrTypeLabels = {
  'NCD': 'NCD', 'CORPORATE_NCD': 'Corporate NCD', 'SOVEREIGN_SURETY': 'Sovereign Surety',
  'CORPORATE_SURETY': 'Corporate Surety', 'PROMISSORY_BOND': 'Promissory Bond', 'TREASURY_BILL': 'Treasury Bill',
  'KBOND': 'KoreBond'
};
var _instrBadge = {
  'NCD': '', 'CORPORATE_NCD': 'corporate-ncd', 'SOVEREIGN_SURETY': 'surety', 'CORPORATE_SURETY': 'surety',
  'PROMISSORY_BOND': 'bond', 'KBOND': 'bond', 'TREASURY_BILL': 'tbill'
};
var _registryData = [];
// Registry renders all rows (no client paging). Prior 60-row "Show more" batches avoided
// multi-MB DOM freezes with 366+ instruments; full table is acceptable at current scale.
var _registryLoaded = false;
var _gridState = {};
function _gridHeaderLabel(th) {
  return (th.textContent || '').replace(/[▲▼]/g, '').trim();
}
function _gridIsActionColumn(th, idx, total) {
  var label = _gridHeaderLabel(th);
  if (!label || label === '—' || label === '-') return true;
  if (/^actions?$/i.test(label)) return true;
  if (idx === total - 1 && label.length <= 2) return true;
  return false;
}
function applyGridFilters(tblId) {
  var tbl = document.getElementById(tblId);
  if (!tbl) return;
  var globalQ = (tbl._gridGlobalQ || '').toLowerCase();
  var colFilters = {};
  tbl.querySelectorAll('.grid-col-filter').forEach(function(inp) {
    var v = (inp.value || '').trim().toLowerCase();
    if (v) colFilters[parseInt(inp.getAttribute('data-col'), 10)] = v;
  });
  tbl.querySelectorAll('tbody tr:not(.group-header-row)').forEach(function(r) {
    var show = true;
    if (globalQ && r.textContent.toLowerCase().indexOf(globalQ) < 0) show = false;
    if (show) {
      for (var colIdx in colFilters) {
        if (!colFilters.hasOwnProperty(colIdx)) continue;
        var cell = r.cells[parseInt(colIdx, 10)];
        if (!cell || cell.textContent.toLowerCase().indexOf(colFilters[colIdx]) < 0) {
          show = false;
          break;
        }
      }
    }
    r.style.display = show ? '' : 'none';
  });
}
function sortGridColumn(tblId, colIdx) {
  var tbl = document.getElementById(tblId);
  if (!tbl) return;
  var tbody = tbl.querySelector('tbody');
  if (!tbody) return;
  var state = _gridState[tblId] = _gridState[tblId] || { sortCol: null, sortDir: 'asc' };
  if (state.sortCol === colIdx) state.sortDir = state.sortDir === 'asc' ? 'desc' : 'asc';
  else { state.sortCol = colIdx; state.sortDir = 'asc'; }
  var headerRow = tbl.querySelector('thead tr:first-child');
  if (headerRow) {
    Array.prototype.forEach.call(headerRow.cells, function(th, i) {
      th.classList.remove('grid-sort-asc', 'grid-sort-desc');
      if (i === state.sortCol) th.classList.add(state.sortDir === 'asc' ? 'grid-sort-asc' : 'grid-sort-desc');
    });
  }
  var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr:not(.group-header-row)'));
  rows.sort(function(a, b) {
    var ta = ((a.cells[colIdx] && a.cells[colIdx].textContent) || '').trim();
    var tb = ((b.cells[colIdx] && b.cells[colIdx].textContent) || '').trim();
    var na = parseFloat(ta.replace(/[^0-9.-]/g, ''));
    var nb = parseFloat(tb.replace(/[^0-9.-]/g, ''));
    var cmp;
    if (!isNaN(na) && !isNaN(nb) && /\d/.test(ta) && /\d/.test(tb)) cmp = na - nb;
    else cmp = ta.localeCompare(tb, undefined, { numeric: true, sensitivity: 'base' });
    return state.sortDir === 'asc' ? cmp : -cmp;
  });
  rows.forEach(function(r) { tbody.appendChild(r); });
  applyGridFilters(tblId);
}
function initSortableFilterGrid(tbl) {
  if (!tbl || tbl.dataset.gridEnhanced) return;
  var thead = tbl.querySelector('thead');
  var tbody = tbl.querySelector('tbody');
  if (!thead || !tbody) return;
  var headerRow = thead.querySelector('tr');
  if (!headerRow || thead.querySelector('.grid-filter-row')) return;
  if (!tbl.id) tbl.id = 'grid-' + Math.random().toString(36).slice(2, 10);
  tbl.dataset.gridEnhanced = '1';
  if (!tbl.classList.contains('data-grid')) tbl.classList.add('data-grid');
  _gridState[tbl.id] = { sortCol: null, sortDir: 'asc' };
  var colCount = headerRow.cells.length;
  Array.prototype.forEach.call(headerRow.cells, function(th, idx) {
    if (_gridIsActionColumn(th, idx, colCount)) {
      th.classList.add('grid-no-sort');
      return;
    }
    th.classList.add('grid-sortable');
    th.title = 'Click to sort by ' + _gridHeaderLabel(th);
    th.addEventListener('click', function() { sortGridColumn(tbl.id, idx); });
  });
  var filterRow = document.createElement('tr');
  filterRow.className = 'grid-filter-row';
  Array.prototype.forEach.call(headerRow.cells, function(th, idx) {
    var cell = document.createElement('th');
    if (th.classList.contains('grid-no-sort')) {
      cell.innerHTML = '';
    } else {
      var inp = document.createElement('input');
      inp.type = 'text';
      inp.className = 'grid-col-filter';
      inp.setAttribute('data-col', String(idx));
      inp.placeholder = 'Filter ' + _gridHeaderLabel(th);
      inp.addEventListener('input', function() { applyGridFilters(tbl.id); });
      cell.appendChild(inp);
    }
    filterRow.appendChild(cell);
  });
  thead.appendChild(filterRow);
}
function enhanceAllGrids(root) {
  if (!root) return;
  root.querySelectorAll('table').forEach(function(tbl) {
    if (tbl.dataset.gridSkip) return;
    initSortableFilterGrid(tbl);
  });
}
function syncRegistryGlobalFilter() {
  var wrap = document.getElementById('registry-content');
  if (!wrap) return;
  var q = ((document.getElementById('registry-search') || {}).value || '').toLowerCase().trim();
  wrap.querySelectorAll('table').forEach(function(t) {
    if (!t.id) return;
    t._gridGlobalQ = q;
    applyGridFilters(t.id);
  });
}
function packAgeSeconds(m) {
  var ts = m.pack_created_at;
  if (!ts) return 999999;
  if (typeof ts === 'number') return (Date.now() / 1000) - ts;
  var parsed = Date.parse(ts);
  return isNaN(parsed) ? 999999 : (Date.now() - parsed) / 1000;
}
async function readRegistryResponse(response) {
  if (!response.ok) throw new Error('HTTP ' + response.status);
  var data = await response.json();
  if (!data || data.error || data.success === false || data.status === 'BLOCKED' || !Array.isArray(data.instruments)) {
    throw new Error('Registry response unavailable or invalid');
  }
  return data.instruments;
}
function setRegistryKpiAvailability() {
  ['kpi-total','kpi-notional','reg-badge'].forEach(function(id) {
    var element = document.getElementById(id);
    if (element) element.textContent = 'Unavailable';
  });
}
async function loadRegistry() {
  var wrap = document.getElementById('registry-content');
  wrap.innerHTML = '<div style="text-align:center;padding:40px"><div class="spinner"></div><p style="color:#ffd700;font-weight:600">Loading...</p></div>';
  try {
    var resp = await fetch('/api/instruments');
    if (!resp.ok) {
      throw new Error('HTTP ' + resp.status + ' ' + (resp.statusText || ''));
    }
    _registryData = await readRegistryResponse(resp);
    // Update header KPIs
    var kpiTotal = document.getElementById('kpi-total');
    var kpiNotional = document.getElementById('kpi-notional');
    if (kpiTotal) kpiTotal.textContent = _registryData.length;
    var regBadge = document.getElementById('reg-badge');
    if (regBadge) regBadge.textContent = _registryData.length;
    if (kpiNotional) {
      var total = _registryData.reduce(function(s,m){ return s + (parseFloat(m.amount)||0); }, 0);
      var _domCcy = _registryData.length ? (_registryData.reduce(function(acc,m){ var c=m.currency||'USD'; acc[c]=(acc[c]||0)+(parseFloat(m.amount)||0); return acc; }, {})) : {};
      var _topCcy = Object.keys(_domCcy).sort(function(a,b){return _domCcy[b]-_domCcy[a];})[0] || 'USD';
      var _sym = _getCurrencySymbol(_topCcy);
      kpiNotional.textContent = total >= 1e9 ? _sym + (total/1e9).toFixed(1) + 'B' : total >= 1e6 ? _sym + (total/1e6).toFixed(1) + 'M' : _sym + total.toLocaleString();
    }
    _registryLoaded = true;
    applyRegistryView();
  } catch(err) {
    wrap.innerHTML = '<div class="empty-registry" style="color:#f85149">Failed to load registry: ' + escHtml(err.message) + '. Try Refresh or sign in again.</div>';
    setRegistryKpiAvailability();
  }
}
async function loadAnalytics() {
  var wrap = document.getElementById('analytics-content');
  if (!wrap) return;
  wrap.innerHTML = '<div style="text-align:center;padding:40px"><div class="spinner"></div><p style="color:#ffd700;font-weight:600">Loading analytics...</p></div>';
  try {
    var [apexResp, instrResp] = await Promise.all([
      fetch('/api/sovereign/apex-report'),
      fetch('/api/instruments')
    ]);
    var d = await apexResp.json();
    var instrData = await instrResp.json();
    var instruments = instrData.instruments || instrData || [];
    var s = d.summary || {};
    var fv = s.total_face_value_by_currency || {};
    var rr = s.registry_registrations || {};
    var sc = s.status_breakdown || {};

    /* ── Issuer breakdown ── */
    var issuerMap = {};
    instruments.forEach(function(m) {
      var k = m.bank_name || 'Unknown';
      if (!issuerMap[k]) issuerMap[k] = {count:0, fv:0, certified:0};
      issuerMap[k].count++;
      issuerMap[k].fv += parseFloat(m.face_value || m.amount || 0);
      if (m.sovereign_certified || m.status === 'CERTIFIED') issuerMap[k].certified++;
    });
    var issuerKeys = Object.keys(issuerMap).sort(function(a,b){return issuerMap[b].count - issuerMap[a].count;});
    var issuerRows = issuerKeys.map(function(k) {
      var iss = issuerMap[k];
      var certPct = iss.count ? Math.round(iss.certified/iss.count*100) : 0;
      var barColor = certPct >= 80 ? '#3fb950' : certPct >= 50 ? '#d29922' : '#f85149';
      return '<tr>'
        + '<td style="padding:6px 10px;font-weight:600;color:#e6edf3">' + escHtml(k) + '</td>'
        + '<td style="padding:6px 10px;text-align:right;color:#ffd700">' + iss.count + '</td>'
        + '<td style="padding:6px 10px;text-align:right;color:#00d4ff;font-family:monospace">' + iss.fv.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2}) + '</td>'
        + '<td style="padding:6px 10px;min-width:100px">'
          + '<div style="background:#161b22;border-radius:3px;height:5px;overflow:hidden">'
          + '<div style="width:' + certPct + '%;height:5px;background:' + barColor + ';border-radius:3px"></div></div>'
          + '<span style="font-size:10px;color:' + barColor + '">' + certPct + '% cert.</span>'
        + '</td>'
        + '</tr>';
    }).join('');

    /* ── Maturity analysis ── */
    var now_ms = Date.now();
    var within30 = 0, within60 = 0, within90 = 0, overdue = 0;
    instruments.forEach(function(m) {
      var mat = m.maturity_date || m.expiry_date;
      if (!mat) return;
      var diff = (new Date(mat).getTime() - now_ms) / 86400000;
      if (diff < 0) overdue++;
      else if (diff <= 30) within30++;
      else if (diff <= 60) within60++;
      else if (diff <= 90) within90++;
    });

    /* ── Coupon/rate distribution ── */
    var rates = instruments.map(function(m){return parseFloat(m.coupon_rate||m.interest_rate||0);}).filter(function(r){return r>0;});
    var avgRate = rates.length ? (rates.reduce(function(a,b){return a+b;},0)/rates.length).toFixed(2) : 'N/A';
    var maxRate = rates.length ? Math.max.apply(null,rates).toFixed(2) : 'N/A';
    var minRate = rates.length ? Math.min.apply(null,rates).toFixed(2) : 'N/A';

    var fvRows = Object.keys(fv).map(function(c){ return '<tr><td style="color:#8b949e;padding:6px 12px">' + escHtml(c) + '</td><td style="color:#e6edf3;padding:6px 12px;text-align:right;font-family:monospace">' + parseFloat(fv[c]).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2}) + '</td></tr>'; }).join('');
    var scRows = Object.keys(sc).map(function(k){
      var total = Object.values(sc).reduce(function(a,b){return a+b;},0);
      var pct = total ? Math.round(sc[k]/total*100) : 0;
      var c = k==='CERTIFIED'||k==='ACTIVE' ? '#3fb950' : k==='PENDING'||k==='DRAFT' ? '#d29922' : k==='CANCELLED'||k==='MATURED' ? '#8b949e' : '#e6edf3';
      return '<tr><td style="color:#8b949e;padding:6px 12px">' + escHtml(k) + '</td>'
        + '<td style="padding:6px 12px;text-align:right;color:' + c + ';font-weight:700">' + sc[k] + '</td>'
        + '<td style="padding:6px 12px;min-width:80px"><div style="background:#161b22;border-radius:3px;height:4px"><div style="width:' + pct + '%;height:4px;background:' + c + ';border-radius:3px"></div></div></td>'
        + '</tr>';
    }).join('');
    var gradeColor = d.omega777_apex_grade === 'SOVEREIGN_APEX' ? '#3fb950' : '#d29922';

    wrap.innerHTML =
      /* KPI row */
      '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:14px;margin-bottom:24px">'
      + _aKpi('Total Instruments', s.total_instruments || 0, '#ffd700')
      + _aKpi('Sovereign Certified', s.sovereign_certified || 0, '#3fb950')
      + _aKpi('Certification Rate', s.certification_rate || 'N/A', '#58a6ff')
      + _aKpi('Apex Grade', d.omega777_apex_grade || '—', gradeColor)
      + _aKpi('Euroclear', rr.euroclear || 0, '#7eb8f7')
      + _aKpi('Clearstream', rr.clearstream || 0, '#7eda7e')
      + _aKpi('Bloomberg', rr.bloomberg || 0, '#f0a000')
      + _aKpi('Binance', rr.binance || 0, '#f0b90b')
      + '</div>'
      /* Maturity + coupon strip */
      + '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin-bottom:24px;padding:14px;background:#0a0f1a;border:1px solid #1a2a4a;border-radius:10px">'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Maturing &lt;30d</div><div style="font-size:20px;font-weight:700;color:#f85149">' + within30 + '</div></div>'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Maturing 30–60d</div><div style="font-size:20px;font-weight:700;color:#d29922">' + within60 + '</div></div>'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Maturing 60–90d</div><div style="font-size:20px;font-weight:700;color:#ffd700">' + within90 + '</div></div>'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Overdue</div><div style="font-size:20px;font-weight:700;color:#f85149">' + overdue + '</div></div>'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Avg Coupon</div><div style="font-size:20px;font-weight:700;color:#a78bfa">' + avgRate + '%</div></div>'
      + '<div style="text-align:center"><div style="font-size:9px;color:#8b949e;text-transform:uppercase;letter-spacing:1px">Range</div><div style="font-size:14px;font-weight:700;color:#8b949e">' + minRate + '% – ' + maxRate + '%</div></div>'
      + '</div>'
      /* 3-column bottom grid */
      + '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:20px">'
      + '<div><h3 style="color:#ffd700;font-size:13px;letter-spacing:1px;margin-bottom:10px">&#127974; NOTIONAL BY CURRENCY</h3>'
      + (fvRows ? '<table class="data-grid" style="width:100%;border-collapse:collapse"><thead><tr><th>CCY</th><th style="text-align:right">Notional</th></tr></thead><tbody>' + fvRows + '</tbody></table>' : '<p style="color:#8b949e;font-size:13px">No data</p>')
      + '</div>'
      + '<div><h3 style="color:#ffd700;font-size:13px;letter-spacing:1px;margin-bottom:10px">&#9989; STATUS BREAKDOWN</h3>'
      + (scRows ? '<table class="data-grid" style="width:100%;border-collapse:collapse"><thead><tr><th>Status</th><th style="text-align:right">Count</th><th>Share</th></tr></thead><tbody>' + scRows + '</tbody></table>' : '<p style="color:#8b949e;font-size:13px">No data</p>')
      + '</div>'
      + '<div><h3 style="color:#ffd700;font-size:13px;letter-spacing:1px;margin-bottom:10px">&#127968; ISSUER BREAKDOWN</h3>'
      + (issuerRows ? '<table class="data-grid" style="width:100%;border-collapse:collapse"><thead><tr><th style="font-size:10px;color:#8b949e;padding:4px 10px;text-align:left">Issuer</th><th style="font-size:10px;color:#8b949e;padding:4px 10px;text-align:right">#</th><th style="font-size:10px;color:#8b949e;padding:4px 10px;text-align:right">Face Value</th><th style="font-size:10px;color:#8b949e;padding:4px 10px">Cert.</th></tr></thead><tbody>' + issuerRows + '</tbody></table>'
         : '<p style="color:#8b949e;font-size:13px">No issuers</p>')
      + '<div style="margin-top:12px;text-align:center;display:flex;gap:10px;justify-content:center;flex-wrap:wrap"><button class="btn btn-primary" onclick="certifyAll()" style="padding:6px 18px;font-size:11px;font-weight:700">&#9989; Certify All Pending</button><a class="btn btn-secondary" href="/api/sovereign/apex-report.pdf" download style="padding:6px 18px;font-size:11px;font-weight:700">&#8659; Export Apex Report (PDF)</a></div>'
      + '</div>'
      + '</div>'
      + '<p style="color:#484f58;font-size:10px;margin-top:20px">Report: ' + escHtml(d.report_id||'') + '  |  Generated: ' + escHtml(d.generated_at||'') + '  |  Instruments loaded: ' + instruments.length + '</p>';
    enhanceAllGrids(wrap);
  } catch(err) {
    wrap.innerHTML = '<div class="empty-registry" style="color:#f85149">Failed to load analytics: ' + err.message + '</div>';
  }
}
async function certifyAll() {
  if (!confirm('Certify all pending instruments?')) return;
  try {
    var r = await fetch('/api/sovereign/certify-all', {method:'POST', headers:{'Content-Type':'application/json'}});
    var d = await r.json();
    alert('Certify-all completed. Certified: ' + (d.certified || 0) + '  Skipped: ' + (d.skipped || 0));
    loadAnalytics();
  } catch(e) {
    alert('Error: ' + e.message);
  }
}
function _aKpi(label, val, color) {
  return '<div style="background:#0d1117;border:1px solid #21262d;border-radius:8px;padding:14px;text-align:center">'
    + '<div style="font-size:10px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px">' + escHtml(String(label)) + '</div>'
    + '<div style="font-size:22px;font-weight:700;color:' + color + '">' + escHtml(String(val)) + '</div>'
    + '</div>';
}
function applyRegistryView() {
  if (!_registryLoaded) { loadRegistry(); return; }
  renderRegistry(_registryData);
}
function filterRegistry() {
  var wrap = document.getElementById('registry-content');
  if (wrap && wrap.querySelector('table[data-grid-enhanced]')) {
    syncRegistryGlobalFilter();
    return;
  }
  if (!_registryLoaded) { loadRegistry(); return; }
  applyRegistryView();
}
function clearRegistryFilters() {
  var search = document.getElementById('registry-search');
  if (search) search.value = '';
  var wrap = document.getElementById('registry-content');
  if (wrap) {
    wrap.querySelectorAll('.grid-col-filter').forEach(function(inp) { inp.value = ''; });
  }
  syncRegistryGlobalFilter();
}
function _getCurrencySymbol(ccy) {
  var _sym = {'USD':'$','ZAR':'R','EUR':'€','GBP':'£','JPY':'¥','CNY':'¥','AUD':'A$','CAD':'C$','CHF':'CHF ','HKD':'HK$','SGD':'S$','AED':'AED ','SAR':'SAR ','NGN':'₦','KES':'KSh ','GHS':'GH₵','ETB':'ETB ','TZS':'TSh ','UGX':'USh ','MAD':'MAD ','EGP':'E£','NAD':'N$','BWP':'P ','MUR':'Rs ','BTC':'₿','ETH':'Ξ','USDT':'USDT ','USDC':'USDC '};
  return _sym[(ccy||'USD').toUpperCase()] || ((ccy||'USD').toUpperCase() + ' ');
}
function escHtml(str) {
  return String(str||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function _regOnclick(fn, eid) {
  return " onclick=\"" + fn + "('" + eid + "')\"";
}
function renderRegistry(instruments) {
  var wrap = document.getElementById('registry-content');
  if (!instruments || instruments.length === 0) {
    wrap.innerHTML = '<div class="empty-registry">' + (_registryData.length ? 'No instruments match your search.' : 'No instruments in registry yet.') + '</div>';
    return;
  }
  var order = ['NCD','CORPORATE_NCD','SOVEREIGN_SURETY','CORPORATE_SURETY','PROMISSORY_BOND','KBOND','TREASURY_BILL'];
  var visibleGrouped = {};
  instruments.forEach(function(m) {
    var t = m.instrument_type || 'NCD';
    if (!visibleGrouped[t]) visibleGrouped[t] = [];
    visibleGrouped[t].push(m);
  });
  var types = order.filter(function(t){ return visibleGrouped[t]; })
    .concat(Object.keys(visibleGrouped).filter(function(t){ return order.indexOf(t) < 0; }));
  var html = '<p style="color:#8b949e;font-size:12px;margin:0 0 12px 0">' + instruments.length + ' instrument' + (instruments.length === 1 ? '' : 's') + '</p>';
  types.forEach(function(type) {
    var items = visibleGrouped[type];
    var label = _instrTypeLabels[type] || type;
    var badge = _instrBadge[type] || '';
    html += '<div class="registry-section"><h3><span class="type-badge ' + badge + '">' + label + '</span> <span class="reg-count">' + items.length + '</span></h3>';
    html += '<table class="reg-table data-grid"><thead><tr><th>KoreID</th><th>ID</th><th>ISIN</th><th>CUSIP</th><th>Issuer</th><th>Amount</th><th>Issued</th><th>Delivery</th><th>Actions</th></tr></thead><tbody>';
    var displayItems = items.slice().reverse();
    displayItems.forEach(function(m) {
      var del = m.delivery_method || 'SWIFT';
      var cinsStr = m.cins ? '<br><span style="color:#58a6ff;font-size:10px">CINS: ' + m.cins + '</span>' : '';
      var amt = m.amount ? parseFloat(m.amount).toLocaleString() : '-';
      var _packAge = packAgeSeconds(m);
      var _finalPackPdf = m.final_pack_pdf || '';
      var _downloadFile = _finalPackPdf || m.zip_filename;
      var _downloadLabel = _finalPackPdf ? 'Final PDF' : 'Evidence ZIP';
      var dlBtn = (!(_packAge > 86400) && _downloadFile)
        ? '<a class="act-btn primary" href="/api/download/' + encodeURIComponent(_downloadFile) + '" download>&#8659; ' + _downloadLabel + '</a>'
        : '<span class="act-btn" style="opacity:.4;cursor:default">Expired</span>';
      var eid = encodeURIComponent(m.ncd_id||'');
      var uetStr = m.uetr ? '<br><span style="color:#8b949e;font-size:10px">UETR: ' + escHtml(m.uetr) + '</span>' : '';
      var escrowBadge = m.escrow_id ? '<br><span style="color:#3fb950;font-size:10px">&#128274; ' + escHtml(m.escrow_id) + '</span>' : '';
      var depositBadge = m.deposit_status === 'FUNDED'
        ? '<br><span style="background:#0d2b0d;color:#3fb950;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#9679; FUNDED</span>'
        : (m.deposit_status === 'PARTIAL' ? '<br><span style="background:#2b2200;color:#f0a000;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#9679; PARTIAL</span>' : '');
      var cancelBadge = m.status === 'CANCELLED'
        ? '<br><span style="background:#2b1500;color:#f85149;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#10006; CANCELLED</span>'
        : '';
      var txBadge = m.transmission_status === 'DELIVERED'
        ? '<br><span style="background:#0d1f3b;color:#58a6ff;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#9992; DELIVERED</span>'
        : (m.transmission_status === 'SENT' ? '<br><span style="background:#0d1f2b;color:#7eb8f7;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#9992; SENT</span>' : '');
      var verifyBtn = m.verification_url ? ' <a class="act-btn" href="' + escHtml(m.verification_url) + '" target="_blank" style="color:#58a6ff">&#10132; Verify</a>' : '';
      var exchBadges = '';
      if (m.include_euroclear) exchBadges += '<span style="background:#1f3b6e;color:#7eb8f7;font-size:9px;padding:1px 4px;border-radius:3px;margin-right:2px">EC</span>';
      if (m.include_clearstream) exchBadges += '<span style="background:#1a3a1a;color:#7eda7e;font-size:9px;padding:1px 4px;border-radius:3px;margin-right:2px">CS</span>';
      if (m.include_bloomberg) exchBadges += '<span style="background:#3b2a00;color:#f0a000;font-size:9px;padding:1px 4px;border-radius:3px;margin-right:2px">BB</span>';
      if (m.include_binance) exchBadges += '<span style="background:#2b2500;color:#f0b90b;font-size:9px;padding:1px 4px;border-radius:3px;margin-right:2px">BNB</span>';
      if (m.register_okx || m.okx_account_id) exchBadges += '<span style="background:#1a1a2e;color:#a78bfa;font-size:9px;padding:1px 4px;border-radius:3px;margin-right:2px">OKX</span>';
      var walletBadge = m.bond_token_wallet ? '<br><span style="color:#a78bfa;font-size:9px" title="' + escHtml(m.bond_token_wallet) + '">&#128279; ' + escHtml(m.bond_token_wallet.length > 16 ? m.bond_token_wallet.slice(0,8) + '...' + m.bond_token_wallet.slice(-6) : m.bond_token_wallet) + '</span>' : '';
      var settleBadge = m.settle_standard_bank ? '<br><span style="background:#1a2b1a;color:#3fb950;font-size:9px;padding:1px 6px;border-radius:3px;font-weight:700">&#127974; STD BANK</span>' : '';
      var exchStr = exchBadges ? '<br>' + exchBadges : '';
      var koreStr = m.instrument_kore_id
        ? '<span class="mono" style="color:#ffd700;font-size:11px">' + escHtml(m.instrument_kore_id) + '</span>'
        : '<span style="color:#f85149">MISSING</span>';
      html += '<tr>'
        + '<td class="mono">' + koreStr + '</td>'
        + '<td class="mono gold">' + escHtml(m.ncd_id||'-') + uetStr + '</td>'
        + '<td class="mono">' + escHtml(m.isin||'-') + exchStr + walletBadge + '</td>'
        + '<td class="mono">' + escHtml(m.cusip||'-') + cinsStr + '</td>'
        + '<td>' + escHtml(m.bank_name||'-') + escrowBadge + txBadge + cancelBadge + '</td>'
        + '<td style="white-space:nowrap">' + escHtml(m.currency||'') + ' ' + amt + depositBadge + '</td>'
        + '<td style="white-space:nowrap">' + escHtml(m.issue_date||'-') + '</td>'
        + '<td><span class="delivery-badge">' + escHtml(del) + '</span>' + settleBadge + '</td>'
        + '<td style="white-space:nowrap"><div style="display:flex;gap:6px;flex-wrap:wrap">'
        + dlBtn
        + verifyBtn
        + '<button class="act-btn" style="border-color:#a78bfa;color:#a78bfa"' + _regOnclick('regeneratePack', eid) + '>&#8635; Regen</button>'
        + '<button class="act-btn"' + _regOnclick('openEditModal', eid) + '>&#9998; Edit</button>'
        + '<button class="act-btn" style="border-color:#58a6ff;color:#58a6ff"' + _regOnclick('openReissueModal', eid) + '>&#8634; Exchanges</button>'
        + '<button class="act-btn" style="border-color:#3fb950;color:#3fb950"' + _regOnclick('openDepositModal', eid) + '>&#36; Deposit</button>'
        + '<button class="act-btn" style="border-color:#58a6ff;color:#58a6ff"' + _regOnclick('openTransmitModal', eid) + '>&#9992; Send</button>'
        + '<button class="act-btn" style="border-color:#ffd700;color:#ffd700"' + _regOnclick('reprintNcd', eid) + '>&#128438; Reprint</button>'
        + '<button class="act-btn" style="border-color:#a78bfa;color:#a78bfa"' + _regOnclick('regenerateNcd', eid) + '>&#8635; Regenerate</button>'
        + '<button class="act-btn" style="border-color:#22d3ee;color:#22d3ee"' + _regOnclick('reissueInstrument', eid) + '>&#8634; Reissue</button>'
        + '<button class="act-btn" style="border-color:#0078d4;color:#0078d4" title="Send M365 Email Notification"' + _regOnclick('ncdSendEmail', eid) + '>&#9993; M365 Mail</button>'
        + '<button class="act-btn" style="border-color:#5b5ea6;color:#a8a8f0" title="Post Teams Alert"' + _regOnclick('ncdTeamsAlert', eid) + '>&#128172; Teams</button>'
        + '<button class="act-btn" style="border-color:#36b37e;color:#36b37e" title="Share NCD Pack to OneDrive"' + _regOnclick('ncdShareDoc', eid) + '>&#128279; Share</button>'
        + '<button class="act-btn" style="border-color:#f0b429;color:#f0b429" title="Add Maturity Date to M365 Calendar"' + _regOnclick('ncdCalendarEvent', eid) + '>&#128197; Calendar</button>'
        + (m.deletable !== false
          ? '<button class="act-btn" style="border-color:#f85149;color:#f85149" title="Delete (draft/pending only)"' + _regOnclick('deleteInstrument', eid) + '>&#128465; Delete</button>'
          : '')
        + (!m.sovereign_certified && m.status !== 'CERTIFIED'
          ? '<button class="act-btn" style="border-color:#3fb950;color:#3fb950" title="Sovereign certify + lock identifiers"' + _regOnclick('certifyInstrument', eid) + '>&#9989; Certify</button>'
          : '')
        + (!m.identifiers_locked
          ? '<button class="act-btn" style="border-color:#d29922;color:#d29922" title="Repair identifiers"' + _regOnclick('repairIdentifiers', eid) + '>&#128295; Repair</button>'
          : '')
        + '</div></td></tr>';
    });
    html += '</tbody></table></div>';
  });
  wrap.innerHTML = html;
  enhanceAllGrids(wrap);
  syncRegistryGlobalFilter();
}
async function reprintNcd(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  var packAge = packAgeSeconds(m);
  var downloadFile = m.final_pack_pdf || m.zip_filename;
  if (packAge <= 86400 && downloadFile) {
    window.location.href = '/api/download/' + encodeURIComponent(downloadFile);
  } else {
    // Pack expired — regenerate then download
    await regenerateNcd(encodedId);
  }
}
async function regenerateNcd(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var btn = event && event.target;
  if (btn) { btn.disabled = true; btn.textContent = '...'; }
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/regenerate', {
      method: 'POST', headers: {'Content-Type': 'application/json'}
    });
    var result = await resp.json();
    if (result.success && (result.final_pack_pdf || result.zip_filename)) {
      var dlFile = result.final_pack_pdf || result.zip_filename;
      _triggerDownload('/api/download/' + encodeURIComponent(dlFile), dlFile);
      loadRegistry();
    } else {
      alert('Regenerate failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Regenerate failed: ' + err.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '↻ Regenerate'; }
  }
}
async function reissueInstrument(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  if (!confirm('Reissue pack for ' + ncdId + '?\n\nSame ISIN, CUSIP, UETR and NCD ID — fresh document timestamp.')) return;
  var btn = event && event.target;
  if (btn) { btn.disabled = true; btn.textContent = '...'; }
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/reissue', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'
    });
    var result = await resp.json();
    if (result.success && (result.final_pack_pdf || result.zip_filename)) {
      var dlFile = result.final_pack_pdf || result.zip_filename;
      _triggerDownload('/api/download/' + encodeURIComponent(dlFile), dlFile);
      loadRegistry();
    } else {
      alert('Reissue failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Reissue failed: ' + err.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '↺ Reissue'; }
  }
}
var _editingNcdId = null;
var _editingInstrument = null;
function _editSafeVal(raw) {
  if (raw === null || raw === undefined || raw === false || raw === '') return '';
  var s = String(raw).trim();
  if (s === 'null' || s === 'undefined' || s === 'false' || s === 'None') return '';
  return s;
}
function _editInp(name, label, type, m, opts) {
  opts = opts || {};
  var val = escHtml(_editSafeVal(m[name]));
  var ro = opts.readonly ? ' readonly' : '';
  var dis = opts.disabled ? ' disabled' : '';
  var extra = opts.extra || '';
  var style = 'width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box';
  if (opts.readonly) style += ';opacity:0.85';
  return '<div' + (opts.full ? ' style="grid-column:1/-1"' : '') + '>'
    + '<label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">' + label + '</label>'
    + '<input type="' + (type || 'text') + '" id="edit-' + name + '" value="' + val + '"'
    + ro + dis + ' style="' + style + '"' + extra + '></div>';
}
function _editChk(name, label, m) {
  var on = !!m[name];
  return '<label class="checkbox-item"><input type="checkbox" id="edit-' + name + '"' + (on ? ' checked' : '') + '> ' + label + '</label>';
}
function _editIdRow(field, label, m, idsLocked) {
  var immKey = field + '_immutable';
  var immOn = m[immKey] !== false;
  var val = escHtml(_editSafeVal(m[field]));
  var repairBtn = idsLocked
    ? '<button type="button" class="act-btn" style="margin-top:6px;border-color:#484f58;color:#484f58" disabled title="Identifiers locked">&#128295; Repair</button>'
    : '<button type="button" class="act-btn" style="margin-top:6px;border-color:#d29922;color:#d29922" onclick="editRepairIdentifiers()">&#128295; Repair</button>';
  return '<div><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">' + label + '</label>'
    + '<input type="text" id="edit-' + field + '" value="' + val + '" maxlength="' + (field === 'isin' ? '12' : '9') + '"'
    + ' style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;font-family:monospace;box-sizing:border-box"'
    + ' oninput="this.value=this.value.toUpperCase()">'
    + '<label class="checkbox-item" style="margin-top:6px"><input type="checkbox" id="edit-' + immKey + '"' + (immOn ? ' checked' : '')
    + ' onchange="applyEditIdentifierLocks()"> Lock ' + label + ' (immutable)</label>'
    + repairBtn + '</div>';
}
function _editBeneficiaryModel(m) {
  var o = Object.assign({}, m || {});
  if (!o.holder_contact_person && o.holder_contact_name) o.holder_contact_person = o.holder_contact_name;
  if (!o.holder_contact_name && o.holder_contact_person) o.holder_contact_name = o.holder_contact_person;
  return o;
}
function _setEditField(name, value) {
  var el = document.getElementById('edit-' + name);
  if (el) el.value = value == null ? '' : String(value);
}
function applyCrmBeneficiaryToEdit(b) {
  if (!b) return;
  var displayName = b.legal_name || b.trading_name || b.name || '';
  _setEditField('beneficiary_name', displayName);
  _setEditField('beneficiary_bank', b.bank_name || '');
  _setEditField('beneficiary_account_name', b.account_name || displayName);
  _setEditField('beneficiary_account_number', b.account_number || '');
  _setEditField('beneficiary_swift_code', (b.swift_code || b.bic || '').toUpperCase());
  _setEditField('beneficiary_routing_code', b.routing_number || b.routing_code || '');
  _setEditField('holder_reg_number', b.registration_number || '');
  _setEditField('holder_contact_person', b.contact_person || '');
  _setEditField('holder_contact_phone', b.contact_person_phone || b.phone || '');
  _setEditField('holder_contact_email', b.contact_person_email || b.email || '');
  var addr = [b.registered_address, b.registered_city, b.registered_postcode, b.registered_country || b.country]
    .filter(function(x){ return x && String(x).trim(); }).join(', ');
  _setEditField('holder_address', addr);
  _setEditField('crm_beneficiary_id', b.beneficiary_id || b.id || '');
  var box = document.getElementById('edit-crm-ben-results');
  if (box) box.innerHTML = '<span style="color:#3fb950;font-size:12px">Linked CRM entity: ' + escHtml(displayName) + '</span>';
}
async function editLookupCrmBeneficiary() {
  var qEl = document.getElementById('edit-crm-ben-search');
  var q = qEl ? qEl.value.trim() : '';
  if (!q) { alert('Enter an entity name, registration number, SWIFT, or account to search CRM.'); return; }
  var box = document.getElementById('edit-crm-ben-results');
  if (box) box.innerHTML = '<span style="color:#8b949e;font-size:12px">Searching CRM...</span>';
  try {
    var resp = await fetch('/api/crm/beneficiary-lookup?q=' + encodeURIComponent(q) + '&limit=8');
    var data = await resp.json();
    var results = data.results || [];
    if (!results.length) {
      if (box) box.innerHTML = '<span style="color:#f85149;font-size:12px">No CRM entities found.</span>';
      return;
    }
    if (results.length === 1) {
      applyCrmBeneficiaryToEdit(results[0]);
      return;
    }
    window._crmEditResults = results;
    var html = '<div style="display:flex;flex-direction:column;gap:6px">';
    results.forEach(function(b, idx) {
      var label = (b.legal_name || b.trading_name || b.name || 'Entity')
        + (b.registration_number ? ' · Reg ' + b.registration_number : '')
        + (b.beneficiary_type ? ' · ' + b.beneficiary_type : '');
      html += '<button type="button" class="act-btn" style="text-align:left;justify-content:flex-start" onclick="applyCrmBeneficiaryToEdit(_crmEditResults['
        + idx + '])">' + escHtml(label) + '</button>';
    });
    html += '</div>';
    if (box) box.innerHTML = html;
  } catch(err) {
    if (box) box.innerHTML = '<span style="color:#f85149;font-size:12px">CRM lookup failed: ' + escHtml(err.message) + '</span>';
  }
}
function buildEditFormHtml(m) {
  m = _editBeneficiaryModel(m);
  var idsLocked = !!(m.identifiers_locked || m.sovereign_certified);
  var statusLine = (m.status || 'ACTIVE')
    + (m.sovereign_certified ? ' &middot; Sovereign certified' : '')
    + (m.identifiers_locked ? ' &middot; Identifiers locked' : '');
  var html = '<p style="color:#8b949e;font-size:12px;margin:0 0 16px">NCD ID: <span class="mono" style="color:#ffd700">' + escHtml(m.ncd_id || '') + '</span>'
    + ' &mdash; ' + statusLine + '</p>';
  html += '<div class="form-section"><h3>&#127968; Issuing Bank Details</h3><div class="form-row">';
  html += _editInp('bank_name', 'Bank Name *', 'text', m);
  html += _editInp('swift_code', 'SWIFT / BIC Code *', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('bank_address', 'Bank Address', 'text', m);
  html += _editInp('bank_jurisdiction', 'Jurisdiction', 'text', m, { extra: ' oninput="editToggleCINS(this.value)"' });
  html += '</div><div class="form-row">';
  html += _editInp('issuer_name', 'Issuer Name (sub-branding)', 'text', m);
  html += _editInp('bank_logo_path', 'Bank Logo Path', 'text', m);
  html += '</div></div>';
  html += '<div class="form-section"><h3>Instrument Identifiers (KoreID Primary Key)</h3><div class="form-row">';
  html += _editInp('instrument_kore_id', 'Instrument KoreID', 'text', m, { readonly: true });
  html += _editInp('kore_id_ref', 'Transaction KoreID Ref', 'text', m, { readonly: true });
  html += '</div><div class="form-row">';
  html += _editIdRow('isin', 'ISIN', m, idsLocked);
  html += _editIdRow('cusip', 'CUSIP', m, idsLocked);
  html += '</div><div class="form-row" id="edit-cinsFieldWrapper">';
  html += _editIdRow('cins', 'CINS Number', m, idsLocked);
  html += '<div><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">ANNA Registration</label>'
    + '<input type="text" id="edit-anna_registration" value="' + escHtml(_editSafeVal(m.anna_registration)) + '" readonly style="width:100%;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#8b949e;padding:8px 10px;font-size:13px;font-family:monospace;box-sizing:border-box"></div>';
  html += '</div><div class="form-row">';
  html += '<div style="grid-column:1/-1"><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">ANNA Fallback URL</label>'
    + '<input type="text" id="edit-anna_fallback" value="' + escHtml(_editSafeVal(m.anna_fallback)) + '" readonly style="width:100%;background:#161b22;border:1px solid #30363d;border-radius:6px;color:#8b949e;padding:8px 10px;font-size:12px;box-sizing:border-box"></div>';
  html += '</div><div class="checkbox-row" style="margin-top:8px">';
  html += '<label class="checkbox-item"><input type="checkbox" id="edit-pack_template_locked"' + (m.pack_template_locked !== false ? ' checked' : '') + ' disabled> Pack template locked</label>';
  if (idsLocked) html += '<span style="color:#d29922;font-size:11px">Use Repair (registry or below) when identifiers are locked.</span>';
  html += '</div></div>';
  html += '<div class="form-section"><h3>Exchange &amp; Custody References</h3><div class="form-row">';
  html += _editInp('pof_euroclear_ref', 'Euroclear Reference', 'text', m);
  html += _editInp('pof_clearstream_ref', 'Clearstream Reference', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('pof_account_ref', 'Account Reference', 'text', m);
  html += _editInp('pof_custody_ref', 'Custody Reference', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('pof_issuer_lei', 'Issuer LEI', 'text', m);
  html += '<div></div></div></div>';
  html += '<div id="edit-evidence-mapping">' + renderEvidenceMapping(m) + '</div>';
  html += '<div class="form-section"><h3>Instrument Terms</h3><div class="form-row">';
  html += '<div><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Instrument Type</label>'
    + '<select id="edit-instrument_type" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">'
    + ['NCD','CORPORATE_NCD','SOVEREIGN_SURETY','CORPORATE_SURETY','PROMISSORY_BOND','KBOND','TREASURY_BILL'].map(function(t) {
      return '<option value="' + t + '"' + ((m.instrument_type || 'NCD') === t ? ' selected' : '') + '>' + t + '</option>';
    }).join('') + '</select></div>';
  html += _editInp('currency', 'Currency', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('amount', 'Principal Amount', 'number', m);
  html += _editInp('period_years', 'Period (Years)', 'number', m);
  html += _editInp('coupon_rate', 'Coupon Rate (% p.a.)', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('maturity_date', 'Maturity Date', 'text', m);
  html += '<div></div></div>';
  html += '<div class="checkbox-row">' + _editChk('callable', 'Immediately Callable by Holder', m)
    + _editChk('puttable', 'Immediately Puttable by Holder', m)
    + _editChk('long_form', 'Long Form Certificate', m) + '</div></div>';
  html += '<div class="form-section"><h3>Delivery &amp; Settlement</h3><div class="form-row">';
  html += '<div><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Delivery Method</label>'
    + '<select id="edit-delivery_method" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">'
    + ['SWIFT','DTC','EUROCLEAR','CLEARSTREAM','INTRABANK_RAILS','CONNEXUS','BLOOMBERG'].map(function(t) {
      return '<option value="' + t + '"' + ((m.delivery_method || 'SWIFT') === t ? ' selected' : '') + '>' + t + '</option>';
    }).join('') + '</select></div>';
  html += _editInp('bond_token_wallet', 'Bond Token Wallet Address', 'text', m);
  html += '</div><div class="checkbox-row">' + _editChk('settle_standard_bank', 'Settle from Standard Bank Balance Sheet', m) + '</div></div>';
  html += '<div class="form-section"><h3>Registrations &amp; Documents</h3><div class="checkbox-row">'
    + '<label class="checkbox-item"><input type="checkbox" id="edit-include_isin" checked disabled> ISIN Registration (Globally Searchable) (locked)</label>'
    + _editChk('include_clearstream', 'Clearstream Registration', m)
    + _editChk('include_euroclear', 'Euroclear Registration', m)
    + _editChk('include_binance', 'Binance Registration', m)
    + _editChk('include_bloomberg', 'Bloomberg Registration', m)
    + '</div><div class="checkbox-row" style="margin-top:8px">'
    + _editChk('register_okx', 'Register with OKX', m)
    + _editChk('transmit_intrabank', 'Transmit via Intrabank Rails', m)
    + _editChk('immediate_put', 'Immediately Put NCD', m)
    + _editChk('tokenise_beneficiary', 'Tokenise Beneficiary Account', m)
    + '</div></div>';
  html += '<div class="form-section"><h3>Beneficiary / Holder Details</h3>';
  html += '<div class="form-row"><div style="grid-column:1/-1">';
  html += '<label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">CRM Entity Lookup</label>';
  html += '<div style="display:flex;gap:8px;flex-wrap:wrap"><input type="text" id="edit-crm-ben-search" placeholder="Search entity name, reg no, SWIFT, account..." style="flex:1;min-width:220px;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px">';
  html += '<button type="button" class="act-btn" style="border-color:#58a6ff;color:#58a6ff" onclick="editLookupCrmBeneficiary()">Link Entity</button></div>';
  html += '<div id="edit-crm-ben-results" style="margin-top:8px;font-size:12px">';
  if (m.crm_beneficiary_id) html += '<span style="color:#3fb950">CRM ID: ' + escHtml(m.crm_beneficiary_id) + '</span>';
  html += '</div></div></div>';
  html += '<input type="hidden" id="edit-crm_beneficiary_id" value="' + escHtml(_editSafeVal(m.crm_beneficiary_id)) + '">';
  html += '<div class="form-row">';
  html += _editInp('beneficiary_name', 'Beneficiary Name', 'text', m);
  html += _editInp('beneficiary_bank', 'Beneficiary Bank', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('beneficiary_account_name', 'Account Name', 'text', m);
  html += _editInp('beneficiary_account_number', 'Account Number', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('beneficiary_account_type', 'Account Type', 'text', m);
  html += _editInp('beneficiary_swift_code', 'Beneficiary SWIFT/BIC', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('beneficiary_routing_code', 'Beneficiary Routing Code', 'text', m);
  html += _editInp('cis_ref', 'CIS Document Ref', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('binance_account_id', 'Binance Account ID', 'text', m);
  html += _editInp('binance_email', 'Binance Email', 'email', m);
  html += '</div><div class="form-row">';
  html += _editInp('okx_account_id', 'OKX Account ID', 'text', m);
  html += _editInp('notes', 'Notes', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('holder_reg_number', 'Holder Reg Number', 'text', m);
  html += _editInp('holder_contact_person', 'Contact Person', 'text', m);
  html += '</div><div class="form-row">';
  html += _editInp('holder_contact_phone', 'Contact Phone', 'tel', m);
  html += _editInp('holder_contact_email', 'Contact Email', 'email', m);
  html += '</div><div class="form-row">';
  html += '<div style="grid-column:1/-1"><label style="display:block;font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:1px;margin-bottom:5px;font-weight:600">Company Address</label>'
    + '<textarea id="edit-holder_address" rows="2" style="width:100%;background:#0d1117;border:1px solid #30363d;border-radius:6px;color:#e6edf3;padding:8px 10px;font-size:13px;box-sizing:border-box;resize:vertical">'
    + escHtml(_editSafeVal(m.holder_address)) + '</textarea></div>';
  html += '</div></div>';
  return html;
}
function populateEditForm(m) {
  if (!m) return;
  var boolFields = ['callable','puttable','long_form','include_clearstream','include_euroclear',
    'include_binance','include_bloomberg','settle_standard_bank','register_okx','transmit_intrabank',
    'immediate_put','tokenise_beneficiary','isin_immutable','cusip_immutable','cins_immutable'];
  boolFields.forEach(function(k) {
    var el = document.getElementById('edit-' + k);
    if (!el) return;
    if (k === 'isin_immutable' || k === 'cusip_immutable' || k === 'cins_immutable') {
      el.checked = m[k] !== false;
    } else {
      el.checked = !!m[k];
    }
  });
  var isinLock = document.getElementById('edit-include_isin');
  if (isinLock) isinLock.checked = true;
  var sel = document.getElementById('edit-instrument_type');
  if (sel && m.instrument_type) sel.value = m.instrument_type;
  applyEditIdentifierLocks();
  editToggleCINS(m.bank_jurisdiction || '');
}
function openEditModal(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  _editingNcdId = ncdId;
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  _editingInstrument = m;
  document.getElementById('edit-form-fields').innerHTML = buildEditFormHtml(m);
  populateEditForm(m);
  document.getElementById('edit-modal').style.display = 'block';
  loadEvidenceMapping();
}
function closeEditModal() {
  document.getElementById('edit-modal').style.display = 'none';
  _editingNcdId = null;
  _editingInstrument = null;
}
function editToggleCINS(val) {
  var wrapper = document.getElementById('edit-cinsFieldWrapper');
  if (!wrapper) return;
  var nonus = val && !/(^|\s)(us|usa|united states|ca|canada)(\s|$)/i.test(String(val).trim());
  wrapper.style.opacity = nonus ? '1' : '0.45';
}
function applyEditIdentifierLocks() {
  [['edit-isin_immutable','edit-isin'],['edit-cusip_immutable','edit-cusip'],['edit-cins_immutable','edit-cins']].forEach(function(p) {
    var chk = document.getElementById(p[0]);
    var inp = document.getElementById(p[1]);
    if (!chk || !inp) return;
    var sovereignLocked = _editingInstrument && (_editingInstrument.identifiers_locked || _editingInstrument.sovereign_certified);
    var locked = chk.checked || sovereignLocked;
    inp.readOnly = locked;
    inp.disabled = locked;
    inp.style.opacity = locked ? '0.75' : '1';
    inp.style.background = locked ? '#161b22' : '#0d1117';
    if (locked && !inp.value) inp.placeholder = 'Auto-generated when locked';
    if (sovereignLocked) chk.disabled = true;
  });
}
async function editRepairIdentifiers() {
  if (!_editingNcdId) return;
  if (_editingInstrument && (_editingInstrument.identifiers_locked || _editingInstrument.sovereign_certified)) {
    alert('Identifiers are locked — cannot repair.');
    return;
  }
  if (!confirm('Repair identifiers for "' + _editingNcdId + '"?\n\nRuns search, ANNA check, and resolution pipeline.')) return;
  try {
    var body = collectEditIdentifierPayload();
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_editingNcdId) + '/repair-identifiers', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
    });
    var result = await resp.json();
    if (result.success) {
      ['isin','cusip','cins','anna_registration','anna_fallback'].forEach(function(k) {
        var el = document.getElementById('edit-' + k);
        if (el && result[k]) el.value = result[k];
      });
      if (_editingInstrument) {
        _editingInstrument.isin = result.isin;
        _editingInstrument.cusip = result.cusip;
        _editingInstrument.cins = result.cins;
      }
      alert('Repaired. ISIN: ' + (result.isin || '') + '  CUSIP: ' + (result.cusip || ''));
    } else {
      alert('Repair failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) { alert('Repair failed: ' + err.message); }
}
function collectEditIdentifierPayload() {
  var m = _editingInstrument || {};
  return {
    bank_jurisdiction: (document.getElementById('edit-bank_jurisdiction') || {}).value || m.bank_jurisdiction,
    swift_code: (document.getElementById('edit-swift_code') || {}).value || m.swift_code,
    instrument_kore_id: m.instrument_kore_id,
    ncd_id: _editingNcdId,
    isin: (document.getElementById('edit-isin') || {}).value || '',
    cusip: (document.getElementById('edit-cusip') || {}).value || '',
    cins: (document.getElementById('edit-cins') || {}).value || '',
    isin_immutable: !!(document.getElementById('edit-isin_immutable') || {}).checked,
    cusip_immutable: !!(document.getElementById('edit-cusip_immutable') || {}).checked,
    cins_immutable: !!(document.getElementById('edit-cins_immutable') || {}).checked,
  };
}
function renderEvidenceMapping(instrument) {
  var mapping = instrument.evidence_mapping || {};
  var html = '<div class="form-section"><h3>Funding &amp; Settlement Mapping</h3><p>'
    + escHtml(mapping.status || 'NOT MAPPED') + ' | Provider: UNVERIFIED'
    + ' | Version ' + escHtml(String(mapping.version || 0)) + '</p><div class="form-row">';
  html += _editInp('connector_id', 'Provider Connector ID', 'text', mapping);
  html += _editInp('provider_transaction_id', 'Provider Transaction ID', 'text', mapping);
  html += _editInp('settlement_id', 'Settlement Record ID', 'text', mapping);
  html += '</div><button type="button" class="btn" onclick="submitEvidenceMapping(&quot;propose&quot;)">Submit Mapping</button>';
  if (mapping.status === 'PENDING_REVIEW') {
    html += '<button type="button" class="btn" onclick="submitEvidenceMapping(&quot;approve&quot;)">Approve Mapping</button>';
    html += '<button type="button" class="btn" onclick="submitEvidenceMapping(&quot;reject&quot;)">Reject Mapping</button>';
  }
  var assessment = instrument.evidence_assessment;
  if (assessment && assessment.mappingVersion === mapping.version) {
    html += '<p>Review checks: ' + (assessment.reviewReadyForVerification === true ? 'COMPLETE' : 'INCOMPLETE')
      + ' | Registry readiness: NOT DETERMINED</p>';
    if (Array.isArray(assessment.blockingChecks) && assessment.blockingChecks.length) {
      html += '<p>' + assessment.blockingChecks.map(escHtml).join(', ') + '</p>';
    }
  }
  return html + '</div>';
}
async function loadEvidenceMapping() {
  var instrument = _editingInstrument;
  var ncdId = _editingNcdId;
  var panel = document.getElementById('edit-evidence-mapping');
  if (!instrument || !ncdId || !panel) return;
  delete instrument.evidence_assessment;
  panel.textContent = 'Loading evidence assessment...';
  try {
    var response = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/evidence-mapping', {cache: 'no-store'});
    var result = await ncdSaveResponse(response);
    if (_editingInstrument !== instrument || _editingNcdId !== ncdId || document.getElementById('edit-evidence-mapping') !== panel) return;
    if (!result.success) { panel.textContent = ncdSaveError(result); return; }
    instrument.evidence_mapping = result.mapping;
    instrument.evidence_assessment = result.assessment;
    panel.innerHTML = renderEvidenceMapping(instrument);
  } catch (error) {
    if (_editingInstrument === instrument && _editingNcdId === ncdId && document.getElementById('edit-evidence-mapping') === panel) {
      panel.textContent = 'Evidence assessment unavailable. Reopen the instrument to retry.';
    }
  }
}
async function submitEvidenceMapping(action) {
  if (!_editingNcdId || !_editingInstrument) return;
  var instrument = _editingInstrument;
  var ncdId = _editingNcdId;
  var mapping = _editingInstrument.evidence_mapping || {};
  if (action !== 'propose' && ['connector_id','provider_transaction_id','settlement_id'].some(function(field) {
    return document.getElementById('edit-' + field).value.trim() !== mapping[field];
  })) { alert('Source IDs have changed. Submit a new mapping proposal before review.'); return; }
  var body = {action: action, expected_version: mapping.version || 0};
  if (action === 'propose') {
    ['connector_id','provider_transaction_id','settlement_id'].forEach(function(field) {
      body[field] = document.getElementById('edit-' + field).value.trim();
    });
  } else if (!confirm(action.toUpperCase() + ' mapping version ' + body.expected_version + '? Provider verification remains outstanding.')) return;
  var panel = document.getElementById('edit-evidence-mapping');
  panel.querySelectorAll('button').forEach(function(button) { button.disabled = true; });
  try {
    var response = await fetch('/api/instruments/' + encodeURIComponent(_editingNcdId) + '/evidence-mapping', {
      method: 'POST', headers: {'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest'}, body: JSON.stringify(body)
    });
    var result = await ncdSaveResponse(response);
    if (_editingInstrument !== instrument || _editingNcdId !== ncdId || document.getElementById('edit-evidence-mapping') !== panel) return;
    if (!result.success) { alert(ncdSaveError(result)); return; }
    _editingInstrument.evidence_mapping = result.mapping;
    _editingInstrument.evidence_assessment = result.assessment;
    panel.innerHTML = renderEvidenceMapping(_editingInstrument);
    loadRegistry();
  } catch (error) {
    alert('Mapping outcome could not be confirmed. Reload the record before retrying.');
  } finally {
    panel.querySelectorAll('button').forEach(function(button) { button.disabled = false; });
  }
}
async function ncdSaveResponse(response) {
  var correlationId = response.headers.get('X-Correlation-ID') || response.headers.get('X-Request-ID');
  try {
    var result = await response.json();
    if (!result || typeof result !== 'object' || Array.isArray(result)) throw new Error('Invalid response');
    result.success = response.ok === true && result.success === true && result.status !== 'BLOCKED';
    result.correlationId = result.correlationId || correlationId;
    if (result.success && Array.isArray(result.warnings)) {
      var warnings = result.warnings.filter(function(item) { return item && typeof item.message === 'string'; });
      if (warnings.length) alert(warnings.map(function(item) { return item.message; }).join(' ') + ' Correlation ID: ' + (result.correlationId || 'unavailable'));
    }
    return result;
  } catch (error) {
    return {success: false, message: 'Save request returned HTTP ' + response.status + '. Reload the record or contact support.', correlationId: correlationId};
  }
}
function ncdSaveError(result) {
  var labels = {fundsEvidenceLinked: 'Funding Evidence', euroclearVerification: 'Euroclear Verification',
    euroclearReferenceMatches: 'Euroclear Reference Match', cinsMatchesIsinCountry: 'CINS matching the ISIN country'};
  var validation = result.validationResults || {};
  var failedChecks = validation.failedChecks;
  var missing = Array.isArray(result.missing) ? result.missing : Object.keys(labels).filter(function(key) {
    return Array.isArray(failedChecks) ? failedChecks.includes(key) : validation[key] === false;
  }).map(function(key) { return labels[key]; });
  var message = typeof result.message === 'string' ? result.message : result.error;
  return [typeof message === 'string' ? message : 'Save could not be completed. Please retry or contact support.',
    missing.length ? 'Requirements: ' + missing.join(', ') : '',
    result.correlationId ? 'Correlation ID: ' + result.correlationId : ''].filter(Boolean).join('; ');
}
function _editChecked(id) {
  var el = document.getElementById(id);
  return el ? !!el.checked : false;
}
async function saveInstrument() {
  if (!_editingNcdId || !_editingInstrument) return;
  var saveBtn = document.querySelector('#edit-modal .btn-primary');
  if (saveBtn) { saveBtn.disabled = true; saveBtn.textContent = 'Saving...'; }
  var orig = _editingInstrument;
  var textFields = ['bank_name','swift_code','bank_address','bank_jurisdiction','issuer_name','bank_logo_path',
    'amount','currency','coupon_rate','period_years','maturity_date','delivery_method','bond_token_wallet',
    'beneficiary_name','beneficiary_bank','beneficiary_account_name','beneficiary_account_number',
    'beneficiary_account_type','beneficiary_swift_code','beneficiary_routing_code',
    'binance_account_id','binance_email','okx_account_id','notes','cis_ref',
    'holder_reg_number','holder_contact_person','holder_contact_phone','holder_contact_email',
    'pof_euroclear_ref','pof_clearstream_ref','pof_account_ref','pof_custody_ref','pof_issuer_lei'];
  var data = { instrument_type: (document.getElementById('edit-instrument_type') || {}).value || orig.instrument_type };
  textFields.forEach(function(f) {
    var el = document.getElementById('edit-' + f);
    if (el) data[f] = el.value.trim();
  });
  var addrEl = document.getElementById('edit-holder_address');
  if (addrEl) data.holder_address = addrEl.value.trim();
  var crmIdEl = document.getElementById('edit-crm_beneficiary_id');
  if (crmIdEl) data.crm_beneficiary_id = crmIdEl.value.trim();
  ['callable','puttable','long_form','include_clearstream','include_euroclear',
    'include_binance','include_bloomberg','settle_standard_bank','register_okx','transmit_intrabank',
    'immediate_put','tokenise_beneficiary','isin_immutable','cusip_immutable','cins_immutable'].forEach(function(cb) {
    data[cb] = _editChecked('edit-' + cb);
  });
  data.include_isin = true;
  var idsLocked = !!(orig.identifiers_locked || orig.sovereign_certified);
  var newIsin = ((document.getElementById('edit-isin') || {}).value || '').trim().toUpperCase();
  var newCusip = ((document.getElementById('edit-cusip') || {}).value || '').trim().toUpperCase();
  var newCins = ((document.getElementById('edit-cins') || {}).value || '').trim().toUpperCase();
  var idChanged = (newIsin && newIsin !== (orig.isin || '')) || (newCusip && newCusip !== (orig.cusip || ''))
    || (newCins && newCins !== (orig.cins || ''));
  var anyUnlocked = !_editChecked('edit-isin_immutable') || !_editChecked('edit-cusip_immutable') || !_editChecked('edit-cins_immutable');
  try {
    if (!idsLocked && (idChanged || anyUnlocked)) {
      var idPayload = collectEditIdentifierPayload();
      if (newIsin) idPayload.isin = newIsin;
      if (newCusip) idPayload.cusip = newCusip;
      if (newCins) idPayload.cins = newCins;
      idPayload.flow = 'override';
      var idChecks = [['isin', newIsin], ['cusip', newCusip], ['cins', newCins]];
      for (var ci = 0; ci < idChecks.length; ci++) {
        var idType = idChecks[ci][0];
        var idVal = idChecks[ci][1];
        if (!idVal) continue;
        var sResp = await fetch('/api/identifiers/search?q=' + encodeURIComponent(idVal)
          + '&type=' + idType + '&exclude_ncd_id=' + encodeURIComponent(_editingNcdId));
        var sResult = await ncdSaveResponse(sResp);
        if (!sResult.success) {
          alert(ncdSaveError(sResult));
          return;
        }
        if (sResult.success && sResult.found) {
          alert('Identifier conflict: ' + idType.toUpperCase() + ' ' + idVal + ' is already registered.');
          return;
        }
      }
      var oResp = await fetch('/api/instruments/' + encodeURIComponent(_editingNcdId) + '/override-identifiers', {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(idPayload)
      });
      var oResult = await ncdSaveResponse(oResp);
      if (!oResult.success) {
        alert(ncdSaveError(oResult));
        return;
      }
    }
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_editingNcdId), {
      method: 'PUT',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    });
    var result = await ncdSaveResponse(resp);
    if (result.success) {
      closeEditModal();
      loadRegistry();
    } else {
      alert(ncdSaveError(result));
    }
  } catch(err) {
    alert('Save failed: ' + err.message);
  } finally {
    if (saveBtn) { saveBtn.disabled = false; saveBtn.textContent = 'SAVE CHANGES'; }
  }
}
async function regeneratePack(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  if (!confirm('Regenerate document pack for "' + ncdId + '"?\n\nThis will rebuild the PDF pack with corrected labels.')) return;
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/regenerate', { method: 'POST' });
    var result = await resp.json();
    if (result.success) {
      var dlFile = result.final_pack_pdf || result.zip_filename || '';
      if (dlFile) _triggerDownload('/api/download/' + encodeURIComponent(dlFile), dlFile);
      loadRegistry();
    } else {
      alert('Regenerate failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Regenerate failed: ' + err.message);
  }
}
function instrumentDeletable(m) {
  if (!m) return false;
  if (m.deletable === true) return true;
  if (m.deletable === false) return false;
  if (m.sovereign_certified || m.identifiers_locked) return false;
  var st = (m.status || 'ACTIVE').toUpperCase();
  if (st === 'CERTIFIED' || st === 'MATURED') return false;
  if (st === 'DRAFT' || st === 'PENDING' || st === 'CANCELLED') return true;
  return !(m.pack_created_at || m.final_pack_pdf);
}
async function certifyInstrument(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  if (!confirm('Run sovereign certification for ' + ncdId + '?\n\nLocks ISIN/CUSIP/CINS and publishes to registry.')) return;
  try {
    var resp = await fetch('/api/sovereign/certify/' + encodeURIComponent(ncdId), { method: 'POST' });
    var result = await resp.json();
    if (result.success) {
      alert('Certified: ' + (result.cert_id || ''));
      loadRegistry();
    } else {
      alert('Certify failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) { alert('Certify failed: ' + err.message); }
}
async function repairIdentifiers(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  if (!confirm('Repair identifiers for ' + ncdId + '?\n\nRuns search, ANNA check, and resolution pipeline.')) return;
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/repair-identifiers', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'
    });
    var result = await resp.json();
    if (result.success) {
      alert('Repaired. ISIN: ' + (result.isin || '') + '  CUSIP: ' + (result.cusip || ''));
      loadRegistry();
    } else {
      alert('Repair failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) { alert('Repair failed: ' + err.message); }
}
async function deleteInstrument(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (m && !instrumentDeletable(m)) {
    alert('Cannot delete issued or certified instrument.\nStatus: ' + (m.status || 'ACTIVE') + (m.sovereign_certified ? ' (sovereign certified)' : ''));
    return;
  }
  var label = m ? (m.bank_name ? m.bank_name + ' — ' + ncdId : ncdId) : ncdId;
  var stLine = m ? '\nStatus: ' + (m.status || 'ACTIVE') : '';
  if (!confirm('Delete "' + label + '" from the registry?' + stLine + '\n\nThis cannot be undone.')) return;
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId), { method: 'DELETE' });
    var result = await resp.json();
    if (result.success) {
      loadRegistry();
    } else {
      alert('Delete failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Delete failed: ' + err.message);
  }
}

// ── M365 Integration Functions ──────────────────────────────────────────────
async function ncdSendEmail(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh.'); return; }
  var recipient = prompt('Recipient email address:', m.beneficiary_email || '');
  if (!recipient) return;
  var event = prompt('Event type (ISSUED / MATURED / CANCELLED / CERTIFIED / REISSUED):', 'ISSUED');
  if (!event) return;
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/notify-m365', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ recipient_email: recipient, event: event.toUpperCase() })
    });
    var result = await resp.json();
    if (result.success) {
      alert('\u2705 M365 email sent to ' + result.recipient + ' (event: ' + result.event + ')');
    } else {
      alert('M365 email failed: ' + (result.error || JSON.stringify(result)));
    }
  } catch(err) { alert('M365 email error: ' + err.message); }
}

async function ncdTeamsAlert(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found. Please refresh.'); return; }
  var event = prompt('Event type (ISSUED / MATURED / CANCELLED / CERTIFIED / REISSUED):', 'CERTIFIED');
  if (!event) return;
  var msg = prompt('Optional note (leave blank to skip):', '');
  try {
    var body = { event: event.toUpperCase() };
    if (msg) body.message = msg;
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/teams-alert', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body)
    });
    var result = await resp.json();
    if (result.success) {
      alert('\u2705 Teams alert posted (event: ' + result.event + ')');
    } else {
      alert('Teams alert failed: ' + (result.error || JSON.stringify(result)));
    }
  } catch(err) { alert('Teams alert error: ' + err.message); }
}

async function ncdShareDoc(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found. Please refresh.'); return; }
  var shareFile = m.final_pack_pdf || m.zip_filename;
  if (!shareFile) { alert('No pack available — generate the pack first.'); return; }
  if (!confirm('Upload "' + shareFile + '" to OneDrive/SharePoint and create a sharing link?')) return;
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/share-document', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'
    });
    var result = await resp.json();
    if (result.success) {
      var shareUrl = result.share_url || result.web_url || 'uploaded';
      alert('\u2705 Document shared!\n\nShare URL: ' + shareUrl);
      loadRegistry();
    } else {
      alert('Share failed: ' + (result.error || JSON.stringify(result)));
    }
  } catch(err) { alert('Share document error: ' + err.message); }
}

async function ncdCalendarEvent(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found. Please refresh.'); return; }
  if (!m.maturity_date) { alert('Instrument has no maturity_date — set it before creating a calendar event.'); return; }
  var organizer = prompt('Organizer email:', 'bryan@korenet.cloud');
  if (!organizer) return;
  var attendeesStr = prompt('Additional attendee emails (comma-separated, or leave blank):', m.beneficiary_email || '');
  var attendees = attendeesStr ? attendeesStr.split(',').map(function(s){ return s.trim(); }).filter(Boolean) : [];
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/calendar-event', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ organizer_email: organizer, attendees: attendees })
    });
    var result = await resp.json();
    if (result.success) {
      alert('\u2705 M365 Calendar event created for maturity: ' + result.maturity_date + '\n' + (result.event_url ? 'URL: ' + result.event_url : ''));
      loadRegistry();
    } else {
      alert('Calendar event failed: ' + (result.error || JSON.stringify(result)));
    }
  } catch(err) { alert('Calendar event error: ' + err.message); }
}
// ── End M365 Integration Functions ─────────────────────────────────────────
// ISIN checkbox mutual exclusion
document.addEventListener('change', function(e) {
  if (e.target.name === 'retain_isin' && e.target.checked) {
    var chg = document.querySelector('[name="change_isin"]');
    if (chg) chg.checked = false;
  }
  if (e.target.name === 'change_isin' && e.target.checked) {
    var ret = document.querySelector('[name="retain_isin"]');
    if (ret) ret.checked = false;
  }
});
var _cancelNcdId = null;
function openCancelModal(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  _cancelNcdId = ncdId;
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  document.getElementById('cancel-ncd-label').textContent = ncdId + (m.bank_name ? '  —  ' + m.bank_name : '');
  document.getElementById('cancel-isin-label').textContent = m.isin || 'N/A';
  document.getElementById('cancel-retain-isin').checked = true;
  document.getElementById('cancel-change-isin').checked = false;
  document.getElementById('cancel-reason').value = '';
  document.getElementById('cancel-modal').style.display = 'block';
}
function closeCancelModal() {
  document.getElementById('cancel-modal').style.display = 'none';
  _cancelNcdId = null;
}
async function confirmCancelInstrument() {
  if (!_cancelNcdId) return;
  var retainIsin = document.getElementById('cancel-retain-isin').checked;
  var changeIsin = document.getElementById('cancel-change-isin').checked;
  var reason = document.getElementById('cancel-reason').value.trim();
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_cancelNcdId) + '/cancel', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ retain_isin: retainIsin, change_isin: changeIsin, reason: reason })
    });
    var result = await resp.json();
    if (result.success) {
      closeCancelModal();
      loadRegistry();
    } else {
      alert('Cancel failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Cancel failed: ' + err.message);
  }
}
var _reissueNcdId = null;
function openReissueModal(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  _reissueNcdId = ncdId;
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  document.getElementById('reissue-ncd-label').textContent = ncdId + (m.bank_name ? '  —  ' + m.bank_name : '');
  document.getElementById('reissue-chk-euroclear').checked = !!m.include_euroclear;
  document.getElementById('reissue-chk-clearstream').checked = !!m.include_clearstream;
  document.getElementById('reissue-chk-bloomberg').checked = !!m.include_bloomberg;
  document.getElementById('reissue-chk-binance').checked = !!m.include_binance;
  document.getElementById('reissue-chk-okx').checked = !!(m.register_okx || m.okx_account_id);
  document.getElementById('reissue-modal').style.display = 'block';
}
function closeReissueModal() {
  document.getElementById('reissue-modal').style.display = 'none';
  _reissueNcdId = null;
}
async function saveReissueExchanges() {
  if (!_reissueNcdId) return;
  var data = {
    include_euroclear:   document.getElementById('reissue-chk-euroclear').checked,
    include_clearstream: document.getElementById('reissue-chk-clearstream').checked,
    include_bloomberg:   document.getElementById('reissue-chk-bloomberg').checked,
    include_binance:     document.getElementById('reissue-chk-binance').checked,
    register_okx:        document.getElementById('reissue-chk-okx').checked,
  };
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_reissueNcdId), {
      method: 'PUT',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    });
    var result = await resp.json();
    if (result.success) {
      closeReissueModal();
      loadRegistry();
    } else {
      alert('Update failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Update failed: ' + err.message);
  }
}
var _depositNcdId = null;
function openDepositModal(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  _depositNcdId = ncdId;
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  document.getElementById('deposit-ncd-label').textContent = ncdId + (m.bank_name ? '  —  ' + m.bank_name : '');
  document.getElementById('deposit-status').value = m.deposit_status || 'FUNDED';
  document.getElementById('deposit-ref').value = m.deposit_ref || '';
  document.getElementById('deposit-amount').value = m.deposit_amount || '';
  document.getElementById('deposit-currency').value = m.deposit_currency || m.currency || 'USD';
  document.getElementById('deposit-date').value = m.deposit_date || new Date().toISOString().slice(0,10);
  document.getElementById('deposit-bank').value = m.deposit_bank || '';
  document.getElementById('deposit-method').value = m.deposit_method || 'SWIFT';
  document.getElementById('deposit-modal').style.display = 'block';
}
function closeDepositModal() {
  document.getElementById('deposit-modal').style.display = 'none';
  _depositNcdId = null;
}
async function saveDeposit() {
  if (!_depositNcdId) return;
  var data = {
    deposit_status:   document.getElementById('deposit-status').value,
    deposit_ref:      document.getElementById('deposit-ref').value.trim(),
    deposit_amount:   document.getElementById('deposit-amount').value.trim(),
    deposit_currency: document.getElementById('deposit-currency').value.trim(),
    deposit_date:     document.getElementById('deposit-date').value.trim(),
    deposit_bank:     document.getElementById('deposit-bank').value.trim(),
    deposit_method:   document.getElementById('deposit-method').value,
  };
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_depositNcdId), {
      method: 'PUT',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    });
    var result = await ncdSaveResponse(resp);
    if (result.success) {
      closeDepositModal();
      loadRegistry();
    } else {
      alert(ncdSaveError(result));
    }
  } catch(err) {
    alert('Update failed: ' + err.message);
  }
}
var _transmitNcdId = null;
function openTransmitModal(encodedId) {
  var ncdId = decodeURIComponent(encodedId);
  _transmitNcdId = ncdId;
  var m = _registryData.find(function(x){ return x.ncd_id === ncdId; });
  if (!m) { alert('Instrument not found in local cache. Please refresh the registry.'); return; }
  document.getElementById('transmit-ncd-label').textContent = ncdId + (m.bank_name ? '  —  ' + m.bank_name : '');
  document.getElementById('transmit-status').value = m.transmission_status || 'SENT';
  document.getElementById('transmit-method').value = m.transmission_method || 'SWIFT_MT760';
  document.getElementById('transmit-ref').value = m.transmission_ref || '';
  document.getElementById('transmit-date').value = m.transmission_date || new Date().toISOString().slice(0,10);
  document.getElementById('transmit-recipient').value = m.transmission_recipient || m.beneficiary_bank || '';
  document.getElementById('transmit-modal').style.display = 'block';
}
function closeTransmitModal() {
  document.getElementById('transmit-modal').style.display = 'none';
  _transmitNcdId = null;
}
async function saveTransmit() {
  if (!_transmitNcdId) return;
  var data = {
    transmission_status:    document.getElementById('transmit-status').value,
    transmission_method:    document.getElementById('transmit-method').value,
    transmission_ref:       document.getElementById('transmit-ref').value.trim(),
    transmission_date:      document.getElementById('transmit-date').value.trim(),
    transmission_recipient: document.getElementById('transmit-recipient').value.trim(),
  };
  try {
    var resp = await fetch('/api/instruments/' + encodeURIComponent(_transmitNcdId), {
      method: 'PUT',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    });
    var result = await resp.json();
    if (result.success) {
      closeTransmitModal();
      loadRegistry();
    } else {
      alert('Update failed: ' + (result.error || 'Unknown error'));
    }
  } catch(err) {
    alert('Update failed: ' + err.message);
  }
}
// Populate header KPIs on initial page load without rendering the full registry tab
async function updateKPIsOnly() {
  try {
    var resp = await fetch('/api/instruments');
    var instruments = await readRegistryResponse(resp);
    _registryData = instruments;
    var kpiTotal = document.getElementById('kpi-total');
    var kpiNotional = document.getElementById('kpi-notional');
    var regBadge = document.getElementById('reg-badge');
    if (kpiTotal) kpiTotal.textContent = instruments.length;
    if (regBadge) regBadge.textContent = instruments.length;
    if (kpiNotional) {
      var total = instruments.reduce(function(s,m){ return s + (parseFloat(m.amount)||0); }, 0);
      var _domCcy2 = instruments.length ? (instruments.reduce(function(acc,m){ var c=m.currency||'USD'; acc[c]=(acc[c]||0)+(parseFloat(m.amount)||0); return acc; }, {})) : {};
      var _topCcy2 = Object.keys(_domCcy2).sort(function(a,b){return _domCcy2[b]-_domCcy2[a];})[0] || 'USD';
      var _sym2 = _getCurrencySymbol(_topCcy2);
      kpiNotional.textContent = total >= 1e12 ? _sym2 + (total/1e12).toFixed(2) + 'T'
        : total >= 1e9 ? _sym2 + (total/1e9).toFixed(1) + 'B'
        : total >= 1e6 ? _sym2 + (total/1e6).toFixed(1) + 'M'
        : _sym2 + total.toLocaleString();
    }
  } catch(e) { setRegistryKpiAvailability(); }
  // Load CRM nostro/vostro summary (best-effort)
  try {
    var crmResp = await fetch('/api/crm/summary');
    var crm = await crmResp.json();
    var kpiNostro = document.getElementById('kpi-nostro');
    var kpiVostro = document.getElementById('kpi-vostro');
    if (kpiNostro) kpiNostro.textContent = crm.reachable ? crm.nostro_accounts : '—';
    if (kpiVostro) kpiVostro.textContent = crm.reachable ? crm.vostro_accounts : '—';
  } catch(e) { /* CRM unreachable — tiles stay as — */ }
}
window.addEventListener('DOMContentLoaded', function() {
  applyIdentifierLocks();
  updateKPIsOnly();
  showTab('registry');
});
function livePreviewUpdate() { /* real-time preview placeholder — no-op */ }
function applyIdentifierLocks() {
  var pairs = [
    ['isinImmutableChk', 'isinInput'],
    ['cusipImmutableChk', 'cusipInput'],
    ['cinsImmutableChk', 'cinsInput']
  ];
  pairs.forEach(function(p) {
    var chk = document.getElementById(p[0]);
    var inp = document.getElementById(p[1]);
    if (!chk || !inp) return;
    var locked = chk.checked;
    inp.readOnly = locked;
    inp.disabled = locked;
    inp.style.opacity = locked ? '0.75' : '1';
    inp.style.background = locked ? '#161b22' : '#0d1117';
    if (locked && !inp.value) inp.placeholder = 'Auto-generated when locked';
  });
  var kidInp = document.getElementById('instrumentKoreIdInput');
  if (kidInp) { kidInp.readOnly = true; kidInp.disabled = false; }
}
function populateFormFromDraft(d) {
  var form = document.getElementById('ncdForm');
  if (!form || !d) return;
  Object.keys(d).forEach(function(k) {
    var el = form.querySelector('[name="' + k + '"]');
    if (!el) return;
    if (el.type === 'checkbox') el.checked = !!d[k];
    else if (d[k] !== null && d[k] !== undefined) el.value = d[k];
  });
  applyIdentifierLocks();
}
async function loadDraft() {
  var koreInput = document.getElementById('loadDraftKoreId');
  var koreId = koreInput ? koreInput.value.trim() : '';
  if (koreId) {
    try {
      var resp = await fetch('/api/instruments/by-kore-id/' + encodeURIComponent(koreId));
      var result = await resp.json();
      if (!result.success || !result.instrument) {
        alert('No instrument found for KoreID: ' + koreId);
        return;
      }
      populateFormFromDraft(result.instrument);
      if (koreInput) koreInput.value = result.instrument.instrument_kore_id || koreId;
      alert('Draft loaded from registry for KoreID: ' + (result.instrument.instrument_kore_id || koreId));
      return;
    } catch(e) {
      alert('Failed to load draft by KoreID: ' + e.message);
      return;
    }
  }
  try {
    var d = JSON.parse(localStorage.getItem('ncd_draft') || 'null');
    if (!d) { alert('Enter a KoreID or save a local draft first.'); return; }
    populateFormFromDraft(d);
    alert('Local draft loaded.');
  } catch(e) { alert('Failed to load draft: ' + e.message); }
}
