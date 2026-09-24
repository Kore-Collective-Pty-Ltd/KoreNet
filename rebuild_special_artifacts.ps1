<#
.SYNOPSIS
  Post-regeneration restore chain for sovereign delivery packs.

.DESCRIPTION
  A full `assemble_delivery_packs.py --regenerate` rebuilds every pack's PDFs
  and (via combine_from_zip) WIPES all *.pdf in each Delivery_Pack before
  re-merging. That destroys the bespoke artifacts that are produced by
  standalone generators rather than the binder:

    * the four special infographic letters (Postbank SA 07, SARB SA 08,
      ANC/Luthuli House SA 09, Uganda founding 07), and
    * the per-country Sovereign Topology Atlas (10_Sovereign_Topology_Atlas.pdf).

  Run this script AFTER any full regen + collect to restore all of them in one
  shot. It is idempotent: each generator rewrites its own output.

  The topology atlas reads each pack's Credentials_Pack/credentials.json and
  uses only _seal_hash (sha256) -- it does NOT need KORE_LICK_HMAC_KEY.
  The special-letter generators likewise self-contain their content.

.EXAMPLE
  pwsh -File rebuild_special_artifacts.ps1
#>

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$py = 'C:/Python313/python.exe'

Write-Host '=== [1/5] Postbank SA 07 (R260bn capital-flow infographic) ===' -ForegroundColor Cyan
& $py generate_postbank_sa_letter_infographic.py

Write-Host '=== [2/5] SARB SA 08 (genesis-proposal infographic) ===' -ForegroundColor Cyan
& $py generate_sarb_sa_genesis_proposal_infographic.py

Write-Host '=== [3/5] ANC / Luthuli House SA 09 (settlement-flow infographic) ===' -ForegroundColor Cyan
& $py generate_anc_luthuli_house_letter_infographic.py

Write-Host '=== [4/5] Uganda founding 07 (build-phases + floor-plan infographic) ===' -ForegroundColor Cyan
& $py generate_uganda_founding_proposal_infographic.py

Write-Host '=== [5/5] Per-country Sovereign Topology Atlas (all countries) ===' -ForegroundColor Cyan
& $py generate_country_topology_atlas.py

Write-Host 'ALL_SPECIAL_ARTIFACTS_RESTORED' -ForegroundColor Green
