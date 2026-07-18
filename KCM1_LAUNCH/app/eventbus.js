// KCM1 QFCE — EventBus enforcement (SHADOW MODE).
//
// Console-based EventBus stand-in for the local launch orchestrator. Registers
// the five mandatory KoreNet topics (incl. the new korenet-vault-errors),
// captures every event to an in-memory ledger for verification, and provides
// the universal fail-closed error handler + Teams notifier. NO silent failures:
// every caught error is published to its mapped topic AND surfaced to Teams.

const TOPICS = [
  "korenet-infrastructure-events",
  "korenet-payment-errors",
  "korenet-settlement-errors",
  "korenet-compliance-errors",
  "korenet-infrastructure-errors",
  "korenet-vault-errors", // NEW — vault-segregation / imbalance faults
];

// In-memory audit ledger so a smoke/test can assert what was emitted.
const ledger = [];
global.__KCM1_EVENTS = ledger;
global.__KCM1_TOPICS = TOPICS;

async function sendToEventBus(topic, data) {
  if (!TOPICS.includes(topic)) {
    // Fail-closed: publishing to an unregistered topic is a governance fault.
    throw new Error(`refusing to publish to unregistered EventBus topic: ${topic}`);
  }
  const entry = { topic, data, at: new Date().toISOString() };
  ledger.push(entry);
  console.log("📡 EventBus:", topic, JSON.stringify(data));
  return entry;
}

function notifyTeams(title, message) {
  console.log(`💬 Teams: ${title} — ${message}`);
  return { title, message, at: new Date().toISOString() };
}

// Universal error handler (NO_SILENT_FAILURES): route to the mapped topic and
// always raise a Teams alert. Never swallows.
async function handleError(err, topic) {
  const t = topic && TOPICS.includes(topic) ? topic : "korenet-infrastructure-errors";
  const message = (err && err.message) || String(err);
  await sendToEventBus(t, {
    type: "error",
    message,
    context: (err && err.context) || {},
    timestamp: new Date().toISOString(),
  });
  notifyTeams("🚨 ERROR", message);
}

global.sendToEventBus = sendToEventBus;
global.notifyTeams = notifyTeams;
global.handleError = handleError;

module.exports = { TOPICS, sendToEventBus, notifyTeams, handleError, ledger };
