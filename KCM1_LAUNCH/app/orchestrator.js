const runbooks = require("./runbooks");

module.exports = async function startSystem() {

  try {

    for (let key of Object.keys(runbooks)) {
      await runbooks[key]();
    }

    console.log("\n🚀 KCM1 FULLY LIVE ✅");

  } catch (err) {

    await sendToEventBus("korenet-infrastructure-errors", {
      error: err.message
    });

    console.error("❌ FAILURE:", err.message);
  }
};
