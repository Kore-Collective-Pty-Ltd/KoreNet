# Parallel fleet / FCMO / godmode / hydration / go-live orchestration launcher
param(
    [string]$CorrelationId = "FLEET-ORCH-20260619",
    [string]$LogDir = "artifacts/unified_ecosystem_master/parallel-fleet-20260619"
)

$ErrorActionPreference = "Continue"
$Repo = Split-Path -Parent $PSScriptRoot
Set-Location $Repo
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

function Bootstrap-FleetEnv {
    $env:PYTHONIOENCODING = "utf-8"
    $env:PYTHONUTF8 = "1"
    $env:NO_STUBS = "1"
    $env:PRODUCTION_MODE = "1"
    $env:KORENET_API_BASE = "https://api.korenet.cloud"
    $env:GLOBAL_ACTIVATION_PARALLEL = "50"
    $env:CORRELATION_ID = $CorrelationId
    $token = kubectl -n korenet get secret pnr-ops-auth -o jsonpath='{.data.SENTINEL_BEARER}' 2>$null
    if ($token) {
        $env:SENTINEL_BEARER = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($token))
        $env:PNR_BEARER_TOKEN = $env:SENTINEL_BEARER
    }
    python Scripts/load_pnr_env_from_koreconfigsa.py 2>$null | Out-Null
    python Scripts/load_fcmo_env.py --load-env 2>$null | Out-Null
}

Bootstrap-FleetEnv

$ConfirmCustomerVisible = 'CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1'

$tasks = @(
    @{
        Name = "01-unified-ecosystem-master"
        Args = @(
            "Scripts/execute_unified_ecosystem_master_orchestrator_v1.py",
            "--execute",
            "--correlation-id", "$CorrelationId-MASTER"
        )
    },
    @{
        Name = "02-godmode-autonomous"
        Args = @("Scripts/execute_godmode_autonomous_orchestrator.py")
    },
    @{
        Name = "03-global-activations"
        Args = @(
            "Scripts/run_sovereign_stack_global_activations.py",
            "--correlation-id", "$CorrelationId-GLOBAL",
            "--mode", "all",
            "--parallel-workers", "50"
        )
    },
    @{
        Name = "04-remaining-production-runbooks"
        Args = @(
            "Scripts/execute_remaining_production_runbooks_v1.py",
            "--execute",
            "--apex-sovereign-profile",
            "--correlation-id", "$CorrelationId-REMAINING",
            "--refresh-portal-configmap",
            "--include-fleet-manifest-sync",
            "--include-master-vault-sync",
            "--include-godmode-autonomous",
            "--include-uetr-uv-unification"
        )
    },
    @{
        Name = "05-e2e-production"
        Args = @(
            "Scripts/execute_e2e_production_orchestrator_v1.py",
            "--execute",
            "--include-payroll-live",
            "--correlation-id", "$CorrelationId-E2E"
        )
    },
    @{
        Name = "06-omega-ultra-ecosystem"
        Args = @(
            "Scripts/omega_ultra_sovereign_ecosystem_orchestrator.py",
            "--parallel", "50",
            "--repeat", "3",
            "--live-health"
        )
    },
    @{
        Name = "07-unify-topology"
        Args = @(
            "Scripts/run_unify_topology_orchestration.py",
            "--correlation-id", "$CorrelationId-TOPOLOGY"
        )
    },
    @{
        Name = "08-sync-rails-uetr-uv"
        Args = @(
            "Scripts/run_sync_rails_uetr_uv_orchestrator.py",
            "--correlation-id", "$CorrelationId-RAILS"
        )
    },
    @{
        Name = "09-uetr-uv-koreid-unification"
        Args = @(
            "Scripts/execute_uetr_uv_koreid_unification_v1.py",
            "--execute",
            "--correlation-id", "$CorrelationId-UETR"
        )
    },
    @{
        Name = "10-full-sovereign-enforcement-hydration"
        Args = @("Scripts/execute_full_sovereign_enforcement_v777.py")
    },
    @{
        Name = "11-customer-visible-fcmo"
        Args = @(
            "Scripts/execute_customer_visible_full_stack_go_live_v1.py",
            "--correlation-id", "$CorrelationId-CUSTVIS",
            "--execute",
            "--confirmation-phrase", $ConfirmCustomerVisible,
            "--load-fcmo-env",
            "--run-fcmo",
            "--refresh-portal-configmap",
            "--post-client-apps"
        )
    },
    @{
        Name = "12-portal-ecosystem-max"
        Args = @(
            "Scripts/orchestrate_portal_ecosystem_maximum_evolution.py",
            "--full-orchestrate",
            "--repeat", "3",
            "--correlation-id", "$CorrelationId-PORTAL"
        )
    },
    @{
        Name = "13-crypto-blockchain-omniversal"
        Args = @("Scripts/crypto_blockchain_omniversal_orchestrator.py")
    },
    @{
        Name = "14-global-forced-orchestration"
        Args = @("Scripts/global_forced_orchestration.py")
    },
    @{
        Name = "15-omniversal-parallel"
        Args = @("Scripts/omniversal-parallel-orchestrator.py")
    },
    @{
        Name = "16-mass-extended-godmode"
        Args = @("Scripts/execute_mass_extended_godmode_orchestrator.py")
    },
    @{
        Name = "17-migration-orchestration"
        Args = @(
            "Scripts/run_migration_orchestration.py",
            "--probe-orchestrate"
        )
    },
    @{
        Name = "18-sovereign-full-stack-golive"
        Args = @(
            "Scripts/orchestrate_sovereign_full_stack_v1.py",
            "--full-golive",
            "--include-godmode",
            "--correlation-id", "$CorrelationId-FULLSTACK"
        )
    },
    @{
        Name = "19-payroll-pending-resubmit"
        Args = @(
            "Scripts/execute_payroll_quorum_live_disbursement_v1.py",
            "--correlation-id", "$CorrelationId-PAYROLL",
            "--prior-runbook", "EPR-RB-20260607211128-BCB3D24B",
            "--rerun-all-pending"
        )
    }
)

$env:PAYROLL_RERUN_PENDING_ONLY = "1"
$env:PAYROLL_CORRIDOR_BANK_ACK = "MT199-ACK-A2825A685F71"
$env:PAYROLL_VAULT_PAIRINGS_RESOLVED = "1"

$started = @()
foreach ($task in $tasks) {
    $logFile = Join-Path $LogDir "$($task.Name).log"
    $argList = @("-NoProfile", "-Command", "& { Set-Location '$Repo'; `$env:PYTHONIOENCODING='utf-8'; python $($task.Args -join ' ') *>&1 | Tee-Object -FilePath '$logFile' }")
    $proc = Start-Process -FilePath "powershell.exe" -ArgumentList $argList -PassThru -WindowStyle Hidden
    $started += [PSCustomObject]@{
        name = $task.Name
        pid = $proc.Id
        log = $logFile
    }
    Start-Sleep -Milliseconds 200
}

$manifest = @{
    correlationId = $CorrelationId
    launchedAtUtc = (Get-Date).ToUniversalTime().ToString("o")
    logDir = $LogDir
    tasks = $started
}
$manifestPath = Join-Path $LogDir "launch-manifest.json"
$manifest | ConvertTo-Json -Depth 6 | Set-Content -Path $manifestPath -Encoding UTF8
Write-Output "Launched $($started.Count) parallel orchestrators. Manifest: $manifestPath"
$started | Format-Table -AutoSize
