$ErrorActionPreference = 'Stop'
Set-Location 'C:\Code\korenetnew'

$branch = 'fix/krpt-trigger-vocabulary-separation'
$files = @(
    'config/banks/_schema.yaml',
    'KoreNet.Config/Services/BankProfileLoader.cs',
    'src/KoreNet.Shared.Contracts/Models/BankProfile.cs',
    'Scripts/check_krpt_trigger_vocabularies.py'
)

$msg = @'
docs(krpt): separate two unrelated things that share the name krptTriggers

G-P0-020's third validation criterion asks that per-bank krptTriggers be wired to a
consumer or explicitly marked declarative. Reading them, the first option is not
available: they are not the same kind of object as the triggers KRPT runs on.

  config/krpt/triggers.yaml   LEDGER.POSTED, ACK.RECEIVED, TIMER.NO_RESPONSE
                              event/action/tier objects driving escalation state

  per-bank krptTriggers       PEP_TRANSACTION, SANCTIONS_NEAR_MATCH, CTR_THRESHOLD
                              bare strings naming AML risk conditions

39 bank profiles declare 13 distinct values between them, and not one appears in
the registry the Sentinel KRPT service loads. One set describes transitions of a
settlement escalation state machine; the other records compliance conditions
against a counterparty. They share a name and nothing else.

The schema described them as "KRPT trigger conditions specific to this bank",
which reads as though the escalation engine consults them per bank. It does not.
BankProfileLoader and BankProfile deserialise the list and no code anywhere
references it - verified by search, not assumed.

That wording is the actual risk here. Acting on it would mean feeding compliance
strings into an escalation state machine that expects event/action/tier objects,
which either fails loudly or, worse, silently registers triggers that never fire
while appearing configured. The schema now says declarative only, says what the
values are, says where the real registry lives, and says not to wire them together
on the strength of the name.

Scripts/check_krpt_trigger_vocabularies.py holds the separation. It fails if a
bank profile starts declaring a value the KRPT registry also uses, and fails if
either side stops having the shape that makes them distinguishable - so the
distinction cannot quietly erode into the confusion it documents. Mutation-checked
both ways: injecting an overlapping value trips it, and flattening a registry
entry to a bare string trips it.

No behaviour changes. The C# edits are comments; the schema edit is a description.

Criterion 3 of G-P0-020 is satisfied by this. Criterion 1 is already met in
production - the live status endpoint reports triggersConfigured 8 and
tiersConfigured 6, against the 0 and 0 recorded when the gap was written.
Criterion 2 is not met and is not addressed here: recent is empty, cases is empty
and the cockpit reports totalCount 0, so nothing has ever traversed the registry.
'@

$idx = Join-Path $env:TEMP ("idx-" + [guid]::NewGuid().ToString('N'))
$env:GIT_INDEX_FILE = $idx
try {
    git read-tree origin/main
    if ($LASTEXITCODE -ne 0) { throw 'read-tree failed' }
    git add -- $files
    if ($LASTEXITCODE -ne 0) { throw 'add failed' }
    $tree = (git write-tree).Trim()
    $msgFile = Join-Path $env:TEMP 'krpt-msg.txt'
    Set-Content -Path $msgFile -Value $msg -Encoding utf8
    $commit = (git commit-tree $tree -p (git rev-parse origin/main) -F $msgFile).Trim()
    Remove-Item $msgFile -Force -ErrorAction SilentlyContinue
    git update-ref "refs/heads/$branch" $commit
    Write-Output "branch = $branch"
    git diff-tree --no-commit-id --name-status -r origin/main $commit | ForEach-Object { "   $_" }
    git --no-pager diff --shortstat origin/main $commit | ForEach-Object { "   $_" }
}
finally {
    Remove-Item Env:GIT_INDEX_FILE -ErrorAction SilentlyContinue
    Remove-Item $idx -Force -ErrorAction SilentlyContinue
}
