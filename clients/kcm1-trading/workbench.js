"use strict";

var API = "/api/v1";
var state = { token: "", operator: null, lcs: [], invoices: [], counterparties: [], selected: {} };

function $(id) { return document.getElementById(id); }
function text(value) { return value === null || value === undefined || value === "" ? "-" : String(value); }
function shortId(value) { return value ? String(value).slice(0, 8).toUpperCase() : "-"; }
function money(value) { return value ? value.currency + " " + value.amount : "-"; }
function today() { return new Date().toISOString().slice(0, 10); }
function correlationId() { return globalThis.crypto && crypto.randomUUID ? crypto.randomUUID() : "kx-" + Date.now() + "-" + Math.random().toString(16).slice(2); }

function showNotice(message, kind) {
  var node = $("notice");
  node.hidden = !message;
  node.className = "notice " + (kind || "info");
  node.textContent = message || "";
}

function setBusy(element, busy) {
  if (!element) return;
  element.disabled = busy;
  element.classList.toggle("busy", busy);
}

async function request(path, options) {
  options = options || {};
  var headers = Object.assign({ Accept: "application/json", "X-Correlation-Id": correlationId() }, options.headers || {});
  if (state.token) headers.Authorization = "Bearer " + state.token;
  if (options.body && typeof options.body !== "string") {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(options.body);
  }
  var response = await fetch(path, Object.assign({}, options, { headers: headers, credentials: "include" }));
  var body = null;
  try { body = await response.json(); } catch (_) { body = { detail: "Non-JSON response" }; }
  if (!response.ok) {
    var error = new Error(body.detail || body.error || "Request failed (HTTP " + response.status + ")");
    error.status = response.status;
    error.correlationId = body.correlationId || response.headers.get("X-Correlation-Id");
    throw error;
  }
  return { body: body, correlationId: body.correlationId || response.headers.get("X-Correlation-Id") || "" };
}

async function loadSession() {
  try {
    var response = await fetch("/auth/session", { credentials: "include", headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error("not authenticated");
    var session = await response.json();
    state.token = session.accessToken || session.token || "";
    state.operator = session;
    $("operator").textContent = session.email || session.username || "Operator";
    $("authAction").textContent = "Sign out";
    $("authAction").href = "/auth/logout";
    return true;
  } catch (_) {
    state.token = "";
    state.operator = null;
    $("operator").textContent = "";
    $("authAction").textContent = "Sign in";
    $("authAction").href = "/auth/login?next=/";
    showNotice("Sign in with an authorized trading role to access the operational workspaces.", "warn");
    return false;
  }
}

function openView(name) {
  document.querySelectorAll(".tab").forEach(function (tab) { tab.classList.toggle("active", tab.dataset.view === name); });
  document.querySelectorAll(".view").forEach(function (view) { view.classList.toggle("active", view.dataset.viewPanel === name); });
}

function stateBadge(value) {
  var node = document.createElement("span");
  node.className = "state state-" + String(value || "unknown").replaceAll("_", "-");
  node.textContent = text(value).replaceAll("_", " ");
  return node;
}

function cell(row, value) {
  var node = document.createElement("td");
  node.textContent = text(value);
  row.appendChild(node);
}

function renderRows(targetId, items, columns, kind) {
  var target = $(targetId);
  target.replaceChildren();
  items.forEach(function (item) {
    var row = document.createElement("tr");
    if (state.selected[kind] && state.selected[kind].aggregateId === item.aggregateId) row.classList.add("selected");
    columns.forEach(function (column) {
      if (column === "state") {
        var stateCell = document.createElement("td");
        stateCell.appendChild(stateBadge(item.state));
        row.appendChild(stateCell);
      } else {
        cell(row, column(item));
      }
    });
    row.tabIndex = 0;
    row.addEventListener("click", function () { selectEntity(kind, item); });
    row.addEventListener("keydown", function (event) { if (event.key === "Enter") selectEntity(kind, item); });
    target.appendChild(row);
  });
  if (!items.length) {
    var empty = document.createElement("tr");
    var emptyCell = document.createElement("td");
    emptyCell.colSpan = columns.length;
    emptyCell.className = "empty-state";
    emptyCell.textContent = "No records";
    empty.appendChild(emptyCell);
    target.appendChild(empty);
  }
}

function renderCompact(targetId, items, type) {
  var target = $(targetId);
  target.replaceChildren();
  items.slice(-5).reverse().forEach(function (item) {
    var button = document.createElement("button");
    button.type = "button";
    button.className = "compact-row";
    var label = document.createElement("span");
    label.textContent = type === "lc" ? item.applicant + " → " + item.beneficiary : item.seller + " → " + item.debtor;
    var detail = document.createElement("small");
    detail.textContent = shortId(item.aggregateId) + " · " + text(item.state).replaceAll("_", " ");
    button.append(label, detail);
    button.addEventListener("click", function () { openView(type === "lc" ? "credits" : "receivables"); selectEntity(type, item); });
    target.appendChild(button);
  });
  if (!items.length) target.textContent = "No records";
}

function detailHeader(title, item) {
  var wrapper = document.createElement("div");
  wrapper.className = "detail-head";
  var heading = document.createElement("div");
  var eyebrow = document.createElement("p");
  eyebrow.className = "eyebrow";
  eyebrow.textContent = shortId(item.aggregateId);
  var h2 = document.createElement("h2");
  h2.textContent = title;
  heading.append(eyebrow, h2);
  wrapper.append(heading, stateBadge(item.state));
  return wrapper;
}

function facts(entries) {
  var host = document.createElement("dl");
  host.className = "facts";
  entries.forEach(function (entry) {
    var dt = document.createElement("dt"); dt.textContent = entry[0];
    var dd = document.createElement("dd"); dd.textContent = text(entry[1]);
    host.append(dt, dd);
  });
  return host;
}

function actionButton(label, command, disabled, kind) {
  var button = document.createElement("button");
  button.type = "button";
  button.textContent = label;
  button.disabled = Boolean(disabled);
  if (kind) button.className = kind;
  button.addEventListener("click", command);
  return button;
}

function renderLcDetail(item) {
  var host = $("lcDetail"); host.replaceChildren();
  host.append(detailHeader("Documentary credit", item));
  host.append(facts([["Applicant", item.applicant], ["Beneficiary", item.beneficiary], ["Issuing bank", item.issuingBank], ["Amount", money(item.amount)], ["Expiry", item.expiryDate], ["Shipment", item.latestShipmentDate], ["Version", item.version]]));
  var actions = document.createElement("div"); actions.className = "command-grid";
  actions.append(
    actionButton("Issue credit", function () { runEntityCommand("lc", item, "issue"); }, item.state !== "draft"),
    actionButton("Present documents", function () { openLcPresentation(item); }, item.state !== "issued", "secondary"),
    actionButton("Examine", function () { runEntityCommand("lc", item, "examine", { examination_date: today() }); }, item.state !== "docs_presented", "secondary"),
    actionButton("Request payment", function () { runEntityCommand("lc", item, "propose-payment"); }, item.state !== "examined_compliant"),
    actionButton("Reject", function () { runEntityCommand("lc", item, "reject"); }, item.state !== "examined_discrepant", "danger"),
    actionButton("Cancel", function () { openReasonCommand("lc", item, "cancel", "Cancel credit"); }, ["draft", "issued"].indexOf(item.state) === -1, "danger")
  );
  host.append(actions);
  host.append(actionButton("Open audit trail", function () { loadAudit("letters-of-credit", item.aggregateId); openView("audit"); }, false, "link-button"));
}

function renderInvoiceDetail(item) {
  var host = $("invoiceDetail"); host.replaceChildren();
  host.append(detailHeader("Receivable", item));
  host.append(facts([["Seller", item.seller], ["Debtor", item.debtor], ["Face amount", money(item.faceAmount)], ["Program", item.program], ["Issue date", item.issueDate], ["Due date", item.dueDate], ["Version", item.version]]));
  if (item.quote) host.append(facts([["Advance", money(item.quote.advance)], ["Discount", money(item.quote.discount)], ["Net proceeds", money(item.quote.netProceeds || item.quote.net_proceeds)]]));
  var actions = document.createElement("div"); actions.className = "command-grid";
  actions.append(
    actionButton("Verify", function () { runEntityCommand("invoice", item, "verify"); }, item.state !== "registered"),
    actionButton("Request finance", function () { openFinanceCommand(item); }, item.state !== "verified"),
    actionButton("Request settlement", function () { runEntityCommand("invoice", item, "propose-settlement"); }, item.state !== "finance_proposed"),
    actionButton("Dispute", function () { openReasonCommand("invoice", item, "dispute", "Dispute receivable"); }, ["settlement_proposed", "written_off", "disputed"].indexOf(item.state) !== -1, "danger"),
    actionButton("Write off", function () { openReasonCommand("invoice", item, "write-off", "Write off receivable"); }, ["settlement_proposed", "written_off"].indexOf(item.state) !== -1, "danger")
  );
  host.append(actions);
  host.append(actionButton("Open audit trail", function () { loadAudit("invoices", item.aggregateId); openView("audit"); }, false, "link-button"));
}

function renderCpDetail(item) {
  var host = $("cpDetail"); host.replaceChildren();
  host.append(detailHeader(item.name, item));
  host.append(facts([["Country", item.country], ["KoreID", item.koreId], ["Risk score", item.score], ["Risk band", item.band], ["Limit", money(item.limit)], ["Exposure", money(item.exposure)], ["Utilisation", item.limitUtilisation === null || item.limitUtilisation === undefined ? "-" : item.limitUtilisation + "%"], ["Version", item.version]]));
  var actions = document.createElement("div"); actions.className = "command-grid";
  actions.append(
    actionButton("Assess risk", function () { openRiskCommand(item); }, item.state !== "active"),
    actionButton("Set limit", function () { openMoneyCommand(item, "limit", "Set credit limit"); }, item.state !== "active", "secondary"),
    actionButton("Set exposure", function () { openMoneyCommand(item, "exposure", "Set exposure"); }, item.state !== "active", "secondary"),
    actionButton("Suspend", function () { openReasonCommand("cp", item, "suspend", "Suspend counterparty"); }, item.state !== "active", "danger"),
    actionButton("Reactivate", function () { runEntityCommand("cp", item, "reactivate"); }, item.state !== "suspended")
  );
  host.append(actions);
  host.append(actionButton("Open audit trail", function () { loadAudit("counterparties", item.aggregateId); openView("audit"); }, false, "link-button"));
}

function selectEntity(kind, item) {
  state.selected[kind] = item;
  if (kind === "lc") renderLcDetail(item);
  if (kind === "invoice") renderInvoiceDetail(item);
  if (kind === "cp") renderCpDetail(item);
  renderTables();
}

function renderTables() {
  renderRows("lcRows", state.lcs, [function (x) { return shortId(x.aggregateId); }, function (x) { return x.applicant; }, function (x) { return x.beneficiary; }, function (x) { return money(x.amount); }, "state"], "lc");
  renderRows("invoiceRows", state.invoices, [function (x) { return shortId(x.aggregateId); }, function (x) { return x.seller; }, function (x) { return x.debtor; }, function (x) { return money(x.faceAmount); }, "state"], "invoice");
  renderRows("cpRows", state.counterparties, [function (x) { return shortId(x.aggregateId); }, function (x) { return x.name; }, function (x) { return x.country; }, function (x) { return x.band || "Unassessed"; }, "state"], "cp");
  $("lcTableCount").textContent = state.lcs.length + " records";
  $("invoiceTableCount").textContent = state.invoices.length + " records";
  $("cpTableCount").textContent = state.counterparties.length + " records";
  $("lcCount").textContent = state.lcs.length;
  $("invoiceCount").textContent = state.invoices.length;
  $("cpCount").textContent = state.counterparties.length;
  $("lcOpen").textContent = state.lcs.filter(function (x) { return ["payment_proposed", "rejected", "cancelled"].indexOf(x.state) === -1; }).length + " active";
  $("invoiceOpen").textContent = state.invoices.filter(function (x) { return ["settlement_proposed", "disputed", "written_off"].indexOf(x.state) === -1; }).length + " active";
  $("cpRisk").textContent = state.counterparties.filter(function (x) { return x.overLimit; }).length + " over limit";
  renderCompact("recentCredits", state.lcs, "lc");
  renderCompact("recentInvoices", state.invoices, "invoice");
}

async function refreshAll() {
  if (!state.token) return;
  try {
    var results = await Promise.all([request(API + "/letters-of-credit"), request(API + "/invoices"), request(API + "/counterparties")]);
    state.lcs = results[0].body.items || [];
    state.invoices = results[1].body.items || [];
    state.counterparties = results[2].body.items || [];
    ["lc", "invoice", "cp"].forEach(function (kind) {
      var items = kind === "lc" ? state.lcs : kind === "invoice" ? state.invoices : state.counterparties;
      if (state.selected[kind]) {
        var current = items.find(function (item) { return item.aggregateId === state.selected[kind].aggregateId; });
        if (current) state.selected[kind] = current;
      }
    });
    renderTables();
    if (state.selected.lc) renderLcDetail(state.selected.lc);
    if (state.selected.invoice) renderInvoiceDetail(state.selected.invoice);
    if (state.selected.cp) renderCpDetail(state.selected.cp);
    showNotice("", "info");
  } catch (error) { showNotice(error.message + (error.correlationId ? " · " + error.correlationId : ""), "error"); }
}

async function refreshMode() {
  try {
    var result = await request("/readyz");
    $("mode").textContent = result.body.status === "ready" ? "Operational" : text(result.body.status);
    $("mode").classList.toggle("ok", result.body.status === "ready");
    $("backendState").textContent = result.body.status === "ready" ? "Ready" : text(result.body.status);
    $("backendVersion").textContent = "v" + text(result.body.version || "1.0.0");
  } catch (_) {
    $("mode").textContent = "Unavailable";
    $("mode").classList.remove("ok");
    $("backendState").textContent = "Offline";
  }
}

async function submitForm(form, path, payload, entityKey, kind) {
  var submit = form.querySelector("button[type=submit]"); setBusy(submit, true);
  try {
    var result = await request(path, { method: "POST", body: payload });
    showNotice("Command accepted · " + result.correlationId, "success");
    form.reset(); form.hidden = true;
    await refreshAll();
    if (result.body[entityKey]) selectEntity(kind, result.body[entityKey]);
  } catch (error) { showNotice(error.message + (error.correlationId ? " · " + error.correlationId : ""), "error"); }
  finally { setBusy(submit, false); }
}

async function runEntityCommand(kind, item, action, body) {
  var base = kind === "lc" ? "letters-of-credit" : kind === "invoice" ? "invoices" : "counterparties";
  try {
    var result = await request(API + "/" + base + "/" + encodeURIComponent(item.aggregateId) + "/" + action, { method: "POST", body: body });
    showNotice("Command accepted · " + result.correlationId, "success");
    await refreshAll();
    var entity = result.body.letterOfCredit || result.body.invoice || result.body.counterparty;
    if (entity) selectEntity(kind, entity);
  } catch (error) { showNotice(error.message + (error.correlationId ? " · " + error.correlationId : ""), "error"); }
}

function commandDialog(title, fields, onConfirm) {
  $("dialogTitle").textContent = title;
  var body = $("dialogBody"); body.replaceChildren();
  fields.forEach(function (field) {
    var label = document.createElement("label"); label.textContent = field.label;
    var input = field.type === "select" ? document.createElement("select") : field.type === "textarea" ? document.createElement("textarea") : document.createElement("input");
    input.name = field.name; input.required = field.required !== false;
    if (field.type && field.type !== "select" && field.type !== "textarea") input.type = field.type;
    if (field.value !== undefined) input.value = field.value;
    if (field.min !== undefined) input.min = field.min;
    if (field.max !== undefined) input.max = field.max;
    if (field.step !== undefined) input.step = field.step;
    (field.options || []).forEach(function (option) { var node = document.createElement("option"); node.value = option.value; node.textContent = option.label; input.appendChild(node); });
    label.appendChild(input); body.appendChild(label);
  });
  var node = $("commandDialog");
  var form = node.querySelector("form");
  node.returnValue = "";
  form.addEventListener("submit", async function submitHandler(event) {
    event.preventDefault();
    form.removeEventListener("submit", submitHandler);
    var action = event.submitter ? event.submitter.value : "cancel";
    node.close(action);
    if (action !== "default") return;
    var values = {}; body.querySelectorAll("input,select,textarea").forEach(function (input) { values[input.name] = input.value; });
    await onConfirm(values);
  });
  node.showModal();
}

function openLcPresentation(item) {
  commandDialog("Present documents", [
    { name: "presentation_date", label: "Presentation date", type: "date", value: today() },
    { name: "shipment_date", label: "Shipment date", type: "date", value: today() },
    { name: "amount", label: "Drawn amount", type: "number", value: item.amount.amount, min: "0.01", step: "0.01" },
    { name: "currency", label: "Currency", value: item.amount.currency },
    { name: "documents", label: "Presented documents", value: (item.requiredDocuments || []).join(", ") }
  ], function (values) {
    return runEntityCommand("lc", item, "present", { presentation_date: values.presentation_date, shipment_date: values.shipment_date, drawn_amount: { amount: values.amount, currency: values.currency }, documents: values.documents.split(",").map(function (name) { return { doc_type: name.trim(), issued: true }; }).filter(function (doc) { return doc.doc_type; }), partial_shipment: false });
  });
}

function openFinanceCommand(item) {
  commandDialog("Request receivables finance", [
    { name: "as_of", label: "As of", type: "date", value: today() },
    { name: "advance_rate_bps", label: "Advance rate (bps)", type: "number", value: "8000", min: "1", max: "10000" },
    { name: "discount_rate_bps", label: "Discount rate (bps)", type: "number", value: "1000", min: "0", max: "10000" },
    { name: "day_count", label: "Day-count basis", type: "select", options: [{ value: "360", label: "360" }, { value: "365", label: "365" }] }
  ], function (values) { return runEntityCommand("invoice", item, "propose-finance", { as_of: values.as_of, advance_rate_bps: Number(values.advance_rate_bps), discount_rate_bps: Number(values.discount_rate_bps), day_count: Number(values.day_count) }); });
}

function openReasonCommand(kind, item, action, title) {
  commandDialog(title, [{ name: "reason", label: "Reason", type: "textarea" }], function (values) { return runEntityCommand(kind, item, action, { reason: values.reason }); });
}

function openMoneyCommand(item, action, title) {
  commandDialog(title, [{ name: "amount", label: "Amount", type: "number", min: "0", step: "0.01" }, { name: "currency", label: "Currency", value: (item.limit || item.exposure || {}).currency || "USD" }], function (values) { return runEntityCommand("cp", item, action, { amount: values.amount, currency: values.currency }); });
}

function openRiskCommand(item) {
  commandDialog("Assess counterparty risk", [
    { name: "country_risk", label: "Country risk (0-100)", type: "number", value: "20", min: "0", max: "100" },
    { name: "years_trading", label: "Years trading", type: "number", value: "5", min: "0" },
    { name: "on_time_payment_rate", label: "On-time payment rate", type: "number", value: "0.95", min: "0", max: "1", step: "0.01" },
    { name: "leverage_ratio", label: "Leverage ratio", type: "number", value: "1.5", min: "0", step: "0.01" },
    { name: "current_ratio", label: "Current ratio", type: "number", value: "1.5", min: "0", step: "0.01" },
    { name: "disputes_last_12m", label: "Disputes (12 months)", type: "number", value: "0", min: "0" }
  ], function (values) {
    var features = {}; Object.keys(values).forEach(function (key) { features[key] = Number(values[key]); });
    return runEntityCommand("cp", item, "assess", { features: features });
  });
}

async function loadAudit(kind, id) {
  var form = $("auditForm"); form.elements.kind.value = kind; form.elements.id.value = id;
  var target = $("auditTimeline"); target.replaceChildren();
  try {
    var result = await request(API + "/" + kind + "/" + encodeURIComponent(id) + "/audit");
    (result.body.events || []).forEach(function (event) {
      var row = document.createElement("article"); row.className = "timeline-row";
      var dot = document.createElement("span"); dot.className = "timeline-dot";
      var copy = document.createElement("div");
      var title = document.createElement("strong"); title.textContent = text(event.eventType).replace("korenet.trade.", "").replace(".v1", "").replaceAll("_", " ");
      var meta = document.createElement("small"); meta.textContent = text(event.occurredAt) + " · " + text(event.correlationId);
      copy.append(title, meta); row.append(dot, copy); target.appendChild(row);
    });
    if (!target.children.length) target.textContent = "No audit events";
  } catch (error) { target.textContent = error.message; }
}

function bindForms() {
  $("lcCreateForm").addEventListener("submit", function (event) {
    event.preventDefault(); var form = event.currentTarget; var data = new FormData(form);
    submitForm(form, API + "/letters-of-credit", { applicant: data.get("applicant"), beneficiary: data.get("beneficiary"), issuing_bank: data.get("issuing_bank"), amount: { amount: data.get("amount"), currency: String(data.get("currency")).toUpperCase() }, expiry_date: data.get("expiry_date"), latest_shipment_date: data.get("latest_shipment_date"), required_documents: String(data.get("required_documents")).split(",").map(function (x) { return x.trim(); }).filter(Boolean), tolerance_pct: Number(data.get("tolerance_pct")), incoterm: data.get("incoterm"), description: data.get("description") }, "letterOfCredit", "lc");
  });
  $("invoiceCreateForm").addEventListener("submit", function (event) {
    event.preventDefault(); var form = event.currentTarget; var data = new FormData(form);
    submitForm(form, API + "/invoices", { seller: data.get("seller"), debtor: data.get("debtor"), face_amount: { amount: data.get("amount"), currency: String(data.get("currency")).toUpperCase() }, issue_date: data.get("issue_date"), due_date: data.get("due_date"), program: data.get("program") }, "invoice", "invoice");
  });
  $("cpCreateForm").addEventListener("submit", function (event) {
    event.preventDefault(); var form = event.currentTarget; var data = new FormData(form);
    submitForm(form, API + "/counterparties", { name: data.get("name"), country: String(data.get("country")).toUpperCase(), kore_id: data.get("kore_id") }, "counterparty", "cp");
  });
  $("auditForm").addEventListener("submit", function (event) { event.preventDefault(); var data = new FormData(event.currentTarget); loadAudit(data.get("kind"), data.get("id")); });
}

document.addEventListener("DOMContentLoaded", async function () {
  document.querySelectorAll(".tab").forEach(function (tab) { tab.addEventListener("click", function () { openView(tab.dataset.view); }); });
  document.querySelectorAll("[data-open-view]").forEach(function (button) { button.addEventListener("click", function () { openView(button.dataset.openView); }); });
  $("newLcToggle").addEventListener("click", function () { $("lcCreateForm").hidden = false; });
  $("newInvoiceToggle").addEventListener("click", function () { $("invoiceCreateForm").hidden = false; });
  $("newCpToggle").addEventListener("click", function () { $("cpCreateForm").hidden = false; });
  document.querySelectorAll(".cancel-form").forEach(function (button) { button.addEventListener("click", function () { button.closest("form").hidden = true; }); });
  $("refreshAll").addEventListener("click", refreshAll);
  bindForms();
  await refreshMode();
  if (await loadSession()) await refreshAll();
});