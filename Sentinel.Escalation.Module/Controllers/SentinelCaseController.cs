using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Enums;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Escalation.Module.Data;
using Sentinel.Escalation.Module.Services;
using System.Text.Json;

namespace Sentinel.Escalation.Module.Controllers;

/// <summary>
/// API controller for Sentinel case queries.
/// Implements GET /sentinel/case/v1/{koreId}
/// </summary>
[ApiController]
[Route("sentinel/case/v1")]
public class SentinelCaseController : ControllerBase
{
    private readonly ILogger<SentinelCaseController> _logger;
    private readonly SentinelDbContext _dbContext;
    private readonly IArtifactStorageService _storageService;
    private readonly TimeSpan _signedUrlExpiry = TimeSpan.FromMinutes(15);

    public SentinelCaseController(
        ILogger<SentinelCaseController> logger,
        SentinelDbContext dbContext,
        IArtifactStorageService storageService)
    {
        _logger = logger;
        _dbContext = dbContext;
        _storageService = storageService;
    }

    /// <summary>
    /// Get case details by KoreId.
    /// </summary>
    [HttpGet("{koreId}")]
    [ProducesResponseType(typeof(SentinelCaseDto), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetCase(
        [FromRoute] string koreId,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Getting case: {KoreId}", koreId);

        var caseEntity = await _dbContext.Cases
            .FirstOrDefaultAsync(c => c.KoreId == koreId, cancellationToken);

        if (caseEntity == null)
        {
            return NotFound();
        }

        // Generate signed URLs for evidence packs
        var evidenceUris = JsonSerializer.Deserialize<List<string>>(caseEntity.EvidencePackUrisJson) ?? new List<string>();
        var signedEvidenceUris = new List<string>();
        foreach (var uri in evidenceUris)
        {
            try
            {
                var signedUri = await _storageService.GenerateSignedUrlAsync(uri, _signedUrlExpiry, cancellationToken);
                signedEvidenceUris.Add(signedUri);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to generate signed URL for {Uri}", uri);
                signedEvidenceUris.Add(uri);
            }
        }

        // Generate signed URL for audit hash manifest
        string? signedManifestUri = null;
        if (!string.IsNullOrEmpty(caseEntity.AuditHashManifestUri))
        {
            try
            {
                signedManifestUri = await _storageService.GenerateSignedUrlAsync(
                    caseEntity.AuditHashManifestUri, _signedUrlExpiry, cancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to generate signed URL for manifest {Uri}", caseEntity.AuditHashManifestUri);
                signedManifestUri = caseEntity.AuditHashManifestUri;
            }
        }

        var dto = new SentinelCaseDto
        {
            KoreId = caseEntity.KoreId,
            State = caseEntity.CurrentState,
            Tier = caseEntity.CurrentTier,
            TierEnteredAtUtc = caseEntity.TierEnteredAtUtc,
            SlaDeadlineAtUtc = caseEntity.SlaDeadlineAtUtc,
            NextAction = caseEntity.NextAction,
            Owner = caseEntity.Owner,
            EvidencePackUris = signedEvidenceUris,
            AuditHashManifestUri = signedManifestUri
        };

        return Ok(dto);
    }
}
