using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreCard.Module.Models;
using KoreCard.Module.Services;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreCard.Module.Controllers
{
    [ApiController]
    [Route("v1/cards")]
    [AllowAnonymous]
    public class KoreCardController : ControllerBase
    {
        private readonly ICardIssuanceService _issuanceService;
        private readonly ICardLifecycleService _lifecycleService;
        private readonly ICardSecurityService _securityService;
        private readonly ICardTokenizationService _tokenizationService;
        private readonly ICardAuthorizationService _authorizationService;
        private readonly ICardTransactionService _transactionService;
        private readonly ICardBalanceService _balanceService;
        private readonly ICardSettlementService _settlementService;
        private readonly ICardComplianceService _complianceService;
        private readonly ICardholderControlService _cardholderControlService;
        private readonly ICardReportingService _reportingService;
        private readonly ICardAdminMaintenanceService _adminMaintenanceService;
        private readonly ILogger<KoreCardController> _logger;

        public KoreCardController(
            ICardIssuanceService issuanceService,
            ICardLifecycleService lifecycleService,
            ICardSecurityService securityService,
            ICardTokenizationService tokenizationService,
            ICardAuthorizationService authorizationService,
            ICardTransactionService transactionService,
            ICardBalanceService balanceService,
            ICardSettlementService settlementService,
            ICardComplianceService complianceService,
            ICardholderControlService cardholderControlService,
            ICardReportingService reportingService,
            ICardAdminMaintenanceService adminMaintenanceService,
            ILogger<KoreCardController> logger)
        {
            _issuanceService = issuanceService;
            _lifecycleService = lifecycleService;
            _securityService = securityService;
            _tokenizationService = tokenizationService;
            _authorizationService = authorizationService;
            _transactionService = transactionService;
            _balanceService = balanceService;
            _settlementService = settlementService;
            _complianceService = complianceService;
            _cardholderControlService = cardholderControlService;
            _reportingService = reportingService;
            _adminMaintenanceService = adminMaintenanceService;
            _logger = logger;
        }

        #region L1: Card Issuance & Product Setup

        /// <summary>
        /// Create Card Product.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("products")]
        [ProducesResponseType(typeof(CardProduct), 200)]
        public async Task<IActionResult> CreateCardProduct([FromBody] CreateCardProductRequest request)
        {
            try
            {
                var product = await _issuanceService.CreateCardProductAsync(request);
                return Ok(product);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Issue Virtual Card.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("issue/virtual")]
        [ProducesResponseType(typeof(Card), 200)]
        public async Task<IActionResult> IssueVirtualCard([FromBody] IssueVirtualCardRequest request)
        {
            try
            {
                var card = await _issuanceService.IssueVirtualCardAsync(request);
                return Ok(card);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Issue Physical Card.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("issue/physical")]
        [ProducesResponseType(typeof(Card), 200)]
        public async Task<IActionResult> IssuePhysicalCard([FromBody] IssuePhysicalCardRequest request)
        {
            try
            {
                var card = await _issuanceService.IssuePhysicalCardAsync(request);
                return Ok(card);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Pair External Card.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("pair/external")]
        [ProducesResponseType(typeof(Card), 200)]
        public async Task<IActionResult> PairExternalCard([FromBody] PairExternalCardRequest request)
        {
            try
            {
                var card = await _issuanceService.PairExternalCardAsync(request);
                return Ok(card);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Configure3D Secure.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/3ds/configure")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> Configure3DSecure(string cardId, [FromBody] Configure3DSecureRequest request)
        {
            try
            {
                var result = await _issuanceService.Configure3DSecureAsync(cardId, request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Register Funding Source.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/funding-source")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> RegisterFundingSource(string cardId, [FromBody] RegisterFundingSourceRequest request)
        {
            try
            {
                var result = await _issuanceService.RegisterFundingSourceAsync(cardId, request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion

        #region L2: Card Lifecycle Management

        /// <summary>
        /// Activate Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/activate")]
        [ProducesResponseType(typeof(Card), 200)]
        public async Task<IActionResult> ActivateCard(string cardId, [FromBody] ActivateCardRequest request)
        {
            try
            {
                request.CardKoreId = cardId;
                var card = await _lifecycleService.ActivateCardAsync(request);
                return Ok(card);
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
        [HttpPost("{cardId}/status")]
        [ProducesResponseType(typeof(Card), 200)]
        public async Task<IActionResult> UpdateCardStatus(string cardId, [FromBody] UpdateCardStatusRequest request)
        {
            try
            {
                var card = await _lifecycleService.UpdateCardStatusAsync(cardId, request);
                return Ok(card);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Replace Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/replace")]
        [ProducesResponseType(typeof(Card), 200)]
        public async Task<IActionResult> ReplaceCard(string cardId, [FromBody] ReplaceCardRequest request)
        {
            try
            {
                request.CardKoreId = cardId;
                var newCard = await _lifecycleService.ReplaceCardAsync(request);
                return Ok(newCard);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Update Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="updates">The date value.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("{cardId}")]
        [ProducesResponseType(typeof(Card), 200)]
        public async Task<IActionResult> UpdateCard(string cardId, [FromBody] Dictionary<string, object> updates)
        {
            try
            {
                var card = await _lifecycleService.UpdateCardMetadataAsync(cardId, updates);
                return Ok(card);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion

        #region L3: Security & Controls

        /// <summary>
        /// Set Pin.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/pin")]
        [ProducesResponseType(200)]
        public async Task<IActionResult> SetPin(string cardId, [FromBody] SetPinRequest request)
        {
            try
            {
                await _securityService.SetPinAsync(cardId, request);
                return Ok(new { success = true, message = "PIN updated successfully" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Generate Dynamic Cvv.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/security/dcvv")]
        [ProducesResponseType(typeof(Dictionary<string, string>), 200)]
        public async Task<IActionResult> GenerateDynamicCvv(string cardId)
        {
            try
            {
                var dcvv = await _securityService.GenerateDynamicCvvAsync(cardId);
                return Ok(new { dcvv, expiresAt = DateTime.UtcNow.AddMinutes(5) });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Set Card Controls.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("{cardId}/controls")]
        [ProducesResponseType(200)]
        public async Task<IActionResult> SetCardControls(string cardId, [FromBody] CardControlsRequest request)
        {
            try
            {
                await _securityService.SetCardControlsAsync(cardId, request);
                return Ok(new { success = true, message = "Card controls updated successfully" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion

        #region L4: Tokenization Services

        /// <summary>
        /// Provision Token.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("tokens/provision")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> ProvisionToken([FromBody] ProvisionTokenRequest request)
        {
            try
            {
                var token = await _tokenizationService.ProvisionTokenAsync(request);
                return Ok(token);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Suspend Token.
        /// </summary>
        /// <param name="tokenId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("tokens/{tokenId}/suspend")]
        [ProducesResponseType(200)]
        public async Task<IActionResult> SuspendToken(string tokenId)
        {
            try
            {
                await _tokenizationService.SuspendTokenAsync(tokenId);
                return Ok(new { success = true, message = "Token suspended successfully" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Validate Token Transaction.
        /// </summary>
        /// <param name="tokenId">The unique identifier.</param>
        /// <param name="cryptogram">The cryptogram parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("tokens/{tokenId}/transact")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> ValidateTokenTransaction(string tokenId, [FromBody] Dictionary<string, object> cryptogram)
        {
            try
            {
                var result = await _tokenizationService.ValidateTokenTransactionAsync(tokenId, cryptogram);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion

        #region L5: Authorization Engine

        /// <summary>
        /// Authorize Transaction.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("authorizations")]
        [ProducesResponseType(typeof(AuthorizationResponse), 200)]
        public async Task<IActionResult> AuthorizeTransaction([FromBody] AuthorizationRequest request)
        {
            try
            {
                var response = await _authorizationService.AuthorizeTransactionAsync(request);
                return Ok(response);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Capture Authorization.
        /// </summary>
        /// <param name="authId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("authorizations/{authId}")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> CaptureAuthorization(string authId, [FromBody] CaptureAuthorizationRequest request)
        {
            try
            {
                var result = await _authorizationService.CaptureAuthorizationAsync(authId, request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Reverse Authorization.
        /// </summary>
        /// <param name="authId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpDelete("authorizations/{authId}")]
        [ProducesResponseType(200)]
        public async Task<IActionResult> ReverseAuthorization(string authId)
        {
            try
            {
                await _authorizationService.ReverseAuthorizationAsync(authId);
                return Ok(new { success = true, message = "Authorization reversed successfully" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion

        #region L6: Transaction & Dispute Management

        /// <summary>
        /// Get Transactions.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("transactions")]
        [ProducesResponseType(typeof(List<CardTransaction>), 200)]
        public async Task<IActionResult> GetTransactions(
            [FromQuery] string? cardId = null,
            [FromQuery] DateTime? startDate = null,
            [FromQuery] DateTime? endDate = null,
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 50)
        {
            try
            {
                var transactions = await _transactionService.GetTransactionsAsync(cardId, startDate, endDate, page, pageSize);
                return Ok(transactions);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Get Transaction.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("transactions/{transactionId}")]
        [ProducesResponseType(typeof(CardTransaction), 200)]
        public async Task<IActionResult> GetTransaction(string transactionId)
        {
            try
            {
                var transaction = await _transactionService.GetTransactionAsync(transactionId);
                return Ok(transaction);
            }
            catch (Exception ex)
            {
                return NotFound(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Refund Transaction.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("transactions/{transactionId}/refund")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> RefundTransaction(string transactionId, [FromBody] RefundRequest request)
        {
            try
            {
                var result = await _transactionService.RefundTransactionAsync(transactionId, request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Create Dispute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("disputes")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> CreateDispute([FromBody] DisputeRequest request)
        {
            try
            {
                var dispute = await _transactionService.CreateDisputeAsync(request);
                return Ok(dispute);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion

        #region L7: Balance & Ledger

        /// <summary>
        /// Get Account Balance.
        /// </summary>
        /// <param name="accountId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("accounts/{accountId}/balance")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> GetAccountBalance(string accountId)
        {
            try
            {
                var balance = await _balanceService.GetAccountBalanceAsync(accountId);
                return Ok(balance);
            }
            catch (Exception ex)
            {
                return NotFound(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Load Account.
        /// </summary>
        /// <param name="accountId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("accounts/{accountId}/load")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> LoadAccount(string accountId, [FromBody] LoadAccountRequest request)
        {
            try
            {
                request.AccountKoreId = accountId;
                var result = await _balanceService.LoadAccountAsync(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Unload Account.
        /// </summary>
        /// <param name="accountId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("accounts/{accountId}/unload")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> UnloadAccount(string accountId, [FromBody] UnloadAccountRequest request)
        {
            try
            {
                request.AccountKoreId = accountId;
                var result = await _balanceService.UnloadAccountAsync(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion

        #region L8: Settlement & Clearing

        /// <summary>
        /// Get Settlement Files.
        /// </summary>
        /// <param name="date">The date value.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("settlement/files/{date}")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> GetSettlementFiles(string date)
        {
            try
            {
                var files = await _settlementService.GetSettlementFilesAsync(date);
                return Ok(files);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Reconcile Settlement.
        /// </summary>
        /// <param name="reconciliationData">The reconciliationData parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("settlement/reconcile")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> ReconcileSettlement([FromBody] Dictionary<string, object> reconciliationData)
        {
            try
            {
                var result = await _settlementService.ReconcileSettlementAsync(reconciliationData);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Get Daily Settlement Report.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("settlement/reports/daily")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> GetDailySettlementReport([FromQuery] string? date = null)
        {
            try
            {
                var report = await _settlementService.GetDailySettlementReportAsync(date);
                return Ok(report);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion

        #region L9: KYC, AML & Compliance

        /// <summary>
        /// Submit Kyc Check.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("kyc/checks")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> SubmitKycCheck([FromBody] KycCheckRequest request)
        {
            try
            {
                var result = await _complianceService.SubmitKycCheckAsync(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Get Kyc Check Status.
        /// </summary>
        /// <param name="checkId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("kyc/checks/{checkId}")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> GetKycCheckStatus(string checkId)
        {
            try
            {
                var status = await _complianceService.GetKycCheckStatusAsync(checkId);
                return Ok(status);
            }
            catch (Exception ex)
            {
                return NotFound(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Screen Aml.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("aml/screening")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> ScreenAml([FromBody] AmlScreeningRequest request)
        {
            try
            {
                var result = await _complianceService.ScreenAmlAsync(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion

        #region L10: Cardholder Control API

        /// <summary>
        /// Freeze Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/freeze")]
        [ProducesResponseType(200)]
        public async Task<IActionResult> FreezeCard(string cardId, [FromBody] FreezeCardRequest request)
        {
            try
            {
                await _cardholderControlService.FreezeCardAsync(cardId, request);
                return Ok(new { success = true, message = "Card frozen successfully" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Unfreeze Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/unfreeze")]
        [ProducesResponseType(200)]
        public async Task<IActionResult> UnfreezeCard(string cardId)
        {
            try
            {
                await _cardholderControlService.UnfreezeCardAsync(cardId);
                return Ok(new { success = true, message = "Card unfrozen successfully" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Set Spend Limits.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/controls/spend-limits")]
        [ProducesResponseType(200)]
        public async Task<IActionResult> SetSpendLimits(string cardId, [FromBody] SpendLimitsRequest request)
        {
            try
            {
                await _cardholderControlService.SetSpendLimitsAsync(cardId, request);
                return Ok(new { success = true, message = "Spend limits updated successfully" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Set Channel Controls.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{cardId}/controls/channels")]
        [ProducesResponseType(200)]
        public async Task<IActionResult> SetChannelControls(string cardId, [FromBody] ChannelControlsRequest request)
        {
            try
            {
                await _cardholderControlService.SetChannelControlsAsync(cardId, request);
                return Ok(new { success = true, message = "Channel controls updated successfully" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Create One Time Card.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("virtual/one-time")]
        [ProducesResponseType(typeof(Card), 200)]
        public async Task<IActionResult> CreateOneTimeCard([FromBody] CreateOneTimeCardRequest request)
        {
            try
            {
                var card = await _cardholderControlService.CreateOneTimeCardAsync(request);
                return Ok(card);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion

        #region Card Listing & Search

        /// <summary>
        /// Import Card.
        /// </summary>
        /// <param name="card">The card parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("import")]
        [ProducesResponseType(typeof(Card), 200)]
        public async Task<IActionResult> ImportCard([FromBody] Card card)
        {
            try
            {
                var existingCard = await _lifecycleService.GetCardAsync(card.CardKoreId);
                if (existingCard != null)
                {
                    _logger.LogInformation("Card {CardId} already exists, skipping import", card.CardKoreId);
                    return Ok(existingCard);
                }
                
                var importedCard = await _issuanceService.ImportCardAsync(card);
                return Ok(importedCard);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error importing card");
                return StatusCode(500, new { error = "Failed to import card", message = ex.Message });
            }
        }

        /// <summary>
        /// Get Cards.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet]
        [ProducesResponseType(typeof(List<Card>), 200)]
        public async Task<IActionResult> GetCards([FromQuery] string? email = null, [FromQuery] string? cardholderEmail = null)
        {
            try
            {
                var searchEmail = email ?? cardholderEmail;
                if (string.IsNullOrEmpty(searchEmail))
                {
                    return BadRequest(new { error = "email or cardholderEmail query parameter is required" });
                }

                var cards = await _reportingService.GetCardsByEmailAsync(searchEmail);
                return Ok(new { cards = cards ?? new List<Card>() });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching cards for email");
                return Ok(new { cards = new List<Card>() });
            }
        }

        /// <summary>
        /// Get Card.
        /// </summary>
        /// <param name="cardId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{cardId}")]
        [ProducesResponseType(typeof(Card), 200)]
        public async Task<IActionResult> GetCard(string cardId)
        {
            try
            {
                var card = await _lifecycleService.GetCardAsync(cardId);
                return Ok(card);
            }
            catch (Exception ex)
            {
                return NotFound(new { error = ex.Message });
            }
        }

        #endregion

        #region L11: Reporting & Audit

        /// <summary>
        /// Get Audit Logs.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("audit/logs")]
        [ProducesResponseType(typeof(List<Dictionary<string, object>>), 200)]
        public async Task<IActionResult> GetAuditLogs(
            [FromQuery] string? entityType = null,
            [FromQuery] string? entityId = null,
            [FromQuery] DateTime? startDate = null,
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 50)
        {
            try
            {
                var logs = await _reportingService.GetAuditLogsAsync(entityType, entityId, startDate, page, pageSize);
                return Ok(logs);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Get Fraud Report.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("reports/fraud")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> GetFraudReport(
            [FromQuery] DateTime? startDate = null,
            [FromQuery] DateTime? endDate = null)
        {
            try
            {
                var report = await _reportingService.GetFraudReportAsync(startDate, endDate);
                return Ok(report);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Get Disputes Report.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("reports/disputes")]
        [ProducesResponseType(typeof(Dictionary<string, object>), 200)]
        public async Task<IActionResult> GetDisputesReport(
            [FromQuery] DateTime? startDate = null,
            [FromQuery] DateTime? endDate = null)
            {
            try
            {
                var report = await _reportingService.GetDisputesReportAsync(startDate, endDate);
                return Ok(report);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion

        #region L12: Admin Maintenance Operations

        /// <summary>
        /// Global Resync Pairings.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("admin/global-resync-pairings")]
        [ProducesResponseType(typeof(GlobalResyncResult), 200)]
        public async Task<IActionResult> GlobalResyncPairings([FromBody] GlobalResyncRequest request)
        {
            try
            {
                var result = await _adminMaintenanceService.GlobalResyncPairedCardsAsync(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        /// <summary>
        /// Force Release Loads.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("admin/force-release-loads")]
        [ProducesResponseType(typeof(ForceReleaseLoadsResult), 200)]
        public async Task<IActionResult> ForceReleaseLoads([FromBody] ForceReleaseLoadsRequest request)
        {
            try
            {
                var result = await _adminMaintenanceService.ForceReleaseLoadsAsync(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        #endregion
    }
}
