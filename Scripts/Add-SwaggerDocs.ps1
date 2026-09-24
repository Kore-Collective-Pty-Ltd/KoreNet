#Requires -Version 5.1
<# 
  Add-SwaggerDocs.ps1
  Adds XML documentation comments to KoreNet.API controllers that are missing them.
  Adds class-level summaries and method-level summaries with param/returns docs.
#>

param(
    [string]$ControllersPath = "$PSScriptRoot\..\KoreNet.API\Controllers",
    [switch]$WhatIf
)

function ConvertPascalToWords([string]$name) {
    # Split PascalCase into space-separated words, lowercasing all but first
    $words = [System.Text.RegularExpressions.Regex]::Replace($name, '(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', ' ')
    return $words
}

function GetControllerDescription([string]$controllerName) {
    # Remove "Controller" suffix
    $baseName = $controllerName -replace 'Controller$', ''
    $words = ConvertPascalToWords $baseName
    return "Provides REST API endpoints for $words operations."
}

function GetMethodDescription([string]$methodName, [string]$httpVerb, [string]$route) {
    $words = ConvertPascalToWords $methodName
    $action = switch ($httpVerb.ToUpper()) {
        'HTTPGET'    { "Retrieves" }
        'HTTPPOST'   { "Creates or submits" }
        'HTTPPUT'    { "Updates" }
        'HTTPDELETE' { "Deletes" }
        'HTTPPATCH'  { "Partially updates" }
        'HTTPHEAD'   { "Checks existence of" }
        default      { "Processes" }
    }
    # If method name starts with Get/Create/Update/Delete/Post/Submit/Execute/etc. use that verb
    if ($methodName -cmatch '^(Get|Retrieve|Fetch|List|Search|Find)') { $action = "Retrieves" }
    elseif ($methodName -cmatch '^(Create|Add|Register|Submit|Post|Issue|Generate|Initiate|Start|Begin|Trigger|Execute|Process|Dispatch|Send)') { $action = "Submits or creates" }
    elseif ($methodName -cmatch '^(Update|Modify|Edit|Set|Change|Patch)') { $action = "Updates" }
    elseif ($methodName -cmatch '^(Delete|Remove|Revoke|Cancel|Reject|Terminate|Disable|Deactivate)') { $action = "Removes or revokes" }
    elseif ($methodName -cmatch '^(Validate|Verify|Check|Confirm)') { $action = "Validates" }
    elseif ($methodName -cmatch '^(Approve|Authorize)') { $action = "Approves or authorizes" }
    elseif ($methodName -cmatch '^(Orchestrate|Sync|Settle|Release|Finalize|Close|Complete)') { $action = "Orchestrates" }

    return "$action $words."
}

function ExtractParameters([string]$signature) {
    # Extract parameter names from a method signature string
    # e.g. "string vaultId, [FromBody] PaymentRequest request, int limit = 50"
    $params = [System.Collections.Generic.List[hashtable]]::new()
    # Remove defaults
    $sig = $signature -replace '\s*=\s*[^,)]+', ''
    # Remove attributes like [FromBody], [FromQuery], [FromRoute]
    $sig = $sig -replace '\[.*?\]', ''
    # Remove generic qualifiers and type names, keep only last token (param name)
    $tokens = $sig -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ -ne '' }
    foreach ($token in $tokens) {
        $parts = $token.Trim() -split '\s+' | Where-Object { $_ -ne '' }
        if ($parts.Count -ge 2) {
            $pname = ($parts[-1] -replace '[?]$', '').Trim()
            if ($pname -match '^[a-zA-Z_][a-zA-Z0-9_]*$' -and $pname -notin @('cancellationToken', 'ct')) {
                $params.Add(@{ Name = $pname; Description = "The $(ConvertPascalToWords $pname).".ToLower() })
            }
        }
    }
    return $params
}

function ProcessControllerFile([string]$filePath) {
    $lines = [System.IO.File]::ReadAllLines($filePath)
    $modified = $false
    $result = [System.Collections.Generic.List[string]]::new($lines)

    # Work backwards so insertions don't shift earlier line indices
    $insertions = [System.Collections.Generic.SortedDictionary[int, string[]]]::new(
        [System.Collections.Generic.Comparer[int]]::Create({ param($a, $b) $b.CompareTo($a) })
    )

    $i = 0
    while ($i -lt $result.Count) {
        $line = $result[$i]
        $trimmed = $line.TrimStart()
        $indent = $line.Substring(0, $line.Length - $trimmed.Length)

        # ---- CLASS DECLARATION ----
        if ($trimmed -match '^public\s+(partial\s+)?class\s+(\w+Controller)\s*:') {
            $className = $Matches[2]
            # Walk up to find the insertion point (before first [ApiController] or [Route] above)
            $insertAt = $i
            $j = $i - 1
            while ($j -ge 0) {
                $above = $result[$j].TrimStart()
                if ($above -match '^\[Api|^\[Route|^\[Authorize|^\[Allow') {
                    $insertAt = $j
                    $j--
                } elseif ($above -match '^//') {
                    # Already has doc — abort
                    $insertAt = -1
                    break
                } elseif ($above -eq '') {
                    $j--
                } else {
                    break
                }
            }
            if ($insertAt -ge 0) {
                $desc = GetControllerDescription $className
                $doc = @(
                    "$indent/// <summary>",
                    "$indent/// $desc",
                    "$indent/// </summary>"
                )
                $insertions[$insertAt] = $doc
                $modified = $true
            }
        }

        # ---- HTTP ACTION METHODS ----
        if ($trimmed -match '^\[Http(Get|Post|Put|Delete|Patch|Head|Options)') {
            $httpVerb = "Http$($Matches[1])"
            # Look ahead to find the public method signature
            $methodLine = -1
            $k = $i + 1
            while ($k -lt $result.Count -and $k -le $i + 5) {
                $ahead = $result[$k].TrimStart()
                if ($ahead -match '^public\s+.*\s+(\w+)\s*\(([^)]*)\)') {
                    $methodLine = $k
                    $methodName = $Matches[1]
                    $paramList = $Matches[2]
                    break
                }
                $k++
            }
            if ($methodLine -eq -1) { $i++; continue }

            # Find the insertion point — walk up from current [Http...] to find block start
            $insertAt = $i
            $j = $i - 1
            $hasDoc = $false
            while ($j -ge 0) {
                $above = $result[$j].TrimStart()
                if ($above -match '^///') {
                    $hasDoc = $true
                    break
                } elseif ($above -match '^\[') {
                    $insertAt = $j
                    $j--
                } elseif ($above -eq '') {
                    break
                } else {
                    break
                }
            }

            if (-not $hasDoc -and -not $insertions.ContainsKey($insertAt)) {
                $desc = GetMethodDescription $methodName $httpVerb ''
                $params = ExtractParameters $paramList

                $doc = [System.Collections.Generic.List[string]]::new()
                $doc.Add("$indent/// <summary>")
                $doc.Add("$indent/// $desc")
                $doc.Add("$indent/// </summary>")
                foreach ($p in $params) {
                    $doc.Add("$indent/// <param name=""$($p.Name)"">$($p.Description)</param>")
                }
                $doc.Add("$indent/// <returns>An <see cref=""IActionResult""/> containing the operation result.</returns>")

                $insertions[$insertAt] = $doc.ToArray()
                $modified = $true
            }
        }

        $i++
    }

    if ($modified) {
        # Apply insertions in reverse order (highest line number first, since dict is reverse-sorted)
        foreach ($kvp in $insertions.GetEnumerator()) {
            $idx = $kvp.Key
            $docLines = $kvp.Value
            $pos = $idx
            foreach ($docLine in $docLines) {
                $result.Insert($pos, $docLine)
                $pos++
            }
        }
        return $result.ToArray()
    }
    return $null
}

# ---- MAIN ----
$files = Get-ChildItem $ControllersPath -Filter "*.cs" | Where-Object {
    (Get-Content $_.FullName -Raw) -notmatch "/// <summary>"
}

Write-Host "Processing $($files.Count) undocumented controllers..."
$count = 0

foreach ($file in $files) {
    $newContent = ProcessControllerFile $file.FullName
    if ($newContent) {
        if (-not $WhatIf) {
            [System.IO.File]::WriteAllLines($file.FullName, $newContent, [System.Text.Encoding]::UTF8)
        }
        $count++
        if ($count % 20 -eq 0) { Write-Host "  Processed $count files..." }
    }
}

Write-Host "Done. Modified $count controller files."
