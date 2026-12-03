using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using PaymentFinality.Module.Models;
using PaymentFinality.Module.Services;

namespace PaymentFinality.Module.Controllers
{
    /// <summary>
    /// Payment Finality API Controller.
    /// Exposes the canonical API for payment finality status.
    /// 
    /// CEO-Level Truth: This is not a payments system. This is a financial truth enforcement system.
    /// Its job is not to move money. Its job is to prevent the company from lying to itself about money.
    /// </summary>
    [ApiController]
    [Route("api/payment")]
    public class PaymentFinalityController : ControllerBase
    {
        /// <summary>
        /// Authorization policy (registered by the host) required for every action that
        /// advances, terminates or records state on a payment. Reads and initiation are
        /// not covered.
        /// </summary>
        public const string TransitionPolicy = "PaymentFinalityTransition";

        private readonly IPaymentFinalityService _paymentFinalityService;
        private readonly ISettlementSentinelService _settlementSentinel;
        private readonly IPostingSentinelService _postingSentinel;
        private readonly IBookingClassificationService _bookingClassification;
        private readonly IReconciliationEngineService _reconciliationEngine;
        private readonly ILogger<PaymentFinalityController> _logger;

        public PaymentFinalityController(
            IPaymentFinalityService paymentFinalityService,
            ISettlementSentinelService settlementSentinel,
            IPostingSentinelService postingSentinel,
            IBookingClassificationService bookingClassification,
            IReconciliationEngineService reconciliationEngine,
            ILogger<PaymentFinalityController> logger)
        {
            _paymentFinalityService = paymentFinalityService;
            _settlementSentinel = settlementSentinel;
            _postingSentinel = postingSentinel;
            _bookingClassification = bookingClassification;
            _reconciliationEngine = reconciliationEngine;
            _logger = logger;
        }

        #region Canonical Finality API

        /// <summary>
        /// GET /payment/{id}/finality
        /// 
        /// The canonical API for checking payment finality.
        /// Returns:
        /// - Rail settlement status
        /// - GL posting status
        /// - Sub-ledger posting status
        /// - Reconciliation state
        /// - Economic finality flag
        /// - Legal ownership state
        /// </summary>
        [HttpGet("{id}/finality")]
        [ProducesResponseType(typeof(PaymentFinalityStatus), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<ActionResult<PaymentFinalityStatus>> GetFinality(string id, CancellationToken cancellationToken)
        {
            try
            {
                var status = await _paymentFinalityService.GetFinalityStatusAsync(id, cancellationToken);
                return Ok(status);
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = $"Payment {id} not found" });
            }
        }

        /// <summary>
        /// GET /payment/uetr/{uetr}/finality
        /// 
        /// Get finality status by UETR (SWIFT GPI tracking).
        /// </summary>
        [HttpGet("uetr/{uetr}/finality")]
        [ProducesResponseType(typeof(PaymentFinalityStatus), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<ActionResult<PaymentFinalityStatus>> GetFinalityByUetr(Guid uetr, CancellationToken cancellationToken)
        {
            try
            {
                var status = await _paymentFinalityService.GetFinalityStatusByUetrAsync(uetr, cancellationToken);
                return Ok(status);
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = $"Payment with UETR {uetr} not found" });
            }
        }

        #endregion

        #region Payment Lifecycle

        /// <summary>
        /// POST /payment/initiate
        /// 
        /// Initiates a new payment in the finality state machine.
        /// </summary>
        [HttpPost("initiate")]
        [ProducesResponseType(typeof(PaymentFinalityResult), StatusCodes.Status201Created)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<ActionResult<PaymentFinalityResult>> InitiatePayment([FromBody] InitiatePaymentRequest request, CancellationToken cancellationToken)
        {
            if (request.Amount <= 0)
            {
                return BadRequest(new { error = "Amount must be greater than zero" });
            }

            var result = await _paymentFinalityService.InitiatePaymentAsync(request, cancellationToken);

            if (!result.Success)
            {
                return BadRequest(result);
            }

            return CreatedAtAction(nameof(GetFinality), new { id = result.KoreId }, result);
        }

        /// <summary>
        /// GET /payment/{id}
        /// 
        /// Gets the full payment finality record.
        /// </summary>
        [HttpGet("{id}")]
        [ProducesResponseType(typeof(PaymentFinalityEntity), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<ActionResult<PaymentFinalityEntity>> GetPayment(string id, CancellationToken cancellationToken)
        {
            var payment = await _paymentFinalityService.GetPaymentFinalityAsync(id, cancellationToken);

            if (payment == null)
            {
                return NotFound(new { error = $"Payment {id} not found" });
            }

            return Ok(payment);
        }

        /// <summary>
        /// GET /payment/{id}/transitions
        /// 
        /// Gets all state transitions for a payment (immutable audit trail).
        /// </summary>
        [HttpGet("{id}/transitions")]
        [ProducesResponseType(typeof(IEnumerable<PaymentFinalityTransitionEntity>), StatusCodes.Status200OK)]
        public async Task<ActionResult<IEnumerable<PaymentFinalityTransitionEntity>>> GetTransitions(string id, CancellationToken cancellationToken)
        {
            var transitions = await _paymentFinalityService.GetTransitionHistoryAsync(id, cancellationToken);
            return Ok(transitions);
        }

        #endregion

        #region State Transitions

        /// <summary>
        /// POST /payment/{id}/instruction-accepted
        /// 
        /// Records instruction acceptance from payment processor.
        /// Transitions: INITIATED → INSTRUCTION_ACCEPTED
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/instruction-accepted")]
        [ProducesResponseType(typeof(PaymentFinalityResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<ActionResult<PaymentFinalityResult>> RecordInstructionAccepted(string id, [FromBody] InstructionAcceptedEvent eventData, CancellationToken cancellationToken)
        {
            var result = await _paymentFinalityService.RecordInstructionAcceptedAsync(id, eventData, cancellationToken);
            return result.Success ? Ok(result) : BadRequest(result);
        }

        /// <summary>
        /// POST /payment/{id}/interbank-settled
        /// 
        /// Records interbank settlement confirmation.
        /// Transitions: INSTRUCTION_ACCEPTED → INTERBANK_SETTLED
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/interbank-settled")]
        [ProducesResponseType(typeof(PaymentFinalityResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<ActionResult<PaymentFinalityResult>> RecordInterbankSettlement(string id, [FromBody] InterbankSettlementEvent eventData, CancellationToken cancellationToken)
        {
            var result = await _paymentFinalityService.RecordInterbankSettlementAsync(id, eventData, cancellationToken);
            return result.Success ? Ok(result) : BadRequest(result);
        }

        /// <summary>
        /// POST /payment/{id}/nostro-confirmed
        /// 
        /// Records nostro account confirmation.
        /// Transitions: INTERBANK_SETTLED → NOSTRO_CONFIRMED
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/nostro-confirmed")]
        [ProducesResponseType(typeof(PaymentFinalityResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<ActionResult<PaymentFinalityResult>> RecordNostroConfirmation(string id, [FromBody] NostroConfirmationEvent eventData, CancellationToken cancellationToken)
        {
            var result = await _paymentFinalityService.RecordNostroConfirmationAsync(id, eventData, cancellationToken);
            return result.Success ? Ok(result) : BadRequest(result);
        }

        /// <summary>
        /// POST /payment/{id}/treasury-booked
        /// 
        /// Records treasury booking completion.
        /// Transitions: NOSTRO_CONFIRMED → TREASURY_BOOKED
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/treasury-booked")]
        [ProducesResponseType(typeof(PaymentFinalityResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<ActionResult<PaymentFinalityResult>> RecordTreasuryBooking(string id, [FromBody] TreasuryBookingEvent eventData, CancellationToken cancellationToken)
        {
            var result = await _paymentFinalityService.RecordTreasuryBookingAsync(id, eventData, cancellationToken);
            return result.Success ? Ok(result) : BadRequest(result);
        }

        /// <summary>
        /// POST /payment/{id}/gl-posted
        /// 
        /// Records GL posting completion.
        /// Transitions: TREASURY_BOOKED → GL_POSTED
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/gl-posted")]
        [ProducesResponseType(typeof(PaymentFinalityResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<ActionResult<PaymentFinalityResult>> RecordGLPosting(string id, [FromBody] GLPostingEvent eventData, CancellationToken cancellationToken)
        {
            var result = await _paymentFinalityService.RecordGLPostingAsync(id, eventData, cancellationToken);
            return result.Success ? Ok(result) : BadRequest(result);
        }

        /// <summary>
        /// POST /payment/{id}/subledger-posted
        /// 
        /// Records sub-ledger posting completion.
        /// Transitions: GL_POSTED → SUBLEDGER_POSTED
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/subledger-posted")]
        [ProducesResponseType(typeof(PaymentFinalityResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<ActionResult<PaymentFinalityResult>> RecordSubledgerPosting(string id, [FromBody] SubledgerPostingEvent eventData, CancellationToken cancellationToken)
        {
            var result = await _paymentFinalityService.RecordSubledgerPostingAsync(id, eventData, cancellationToken);
            return result.Success ? Ok(result) : BadRequest(result);
        }

        /// <summary>
        /// POST /payment/{id}/reconciled
        /// 
        /// Records reconciliation completion.
        /// Transitions: SUBLEDGER_POSTED → RECONCILED
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/reconciled")]
        [ProducesResponseType(typeof(PaymentFinalityResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<ActionResult<PaymentFinalityResult>> RecordReconciliation(string id, [FromBody] ReconciliationEvent eventData, CancellationToken cancellationToken)
        {
            var result = await _paymentFinalityService.RecordReconciliationAsync(id, eventData, cancellationToken);
            return result.Success ? Ok(result) : BadRequest(result);
        }

        /// <summary>
        /// POST /payment/{id}/economically-final
        ///
        /// Records economic finality achievement.
        /// Transitions: RECONCILED → ECONOMICALLY_FINAL
        ///
        /// This is THE ULTIMATE STATE. Money is real only after this.
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/economically-final")]
        [ProducesResponseType(typeof(PaymentFinalityResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<ActionResult<PaymentFinalityResult>> RecordEconomicFinality(string id, [FromBody] EconomicFinalityEvent eventData, CancellationToken cancellationToken)
        {
            var result = await _paymentFinalityService.RecordEconomicFinalityAsync(id, eventData, cancellationToken);
            return result.Success ? Ok(result) : BadRequest(result);
        }

        /// <summary>
        /// POST /payment/{id}/terminate
        ///
        /// Terminates a payment that can never settle.
        /// Transitions: INITIATED|INSTRUCTION_ACCEPTED → CANCELLED|EXPIRED|FAILED|REJECTED_OR_RETURNED
        ///
        /// This is the honest recording of non-settlement — it never fabricates
        /// settlement. Fail-closed:
        /// - 400 when the outcome is unknown or evidenceRef is empty
        /// - 404 when the payment does not exist
        /// - 409 when the row is past the pre-settlement window, already settled,
        ///   or any evidence indicates live bank-side processing
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/terminate")]
        [ProducesResponseType(typeof(PaymentTerminationResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        [ProducesResponseType(StatusCodes.Status409Conflict)]
        public async Task<ActionResult<PaymentTerminationResult>> TerminatePayment(string id, [FromBody] TerminatePaymentRequest request, CancellationToken cancellationToken)
        {
            var result = await _paymentFinalityService.TerminatePaymentAsync(id, request, cancellationToken);

            if (result.Success)
            {
                return Ok(result);
            }

            return result.RefusalCode switch
            {
                "NOT_FOUND" => NotFound(result),
                "INVALID_OUTCOME" or "EVIDENCE_REQUIRED" => BadRequest(result),
                _ => Conflict(result)
            };
        }

        #endregion

        #region Economic Finality Gate

        /// <summary>
        /// GET /payment/{id}/economic-finality-check
        /// 
        /// Checks if all economic finality conditions are met.
        /// </summary>
        [HttpGet("{id}/economic-finality-check")]
        [ProducesResponseType(typeof(EconomicFinalityCheckResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<ActionResult<EconomicFinalityCheckResult>> CheckEconomicFinality(string id, CancellationToken cancellationToken)
        {
            try
            {
                var result = await _paymentFinalityService.CheckEconomicFinalityConditionsAsync(id, cancellationToken);
                return Ok(result);
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = $"Payment {id} not found" });
            }
        }

        /// <summary>
        /// POST /payment/{id}/legal-ownership
        /// 
        /// Establishes legal ownership for a payment.
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/legal-ownership")]
        [ProducesResponseType(typeof(PaymentFinalityResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<ActionResult<PaymentFinalityResult>> EstablishLegalOwnership(string id, [FromBody] LegalOwnershipEvent eventData, CancellationToken cancellationToken)
        {
            try
            {
                var result = await _paymentFinalityService.EstablishLegalOwnershipAsync(id, eventData, cancellationToken);
                return Ok(result);
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = $"Payment {id} not found" });
            }
        }

        #endregion

        #region Booking Instructions

        /// <summary>
        /// POST /payment/{id}/booking-instruction
        /// 
        /// Creates a booking instruction for a payment.
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/booking-instruction")]
        [ProducesResponseType(typeof(BookingInstructionEntity), StatusCodes.Status201Created)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        public async Task<ActionResult<BookingInstructionEntity>> CreateBookingInstruction(string id, [FromBody] CreateBookingInstructionRequest request, CancellationToken cancellationToken)
        {
            request.KoreId = id;
            var instruction = await _paymentFinalityService.CreateBookingInstructionAsync(request, cancellationToken);
            return CreatedAtAction(nameof(GetPayment), new { id }, instruction);
        }

        /// <summary>
        /// POST /payment/{id}/classify
        /// 
        /// Classifies a payment into a booking category.
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/classify")]
        [ProducesResponseType(typeof(BookingClassificationResult), StatusCodes.Status200OK)]
        public async Task<ActionResult<BookingClassificationResult>> ClassifyPayment(string id, [FromBody] ClassifyPaymentRequest request, CancellationToken cancellationToken)
        {
            request.KoreId = id;
            var result = await _bookingClassification.ClassifyPaymentAsync(request, cancellationToken);
            return Ok(result);
        }

        #endregion

        #region Reconciliation

        /// <summary>
        /// POST /payment/{id}/reconcile
        /// 
        /// Performs reconciliation for a payment.
        /// </summary>
        [Authorize(Policy = TransitionPolicy)]
        [HttpPost("{id}/reconcile")]
        [ProducesResponseType(typeof(ReconciliationRecordEntity), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<ActionResult<ReconciliationRecordEntity>> PerformReconciliation(string id, CancellationToken cancellationToken)
        {
            try
            {
                var record = await _paymentFinalityService.PerformReconciliationAsync(id, cancellationToken);
                return Ok(record);
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = $"Payment {id} not found" });
            }
        }

        /// <summary>
        /// GET /payment/{id}/reconciliation-records
        /// 
        /// Gets reconciliation records for a payment.
        /// </summary>
        [HttpGet("{id}/reconciliation-records")]
        [ProducesResponseType(typeof(IEnumerable<ReconciliationRecordEntity>), StatusCodes.Status200OK)]
        public async Task<ActionResult<IEnumerable<ReconciliationRecordEntity>>> GetReconciliationRecords(string id, CancellationToken cancellationToken)
        {
            var records = await _paymentFinalityService.GetReconciliationRecordsAsync(id, cancellationToken);
            return Ok(records);
        }

        /// <summary>
        /// GET /payment/reconciliation-exceptions
        /// 
        /// Gets all reconciliation exceptions (mismatches).
        /// </summary>
        [HttpGet("reconciliation-exceptions")]
        [ProducesResponseType(typeof(IEnumerable<ReconciliationRecordEntity>), StatusCodes.Status200OK)]
        public async Task<ActionResult<IEnumerable<ReconciliationRecordEntity>>> GetReconciliationExceptions([FromQuery] int limit = 100, CancellationToken cancellationToken = default)
        {
            var records = await _paymentFinalityService.GetReconciliationExceptionsAsync(limit, cancellationToken);
            return Ok(records);
        }

        #endregion

        #region Sentinel Monitoring

        /// <summary>
        /// GET /payment/{id}/settlement-status
        /// 
        /// Checks settlement status via Settlement Sentinel.
        /// </summary>
        [HttpGet("{id}/settlement-status")]
        [ProducesResponseType(typeof(SettlementCheckResult), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<ActionResult<SettlementCheckResult>> CheckSettlementStatus(string id, CancellationToken cancellationToken)
        {
            try
            {
                var result = await _settlementSentinel.CheckSettlementStatusAsync(id, cancellationToken);
                return Ok(result);
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = $"Payment {id} not found" });
            }
        }

        /// <summary>
        /// GET /payment/{id}/posting-status
        /// 
        /// Checks posting status via Posting Sentinel.
        /// </summary>
        [HttpGet("{id}/posting-status")]
        [ProducesResponseType(typeof(object), StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<ActionResult> CheckPostingStatus(string id, CancellationToken cancellationToken)
        {
            try
            {
                var glStatus = await _postingSentinel.CheckGLPostingStatusAsync(id, cancellationToken);
                var subledgerStatus = await _postingSentinel.CheckSubledgerPostingStatusAsync(id, cancellationToken);

                return Ok(new
                {
                    gl = glStatus,
                    subledger = subledgerStatus
                });
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new { error = $"Payment {id} not found" });
            }
        }

        #endregion

        #region Queries

        /// <summary>
        /// GET /payment/by-state/{state}
        /// 
        /// Gets payments by state.
        /// </summary>
        [HttpGet("by-state/{state}")]
        [ProducesResponseType(typeof(IEnumerable<PaymentFinalityEntity>), StatusCodes.Status200OK)]
        public async Task<ActionResult<IEnumerable<PaymentFinalityEntity>>> GetPaymentsByState(string state, [FromQuery] int limit = 100, CancellationToken cancellationToken = default)
        {
            var payments = await _paymentFinalityService.GetPaymentsByStateAsync(state, limit, cancellationToken);
            return Ok(payments);
        }

        /// <summary>
        /// GET /payment/pending
        /// 
        /// Gets payments that are not economically final.
        /// </summary>
        [HttpGet("pending")]
        [ProducesResponseType(typeof(IEnumerable<PaymentFinalityEntity>), StatusCodes.Status200OK)]
        public async Task<ActionResult<IEnumerable<PaymentFinalityEntity>>> GetPendingPayments([FromQuery] int limit = 100, CancellationToken cancellationToken = default)
        {
            var payments = await _paymentFinalityService.GetPendingPaymentsAsync(limit, cancellationToken);
            return Ok(payments);
        }

        /// <summary>
        /// GET /payment/sla-breached
        /// 
        /// Gets payments with SLA breaches.
        /// </summary>
        [HttpGet("sla-breached")]
        [ProducesResponseType(typeof(IEnumerable<PaymentFinalityEntity>), StatusCodes.Status200OK)]
        public async Task<ActionResult<IEnumerable<PaymentFinalityEntity>>> GetSlaBreachedPayments([FromQuery] int limit = 100, CancellationToken cancellationToken = default)
        {
            var payments = await _paymentFinalityService.GetSlaBreachedPaymentsAsync(limit, cancellationToken);
            return Ok(payments);
        }

        /// <summary>
        /// GET /payment/awaiting-settlement
        /// 
        /// Gets payments awaiting settlement confirmation.
        /// </summary>
        [HttpGet("awaiting-settlement")]
        [ProducesResponseType(typeof(IEnumerable<PaymentFinalityEntity>), StatusCodes.Status200OK)]
        public async Task<ActionResult<IEnumerable<PaymentFinalityEntity>>> GetAwaitingSettlement([FromQuery] int limit = 100, CancellationToken cancellationToken = default)
        {
            var payments = await _settlementSentinel.GetAwaitingSettlementAsync(limit, cancellationToken);
            return Ok(payments);
        }

        /// <summary>
        /// GET /payment/awaiting-gl-posting
        /// 
        /// Gets payments awaiting GL posting.
        /// </summary>
        [HttpGet("awaiting-gl-posting")]
        [ProducesResponseType(typeof(IEnumerable<PaymentFinalityEntity>), StatusCodes.Status200OK)]
        public async Task<ActionResult<IEnumerable<PaymentFinalityEntity>>> GetAwaitingGLPosting([FromQuery] int limit = 100, CancellationToken cancellationToken = default)
        {
            var payments = await _postingSentinel.GetAwaitingGLPostingAsync(limit, cancellationToken);
            return Ok(payments);
        }

        /// <summary>
        /// GET /payment/awaiting-subledger-posting
        /// 
        /// Gets payments awaiting sub-ledger posting.
        /// </summary>
        [HttpGet("awaiting-subledger-posting")]
        [ProducesResponseType(typeof(IEnumerable<PaymentFinalityEntity>), StatusCodes.Status200OK)]
        public async Task<ActionResult<IEnumerable<PaymentFinalityEntity>>> GetAwaitingSubledgerPosting([FromQuery] int limit = 100, CancellationToken cancellationToken = default)
        {
            var payments = await _postingSentinel.GetAwaitingSubledgerPostingAsync(limit, cancellationToken);
            return Ok(payments);
        }

        #endregion
    }
}
