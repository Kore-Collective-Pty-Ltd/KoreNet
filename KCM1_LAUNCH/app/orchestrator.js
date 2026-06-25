const runbooks = require("./runbooks");

module.exports = async function startSystem() {

  try {

    for (let key of Object.keys(runbooks)) {
      await runbooks[key]();
    }

    console.log("\n\uD83D\uDE80 KCM1 IS NOW LIVE \u2705");

  } catch (err) {

    await sendToEventBus("korenet-infrastructure-errors", {
      error: err.message
    });

    console.error("\u274C FAILED:", err.message);
  }
};
