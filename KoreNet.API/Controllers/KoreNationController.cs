using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Configuration;
using Grpc.Net.Client;
using System;
using System.Security.Claims;
using System.Threading;
using System.Threading.Tasks;
using KN = KoreNation.Module;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class KoreNationController : ControllerBase
        {
        private readonly ILogger<KoreNationController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly IConfiguration _configuration;
        private readonly string _koreNationGrpcEndpoint;
        public KoreNationController(
        ILogger<KoreNationController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
        IConfiguration configuration)
        {
            _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _configuration = configuration;
        _koreNationGrpcEndpoint = configuration["KoreNation:GrpcEndpoint"] ?? "http://korenation.default.svc.cluster.local:50051";
        }

        private static readonly System.Collections.Concurrent.ConcurrentDictionary<string, GrpcChannel> Channels = new();

        private KN.KoreNationService.KoreNationServiceClient CreateNationClient()
            => new(Channels.GetOrAdd(_koreNationGrpcEndpoint, GrpcChannel.ForAddress));
        /// <summary>
        /// Get Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        public async Task<IActionResult> GetStatus(CancellationToken ct = default)
        {
            var client = CreateNationClient();
            var status = await client.GetOmniversalStatusAsync(new KN.OmniversalStatusRequest(), cancellationToken: ct);
            return Ok(new { success = status.IsOperational, module = "KoreNation", mode = status.Mode, version = status.Version, capabilities = status.Capabilities, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Register Citizen.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("citizen/register")]
        public async Task<IActionResult> RegisterCitizen([FromBody] CitizenRegisterRequest request, CancellationToken ct = default)
        {
            var client = CreateNationClient();
            var result = await client.RegisterCitizenAsync(new KN.RegisterCitizenRequest
            {
                FullName = request.Name,
                Email = request.Email ?? string.Empty,
                Jurisdiction = request.Jurisdiction ?? string.Empty
            }, cancellationToken: ct);
            if (!result.Success)
                return BadRequest(new { success = false, error = result.ErrorMessage });
            return Ok(new { success = true, citizenId = result.CitizenId, koreId = result.KoreId, name = result.FullName, status = result.CitizenshipStatus, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Get Citizen.
        /// </summary>
        /// <param name="citizenId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("citizen/{citizenId}")]
        public async Task<IActionResult> GetCitizen(string citizenId, CancellationToken ct = default)
        {
            var client = CreateNationClient();
            try
            {
                var profile = await client.GetCitizenProfileAsync(new KN.GetCitizenProfileRequest { CitizenId = citizenId }, cancellationToken: ct);
                return Ok(new { success = true, citizenId = profile.CitizenId, koreId = profile.KoreId, name = profile.FullName, status = profile.CitizenshipStatus, clearanceLevel = profile.ClearanceLevel, timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Grpc.Core.RpcException ex) when (ex.StatusCode == Grpc.Core.StatusCode.NotFound)
            {
                return NotFound(new { success = false, error = "Citizen not found" });
            }
        }
        /// <summary>
        /// Create Proposal.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("proposal")]
        public async Task<IActionResult> CreateProposal([FromBody] ProposalRequest request, CancellationToken ct = default)
        {
            var client = CreateNationClient();
            var proposerId = User.FindFirstValue(ClaimTypes.NameIdentifier) ?? User.Identity?.Name ?? "UNKNOWN";
            var result = await client.CreateGovernanceProposalAsync(new KN.CreateGovernanceProposalRequest
            {
                Title = request.Title,
                Description = request.Description ?? string.Empty,
                ProposalType = "GENERAL",
                ProposerId = proposerId
            }, cancellationToken: ct);
            if (!result.Success)
                return BadRequest(new { success = false, error = result.ErrorMessage });
            return Ok(new { success = true, proposalId = result.ProposalId, title = result.Title, status = result.Status, votingOpen = result.Status == "OPEN", timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Vote.
        /// </summary>
        /// <param name="proposalId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("proposal/{proposalId}/vote")]
        public async Task<IActionResult> Vote(string proposalId, [FromBody] VoteRequest request, CancellationToken ct = default)
        {
            var client = CreateNationClient();
            var voterId = User.FindFirstValue(ClaimTypes.NameIdentifier) ?? User.Identity?.Name ?? "UNKNOWN";
            var result = await client.VoteOnProposalAsync(new KN.VoteOnProposalRequest
            {
                ProposalId = proposalId,
                VoterId = voterId,
                VoteFor = !string.Equals(request.Vote, "NO", StringComparison.OrdinalIgnoreCase)
            }, cancellationToken: ct);
            if (!result.Success)
                return BadRequest(new { success = false, error = result.ErrorMessage });
            return Ok(new { success = true, proposalId, vote = request.Vote, voteId = result.VoteId, recorded = true, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Get Treasury.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("treasury")]
        public IActionResult GetTreasury() => StatusCode(503, new { success = false, error = "KoreNation treasury is not backed by a treasury service; no balance can be reported" });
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => KoreNet.API.Helpers.LiveHealthResponses.Metrics(this, "KoreNation");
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KoreNation-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KoreNation", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KoreNation",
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
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "KoreNation",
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
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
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
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
}
    public class CitizenRegisterRequest { public string Name { get; set; } = string.Empty; public string? Email { get; set; } public string? Jurisdiction { get; set; } }
    public class ProposalRequest { public string Title { get; set; } = string.Empty; public string? Description { get; set; } }
    public class VoteRequest { public string Vote { get; set; } = "YES"; }
}
