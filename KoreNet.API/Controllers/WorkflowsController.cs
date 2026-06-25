extern alias FabricDataRef;

using global::Common.Fabric.Services;
using Fabric.Data.Protos;
using Grpc.Net.Client;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Net.Http;
using System.Net.Mime;
using System.Threading.Tasks;
using System.Threading;
using System;
using UCC.Module.Models;
using UCC.Module.Services;
using UllReq = KoreNet.API.Models.ULLBroadcastRequest;
using global::Common.Fabric.Audit;
using FabricDataClient = FabricDataRef::Fabric.Data.Protos.FabricData.FabricDataClient;
using FabricDataProtos = FabricDataRef::Fabric.Data.Protos;

using KoreNet.API.Helpers;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/workflows")]
    public class WorkflowsController : ControllerBase
    {
        private readonly IReleaseGuardService _guard;
        private readonly IVaultHandler _vaultHandler;
        private readonly IEscrowSettlementService _escrowSettlementService;
        private readonly IULLBroadcastService _ullBroadcastService;
        private readonly IUCCDeedService _uccDeedService;
        private readonly ITreasuryReservationService _treasuryReservationService;
        private readonly ILickSignatureService _lickSignatureService;
        private readonly IPdfConfirmationService _pdfConfirmationService;
        private readonly ILogger<WorkflowsController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly IAuditTrail _auditTrail;
        private readonly IReleaseWorkflowOrchestrator _releaseWorkflowOrchestrator;

        public WorkflowsController(IReleaseGuardService guard,
            IVaultHandler vaultHandler,
            IEscrowSettlementService escrowSettlementService,
            IULLBroadcastService ullBroadcastService,
            IUCCDeedService uccDeedService,
            ITreasuryReservationService treasuryReservationService,
            ILickSignatureService lickSignatureService,
            IPdfConfirmationService pdfConfirmationService,
            ILogger<WorkflowsController> logger,
            IAuditTrail auditTrail,
            IReleaseWorkflowOrchestrator releaseWorkflowOrchestrator,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _guard = guard;
            _vaultHandler = vaultHandler;
            _escrowSettlementService = escrowSettlementService;
            _ullBroadcastService = ullBroadcastService;
            _uccDeedService = uccDeedService;
            _treasuryReservationService = treasuryReservationService;
            _lickSignatureService = lickSignatureService;
            _pdfConfirmationService = pdfConfirmationService;
            _logger = logger;
            _auditTrail = auditTrail;
            _releaseWorkflowOrchestrator = releaseWorkflowOrchestrator;
        }

        public class ReleaseRequest
        {
            [Required] public string TargetId { get; set; } = "";
            [Required] public string Type { get; set; } = ""; // nostro | bridge | vault | escrow
            [Required] public string Currency { get; set; } = "";
            [Required] public decimal Amount { get; set; }
            public string? Uetr { get; set; }
            public string? Pid { get; set; }
            public string? IdempotencyKey { get; set; }
            public bool? SuperadminOverride { get; set; }
            public decimal? CurrentBalance { get; set; }
        }

        public class BatchReleaseRequest
        {
            [Required] public string ReleaseBatchId { get; set; } = "";
            [Required] public List<ReleaseRequest> Items { get; set; } = new();
            public string? IdempotencyKey { get; set; }
            public Dictionary<string, string>? PolicyFlags { get; set; }
            public bool? SuperadminOverride { get; set; }
        }

        public class WorkflowKipResyncRequest
        {
            [Required] public string Mode { get; set; } = "swift"; // swift|iso
            public string? BankStyle { get; set; }
            public DateTime? FromDate { get; set; }
            public DateTime? ToDate { get; set; }
            public string? IdempotencyKey { get; set; }
        }

        private static GrpcChannel CreateFabricChannel()
        {
            var endpoint = Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT");
            if (string.IsNullOrWhiteSpace(endpoint))
                endpoint = "http://fabric-grpc.korenet-prod.svc.cluster.local:50051";

            var handler = new SocketsHttpHandler
            {
                EnableMultipleHttp2Connections = true,
                PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5),
                KeepAlivePingDelay = TimeSpan.FromSeconds(60),
                KeepAlivePingTimeout = TimeSpan.FromSeconds(30)
            };

            if (endpoint.StartsWith("https://", StringComparison.OrdinalIgnoreCase))
            {
                handler.SslOptions = new System.Net.Security.SslClientAuthenticationOptions
                {
                    RemoteCertificateValidationCallback = (_, _, _, _) => true
                };
            }

            return GrpcChannel.ForAddress(endpoint, new GrpcChannelOptions
            {
                HttpHandler = handler,
                HttpVersion = new Version(2, 0),
                ThrowOperationCanceledOnCancellation = true
            });
        }

        /// <summary>
        /// Release.
        /// </summary>
        /// <param name="req">The req parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>

        /// <summary>
        /// Global Release.
        /// </summary>
        /// <param name="req">The req parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>

        // KIP resync endpoint moved to PaymentOpsController for DI resilience

        /// <summary>
        /// Absa Sovereign Escrow With Deed Broadcast.
        /// </summary>
        /// <param name="req">The req parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>

        public class AbsaSovereignEscrowWorkflowRequest
        {
            public string? VaultId { get; set; }
            public string BankAccountNumber { get; set; } = string.Empty;
            public string? BankName { get; set; }
            public string? AccountHolder { get; set; }
            public string? BranchCode { get; set; }
            public string? SwiftCode { get; set; }
            public decimal EscrowAmount { get; set; }
            public decimal DrawdownAmount { get; set; }
            public string Currency { get; set; } = "ZAR";
            public string? IdempotencyKey { get; set; }
        }

        public class AbsaSovereignEscrowWorkflowResult
        {
            public string OperationId { get; set; } = string.Empty;
            public string IdempotencyKey { get; set; } = string.Empty;
            public bool Success { get; set; }
            public string? Error { get; set; }
            public DateTime StartedAt { get; set; }
            public DateTime? CompletedAt { get; set; }
            public List<string> ExecutionSteps { get; set; } = new();
            public Dictionary<string, string> LickSignatures { get; set; } = new();
            public string VaultId { get; set; } = string.Empty;
            public string BankPairingId { get; set; } = string.Empty;
            public string TreasuryHoldId { get; set; } = string.Empty;
            public string ProofOfReservesHash { get; set; } = string.Empty;
            public string EscrowId { get; set; } = string.Empty;
            public string DeedId { get; set; } = string.Empty;
            public string PhaseABroadcastId { get; set; } = string.Empty;
            public string Uetr { get; set; } = string.Empty;
            public string BankInstructionReference { get; set; } = string.Empty;
            public string DrawdownUetr { get; set; } = string.Empty;
            public string PhaseBBroadcastId { get; set; } = string.Empty;
            public string KipPdfPath { get; set; } = string.Empty;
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
<<<<<<< HEAD
    [HttpPost("cross-integration/sync")]
=======
>>>>>>> origin/main
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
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
<<<<<<< HEAD
    [HttpPost("orchestrator/execute")]
=======
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

}
}
