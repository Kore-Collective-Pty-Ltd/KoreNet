Run the smoke test for the interactive runner:

pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\test_store_runner_dryrun.ps1

This runs the runner in DryRun against the template and expects dry-run messages. It does NOT call the Azure CLI.
