require("./eventbus");
const express = require("express");
const startSystem = require("./orchestrator");

const app = express();

app.get("/go-live", async (req, res) => {
  await startSystem();
  res.send("\u2705 KCM1 LIVE");
});

app.listen(3000, () => {
  console.log("KCM1 running on http://localhost:3000");
});
