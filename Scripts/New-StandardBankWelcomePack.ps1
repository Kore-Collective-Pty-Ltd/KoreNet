<#
.SYNOPSIS
    Build a Standard Bank welcome-pack ZIP per user (endpoints, first-login steps,
    and the temporary initial password for out-of-band delivery).

.DESCRIPTION
    Produces one ZIP per user under -OutputDir. The ZIPs contain the initial
    must-change password and are intended for secure out-of-band hand-off; they are
    written to a local output folder and MUST NOT be committed to the repository.

.PARAMETER OutputDir
    Directory to write the ZIP(s) into. Created if missing.

.PARAMETER InitialPassword
    Temporary initial M365 password (forced change on first sign-in).

.PARAMETER Users
    Array of hashtables: @{ name=..; upn=..; role=.. }.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $OutputDir,
    [Parameter(Mandatory)] [string] $InitialPassword,
    [Parameter(Mandatory)] [object[]] $Users
)

$ErrorActionPreference = 'Stop'
$prodHost = 'standardbank.bank.korenet.cloud'
$sandboxHost = 'sandbox.standardbank.bank.korenet.cloud'
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

foreach ($u in $Users) {
    $slug = ($u.upn.Split('@')[0]) -replace '[^a-zA-Z0-9._-]', '_'
    $staging = Join-Path ([System.IO.Path]::GetTempPath()) ("sbwelcome-" + [Guid]::NewGuid().ToString('N').Substring(0, 8))
    New-Item -ItemType Directory -Force -Path $staging | Out-Null

    $welcome = @"
Standard Bank x KoreNet - Welcome Pack
======================================

Name    : $($u.name)
Login   : $($u.upn)
Role    : $($u.role)

FIRST SIGN-IN
-------------
1. Go to https://portal.office.com and sign in with the login above.
2. Initial password: $InitialPassword
   You WILL be required to change it on first sign-in.
3. Complete MFA registration when prompted.
4. KoreNet portal: https://$prodHost  (sign in with the same identity).

THE THREE RAILS
---------------
  Sandbox     https://$sandboxHost                         (armed - safe integration testing)
  Production  https://$prodHost                            (ready; money movement armed via governed runbook only)
  H2H         https://$prodHost/api/v1/standardbank/h2h    (ISO 20022 / SWIFT; armed via governed runbook only)

CREDENTIAL CAPTURE (per rail)
-----------------------------
  Status : GET  https://$prodHost/api/v1/standardbank/h2h/credentials/status
  Store  : POST https://$prodHost/api/v1/standardbank/h2h/credentials
           body includes: rail (sandbox|production|h2h), clientId, clientSecret, apiKey
           confirmationPhrase: CONFIRM STANDARD BANK PORTAL CREDENTIALS

SUPPORT
-------
  KoreNet Docs team (Teams) - for onboarding questions and runbooks.

SECURITY
--------
  * Change your password immediately on first sign-in.
  * Never share credentials or this pack.
  * Production and H2H money rails do not transmit until armed under sovereign authority.
"@
    Set-Content -Path (Join-Path $staging 'WELCOME.txt') -Value $welcome -Encoding utf8

    $checklist = @"
Onboarding checklist - $($u.name)
---------------------------------
[ ] First sign-in + password change
[ ] MFA registered
[ ] KoreNet portal access confirmed (https://$prodHost)
[ ] Sandbox rail reachable and credentials captured
[ ] Production rail credentials captured (transmit stays OFF until armed)
[ ] H2H rail credentials captured (transmit stays OFF until armed)
[ ] Copilot available (if licensed)
[ ] Added to KoreNet Docs team
"@
    Set-Content -Path (Join-Path $staging 'ONBOARDING-CHECKLIST.txt') -Value $checklist -Encoding utf8

    $zip = Join-Path $OutputDir ("welcome-$slug.zip")
    if (Test-Path $zip) { Remove-Item $zip -Force }
    Compress-Archive -Path (Join-Path $staging '*') -DestinationPath $zip -Force
    Remove-Item $staging -Recurse -Force -EA SilentlyContinue
    Write-Host "  welcome pack -> $zip"
}
