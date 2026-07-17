# KoreNet SQL Migration Runner
# Version: 7.7.7
# Purpose: Execute SQL migrations in order against Azure SQL database

param(
    [Parameter(Mandatory=$true)]
    [string]$ConnectionString,
    
    [Parameter(Mandatory=$false)]
    [string]$MigrationPath = $PSScriptRoot,
    
    [Parameter(Mandatory=$false)]
    [switch]$DryRun,
    
    [Parameter(Mandatory=$false)]
    [switch]$Verbose
)

$ErrorActionPreference = "Stop"

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "KoreNet SQL Migration Runner v7.7.7" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# Get all SQL files in order
$sqlFiles = Get-ChildItem -Path $MigrationPath -Filter "*.sql" | Sort-Object Name

if ($sqlFiles.Count -eq 0) {
    Write-Host "No SQL files found in $MigrationPath" -ForegroundColor Yellow
    exit 0
}

Write-Host "Found $($sqlFiles.Count) migration file(s):" -ForegroundColor Green
foreach ($file in $sqlFiles) {
    Write-Host "  - $($file.Name)" -ForegroundColor White
}
Write-Host ""

if ($DryRun) {
    Write-Host "[DRY RUN] No changes will be made to the database." -ForegroundColor Yellow
    Write-Host ""
}

# Create migration tracking table if it doesn't exist
$createTrackingTable = @"
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'migrations')
BEGIN
    EXEC('CREATE SCHEMA migrations');
END

IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'migration_history' AND schema_id = SCHEMA_ID('migrations'))
BEGIN
    CREATE TABLE migrations.migration_history (
        Id INT IDENTITY(1,1) PRIMARY KEY,
        MigrationName NVARCHAR(255) NOT NULL,
        AppliedAt DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
        Checksum NVARCHAR(64) NOT NULL,
        ExecutionTimeMs INT NOT NULL,
        AppliedBy NVARCHAR(100) NOT NULL DEFAULT SYSTEM_USER,
        CONSTRAINT UQ_MigrationHistory_Name UNIQUE (MigrationName)
    );
END
"@

function Get-FileChecksum {
    param([string]$FilePath)
    $hash = Get-FileHash -Path $FilePath -Algorithm SHA256
    return $hash.Hash.Substring(0, 64)
}

function Execute-SqlScript {
    param(
        [string]$ConnectionString,
        [string]$Script,
        [string]$Description
    )
    
    try {
        $connection = New-Object System.Data.SqlClient.SqlConnection($ConnectionString)
        $connection.Open()
        
        # Split script by GO statements
        $batches = $Script -split '\r?\nGO\r?\n|\r?\nGO$|^GO\r?\n'
        
        $stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
        
        foreach ($batch in $batches) {
            $batch = $batch.Trim()
            if ($batch -ne "") {
                $command = New-Object System.Data.SqlClient.SqlCommand($batch, $connection)
                $command.CommandTimeout = 300 # 5 minutes
                $command.ExecuteNonQuery() | Out-Null
            }
        }
        
        $stopwatch.Stop()
        $connection.Close()
        
        return @{
            Success = $true
            ExecutionTimeMs = $stopwatch.ElapsedMilliseconds
        }
    }
    catch {
        if ($connection -and $connection.State -eq 'Open') {
            $connection.Close()
        }
        return @{
            Success = $false
            Error = $_.Exception.Message
        }
    }
}

function Get-AppliedMigrations {
    param([string]$ConnectionString)
    
    try {
        $connection = New-Object System.Data.SqlClient.SqlConnection($ConnectionString)
        $connection.Open()
        
        $query = "SELECT MigrationName, Checksum FROM migrations.migration_history"
        $command = New-Object System.Data.SqlClient.SqlCommand($query, $connection)
        $reader = $command.ExecuteReader()
        
        $migrations = @{}
        while ($reader.Read()) {
            $migrations[$reader["MigrationName"]] = $reader["Checksum"]
        }
        
        $reader.Close()
        $connection.Close()
        
        return $migrations
    }
    catch {
        # Table might not exist yet
        return @{}
    }
}

function Record-Migration {
    param(
        [string]$ConnectionString,
        [string]$MigrationName,
        [string]$Checksum,
        [int]$ExecutionTimeMs
    )
    
    $query = @"
INSERT INTO migrations.migration_history (MigrationName, Checksum, ExecutionTimeMs)
VALUES (@MigrationName, @Checksum, @ExecutionTimeMs)
"@
    
    $connection = New-Object System.Data.SqlClient.SqlConnection($ConnectionString)
    $connection.Open()
    
    $command = New-Object System.Data.SqlClient.SqlCommand($query, $connection)
    $command.Parameters.AddWithValue("@MigrationName", $MigrationName) | Out-Null
    $command.Parameters.AddWithValue("@Checksum", $Checksum) | Out-Null
    $command.Parameters.AddWithValue("@ExecutionTimeMs", $ExecutionTimeMs) | Out-Null
    $command.ExecuteNonQuery() | Out-Null
    
    $connection.Close()
}

# Main execution
Write-Host "Creating migration tracking table..." -ForegroundColor Cyan
if (-not $DryRun) {
    $result = Execute-SqlScript -ConnectionString $ConnectionString -Script $createTrackingTable -Description "Migration tracking table"
    if (-not $result.Success) {
        Write-Host "ERROR: Failed to create migration tracking table: $($result.Error)" -ForegroundColor Red
        exit 1
    }
}
Write-Host "Migration tracking table ready." -ForegroundColor Green
Write-Host ""

# Get already applied migrations
$appliedMigrations = @{}
if (-not $DryRun) {
    $appliedMigrations = Get-AppliedMigrations -ConnectionString $ConnectionString
}

$migrationsApplied = 0
$migrationsSkipped = 0

foreach ($file in $sqlFiles) {
    $migrationName = $file.Name
    $checksum = Get-FileChecksum -FilePath $file.FullName
    
    Write-Host "Processing: $migrationName" -ForegroundColor White
    
    # Check if already applied
    if ($appliedMigrations.ContainsKey($migrationName)) {
        $existingChecksum = $appliedMigrations[$migrationName]
        if ($existingChecksum -eq $checksum) {
            Write-Host "  SKIPPED: Already applied" -ForegroundColor Yellow
            $migrationsSkipped++
            continue
        }
        else {
            Write-Host "  ERROR: Checksum mismatch! Migration file has been modified after application." -ForegroundColor Red
            Write-Host "    Expected: $existingChecksum" -ForegroundColor Red
            Write-Host "    Actual:   $checksum" -ForegroundColor Red
            exit 1
        }
    }
    
    # Read and execute the script
    $script = Get-Content -Path $file.FullName -Raw
    
    if ($DryRun) {
        Write-Host "  [DRY RUN] Would execute migration" -ForegroundColor Yellow
        if ($Verbose) {
            Write-Host "  Checksum: $checksum" -ForegroundColor Gray
        }
        $migrationsApplied++
        continue
    }
    
    Write-Host "  Executing..." -ForegroundColor Cyan
    $result = Execute-SqlScript -ConnectionString $ConnectionString -Script $script -Description $migrationName
    
    if ($result.Success) {
        # Record the migration
        Record-Migration -ConnectionString $ConnectionString -MigrationName $migrationName -Checksum $checksum -ExecutionTimeMs $result.ExecutionTimeMs
        Write-Host "  SUCCESS: Applied in $($result.ExecutionTimeMs)ms" -ForegroundColor Green
        $migrationsApplied++
    }
    else {
        Write-Host "  ERROR: $($result.Error)" -ForegroundColor Red
        exit 1
    }
}

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "Migration Summary" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Applied: $migrationsApplied" -ForegroundColor Green
Write-Host "  Skipped: $migrationsSkipped" -ForegroundColor Yellow
Write-Host ""

if ($DryRun) {
    Write-Host "[DRY RUN] No changes were made to the database." -ForegroundColor Yellow
}
else {
    Write-Host "All migrations completed successfully!" -ForegroundColor Green
}
