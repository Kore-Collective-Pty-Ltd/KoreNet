using KoreNet.EdgeNode.Models;
using KoreNet.EdgeNode.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.EdgeNode.Controllers;

[ApiController]
[Route("api/v1/edge/routing")]
[Authorize]
public sealed class RoutingController : ControllerBase
{
    private readonly IJurisdictionRouter _router;
    private readonly IPaymentRailRegistry _railRegistry;
    private readonly ICorridorManager _corridorManager;
    private readonly ILogger<RoutingController> _logger;

    public RoutingController(
        IJurisdictionRouter router,
        IPaymentRailRegistry railRegistry,
        ICorridorManager corridorManager,
        ILogger<RoutingController> logger)
    {
        _router = router;
        _railRegistry = railRegistry;
        _corridorManager = corridorManager;
        _logger = logger;
    }

    [HttpPost("resolve")]
    [Authorize(Policy = "BankOperator")]
    public async Task<ActionResult<RoutingDecision>> ResolveRoute([FromBody] TransactionRelayRequest request, CancellationToken ct)
    {
        var decision = await _router.RouteTransactionAsync(request, ct);

        if (!decision.JurisdictionCompliant)
        {
            _logger.LogWarning(
                "Non-compliant routing for {TxId}: {Reason}",
                request.TransactionId, decision.Reason);
        }

        return Ok(decision);
    }

    [HttpPost("resolve/countries")]
    [Authorize(Policy = "BankOperator")]
    public async Task<ActionResult<RoutingDecision>> ResolveByCountries([FromBody] CountryRoutingRequest request, CancellationToken ct)
    {
        var decision = await _router.RouteByCountriesAsync(
            request.SourceCountry, request.DestinationCountry,
            request.Currency, request.Amount, request.TransactionId, ct);
        return Ok(decision);
    }

    [HttpGet("jurisdiction/{swiftBic}")]
    public ActionResult<JurisdictionLookupResponse> LookupJurisdiction(string swiftBic)
    {
        var jurisdiction = _router.ResolveJurisdiction(swiftBic);
        var nodes = _router.GetNodesForJurisdiction(jurisdiction);

        return Ok(new JurisdictionLookupResponse
        {
            SwiftBic = swiftBic,
            Jurisdiction = jurisdiction,
            AvailableNodes = nodes
        });
    }

    [HttpGet("table")]
    public ActionResult<IReadOnlyList<RoutingTableEntry>> GetRoutingTable()
    {
        return Ok(_router.GetRoutingTable());
    }

    [HttpGet("corridors")]
    public ActionResult<IReadOnlyList<PaymentCorridor>> GetAllCorridors()
    {
        return Ok(_corridorManager.GetAllCorridors());
    }

    [HttpGet("corridors/{sourceCountry}/{destinationCountry}")]
    public ActionResult<PaymentCorridor> GetCorridor(string sourceCountry, string destinationCountry)
    {
        var corridor = _corridorManager.GetCorridor(
            sourceCountry.ToUpperInvariant(), destinationCountry.ToUpperInvariant());

        if (corridor is null)
            return NotFound($"No corridor defined for {sourceCountry} → {destinationCountry}");

        return Ok(corridor);
    }

    [HttpGet("corridors/from/{jurisdiction}")]
    public ActionResult<IReadOnlyList<PaymentCorridor>> GetCorridorsFrom(string jurisdiction)
    {
        return Ok(_corridorManager.GetCorridorsFromJurisdiction(jurisdiction.ToUpperInvariant()));
    }

    [HttpGet("corridors/to/{jurisdiction}")]
    public ActionResult<IReadOnlyList<PaymentCorridor>> GetCorridorsTo(string jurisdiction)
    {
        return Ok(_corridorManager.GetCorridorsToJurisdiction(jurisdiction.ToUpperInvariant()));
    }

    [HttpGet("rails")]
    public ActionResult<IReadOnlyList<PaymentRail>> GetAllRails()
    {
        return Ok(_railRegistry.GetAllRails());
    }

    [HttpGet("rails/{railCode}")]
    public ActionResult<PaymentRail> GetRail(string railCode)
    {
        var rail = _railRegistry.GetRail(railCode.ToUpperInvariant());
        if (rail is null)
            return NotFound($"Rail {railCode} not found");
        return Ok(rail);
    }

    [HttpGet("rails/jurisdiction/{jurisdiction}")]
    public ActionResult<IReadOnlyList<PaymentRail>> GetRailsForJurisdiction(string jurisdiction)
    {
        return Ok(_railRegistry.GetRailsForJurisdiction(jurisdiction.ToUpperInvariant()));
    }

    [HttpGet("rails/currency/{currency}")]
    public ActionResult<IReadOnlyList<PaymentRail>> GetRailsForCurrency(string currency)
    {
        return Ok(_railRegistry.GetRailsForCurrency(currency.ToUpperInvariant()));
    }

    [HttpGet("nodes/{jurisdiction}")]
    public ActionResult<IReadOnlyList<JurisdictionNode>> GetNodesForJurisdiction(string jurisdiction)
    {
        return Ok(_router.GetNodesForJurisdiction(jurisdiction.ToUpperInvariant()));
    }
}

public sealed record CountryRoutingRequest
{
    public required string TransactionId { get; init; }
    public required string SourceCountry { get; init; }
    public required string DestinationCountry { get; init; }
    public required string Currency { get; init; }
    public required decimal Amount { get; init; }
}

public sealed record JurisdictionLookupResponse
{
    public required string SwiftBic { get; init; }
    public required string Jurisdiction { get; init; }
    public IReadOnlyList<JurisdictionNode> AvailableNodes { get; init; } = [];
}
