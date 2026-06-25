async function sendToEventBus(topic, data) {
  console.log("\uD83D\uDCE1 EventBus:", topic, data);
}
global.sendToEventBus = sendToEventBus;
