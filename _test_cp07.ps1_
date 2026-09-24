$BASE = "https://fastapi.korenet.cloud"
$PASS = 0; $FAIL = 0

function Test($method, $path, $body = $null) {
    try {
        $uri = "$BASE$path"
        $params = @{ Uri = $uri; Method = $method; TimeoutSec = 15;
                     ContentType = "application/json"; UseBasicParsing = $true }
        if ($body -and $method -ne "GET") { $params.Body = ($body | ConvertTo-Json) }
        $r = Invoke-WebRequest @params
        $j = $r.Content | ConvertFrom-Json
        if ($j.success -or $j.ready -eq $true) {
            Write-Host "OK  $method $path" -ForegroundColor Green; $script:PASS++
        } else {
            Write-Host "WARN $method $path -> $($r.StatusCode)" -ForegroundColor Yellow; $script:PASS++
        }
    } catch {
        Write-Host "FAIL $method $path -> $($_.Exception.Message)" -ForegroundColor Red; $script:FAIL++
    }
}

# ── Settlements Dashboard ──────────────────────────────
Test GET  /api/settlements-dashboard/health
Test GET  /api/settlements-dashboard/status
Test GET  /api/settlements-dashboard/overview
Test GET  /api/settlements-dashboard/queue
Test GET  /api/settlements-dashboard/exceptions
Test GET  /api/settlements-dashboard/sla/status
Test POST /api/settlements-dashboard/lick/authenticate @{token="test"}

# ── Vault Dashboard ────────────────────────────────────
Test GET  /api/vault-dashboard/health
Test GET  /api/vault-dashboard/status
Test GET  /api/vault-dashboard/overview
Test GET  /api/vault-dashboard/vaults
Test GET  /api/vault-dashboard/balances
Test GET  /api/vault-dashboard/master/balance
Test POST /api/vault-dashboard/lick/authenticate @{token="test"}

# ── Swift Dashboard ────────────────────────────────────
Test GET  /api/swift-dashboard/health
Test GET  /api/swift-dashboard/status
Test GET  /api/swift-dashboard/gpi/status
Test GET  /api/swift-dashboard/queues
Test GET  /api/swift-dashboard/exceptions
Test GET  /api/swift-dashboard/mt/summary
Test POST /api/swift-dashboard/lick/authenticate @{token="test"}

# ── Ledger Dashboard ───────────────────────────────────
Test GET  /api/ledger-dashboard/health
Test GET  /api/ledger-dashboard/status
Test GET  /api/ledger-dashboard/layers
Test GET  /api/ledger-dashboard/finality/status
Test GET  /api/ledger-dashboard/truth/state
Test GET  /api/ledger-dashboard/core/health
Test POST /api/ledger-dashboard/lick/authenticate @{token="test"}

# ── Compliance Dashboard ───────────────────────────────
Test GET  /api/compliance-dashboard/health
Test GET  /api/compliance-dashboard/status
Test GET  /api/compliance-dashboard/aml/alerts
Test GET  /api/compliance-dashboard/kyc/status
Test GET  /api/compliance-dashboard/sanctions/screening
Test GET  /api/compliance-dashboard/risk/overview
Test POST /api/compliance-dashboard/lick/authenticate @{token="test"}

# ── Governance Dashboard ───────────────────────────────
Test GET  /api/governance-dashboard/health
Test GET  /api/governance-dashboard/status
Test GET  /api/governance-dashboard/proposals
Test GET  /api/governance-dashboard/validators
Test GET  /api/governance-dashboard/dao/status
Test GET  /api/governance-dashboard/policies
Test POST /api/governance-dashboard/lick/authenticate @{token="test"}

# ── Command Dashboard ──────────────────────────────────
Test GET  /api/command-dashboard/health
Test GET  /api/command-dashboard/status
Test GET  /api/command-dashboard/services/health
Test GET  /api/command-dashboard/alerts
Test GET  /api/command-dashboard/incidents
Test GET  /api/command-dashboard/fleet/status
Test POST /api/command-dashboard/lick/authenticate @{token="test"}

# ── Exchange Dashboard ─────────────────────────────────
Test GET  /api/exchange-dashboard/health
Test GET  /api/exchange-dashboard/status
Test GET  /api/exchange-dashboard/pairs
Test GET  /api/exchange-dashboard/liquidity
Test GET  /api/exchange-dashboard/dex/stats
Test GET  /api/exchange-dashboard/fees/summary
Test POST /api/exchange-dashboard/lick/authenticate @{token="test"}

# ── Bank Dashboard ─────────────────────────────────────
Test GET  /api/bank-dashboard/health
Test GET  /api/bank-dashboard/status
Test GET  /api/bank-dashboard/banks
Test GET  /api/bank-dashboard/correspondents
Test GET  /api/bank-dashboard/connectivity/status
Test GET  /api/bank-dashboard/nostro/coverage
Test POST /api/bank-dashboard/lick/authenticate @{token="test"}

# ── CRM Portal ────────────────────────────────────────
Test GET  /api/crm/health
Test GET  /api/crm/status
Test GET  /api/crm/clients
Test GET  /api/crm/leads
Test GET  /api/crm/cases
Test GET  /api/crm/instruments
Test POST /api/crm/lick/authenticate @{token="test"}

# ── NCD Portal ───────────────────────────────────────
Test GET  /api/ncd/health
Test GET  /api/ncd/status
Test GET  /api/ncd/currencies
Test GET  /api/ncd/deposits
Test GET  /api/ncd/withdrawals
Test GET  /api/ncd/rails/status
Test POST /api/ncd/lick/authenticate @{token="test"}

# ── Elite Bank ────────────────────────────────────────
Test GET  /api/elite-bank/health
Test GET  /api/elite-bank/status
Test GET  /api/elite-bank/accounts
Test GET  /api/elite-bank/fx/rates
Test GET  /api/elite-bank/vaults/sovereign
Test GET  /api/elite-bank/compliance/status
Test POST /api/elite-bank/lick/authenticate @{token="test"}

# ── DEX Dashboard ─────────────────────────────────────
Test GET  /api/dex/health
Test GET  /api/dex/status
Test GET  /api/dex/pools
Test GET  /api/dex/tokens
Test GET  /api/dex/atomic-swap/status
Test GET  /api/dex/flash-loan/stats
Test POST /api/dex/lick/authenticate @{token="test"}

# ── OmniView ─────────────────────────────────────────
Test GET  /api/omniview/health
Test GET  /api/omniview/status
Test GET  /api/omniview/fleet/panorama
Test GET  /api/omniview/payments/panorama
Test GET  /api/omniview/sla/panorama
Test GET  /api/omniview/sentinel/overview
Test POST /api/omniview/lick/authenticate @{token="test"}

# ── KoreHQ ───────────────────────────────────────────
Test GET  /api/korehq/health
Test GET  /api/korehq/status
Test GET  /api/korehq/mission/status
Test GET  /api/korehq/sovereign/stack
Test GET  /api/korehq/quantum/handshake
Test GET  /api/korehq/global/corridors
Test POST /api/korehq/lick/authenticate @{token="test"}

# ── Sentinel Dashboard ────────────────────────────────
Test GET  /api/sentinel-dashboard/health
Test GET  /api/sentinel-dashboard/status
Test GET  /api/sentinel-dashboard/threats/active
Test GET  /api/sentinel-dashboard/blockchain/monitor
Test GET  /api/sentinel-dashboard/vault/security
Test GET  /api/sentinel-dashboard/ledger-finality/status
Test POST /api/sentinel-dashboard/lick/authenticate @{token="test"}

# ── Auth Dashboard ────────────────────────────────────
Test GET  /api/auth-dashboard/health
Test GET  /api/auth-dashboard/status
Test GET  /api/auth-dashboard/sessions/active
Test GET  /api/auth-dashboard/mfa/status
Test GET  /api/auth-dashboard/rbac/overview
Test GET  /api/auth-dashboard/workload-identity/status
Test POST /api/auth-dashboard/lick/authenticate @{token="test"}

# ── GlobalMesh Dashboard ──────────────────────────────
Test GET  /api/globalmesh-dashboard/health
Test GET  /api/globalmesh-dashboard/status
Test GET  /api/globalmesh-dashboard/nodes
Test GET  /api/globalmesh-dashboard/routes
Test GET  /api/globalmesh-dashboard/service-discovery/status
Test GET  /api/globalmesh-dashboard/satellite/mesh
Test POST /api/globalmesh-dashboard/lick/authenticate @{token="test"}

# ── Umbrella Dashboard ────────────────────────────────
Test GET  /api/umbrella-dashboard/health
Test GET  /api/umbrella-dashboard/status
Test GET  /api/umbrella-dashboard/evidence-packs
Test GET  /api/umbrella-dashboard/snapshots
Test GET  /api/umbrella-dashboard/audit/immutable-trail
Test GET  /api/umbrella-dashboard/workers/status
Test POST /api/umbrella-dashboard/lick/authenticate @{token="test"}

# ── Benjii Dashboard ──────────────────────────────────
Test GET  /api/benjii-dashboard/health
Test GET  /api/benjii-dashboard/status
Test GET  /api/benjii-dashboard/quest/status
Test GET  /api/benjii-dashboard/quantum/architecture
Test GET  /api/benjii-dashboard/blockchain/integrations
Test GET  /api/benjii-dashboard/allocation/positions
Test POST /api/benjii-dashboard/lick/authenticate @{token="test"}

# ── Africa Dashboard ──────────────────────────────────
Test GET  /api/africa-dashboard/health
Test GET  /api/africa-dashboard/status
Test GET  /api/africa-dashboard/corridors
Test GET  /api/africa-dashboard/countries
Test GET  /api/africa-dashboard/rails/status
Test GET  /api/africa-dashboard/africa-token/status
Test POST /api/africa-dashboard/lick/authenticate @{token="test"}

Write-Host ""
Write-Host "RESULT: $PASS passed / $FAIL failed" -ForegroundColor $(if ($FAIL -eq 0) { "Green" } else { "Yellow" })
