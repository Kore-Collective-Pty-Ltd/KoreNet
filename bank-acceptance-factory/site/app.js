/* KoreNet Bank Integration & Acceptance Factory — control center SPA.
   Data: registry.json (schema 1.0.0). Local annotations persist in localStorage
   and merge into the exported registry. Nothing is mutated server-side. */

const STAGES = ["registered", "evidence-collection", "verification", "acceptance", "activation"];
const STAGE_LABELS = {
  "registered": "Registered",
  "evidence-collection": "Evidence",
  "verification": "Verification",
  "acceptance": "Acceptance",
  "activation": "Activation"
};
const TIERS = ["verified", "pending-claim", "unverified", "unknown"];

let registry = null;
let localEdits = loadLocal(); // { bankId: { status?, notes? } }
let view = "overview";
let filters = { corridor: "", tier: "", provenance: "", status: "", q: "" };

function loadLocal() {
  try { return JSON.parse(localStorage.getItem("baf-edits") || "{}"); }
  catch { return {}; }
}
function saveLocal() { localStorage.setItem("baf-edits", JSON.stringify(localEdits)); }

function effStatus(b) { return (localEdits[b.id] && localEdits[b.id].status) || b.acceptanceStatus; }
function effNotes(b) {
  const e = localEdits[b.id];
  return e && e.notes ? e.notes : b.notes;
}
function badge(text, cls) { return `<span class="badge ${cls || text}">${esc(text)}</span>`; }
function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, c =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function bankTierCounts(b) {
  const c = { verified: 0, "pending-claim": 0, unverified: 0, unknown: 0 };
  (b.evidence || []).forEach(e => { c[e.tier] = (c[e.tier] || 0) + 1; });
  return c;
}
function readiness(b) {
  // Readiness = verified share of evidence + confirmation coverage, conservative.
  const ev = b.evidence || [];
  if (!ev.length) return 0;
  const c = bankTierCounts(b);
  let score = (c.verified / ev.length) * 60 + (c["pending-claim"] / ev.length) * 20;
  const conf = b.confirmations || {};
  if (conf.mt910 === "confirmed" || conf.camt054 === "confirmed" || conf.equivalent === "confirmed") score += 25;
  else if (conf.mt910 === "claimed" || conf.equivalent === "claimed") score += 8;
  if (b.traceability && (b.traceability.uetrStatus === "present" || b.traceability.trn === "present")) score += 10;
  else if (b.traceability && (b.traceability.uetrStatus === "partial" || b.traceability.trn === "partial")) score += 5;
  if (effStatus(b) === "accepted") score += 5;
  return Math.min(100, Math.round(score));
}
function missingConfirmation(b) {
  const c = b.confirmations || {};
  const na = v => v === "not-applicable";
  if (na(c.mt910) && na(c.camt054) && na(c.equivalent)) return null;
  if ([c.mt910, c.camt054, c.equivalent].includes("confirmed")) return null;
  return true;
}
function stageIndex(b) { return Math.max(0, STAGES.indexOf(b.stage)); }

function corridorBanks(cid) { return registry.banks.filter(b => b.corridor === cid); }

/* ---------------- Views ---------------- */

function renderOverview() {
  const banks = registry.banks;
  const allEv = banks.flatMap(b => (b.evidence || []).map(e => ({ ...e, bank: b.name })));
  const totals = { verified: 0, "pending-claim": 0, unverified: 0, unknown: 0 };
  allEv.forEach(e => totals[e.tier]++);
  const miss = banks.filter(missingConfirmation).length;

  let html = `<div class="grid cols-4 section">`;
  const cards = [
    ["Banks registered", banks.length, ""],
    ["Verified evidence items", totals.verified, "verified"],
    ["Pending claims", totals["pending-claim"], "pending-claim"],
    ["Unverified internal records", totals.unverified, "unverified"],
    ["Corridors", registry.corridors.length, ""],
    ["Banks missing confirmations", miss, miss ? "missing" : ""],
    ["Open blockers", banks.reduce((n, b) => n + (b.blockers || []).length, 0), "blocked"],
    ["Decisions required", banks.reduce((n, b) => n + (b.decisionsRequired || []).length, 0), ""]
  ];
  cards.forEach(([l, n, cls]) => {
    html += `<div class="card"><div class="stat"><div class="n">${n}</div><div class="l">${l}</div></div></div>`;
  });
  html += `</div>`;

  html += `<h2>Corridors — rollout readiness</h2><div class="grid cols-2">`;
  registry.corridors.slice().sort((a, b) => a.order - b.order).forEach(c => {
    const cb = corridorBanks(c.id);
    const avg = cb.length ? Math.round(cb.reduce((s, b) => s + readiness(b), 0) / cb.length) : 0;
    html += `<div class="card">
      <div class="card-head"><span class="card-title">${esc(c.name)}</span>
      ${badge(c.phase)}</div>
      <div class="muted">${esc(c.notes || "")}</div>
      <div class="stat-row">
        <div class="stat"><div class="n">${cb.length}</div><div class="l">banks</div></div>
        <div class="stat"><div class="n">${avg}%</div><div class="l">readiness</div></div>
        <div class="stat"><div class="n">${cb.filter(b => effStatus(b) === "in-remediation").length}</div><div class="l">in remediation</div></div>
        <div class="stat"><div class="n">${cb.filter(missingConfirmation).length}</div><div class="l">missing conf.</div></div>
      </div>
      <div class="progress"><div style="width:${avg}%"></div></div>
    </div>`;
  });
  html += `</div>`;

  html += `<h2>Legend</h2><div class="card">
    <h3>Acceptance status</h3>${Object.entries(registry.meta.statusLegend).map(([k, v]) => `${badge(k)} <span class="muted">${esc(v)}</span>`).join("<br>")}
    <h3>Evidence tier</h3>${Object.entries(registry.meta.tierLegend).map(([k, v]) => `${badge(k)} <span class="muted">${esc(v)}</span>`).join("<br>")}
    <h3>Provenance</h3>${Object.entries(registry.meta.provenanceLegend).map(([k, v]) => `${badge(k)} <span class="muted">${esc(v)}</span>`).join("<br>")}
  </div>`;
  return html;
}

function renderFactory() {
  let html = filterBar(false);
  const banks = applyBankFilters();
  html += `<div class="card"><table><thead><tr>
    <th>Bank</th><th>Corridor</th><th>Pipeline</th><th>Status</th>
    <th>Readiness</th><th>MT910</th><th>camt.054</th><th>Equiv.</th><th>UETR</th><th>TRN</th><th>Prod only</th>
  </tr></thead><tbody>`;
  banks.forEach(b => {
    const si = stageIndex(b);
    const pipe = `<div class="stage-pipe" title="${STAGES.map((s, i) => STAGE_LABELS[s] + (i <= si ? " ✓" : "")).join(" → ")}">` +
      STAGES.map((s, i) => `<div class="seg ${i <= si ? "done" : ""}"></div>`).join("") + `</div>`;
    const c = b.confirmations || {}, t = b.traceability || {};
    html += `<tr>
      <td><a href="#" data-bank="${b.id}" class="bank-link">${esc(b.name)}</a><div class="muted">${esc(b.country)}</div></td>
      <td>${esc(corrName(b.corridor))}</td>
      <td>${pipe}<span class="muted">${STAGE_LABELS[b.stage] || esc(b.stage)}</span></td>
      <td>${badge(effStatus(b))}${localEdits[b.id] && localEdits[b.id].status ? ' <span class="local-flag">local</span>' : ""}</td>
      <td>${readiness(b)}%</td>
      <td>${badge(c.mt910 || "unknown")}</td><td>${badge(c.camt054 || "unknown")}</td><td>${badge(c.equivalent || "unknown")}</td>
      <td>${badge(t.uetrStatus || "unknown")}</td><td>${badge(t.trn || "unknown")}</td>
      <td>${b.productionOnly ? "yes" : "no"}</td>
    </tr>`;
  });
  html += `</tbody></table></div>`;
  return html;
}

function renderBanks() {
  let html = filterBar(true);
  const banks = applyBankFilters();
  if (!banks.length) return html + `<div class="empty">No banks match the current filters.</div>`;
  html += `<div class="grid cols-2">`;
  banks.forEach(b => {
    const tc = bankTierCounts(b);
    html += `<div class="card clickable" data-bank="${b.id}">
      <div class="card-head"><span class="card-title">${esc(b.name)}</span>${badge(effStatus(b))}</div>
      <div class="muted">${esc(b.country)} · ${esc(corrName(b.corridor))} · stage: ${STAGE_LABELS[b.stage] || b.stage}</div>
      <div class="stat-row">
        ${TIERS.map(t => `<div class="stat"><div class="n">${tc[t]}</div><div class="l">${t}</div></div>`).join("")}
      </div>
      <div class="progress"><div style="width:${readiness(b)}%"></div></div>
      ${missingConfirmation(b) ? `<div style="margin-top:8px">${badge("confirmation missing", "missing")}</div>` : ""}
      ${(b.blockers || []).length ? `<div style="margin-top:4px">${badge(b.blockers.length + " blocker(s)", "blocked")}</div>` : ""}
      ${localEdits[b.id] ? `<div class="local-flag" style="margin-top:4px">local annotations saved</div>` : ""}
    </div>`;
  });
  html += `</div>`;
  return html;
}

function renderEvidence() {
  let html = `<div class="filters">
    <select id="f-tier"><option value="">All tiers</option>${TIERS.map(t => `<option ${filters.tier === t ? "selected" : ""}>${t}</option>`).join("")}</select>
    <select id="f-prov"><option value="">All provenance</option>${["bank-side", "korenet-hosted", "third-party", "unknown"].map(p => `<option ${filters.provenance === p ? "selected" : ""}>${p}</option>`).join("")}</select>
    <select id="f-bank"><option value="">All banks</option>${registry.banks.map(b => `<option value="${b.id}">${esc(b.name)}</option>`).join("")}</select>
    <input id="f-q" placeholder="Search artifacts…" value="${esc(filters.q)}" />
  </div>`;
  const rows = [];
  registry.banks.forEach(b => (b.evidence || []).forEach(e => rows.push({ bank: b, e })));
  const fq = filters.q.toLowerCase();
  const filtered = rows.filter(r =>
    (!filters.tier || r.e.tier === filters.tier) &&
    (!filters.provenance || r.e.provenance === filters.provenance) &&
    (!filters.bank || r.bank.id === filters.bank) &&
    (!fq || r.e.artifact.toLowerCase().includes(fq) || (r.e.note || "").toLowerCase().includes(fq)));

  html += `<div class="card"><table><thead><tr>
    <th>Artifact</th><th>Bank</th><th>Type</th><th>Provenance</th><th>Tier</th><th>Date</th><th>Note</th>
  </tr></thead><tbody>`;
  filtered.forEach(r => {
    html += `<tr>
      <td><span class="artifact">${esc(r.e.artifact)}</span></td>
      <td>${esc(r.bank.name)}</td><td>${esc(r.e.type)}</td>
      <td>${badge(r.e.provenance)}</td><td>${badge(r.e.tier)}</td>
      <td>${esc(r.e.date || "")}</td><td class="muted">${esc(r.e.note || "")}</td>
    </tr>`;
  });
  html += `</tbody></table><div class="muted" style="padding-top:8px">${filtered.length} of ${rows.length} items</div></div>`;

  html += `<h2>Banks missing MT910 / camt.054 / equivalent confirmations</h2><div class="card"><table><thead><tr><th>Bank</th><th>Corridor</th><th>MT910</th><th>camt.054</th><th>Equivalent</th><th>Note</th></tr></thead><tbody>`;
  registry.banks.filter(missingConfirmation).forEach(b => {
    const c = b.confirmations || {};
    html += `<tr><td><a href="#" data-bank="${b.id}" class="bank-link">${esc(b.name)}</a></td><td>${esc(corrName(b.corridor))}</td>
      <td>${badge(c.mt910 || "unknown")}</td><td>${badge(c.camt054 || "unknown")}</td><td>${badge(c.equivalent || "unknown")}</td>
      <td class="muted">${esc(c.equivalentNote || "")}</td></tr>`;
  });
  html += `</tbody></table></div>`;
  return html;
}

function renderTraceability() {
  let html = `<div class="card"><table><thead><tr>
    <th>Bank</th><th>Corridor</th><th>UETR</th><th>TRN</th><th>Production only</th><th>Traceability note</th>
  </tr></thead><tbody>`;
  registry.banks.forEach(b => {
    const t = b.traceability || {};
    html += `<tr><td><a href="#" data-bank="${b.id}" class="bank-link">${esc(b.name)}</a></td>
      <td>${esc(corrName(b.corridor))}</td>
      <td>${badge(t.uetrStatus || "unknown")}</td><td>${badge(t.trn || "unknown")}</td>
      <td>${b.productionOnly ? badge("production-only", "verified") : "—"}</td>
      <td class="muted">${esc(t.note || "")}</td></tr>`;
  });
  html += `</tbody></table></div>
  <div class="card"><h3>Reading this view</h3>
  <p class="muted">UETR/TRN marked <b>partial</b> means trace artifacts exist but end-to-end coverage is unconfirmed.
  <b>Unknown</b> is preserved rather than assumed. Production-only flags indicate the bank records are claimed to be
  production flows; any non-production records should be reclassified on review.</p></div>`;
  return html;
}

function renderDecisions() {
  let html = `<div class="grid cols-2">`;
  const groups = [
    ["Blockers", "blockers", "blocked"],
    ["Decisions required", "decisionsRequired", "pending-claim"],
    ["Dependencies", "dependencies", "onboarding"],
    ["Next actions", "nextActions", "verified"]
  ];
  groups.forEach(([title, key, cls]) => {
    html += `<div class="card"><h2>${title}</h2><table><thead><tr><th>Bank</th><th>Item</th></tr></thead><tbody>`;
    let any = false;
    registry.banks.forEach(b => (b[key] || []).forEach(item => {
      any = true;
      html += `<tr><td><a href="#" data-bank="${b.id}" class="bank-link">${esc(b.name)}</a></td><td>${esc(item)}</td></tr>`;
    }));
    if (!any) html += `<tr><td colspan="2" class="muted">None recorded.</td></tr>`;
    html += `</tbody></table></div>`;
  });
  html += `</div>`;
  return html;
}

function renderUnresolved() {
  let html = `<div class="card"><h2>Unresolved / tentative items — preserved without guessing</h2>
  <p class="muted">These items exist in the record set but cannot be safely attributed. They are kept visible rather than
  silently mapped to a bank or discarded.</p>
  <table><thead><tr><th>Item</th><th>Reason preserved</th><th>Provenance</th><th>Tier</th></tr></thead><tbody>`;
  (registry.unresolvedItems || []).forEach(u => {
    html += `<tr><td><span class="artifact">${esc(u.item)}</span></td><td>${esc(u.reason)}</td>
      <td>${badge(u.provenance)}</td><td>${badge(u.tier)}</td></tr>`;
  });
  html += `</tbody></table></div>`;

  html += `<h2>Corridors with no registered banks</h2><div class="grid cols-2">`;
  registry.corridors.filter(c => !corridorBanks(c.id).length).forEach(c => {
    html += `<div class="card"><div class="card-head"><span class="card-title">${esc(c.name)}</span>${badge(c.phase)}</div>
      <div class="muted">${esc(c.notes || "No banks registered yet.")}</div></div>`;
  });
  html += `</div>`;
  return html;
}

function corrName(id) { const c = registry.corridors.find(x => x.id === id); return c ? c.name : id; }

function filterBar(includeStatus) {
  return `<div class="filters">
    <select id="f-corridor"><option value="">All corridors</option>${registry.corridors.map(c => `<option value="${c.id}" ${filters.corridor === c.id ? "selected" : ""}>${esc(c.name)}</option>`).join("")}</select>
    ${includeStatus ? `<select id="f-status"><option value="">All statuses</option>${Object.keys(registry.meta.statusLegend).map(s => `<option ${filters.status === s ? "selected" : ""}>${s}</option>`).join("")}</select>` : ""}
    <input id="f-q" placeholder="Search banks…" value="${esc(filters.q)}" />
  </div>`;
}

function applyBankFilters() {
  const q = filters.q.toLowerCase();
  return registry.banks.filter(b =>
    (!filters.corridor || b.corridor === filters.corridor) &&
    (!filters.status || effStatus(b) === filters.status) &&
    (!q || b.name.toLowerCase().includes(q) || b.country.toLowerCase().includes(q)));
}

/* ---------------- Bank detail modal ---------------- */

function openBank(id) {
  const b = registry.banks.find(x => x.id === id);
  if (!b) return;
  const c = b.confirmations || {}, t = b.traceability || {};
  const tc = bankTierCounts(b);
  const edit = localEdits[b.id] || {};
  const list = (k) => (b[k] || []).length ? `<ul class="tight">${b[k].map(i => `<li>${esc(i)}</li>`).join("")}</ul>` : `<span class="muted">None recorded.</span>`;

  document.getElementById("modal-body").innerHTML = `
    <div class="card-head"><h1>${esc(b.name)}</h1>${badge(effStatus(b))}</div>
    <div class="muted">${esc(b.country)} · ${esc(corrName(b.corridor))} · pipeline stage: ${STAGE_LABELS[b.stage] || b.stage}
      · readiness ${readiness(b)}% ${b.productionOnly ? "· " + badge("production-only", "verified") : ""}
      ${b.observedArtifactCount ? `· ${b.observedArtifactCount} workspace files observed` : ""}</div>
    <div class="progress"><div style="width:${readiness(b)}%"></div></div>

    <h3>Confirmations</h3>
    <div class="kv">
      <span class="k">MT910</span><span>${badge(c.mt910 || "unknown")}</span>
      <span class="k">camt.054</span><span>${badge(c.camt054 || "unknown")}</span>
      <span class="k">Equivalent</span><span>${badge(c.equivalent || "unknown")} <span class="muted">${esc(c.equivalentNote || "")}</span></span>
      <span class="k">UETR</span><span>${badge(t.uetrStatus || "unknown")}</span>
      <span class="k">TRN</span><span>${badge(t.trn || "unknown")} <span class="muted">${esc(t.note || "")}</span></span>
    </div>

    <h3>Evidence (${(b.evidence || []).length} items — verified ${tc.verified} / pending ${tc["pending-claim"]} / unverified ${tc.unverified})</h3>
    <table><thead><tr><th>Artifact</th><th>Type</th><th>Provenance</th><th>Tier</th><th>Date</th><th>Note</th></tr></thead><tbody>
    ${(b.evidence || []).map(e => `<tr>
      <td><span class="artifact">${esc(e.artifact)}</span></td><td>${esc(e.type)}</td>
      <td>${badge(e.provenance)}</td><td>${badge(e.tier)}</td><td>${esc(e.date || "")}</td>
      <td class="muted">${esc(e.note || "")}</td></tr>`).join("") || `<tr><td colspan="6" class="muted">No evidence recorded.</td></tr>`}
    </tbody></table>

    <h3>Blockers</h3>${list("blockers")}
    <h3>Decisions required</h3>${list("decisionsRequired")}
    <h3>Dependencies</h3>${list("dependencies")}
    <h3>Next actions</h3>${list("nextActions")}

    <h3>Review annotation (stored locally, included in export)</h3>
    <div class="kv">
      <span class="k">Status override</span>
      <span><select id="edit-status">
        <option value="">— no override —</option>
        ${Object.keys(registry.meta.statusLegend).map(s => `<option ${edit.status === s ? "selected" : ""}>${s}</option>`).join("")}
      </select></span>
      <span class="k">Notes</span>
      <span><textarea id="edit-notes" class="note-input" placeholder="Review notes…">${esc(effNotes(b) || "")}</textarea></span>
      <span class="k">Last reviewed</span><span>${b.lastReviewed || "never"}</span>
    </div>
    <button class="btn" id="save-edit">Save annotation</button>
  `;
  document.getElementById("bank-modal").classList.remove("hidden");
  document.getElementById("save-edit").onclick = () => {
    const s = document.getElementById("edit-status").value;
    const n = document.getElementById("edit-notes").value;
    if (!s && !n) delete localEdits[b.id];
    else localEdits[b.id] = { ...(s ? { status: s } : {}), ...(n ? { notes: n } : {}) };
    saveLocal();
    closeModal(); render();
  };
}
function closeModal() { document.getElementById("bank-modal").classList.add("hidden"); }

/* ---------------- Export ---------------- */

function exportRegistry() {
  const merged = JSON.parse(JSON.stringify(registry));
  merged.banks.forEach(b => {
    const e = localEdits[b.id];
    if (e) {
      if (e.status) b.acceptanceStatus = e.status;
      if (e.notes) b.notes = e.notes;
      b.localAnnotationsApplied = true;
    }
  });
  merged.meta.exportedAt = new Date().toISOString();
  const blob = new Blob([JSON.stringify(merged, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "registry-updated.json";
  a.click();
}

/* ---------------- Wire-up ---------------- */

function render() {
  const main = document.getElementById("main");
  main.innerHTML = { overview: renderOverview, factory: renderFactory, banks: renderBanks,
    evidence: renderEvidence, traceability: renderTraceability,
    decisions: renderDecisions, unresolved: renderUnresolved }[view]();
  bindFilters();
  main.querySelectorAll("[data-bank]").forEach(el =>
    el.addEventListener("click", ev => { ev.preventDefault(); openBank(el.dataset.bank); }));
}

function bindFilters() {
  const map = { "f-corridor": "corridor", "f-tier": "tier", "f-prov": "provenance",
    "f-status": "status", "f-bank": "bank", "f-q": "q" };
  Object.entries(map).forEach(([id, key]) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.onchange = el.oninput = () => { filters[key] = el.value; render(); };
  });
}

document.getElementById("tabs").addEventListener("click", ev => {
  const b = ev.target.closest(".tab"); if (!b) return;
  document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
  b.classList.add("active"); view = b.dataset.view; render();
});
document.getElementById("modal-close").onclick = closeModal;
document.getElementById("bank-modal").addEventListener("click", ev => {
  if (ev.target.id === "bank-modal") closeModal();
});
document.getElementById("export-btn").onclick = exportRegistry;
document.getElementById("reset-local-btn").onclick = () => {
  localEdits = {}; saveLocal(); render();
};

fetch("registry.json").then(r => r.json()).then(j => {
  registry = j;
  document.getElementById("generated-at").textContent =
    `registry ${j.meta.schemaVersion} · generated ${j.meta.generatedAt}`;
  render();
}).catch(err => {
  document.getElementById("main").innerHTML =
    `<div class="empty">Failed to load registry.json: ${esc(err.message)}</div>`;
});
