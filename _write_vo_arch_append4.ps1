# Final micro-pass: 02 (+6), 05 (+7)
$append02d = @'

The credential renewal review requires the credential holder to demonstrate ongoing familiarity
with: any changes to the regulatory anchors since the previous review; any updates to the sovereign
production policy or sovereign doctrine; and any changes to the KoreChain.Validators, KoreMesh, or
KoreChain modules that affect the design obligations in §11 of this handbook. Renewal is unconditional
upon completion of this review; there is no examination at renewal.
'@
Add-Content -Path "docs\whitepapers\courses\korechain-dlt\validator-operations\architect\02-handbook.md" -Value $append02d -Encoding UTF8
Write-Host "02-handbook.md final: $((Get-Content 'docs\whitepapers\courses\korechain-dlt\validator-operations\architect\02-handbook.md').Count) lines"

$append05d = @'

These six principles are reviewed annually as part of the programme review described in the
Instructor Guide (§11). Scenario authors must obtain Lead Faculty approval before adding new
active cases to the rotation. Self-study cases may be added by any credential holder subject
to peer review by one other credential holder, with the result anchored to KoreChain.
'@
Add-Content -Path "docs\whitepapers\courses\korechain-dlt\validator-operations\architect\05-case-scenarios.md" -Value $append05d -Encoding UTF8
Write-Host "05-case-scenarios.md final: $((Get-Content 'docs\whitepapers\courses\korechain-dlt\validator-operations\architect\05-case-scenarios.md').Count) lines"
