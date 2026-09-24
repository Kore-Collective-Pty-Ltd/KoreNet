/*
 * Manual Payments Hold Card — inert renderer.
 *
 * This script ONLY reads runbook.json and renders it into the page.
 * It performs NO payment, hold, release, submit, network, or authorization action.
 * There are deliberately no fetch()-to-payment-API, no form submission, and no
 * money-movement code paths. It is display-only.
 *
 * Non-fabrication: values that still read "SOURCE REQUIRED" are shown verbatim as
 * missing. This renderer will NEVER invent, estimate, or autocomplete a value.
 */
(function () {
  "use strict";

  var FIELD_LABELS = {
    recordReference: "Record reference",
    approvedWorkflowId: "Approved workflow ID",
    amount: "Amount",
    currency: "Currency",
    sourceAccountReference: "Source account (masked)",
    beneficiaryReference: "Beneficiary (masked)",
    holdReason: "Hold reason",
    accountableHuman: "Accountable human",
    receiptId: "Receipt ID",
    auditId: "Audit ID",
    correlationId: "Correlation ID",
    lickLoggingReference: "LICK logging reference",
    recordCapturedUtc: "Record captured (UTC)",
    reviewOutcome: "Review outcome"
  };

  function isMissing(value) {
    return typeof value !== "string" || value.indexOf("SOURCE REQUIRED") === 0;
  }

  function renderRecord(record) {
    var grid = document.getElementById("recordGrid");
    if (!grid || !record) return;
    Object.keys(FIELD_LABELS).forEach(function (key) {
      var dt = document.createElement("dt");
      dt.textContent = FIELD_LABELS[key];
      var dd = document.createElement("dd");
      var val = record[key];
      if (isMissing(val)) {
        dd.className = "value--missing";
        dd.textContent = "SOURCE REQUIRED — do not fabricate";
      } else {
        dd.textContent = val; // rendered as text only; never interpreted
      }
      grid.appendChild(dt);
      grid.appendChild(dd);
    });
  }

  function renderList(id, items) {
    var el = document.getElementById(id);
    if (!el || !Array.isArray(items)) return;
    items.forEach(function (item) {
      var li = document.createElement("li");
      li.textContent = item;
      el.appendChild(li);
    });
  }

  function load() {
    // Static, same-origin read of the bundled record only. No external endpoints.
    fetch("runbook.json", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (pkg) {
        renderRecord(pkg.record);
        renderList("flowSteps", pkg.approvedFlow);
        renderList("boundaryList", pkg.boundaries);
      })
      .catch(function () {
        var grid = document.getElementById("recordGrid");
        if (grid) {
          grid.innerHTML =
            '<dt>Record</dt><dd class="value--missing">runbook.json not loaded — open via a static server</dd>';
        }
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", load);
  } else {
    load();
  }
})();
