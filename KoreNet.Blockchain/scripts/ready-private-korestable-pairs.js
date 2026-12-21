#!/usr/bin/env node

const { spawnSync } = require("child_process");
const path = require("path");

function runStep(scriptName, extraArgs) {
  const npmCommand = process.platform === "win32" ? "npm.cmd" : "npm";
  const result = spawnSync(
    npmCommand,
    ["run", scriptName, "--", ...extraArgs],
    {
      cwd: path.resolve(__dirname, ".."),
      stdio: "inherit",
      env: process.env,
      shell: false,
    }
  );

  if (typeof result.status === "number") {
    return result.status;
  }

  return 1;
}

function main() {
  const forwardedArgs = process.argv.slice(2);

  const statusExit = runStep("status:private-pairs", [
    ...forwardedArgs,
    "--summary",
    "--fail-on-missing",
  ]);
  if (statusExit !== 0) {
    process.exit(statusExit);
  }

  const hasMode = forwardedArgs.some(
    (arg) => arg === "--mode" || arg.startsWith("--mode=")
  );
  const preflightArgs = hasMode
    ? forwardedArgs
    : [...forwardedArgs, "--mode", "both"];

  const preflightExit = runStep("preflight:private-pairs", preflightArgs);
  process.exit(preflightExit);
}

main();