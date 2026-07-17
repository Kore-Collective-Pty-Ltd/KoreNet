/* KCM1 Trading — KoreTradeX shadow-mode console.
 *
 * READ-ONLY by construction: this SPA only issues GET requests to the backend
 * (entity state + audit + readyz). It never calls a propose-* or execution
 * endpoint. Any runbook the backend references is displayed as a proposal with
 * its confirmation phrase — execution happens elsewhere, through the gated
 * runbook executor. No value is computed or fabricated client-side.
 */
"use strict";

var API = "/api/v1";

function $(id) {
  return document.getElementById(id);
}

function setError(msg) {
  var el = $("err");
  if (!msg) {
    el.hidden = true;
    el.textContent = "";
    return;
  }
  el.hidden = false;
  el.textContent = msg;
}

async function getJson(path) {
  var res = await fetch(path, {
    method: "GET",
    headers: { Accept: "application/json" },
    credentials: "omit",
  });
  var corr = res.headers.get("X-Correlation-Id") || "";
  var body;
  try {
    body = await res.json();
  } catch (e) {
    body = { error: "non-JSON response" };
  }
  if (!res.ok) {
    throw new Error(
      (body && body.detail) || (body && body.error) || "HTTP " + res.status
    );
  }
  return { body: body, corr: corr };
}

/* Walk the returned entity for any propose-only runbook references so we can
 * surface them as read-only gate cards. The backend attaches gate objects of
 * shape { runbookId, confirmationPhrase, note } to propose-* transitions. */
function collectGates(obj, acc, seen) {
  acc = acc || [];
  seen = seen || [];
  if (!obj || typeof obj !== "object") return acc;
  if (seen.indexOf(obj) !== -1) return acc;
  seen.push(obj);
  if (
    typeof obj.runbookId === "string" &&
    typeof obj.confirmationPhrase === "string"
  ) {
    acc.push({
      runbookId: obj.runbookId,
      confirmationPhrase: obj.confirmationPhrase,
      note: obj.note || "",
    });
  }
  for (var k in obj) {
    if (Object.prototype.hasOwnProperty.call(obj, k)) {
      collectGates(obj[k], acc, seen);
    }
  }
  return acc;
}

function renderGates(gates) {
  var host = $("gates");
  host.innerHTML = "";
  if (!gates.length) {
    host.innerHTML =
      '<p class="muted">No propose-only runbooks referenced by this entity\'s current state.</p>';
    return;
  }
  gates.forEach(function (g) {
    var card = document.createElement("div");
    card.className = "gate";
    var rb = document.createElement("div");
    rb.className = "gate-rb";
    rb.textContent = g.runbookId;
    var phrase = document.createElement("code");
    phrase.className = "gate-phrase";
    phrase.textContent = g.confirmationPhrase;
    var note = document.createElement("div");
    note.className = "gate-note";
    note.textContent =
      g.note ||
      "Execution requires a human operator via the gated runbook executor (confirmation phrase + PNR preflight).";
    card.appendChild(rb);
    card.appendChild(phrase);
    card.appendChild(note);
    host.appendChild(card);
  });
}

async function loadEntity(withAudit) {
  setError("");
  var kind = $("kind").value;
  var id = $("entityId").value.trim();
  if (!id) {
    setError("Enter an entity ID.");
    return;
  }
  var path =
    API + "/" + kind + "/" + encodeURIComponent(id) + (withAudit ? "/audit" : "");
  try {
    var r = await getJson(path);
    $("state").textContent = JSON.stringify(r.body, null, 2);
    $("corr").textContent = r.corr ? "corr: " + r.corr : "";
    renderGates(collectGates(r.body));
  } catch (e) {
    $("state").textContent = "—";
    $("corr").textContent = "";
    renderGates([]);
    setError(e.message || "request failed");
  }
}

async function refreshMode() {
  try {
    var r = await getJson("/readyz");
    var m = (r.body && r.body.executionMode) || "unknown";
    $("mode").textContent = "mode: " + m;
    $("mode").classList.toggle("ok", m === "propose-only");
  } catch (e) {
    $("mode").textContent = "mode: unreachable";
    $("mode").classList.remove("ok");
  }
}

/* Wire the console. Every control issues a GET only — there is deliberately no
 * button, path, or handler in this file that performs a mutating request. */
document.addEventListener("DOMContentLoaded", function () {
  $("loadBtn").addEventListener("click", function () {
    loadEntity(false);
  });
  $("auditBtn").addEventListener("click", function () {
    loadEntity(true);
  });
  $("entityId").addEventListener("keydown", function (e) {
    if (e.key === "Enter") loadEntity(false);
  });
  refreshMode();
  setInterval(refreshMode, 30000);
});
