using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Infrastructure;
using KoreNet.API.Services.Sovereign;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Per-gate sovereign override signoff attestation (operational only [byte 0x9d] does not execute payments).
/// Requires X-KoreNet-Sovereign-Override or armed environment.
/// </summary>
[ApiController]
[Route("api/v1/sovereign/signoff")]
[Authorize]
public class SovereignSignoffOverrideController : ControllerBase
{
    private readonly ISovereignStackOverrideService _sovereignOverride;
    private readonly ISovereignSignoffOverrideService _signoffOverride;

    public SovereignSignoffOverrideController(
        ISovereignStackOverrideService sovereignOverride,
        ISovereignSignoffOverrideService signoffOverride)
    {
        _sovereignOverride = sovereignOverride;
        _signoffOverride = signoffOverride;
    }

    [HttpGet("status")]
    public IActionResult Status()
    {
        var overrideStatus = _sovereignOverride.Evaluate(HttpContext);
        return Ok(new
        {
            success = true,
            failGated = true,
            sovereignOverride = overrideStatus.Active,
            overrideStatus.Reason,
            overrideStatus.ArmedBy,
            authorityChain = overrideStatus.AuthorityChain,
            recordType = "SIGNOFF_OVERRIDE",
            armHint = "X-KoreNet-Sovereign-Override: 1 or KORENET_SOVEREIGN_STACK_OVERRIDE=1",
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpGet("matrix")]
    public IActionResult Matrix()
    {
        var overrideStatus = _sovereignOverride.Evaluate(HttpContext);
        var matrix = _signoffOverride.GetSignatureMatrix(overrideStatus.Active);
        return Ok(new
        {
            success = true,
            failGated = true,
            sovereignOverride = overrideStatus.Active,
            gates = matrix,
            boardNote = "Board column is N/A by design [byte 0x9d] no board-resolution gate in welcome pack or vault config",
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpGet("{subjectId}")]
    public async Task<IActionResult> ListForSubject(string subjectId, CancellationToken ct)
    {
        var records = await _signoffOverride.GetSignoffsForSubjectAsync(subjectId, ct);
        return Ok(new
        {
            success = true,
            failGated = true,
            subjectId,
            count = records.Count,
            signoffs = records,
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpGet("{subjectId}/{gateType}")]
    public async Task<IActionResult> GetGate(string subjectId, string gateType, CancellationToken ct)
    {
        var record = await _signoffOverride.GetSignoffAsync(subjectId, gateType, ct);
        if (record == null)
        {
            return SovereignFailGate.BadRequest(
                "SIGNOFF_NOT_FOUND",
                $"No override signoff for subject={subjectId} gate={gateType}");
        }

        return Ok(new { success = true, failGated = true, signoff = record });
    }

    [HttpPost("record")]
    public async Task<IActionResult> RecordSignoff(
        [FromBody] SovereignSignoffRecordRequest request,
        CancellationToken ct)
    {
        if (request == null)
        {
            return SovereignFailGate.BadRequest("MISSING_BODY", "Request body is required");
        }

        var correlationId = ResolveCorrelationId(request.CorrelationId);
        var enriched = new SovereignSignoffRecordRequest
        {
            GateType = request.GateType,
            SubjectId = request.SubjectId,
            CorrelationId = correlationId,
            AttestedBy = request.AttestedBy,
            Notes = request.Notes,
            Workstream = request.Workstream,
            Signatories = request.Signatories,
            OverrideSoftPass = request.OverrideSoftPass,
        };

        var result = await _signoffOverride.RecordSignoffAsync(enriched, HttpContext, ct);
        if (!result.Success)
        {
            return MapFail(result);
        }

        return Ok(new
        {
            success = true,
            failGated = true,
            signoff = result.Record,
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpPost("record-batch")]
    public async Task<IActionResult> RecordSignoffBatch(
        [FromBody] SovereignSignoffBatchRequest request,
        CancellationToken ct)
    {
        if (request?.Gates == null || request.Gates.Count == 0)
        {
            return SovereignFailGate.BadRequest("MISSING_GATES", "Gates[] is required");
        }

        var subjectId = (request.SubjectId ?? "").Trim();
        if (string.IsNullOrWhiteSpace(subjectId))
        {
            return SovereignFailGate.BadRequest("MISSING_SUBJECT_ID", "SubjectId is required");
        }

        var correlationId = ResolveCorrelationId(request.CorrelationId);
        var results = new List<object>();
        var failures = 0;

        foreach (var gate in request.Gates.Distinct(StringComparer.OrdinalIgnoreCase))
        {
            var single = new SovereignSignoffRecordRequest
            {
                GateType = gate,
                SubjectId = subjectId,
                CorrelationId = correlationId,
                AttestedBy = request.AttestedBy,
                Notes = request.Notes,
                Workstream = request.Workstream,
                Signatories = request.Signatories,
                OverrideSoftPass = request.OverrideSoftPass,
            };

            var result = await _signoffOverride.RecordSignoffAsync(single, HttpContext, ct);
            if (!result.Success)
            {
                failures++;
                results.Add(new { gateType = gate, success = false, failGate = result.FailGate, error = result.Error });
            }
            else
            {
                results.Add(new { gateType = gate, success = true, signatureRef = result.Record!.SignatureRef });
            }
        }

        if (failures > 0 && failures == request.Gates.Count)
        {
            return SovereignFailGate.Gateway("SIGNOFF_BATCH_ALL_FAILED", "All gate signoffs failed", new { results });
        }

        var gapDetails = await _signoffOverride.BuildGapDetailsAsync(subjectId, ct);

        return Ok(new
        {
            success = failures == 0,
            failGated = true,
            subjectId,
            correlationId,
            recorded = request.Gates.Count - failures,
            failed = failures,
            signoffGapDetails = gapDetails,
            results,
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    private string ResolveCorrelationId(string? fromBody)
    {
        if (!string.IsNullOrWhiteSpace(fromBody))
        {
            return fromBody.Trim();
        }

        if (Request.Headers.TryGetValue("X-Correlation-Id", out var header)
            && !string.IsNullOrWhiteSpace(header.FirstOrDefault()))
        {
            return header.First()!.Trim();
        }

        return $"SOV-SIGNOFF-{Guid.NewGuid().ToString("N")[..16].ToUpperInvariant()}";
    }

    private IActionResult MapFail(SovereignSignoffOverrideResult result)
    {
        var gate = result.FailGate ?? "SIGNOFF_OVERRIDE_FAILED";
        return gate switch
        {
            "SOVEREIGN_OVERRIDE_NOT_ARMED" => SovereignFailGate.ServiceUnavailable(gate, result.Error ?? ""),
            "BOARD_GATE_NOT_APPLICABLE" => SovereignFailGate.BadRequest(gate, result.Error ?? ""),
            _ => SovereignFailGate.BadRequest(gate, result.Error ?? ""),
        };
    }
}

public sealed class SovereignSignoffBatchRequest
{
    public required string SubjectId { get; init; }
    public required IReadOnlyList<string> Gates { get; init; }
    public string? CorrelationId { get; init; }
    public string? AttestedBy { get; init; }
    public string? Notes { get; init; }
    public string? Workstream { get; init; }
    public IReadOnlyList<string>? Signatories { get; init; }
    public bool OverrideSoftPass { get; init; }
}
