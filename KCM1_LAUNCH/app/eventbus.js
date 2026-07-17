async function sendToEventBus(topic, data) {
  console.log("📡 EventBus:", topic, data);
}
global.sendToEventBus = sendToEventBus;
