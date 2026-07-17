require("./eventbus");
const startSystem = require("./orchestrator");

(async () => {

  console.log("Starting KCM1...");

  await startSystem();

})();
