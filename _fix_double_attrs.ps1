
# Fix two specific bugs in all controllers:
# 1) Double [HttpPost(...)] attributes
# 2) Missing ); after return Ok(new { ... } (closing paren+semicolon)
$ctrlDir = "C:\Code\KoreNet\KoreNet\KoreNet.API\Controllers"

$files = Get-ChildItem "$ctrlDir\*.cs"
$fixed = 0

foreach ($file in $files) {
    $raw = [System.IO.File]::ReadAllText($file.FullName)
    $orig = $raw
    $crlf = $raw.Contains("`r`n")
    $nl = if ($crlf) { "`r`n" } else { "`n" }

    # ── Fix 1: Remove duplicate [HttpPost(...)] attributes ────────────────────
    # Pattern: [HttpPost("X")]<nl>        [HttpPost("X")]  →  [HttpPost("X")]
    $raw = [System.Text.RegularExpressions.Regex]::Replace(
        $raw,
        '(\[HttpPost\("([^"]+)"\)\])\s*\r?\n\s*(\[HttpPost\("\2"\)\])',
        '$1',
        [System.Text.RegularExpressions.RegexOptions]::Singleline
    )

    # ── Fix 2: Add missing ); after return Ok(new { ... } (no ); closing) ─────
    # The LickAuthenticate and UvVisibility bodies end with:
    #   ...
    #   }
    #       }   ← method close
    # but should end with:
    #   ...
    #   });
    #       }
    # Pattern: timestamp = DateTime.UtcNow<nl>            }<nl>        }
    # We need to add ); after the inner }
    
    # Match the specific return Ok(new { ... } pattern missing the );
    # Find: "            }\r?\n        }" where there's no ")" before the newline
    # Look for the exact pattern in LickAuthenticate (ends with keyRotated, algorithm etc)
    $raw = [System.Text.RegularExpressions.Regex]::Replace(
        $raw,
        '(timestamp = DateTime\.UtcNow\s*\r?\n\s*\})\s*\r?\n(\s*\})',
        {
            param($m)
            # Check if the first } already has ); 
            $inner = $m.Groups[1].Value
            $outer = $m.Groups[2].Value
            if ($inner -match '\};') {
                return $m.Value  # already correct
            }
            # Add ); after the inner }
            "$inner);$nl$outer"
        },
        [System.Text.RegularExpressions.RegexOptions]::Singleline
    )

    if ($raw -ne $orig) {
        [System.IO.File]::WriteAllText($file.FullName, $raw, [System.Text.Encoding]::UTF8)
        $fixed++
        Write-Host "FIXED: $($file.Name)"
    }
}

Write-Host "`nTotal files fixed: $fixed"

# Verify
$doubleAttr = (Get-ChildItem "$ctrlDir\*.cs" | Where-Object {
    $c = Get-Content $_.FullName -Raw
    [System.Text.RegularExpressions.Regex]::IsMatch($c, '\[HttpPost\("([^"]+)"\)\]\s*\r?\n\s*\[HttpPost\("\1"\)\]')
}).Count
Write-Host "Files with duplicate HttpPost attribute: $doubleAttr"
