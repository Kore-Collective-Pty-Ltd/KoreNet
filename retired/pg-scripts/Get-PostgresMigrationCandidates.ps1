[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$rules = [ordered]@{
    DirectConnection = 'UseNpgsql\s*\(|new\s+(Npgsql\.)?NpgsqlConnection\s*\(|NpgsqlDataSource\.Create\s*\(|psycopg(2)?\.connect\s*\(|asyncpg\.(connect|create_pool)\s*\('
    DriverDependency = 'PackageReference\s+Include="(Npgsql|Npgsql.EntityFrameworkCore.PostgreSQL|AspNetCore.HealthChecks.Npgsql)"|^\s*(psycopg(2(-binary)?|\[binary\])?|asyncpg)([<>=!~]|\s*$)'
}
$candidates = [System.Collections.Generic.List[object]]::new()
foreach ($rule in $rules.GetEnumerator()) {
    $matches = & rg --json --glob '*.cs' --glob '*.py' --glob '*.csproj' --glob '*requirements*.txt' `
        --glob '!**/obj/**' --glob '!**/bin/**' --glob '!**/node_modules/**' `
        --glob '!_publish/**' --glob '!archive/**' --glob '!build-stage*/**' --glob '!.buildctx*/**' `
        --glob '!KoreEcoSystem/**' --glob '!**/Migrations/**' $rule.Value $root
    if ($LASTEXITCODE -notin @(0, 1)) { throw "Candidate scan failed: $($rule.Key)." }
    foreach ($message in $matches) {
        $record = $message | ConvertFrom-Json
        if ($record.type -ne 'match') { continue }
        $path = [IO.Path]::GetRelativePath($root, $record.data.path.text).Replace('\', '/')
        $candidates.Add([ordered]@{
            path = $path
            line = $record.data.line_number
            classification = $rule.Key
            status = 'REVIEW_REQUIRED'
        })
    }
}
[ordered]@{
    eventType = 'persistence.migration.candidates'
    source = 'Scripts/Get-PostgresMigrationCandidates.ps1'
    correlationId = [guid]::NewGuid().ToString()
    timestampUtc = [DateTime]::UtcNow.ToString('o')
    scope = 'Workspace C#/Python/project/requirements files; generated outputs, archives and migration histories excluded'
    limitation = 'Lexical candidates only; comments, tests, inactive modules and read-only migration sources require owner review. No deployment or data migration is inferred.'
    candidateRecords = $candidates.Count
    candidates = @($candidates | Sort-Object path, line, classification)
} | ConvertTo-Json -Depth 5
