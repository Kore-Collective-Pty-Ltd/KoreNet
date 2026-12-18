// Completes DLQ originals of the repaired broadcast set on
// korenet-bond-servicebus/ledger-events/*-ledger-sync.
// Runs inside mcp-eventbus pod (SERVICEBUS_CONNECTION_STRING = BOND ns).
// Only completes messages whose messageId is in the known repaired set.
const { ServiceBusClient } = require("@azure/service-bus");
const fs = require("fs");
const KNOWN = new Set(JSON.parse(fs.readFileSync(process.argv[2], "utf8")));
const SUBS = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const cs = process.env.SERVICEBUS_CONNECTION_STRING;
(async () => {
  const client = new ServiceBusClient(cs);
  let done = 0, skipped = 0;
  for (const sub of SUBS) {
    const rx = client.createReceiver("ledger-events", sub,
      { subQueueType: "deadLetter", receiveMode: "peekLock" });
    const seen = new Set();
    let rounds = 0;
    while (rounds++ < 40) {
      const msgs = await rx.receiveMessages(20, { maxWaitTimeInMs: 5000 });
      if (!msgs.length) break;
      let progress = false;
      for (const m of msgs) {
        const key = m.messageId + "@" + m.sequenceNumber;
        if (KNOWN.has(m.messageId)) { await rx.completeMessage(m); done++; progress = true; }
        else if (!seen.has(key)) { seen.add(key); await rx.abandonMessage(m); skipped++; }
        else { await rx.abandonMessage(m); } // already seen unknown — park it
      }
      if (!progress && seen.size >= msgs.length && msgs.every(m => seen.has(m.messageId + "@" + m.sequenceNumber))) break;
    }
    await rx.close();
    console.log(sub, "done");
  }
  await client.close();
  console.log("COMPLETED", done, "SKIPPED(unknown)", skipped);
})().catch(e => { console.error("ERR", e.message); process.exit(1); });
