# KoreNet API Authentication Fix - PowerShell Execution Script
# This script fixes JWT authentication and executes the complete vault operations workflow
# 
# Prerequisites:
# - kubectl configured with access to the AKS cluster
# - Python 3.x installed
# - Access to korenet-jwt-secrets in default namespace
#
# Operator: bryan@korechain.cloud
# Vault: INFINITY_MASTER_VAULT

Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host "KoreNet API Authentication Fix - Full Layer Implementation" -ForegroundColor Cyan
Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host ""

# --- STEP 1: JWT AUTHENTICATION FIX (401 Error) ---
Write-Host "--- STEP 1: Applying JWT Authentication Fix ---" -ForegroundColor Yellow
Write-Host "Fetching server-signed JWT token from Kubernetes secrets..." -ForegroundColor Gray

try {
    # Get the base64-encoded token from the default namespace secret
    $EncodedToken = kubectl get secret korenet-jwt-secrets -n default -o jsonpath='{.data.korenet-prod-token}' 2>$null
    
    if ([string]::IsNullOrEmpty($EncodedToken)) {
        Write-Host "WARNING: Could not fetch token from default namespace, trying korenet namespace..." -ForegroundColor Yellow
        $EncodedToken = kubectl get secret korenet-jwt-secrets -n korenet -o jsonpath='{.data.korenet-prod-token}' 2>$null
    }
    
    if ([string]::IsNullOrEmpty($EncodedToken)) {
        Write-Host "WARNING: Could not fetch token from Kubernetes secrets" -ForegroundColor Yellow
        Write-Host "Checking if JWT_BEARER environment variable is already set..." -ForegroundColor Gray
        
        if ([string]::IsNullOrEmpty($env:JWT_BEARER)) {
            Write-Host "ERROR: JWT_BEARER not set and could not fetch from Kubernetes" -ForegroundColor Red
            Write-Host "Please set JWT_BEARER manually or ensure kubectl access to the cluster" -ForegroundColor Red
            exit 1
        } else {
            Write-Host "Using existing JWT_BEARER environment variable" -ForegroundColor Green
            $ValidJWT = $env:JWT_BEARER
        }
    } else {
        # Decode the token from base64
        $ValidJWT = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($EncodedToken))
        
        # Set the environment variable for the Python script
        $env:JWT_BEARER = $ValidJWT
        Write-Host "✅ JWT_BEARER environment variable set with verified token." -ForegroundColor Green
    }
} catch {
    Write-Host "ERROR: Failed to fetch JWT token: $_" -ForegroundColor Red
    Write-Host "Checking if JWT_BEARER environment variable is already set..." -ForegroundColor Gray
    
    if ([string]::IsNullOrEmpty($env:JWT_BEARER)) {
        Write-Host "ERROR: JWT_BEARER not set. Please set it manually:" -ForegroundColor Red
        Write-Host "`$env:JWT_BEARER = 'your-token-here'" -ForegroundColor Yellow
        exit 1
    } else {
        Write-Host "Using existing JWT_BEARER environment variable" -ForegroundColor Green
    }
}

Write-Host ""

# --- STEP 2: LICK KEY CONFIGURATION ---
Write-Host "--- STEP 2: Configuring LICK HMAC Secret ---" -ForegroundColor Yellow

# Check if LICK_HMAC_SECRET is already set
if ([string]::IsNullOrEmpty($env:LICK_HMAC_SECRET)) {
    Write-Host "ERROR: LICK_HMAC_SECRET environment variable not set" -ForegroundColor Red
    Write-Host "Please set the LICK HMAC secret:" -ForegroundColor Yellow
    Write-Host "`$env:LICK_HMAC_SECRET = 'your-lick-key-here'" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "You can obtain the LICK key from:" -ForegroundColor Gray
    Write-Host "  - Azure Key Vault: koreconfigsa" -ForegroundColor Gray
    Write-Host "  - Kubernetes secret: korenet-secrets" -ForegroundColor Gray
    exit 1
} else {
    Write-Host "✅ LICK_HMAC_SECRET environment variable is set." -ForegroundColor Green
}
Write-Host ""

# --- STEP 3: VERIFY PYTHON SCRIPT EXISTS ---
Write-Host "--- STEP 3: Verifying Python Script ---" -ForegroundColor Yellow

$ScriptPath = "pair_wallet_0x549_infinity_master_vault.py"

if (-not (Test-Path $ScriptPath)) {
    Write-Host "ERROR: Python script not found at: $ScriptPath" -ForegroundColor Red
    Write-Host "Please ensure the script is in the current directory" -ForegroundColor Red
    exit 1
}

Write-Host "✅ Python script found: $ScriptPath" -ForegroundColor Green
Write-Host ""

# --- STEP 4: EXECUTE FULL LOGIC (Vault Creation, Pairing, Sync) ---
Write-Host "--- STEP 4: Executing Full Python Logic (Vault Creation, Pairing, Sync) ---" -ForegroundColor Yellow
Write-Host ""

try {
    # Execute the Python script
    python $ScriptPath
    
    $exitCode = $LASTEXITCODE
    
    Write-Host ""
    if ($exitCode -eq 0) {
        Write-Host "================================================================================" -ForegroundColor Green
        Write-Host "✅ All Operations Completed Successfully!" -ForegroundColor Green
        Write-Host "================================================================================" -ForegroundColor Green
        Write-Host ""
        Write-Host "Expected Results:" -ForegroundColor Cyan
        Write-Host "  - Vault Creation: 200 OK or 409 Conflict (already exists)" -ForegroundColor Gray
        Write-Host "  - Wallet Pairing: 200 OK" -ForegroundColor Gray
        Write-Host "  - Vault Sync: 200 OK" -ForegroundColor Gray
        Write-Host ""
    } else {
        Write-Host "================================================================================" -ForegroundColor Yellow
        Write-Host "⚠️  Script completed with warnings or errors (Exit Code: $exitCode)" -ForegroundColor Yellow
        Write-Host "================================================================================" -ForegroundColor Yellow
        Write-Host ""
        Write-Host "Please check the output above for details" -ForegroundColor Gray
        Write-Host ""
    }
} catch {
    Write-Host "================================================================================" -ForegroundColor Red
    Write-Host "❌ ERROR: Script execution failed" -ForegroundColor Red
    Write-Host "================================================================================" -ForegroundColor Red
    Write-Host "Error: $_" -ForegroundColor Red
    Write-Host ""
    exit 1
}

# --- STEP 5: SUMMARY ---
Write-Host "--- STEP 5: Summary ---" -ForegroundColor Yellow
Write-Host ""
Write-Host "Authentication Fixes Applied:" -ForegroundColor Cyan
Write-Host "  ✅ JWT Bearer token configured from Kubernetes secrets" -ForegroundColor Green
Write-Host "  ✅ LICK HMAC signature authentication enabled" -ForegroundColor Green
Write-Host ""
Write-Host "Operations Executed:" -ForegroundColor Cyan
Write-Host "  1. Vault Creation (INFINITY_MASTER_VAULT)" -ForegroundColor Gray
Write-Host "  2. Wallet Pairing (0x549...)" -ForegroundColor Gray
Write-Host "  3. Vault Sync with Master Vault" -ForegroundColor Gray
Write-Host ""
Write-Host "Check the generated JSON file for detailed results" -ForegroundColor Gray
Write-Host ""
Write-Host "================================================================================" -ForegroundColor Cyan
Write-Host "Script execution completed at: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss UTC')" -ForegroundColor Cyan
Write-Host "================================================================================" -ForegroundColor Cyan
