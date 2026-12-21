$ErrorActionPreference = 'Continue'
Set-Location 'C:\Code\korenetnew'
$l = @()

$l += '=== is Escrow.Module deployed anywhere in the cluster? ==='
$w = kubectl --context akskoreneet get deploy,statefulset,svc -A --no-headers 2>$null |
    Where-Object { $_ -match 'escrow' }
if ($w) { $w | ForEach-Object { $l += '  ' + ($_ -replace '\s+', ' ') } } else { $l += '  NOTHING NAMED ESCROW IN THE CLUSTER' }

$l += ''
$l += '=== EscrowService.cs: real or stubbed? ==='
$f = 'Escrow.Module/Services/EscrowService.cs'
if (Test-Path $f) {
    $t = Get-Content $f -Raw
    $pairs = [ordered]@{
        'lines'                    = ($t -split "`n").Count
        'NotImplementedException'  = [regex]::Matches($t, 'NotImplementedException').Count
        'TODO/FIXME'               = [regex]::Matches($t, 'TODO|FIXME').Count
        'DB persistence'           = [regex]::Matches($t, 'DbContext|SaveChangesAsync').Count
        'outbound HTTP'            = [regex]::Matches($t, 'PostAsJsonAsync|PostAsync|GetAsync').Count
        'on-chain / web3'          = [regex]::Matches($t, 'Nethereum|Web3|SmartContract').Count
        'Guid.NewGuid minted ids'  = [regex]::Matches($t, 'Guid\.NewGuid').Count
        'random-hex fabrication'   = [regex]::Matches($t, 'GenerateSecureHex|RandomNumberGenerator|new Random').Count
        'in-memory dictionary'     = [regex]::Matches($t, 'ConcurrentDictionary|Dictionary<').Count
    }
    foreach ($k in $pairs.Keys) { $l += ('  {0,-26}: {1}' -f $k, $pairs[$k]) }
} else { $l += "  $f NOT FOUND" }

$l += ''
$l += '=== does Common.Fabric reference Escrow.Module? ==='
$proj = Select-String -Path 'Common.Fabric/Common.Fabric.csproj' -Pattern 'Escrow' 2>$null
if ($proj) { $l += '  YES' } else { $l += '  NO - Common.Fabric has no project reference to Escrow.Module' }

$l += ''
$l += '=== routes Escrow.Module actually exposes ==='
Get-ChildItem 'Escrow.Module' -Recurse -Filter '*Controller*.cs' -ErrorAction SilentlyContinue |
    ForEach-Object {
        $l += "  --- $($_.Name) ---"
        Select-String -Path $_.FullName -Pattern '\[Route|\[HttpGet|\[HttpPost|\[HttpPut|\[HttpDelete' 2>$null |
            Select-Object -First 22 | ForEach-Object { $l += '      ' + $_.Line.Trim() }
    }

$l | Set-Content 'C:\Code\korenetnew\_esc.txt' -Encoding utf8
Get-Content 'C:\Code\korenetnew\_esc.txt'
