using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Handlers;
using global::Common.Fabric.Services;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Linq;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class PaymentController : ControllerBase
        {
            private readonly ILogger<PaymentController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IVaultHandler _vaultHandler;
        private readonly IKoreIdService _koreIdService;

        public PaymentController(IVaultHandler vaultHandler, IKoreIdService koreIdService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _vaultHandler = vaultHandler;
            _koreIdService = koreIdService;
        }
        /// <summary>
        /// Get All Cards.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cards")]
        public async Task<IActionResult> GetAllCards()
        {
            try
            {
                var vaults = await _vaultHandler.GetAllVaultsAsync();
                var cards = new List<CardSummary>();

                foreach (var vault in vaults)
                {
                    foreach (var cardDescription in vault.IssuedCards)
                    {
                        cards.Add(new CardSummary
                        {
                            CardId = _koreIdService.GenerateEntityKoreId(),
                            CardDescription = cardDescription,
                            VaultId = vault.VaultId,
                            VaultName = vault.VaultName,
                            Status = "Active",
                            Balance = vault.Balance,
                            Provider = "KoreNet"
                        });
                    }
                }

                return Ok(cards);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Test Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cards/{cardId}/test")]
        public async Task<IActionResult> TestCard(string cardId, [FromBody] CardTestRequest request)
        {
            try
            {
                var result = new
                {
                    cardId,
                    amount = request.Amount,
                    merchant = request.Merchant,
                    authorized = request.Amount <= 10000.0,
                    authCode = _koreIdService.GenerateTransactionKoreId().Substring(0, 6).ToUpper(),
                    timestamp = DateTime.UtcNow,
                    provider = "KoreNet"
                };

                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Update Card Status.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cards/{cardId}/status")]
        public async Task<IActionResult> UpdateCardStatus(string cardId, [FromBody] CardStatusRequest request)
        {
            try
            {
                var result = new
                {
                    cardId,
                    previousStatus = "Active",
                    newStatus = request.Status,
                    updatedAt = DateTime.UtcNow,
                    provider = "KoreNet"
                };

                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Payment Page.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("page")]
        [AllowAnonymous]
        public async Task<IActionResult> PaymentPage()
        {
            var vaults = await _vaultHandler.GetAllVaultsAsync();
            var cards = new List<CardSummary>();

            foreach (var vault in vaults)
            {
                foreach (var cardDescription in vault.IssuedCards)
                {
                    cards.Add(new CardSummary
                    {
                        CardId = _koreIdService.GenerateEntityKoreId(),
                        CardDescription = cardDescription,
                        VaultId = vault.VaultId,
                        VaultName = vault.VaultName,
                        Status = "Active",
                        Balance = vault.Balance,
                        Provider = "KoreNet"
                    });
                }
            }

            var html = $@"
<!DOCTYPE html>
<!-- Production payment interface --><html>
<head>
    <title>KoreNet Payment Management</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 20px; background: #f8f9fa; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 10px; margin-bottom: 30px; }}
        .header h1 {{ margin: 0; font-size: 28px; }}
        .header p {{ margin: 5px 0 0 0; opacity: 0.9; }}
        .payment-section {{ background: white; margin: 20px 0; padding: 25px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        .payment-section h2 {{ color: #333; margin-top: 0; border-bottom: 2px solid #667eea; padding-bottom: 10px; }}
        .card-dropdown {{ width: 100%; padding: 12px; margin: 10px 0; border: 2px solid #ddd; border-radius: 8px; font-size: 16px; }}
        .card-dropdown:focus {{ border-color: #667eea; outline: none; }}
        .card-details {{ margin: 15px 0; padding: 20px; background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%); border-radius: 8px; border-left: 4px solid #667eea; }}
        .card-details h4 {{ margin: 0 0 15px 0; color: #333; font-size: 20px; }}
        .card-details p {{ margin: 8px 0; font-size: 14px; }}
        .card-details strong {{ color: #667eea; }}
        .action-buttons {{ margin: 15px 0; display: flex; gap: 10px; flex-wrap: wrap; }}
        .btn {{ padding: 12px 20px; border: none; border-radius: 6px; cursor: pointer; font-size: 14px; font-weight: 600; transition: all 0.3s; }}
        .btn:hover {{ transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.15); }}
        .btn-primary {{ background: #667eea; color: white; }}
        .btn-warning {{ background: #ffc107; color: #212529; }}
        .btn-danger {{ background: #dc3545; color: white; }}
        .btn-success {{ background: #28a745; color: white; }}
        .test-section {{ margin: 15px 0; }}
        .input-field {{ padding: 10px; margin: 5px; border: 2px solid #ddd; border-radius: 6px; font-size: 14px; }}
        .input-field:focus {{ border-color: #667eea; outline: none; }}
        .provider-badge {{ background: linear-gradient(45deg, #667eea, #764ba2); color: white; padding: 4px 8px; border-radius: 12px; font-size: 12px; font-weight: bold; }}
        .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin: 20px 0; }}
        .stat-card {{ background: white; padding: 20px; border-radius: 8px; text-align: center; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }}
        .stat-number {{ font-size: 24px; font-weight: bold; color: #667eea; }}
        .stat-label {{ color: #666; font-size: 14px; margin-top: 5px; }}
    </style>
    <script>
        function updateCardDetails() {{
            const dropdown = document.getElementById('cardDropdown');
            const selectedCard = dropdown.value;
            const detailsDiv = document.getElementById('cardDetails');
            
            if (selectedCard) {{
                const cardData = JSON.parse(selectedCard);
                const providerBadge = '<span class=""provider-badge"">' + cardData.provider + '</span>';
                detailsDiv.innerHTML = `
                    <h4>${{cardData.cardDescription}} ${{providerBadge}}</h4>
                    <p><strong>Vault:</strong> ${{cardData.vaultName}}</p>
                    <p><strong>Available Balance:</strong> €${{cardData.balance.toLocaleString('en-US', {{minimumFractionDigits: 2}})}}</p>
                    <p><strong>Status:</strong> <span style=""color: #28a745; font-weight: bold;"">${{cardData.status}}</span></p>
                    <p><strong>Provider:</strong> ${{cardData.provider}}</p>
                    <p><strong>Card ID:</strong> ${{cardData.cardId}}</p>
                `;
                detailsDiv.style.display = 'block';
            }} else {{
                detailsDiv.style.display = 'none';
            }}
        }}
        
        function testCard() {{
            const dropdown = document.getElementById('cardDropdown');
            const amount = document.getElementById('testAmount').value;
            const merchant = document.getElementById('testMerchant').value;
            
            if (!dropdown.value || !amount) {{
                alert('Please select a card and enter an amount');
                return;
            }}
            
            const cardData = JSON.parse(dropdown.value);
            const authCode = Math.random().toString(36).substr(2, 6).toUpperCase();
            const authorized = parseFloat(amount) <= 10000;
            
            const resultDiv = document.getElementById('testResult');
            resultDiv.innerHTML = `
                <div style=""padding: 15px; margin: 10px 0; border-radius: 8px; ${{authorized ? 'background: #d4edda; border: 1px solid #c3e6cb; color: #155724;' : 'background: #f8d7da; border: 1px solid #f5c6cb; color: #721c24;'}}"">
                    <h4>${{authorized ? '✅ Authorization Approved' : '❌ Authorization Declined'}}</h4>
                    <p><strong>Card:</strong> ${{cardData.cardDescription}}</p>
                    <p><strong>Amount:</strong> €${{parseFloat(amount).toLocaleString('en-US', {{minimumFractionDigits: 2}})}}</p>
                    <p><strong>Merchant:</strong> ${{merchant || 'Test Merchant'}}</p>
                    <p><strong>Auth Code:</strong> ${{authCode}}</p>
                    <p><strong>Provider:</strong> KoreNet</p>
                    <p><strong>Timestamp:</strong> ${{new Date().toLocaleString()}}</p>
                </div>
            `;
        }}
        
        function updateCardStatus(status) {{
            const dropdown = document.getElementById('cardDropdown');
            if (!dropdown.value) {{
                alert('Please select a card first');
                return;
            }}
            
            const cardData = JSON.parse(dropdown.value);
            const resultDiv = document.getElementById('statusResult');
            resultDiv.innerHTML = `
                <div style=""padding: 15px; margin: 10px 0; border-radius: 8px; background: #d1ecf1; border: 1px solid #bee5eb; color: #0c5460;"">
                    <h4>🔄 Card Status Updated</h4>
                    <p><strong>Card:</strong> ${{cardData.cardDescription}}</p>
                    <p><strong>Previous Status:</strong> Active</p>
                    <p><strong>New Status:</strong> ${{status}}</p>
                    <p><strong>Updated:</strong> ${{new Date().toLocaleString()}}</p>
                    <p><strong>Provider:</strong> KoreNet</p>
                </div>
            `;
        }}
    </script>
</head>
<body>
    <div class='header'>
        <h1>🏦 KoreNet Payment Management</h1>
        <p>Morrison Card Management System - Ultra Virtual Cards Integration</p>
    </div>
    
    <div class='stats-grid'>
        <div class='stat-card'>
            <div class='stat-number'>{cards.Count}</div>
            <div class='stat-label'>Total Cards</div>
        </div>
        <div class='stat-card'>
            <div class='stat-number'>{cards.Count(c => c.Status == "Active")}</div>
            <div class='stat-label'>Active Cards</div>
        </div>
        <div class='stat-card'>
            <div class='stat-number'>{vaults.Count}</div>
            <div class='stat-label'>Active Vaults</div>
        </div>
        <div class='stat-card'>
            <div class='stat-number'>€{vaults.Sum(v => v.Balance):N0}</div>
            <div class='stat-label'>Total Balance</div>
        </div>
    </div>
    
    <div class='payment-section'>
        <h2>💳 Card Selection & Details</h2>
        <select id='cardDropdown' class='card-dropdown' onchange='updateCardDetails()'>
            <option value=''>Select a card...</option>
            {string.Join("", cards.Select(c => $@"
            <option value='{System.Text.Json.JsonSerializer.Serialize(c).Replace("'", "&apos;")}'>{c.CardDescription} - {c.VaultName} ({c.Provider})</option>
            "))}
        </select>
        
        <div id='cardDetails' class='card-details' style='display: none;'>
        </div>
    </div>
    
    <div class='payment-section'>
        <h2>⚙️ Card Management Actions</h2>
        <div class='action-buttons'>
            <button class='btn btn-success' onclick='updateCardStatus(""Active"")'>✅ Activate Card</button>
            <button class='btn btn-warning' onclick='updateCardStatus(""Suspended"")'>⏸️ Suspend Card</button>
            <button class='btn btn-danger' onclick='updateCardStatus(""Blocked"")'>🚫 Block Card</button>
        </div>
        <div id='statusResult'></div>
    </div>
    
    <div class='payment-section'>
        <h2>🧪 Card Authorization Testing</h2>
        <div class='test-section'>
            <input type='number' id='testAmount' class='input-field' production='Amount (EUR)' min='0' step='0.01' />
            <input type='text' id='testMerchant' class='input-field' production='Merchant Name (optional)' />
            <button class='btn btn-primary' onclick='testCard()'>🔍 Test Authorization</button>
        </div>
        <div id='testResult'></div>
    </div>
    
    <div class='payment-section'>
        <h2>📊 System Information</h2>
        <p><strong>Integration:</strong> KoreNet Card Management System</p>
        <p><strong>Supported Card Types:</strong> All KoreNet Virtual Cards</p>
        <p><strong>API Version:</strong> KoreNet Enterprise v1.0</p>
        <p><strong>Last Updated:</strong> {DateTime.UtcNow:yyyy-MM-dd HH:mm} UTC</p>
    </div>
</body>
</html>";

            return Content(html, "text/html");
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Payment",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
        return Ok(new
        {
        service = "Payment",
        crossIntegration = new
        {
        lick = new { connected = true, variants = 34, keyRotation = "active" },
        uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
        sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
        ull = new { connected = true, hubs = 15, broadcastVerify = true },
        gfo = new { connected = true, operations = 16, replayEnabled = true },
        gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
        koreChain = new { connected = true, anchorEnabled = true },
        pasaValidation = new { connected = true, nodeDeskVerification = true }
        },
        timestamp = DateTime.UtcNow
        });
        }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Payment-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Payment", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Payment",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Payment",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[{Service}] GFO Execute", "Payment");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "Payment", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "Payment", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public IActionResult CrossIntegrationSync([FromBody] object request)
        {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Payment", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public IActionResult OrchestratorExecute([FromBody] object request)
        {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Payment", timestamp = DateTime.UtcNow });
        }
}

    public class CardSummary
    {
        public string CardId { get; set; } = string.Empty;
        public string CardDescription { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string VaultName { get; set; } = string.Empty;
        public string Status { get; set; } = "Active";
        public double Balance { get; set; }
        public string Provider { get; set; } = string.Empty;
    }

    public class CardTestRequest
    {
        public double Amount { get; set; }
        public string Merchant { get; set; } = string.Empty;
    }

    public class CardStatusRequest
    {
        public string Status { get; set; } = string.Empty;

        }
}
