using KoreNet.Bankserv.SA.Application.Services;
using KoreNet.Bankserv.SA.Core.Enums;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Bankserv.SA.Host.Controllers;

[ApiController]
[Route("api/v1/bankserv/ingest")]
[Authorize]
public sealed class BankservIngestController : ControllerBase
{
    private readonly IBankservIngestService _service;
    private readonly ILogger<BankservIngestController> _logger;

    public BankservIngestController(IBankservIngestService service, ILogger<BankservIngestController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("file")]
    public async Task<IActionResult> IngestFile([FromBody] IngestFileDto dto, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "api";
        var file = await _service.IngestFileAsync(
            dto.TenantId, dto.FileName, dto.Checksum,
            dto.FileType, dto.FileSizeBytes, dto.EvidenceJson, actor, ct);
        return Ok(file);
    }

    [HttpPost("return")]
    public async Task<IActionResult> RecordReturn([FromBody] RecordReturnDto dto, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "api";
        var ret = await _service.RecordReturnAsync(
            dto.TenantId, dto.ReasonCode, dto.PayloadJson,
            dto.ItemId, dto.TransactionId, actor, ct);
        return Ok(ret);
    }

    [HttpPost("settlement")]
    public async Task<IActionResult> RecordSettlement([FromBody] RecordSettlementDto dto, CancellationToken ct)
    {
        var actor = User.Identity?.Name ?? "api";
        var conf = await _service.RecordSettlementAsync(
            dto.TenantId, dto.TransactionId, dto.SettlementTimestamp,
            dto.PayloadJson, dto.SettlementRef, actor, ct);
        return Ok(conf);
    }
}

public sealed record IngestFileDto(
    Guid TenantId,
    string FileName,
    string Checksum,
    BankservFileType FileType,
    long FileSizeBytes,
    string EvidenceJson);

public sealed record RecordReturnDto(
    Guid TenantId,
    string ReasonCode,
    string PayloadJson,
    Guid? ItemId,
    Guid? TransactionId);

public sealed record RecordSettlementDto(
    Guid TenantId,
    Guid TransactionId,
    DateTime SettlementTimestamp,
    string PayloadJson,
    string? SettlementRef);
