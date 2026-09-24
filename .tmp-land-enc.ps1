$ErrorActionPreference = 'Stop'
Set-Location 'C:\Code\korenetnew'

$branch = 'fix/migration-cp1252-em-dash'
$files = @('Fabric.Data/Migrations/EF/20260525173000_Link4one7VirtualCardToBryanMaiden.cs')

$msg = @'
fix(migrations): re-encode a cp1252 em-dash so the file is valid UTF-8

One tracked C# source did not decode as UTF-8. Byte 924 of the
Link4one7VirtualCardToBryanMaiden migration is a bare 0x97 - the cp1252 em-dash -
inside a SQL string literal:

  'The 4one7 Movement NPO <0x97> FNB Virtual Treasury Card'

It is now U+2014 encoded properly as e2 80 94.

This is the last one. Across 7,235 tracked .cs files the count of sources that fail
a UTF-8 decode goes from 1 to 0, which is the first validation criterion of
G-P2-005. The second criterion, line endings, is untouched: 285 files still carry
\r\r\n, and normalising those repo-wide is held under an existing decision not to
attempt it without owner sign-off, because a 285-file rewrite would conflict with
most in-flight branches touching any controller.

The migration has not been applied - no row for it in __EFMigrationsHistory - so
the corrected character is what will be written when it runs, rather than a byte
the compiler had to guess at.

The replacement was done at byte level rather than by reading and rewriting the
file as text. A naive UTF-8 round-trip rewrites an undecodable byte as U+FFFD and
persists the loss, which is how seven files were corrupted on an earlier attempt at
this class of defect. The script asserted exactly one 0x97 before touching
anything, and asserted afterwards that the result decodes as UTF-8, that the CRLF
count was unchanged at 206, and that the file grew by exactly the two bytes the
wider encoding costs.

No guard is added here. Scripts/detect_source_encoding_defects.py is in flight
locally and already covers this defect class properly - ratcheted against a
baseline, read-only, three classes including crcrlf. A second detector would
collide with it. This change removes one entry from the baseline it will land with.

Verified: Fabric.Data builds clean; the file decodes as UTF-8; diff is one line.
'@

$idx = Join-Path $env:TEMP ("idx-" + [guid]::NewGuid().ToString('N'))
$env:GIT_INDEX_FILE = $idx
try {
    git read-tree origin/main
    if ($LASTEXITCODE -ne 0) { throw 'read-tree failed' }
    git add -- $files
    if ($LASTEXITCODE -ne 0) { throw 'add failed' }
    $tree = (git write-tree).Trim()
    $msgFile = Join-Path $env:TEMP 'enc-msg.txt'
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
