# ==========================================
# Enhanced Full All-in-One Migration Runner for Windows
# ==========================================

# ----------------------------
# CONFIGURATION
# ----------------------------
$ExtractDir = "C:\path\to\extracted\files"

# SQL Test Database connection (adjust as needed)
$SqlServer = "localhost"
$SqlDatabase = "TestMigrationDB"
$SqlUsername = "sa"
$SqlPassword = "YourStrongPassword"

# Output JSON log
$LogFile = Join-Path $ExtractDir ("migration_log_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".json")

# Initialize log object
$MigrationLog = @{
    StartTime = (Get-Date).ToString("s")
    Scripts = @()
}

# ----------------------------
# FUNCTION: Execute SQL script
# ----------------------------
function Execute-SqlScript {
    param($SqlFile)

    $query = Get-Content $SqlFile -Raw
    try {
        $connectionString = "Server=$SqlServer;Database=$SqlDatabase;User Id=$SqlUsername;Password=$SqlPassword;"
        $connection = New-Object System.Data.SqlClient.SqlConnection
        $connection.ConnectionString = $connectionString
        $connection.Open()

        $command = $connection.CreateCommand()
        $command.CommandText = $query
        $command.CommandTimeout = 600

        $command.ExecuteNonQuery() | Out-Null
        $connection.Close()

        return "SQL executed successfully"
    } catch {
        return "SQL ERROR: " + $_.Exception.Message
    }
}

# ----------------------------
# STEP 1: Detect migration scripts
# ----------------------------
$ScriptExtensions = @(".bat",".ps1",".py",".sql")
$Scripts = Get-ChildItem -Path $ExtractDir -Recurse -Include $ScriptExtensions

if ($Scripts.Count -eq 0) {
    Write-Host "No migration scripts found in $ExtractDir!"
    exit 1
}

# ----------------------------
# STEP 2: Process each script
# ----------------------------
foreach ($Script in $Scripts) {
    $ScriptLog = @{
        ScriptName = $Script.FullName
        Type = $Script.Extension
        DryRun = $null
        Execution = $null
        Errors = $null
        Success = $false
        Timestamp = (Get-Date).ToString("s")
    }

    try {
        # ----------------------------
        # DRY-RUN (if supported)
        # ----------------------------
        $SupportsDryRun = Select-String -Path $Script.FullName -Pattern "dry-run" -Quiet

        if ($SupportsDryRun) {
            $ScriptLog.DryRun = "Attempting dry-run"
            if ($Script.Extension -eq ".ps1") {
                $ScriptLog.DryRunOutput = & $Script.FullName -DryRun 2>&1
            } elseif ($Script.Extension -eq ".py") {
                $ScriptLog.DryRunOutput = python $Script.FullName --dry-run 2>&1
            } elseif ($Script.Extension -eq ".bat") {
                $ScriptLog.DryRunOutput = "Dry-run not supported for .bat scripts"
            }
        }

        # ----------------------------
        # EXECUTION
        # ----------------------------
        switch ($Script.Extension) {
            ".ps1" { 
                $output = & $Script.FullName 2>&1
                $ScriptLog.Execution = $output
                $ScriptLog.Success = $LASTEXITCODE -eq 0
            }
            ".py" {
                $output = python $Script.FullName 2>&1
                $ScriptLog.Execution = $output
                $ScriptLog.Success = $LASTEXITCODE -eq 0
            }
            ".bat" {
                $output = & cmd /c $Script.FullName 2>&1
                $ScriptLog.Execution = $output
                $ScriptLog.Success = $LASTEXITCODE -eq 0
            }
            ".sql" {
                $output = Execute-SqlScript $Script.FullName
                $ScriptLog.Execution = $output
                $ScriptLog.Success = -not ($output -like "SQL ERROR*")
            }
            default {
                $ScriptLog.Execution = "Unknown script type. Skipped."
            }
        }

    } catch {
        $ScriptLog.Errors = $_.Exception.Message
        $ScriptLog.Success = $false
    }

    $MigrationLog.Scripts += $ScriptLog
}

# ----------------------------
# STEP 3: Export full JSON log
# ----------------------------
$MigrationLog.EndTime = (Get-Date).ToString("s")
$MigrationLog | ConvertTo-Json -Depth 5 | Out-File -FilePath $LogFile -Encoding UTF8

Write-Host "Migration complete. Full JSON log saved at: $LogFile"
