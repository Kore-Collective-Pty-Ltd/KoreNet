using System.Text.Json;
using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Enums;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using QuestPDF.Fluent;
using QuestPDF.Infrastructure;
using Sentinel.Escalation.Module.Config;
using Sentinel.Escalation.Module.Data;
using Sentinel.Escalation.Module.Services;
using System.Security.Cryptography;

namespace Sentinel.Escalation.Module.Dashboard;

/// <summary>
/// Dashboard service for Sentinel escalation workflow.
/// Provides read-only views for OpsCockpit, BoardView, and RegulatorView.
/// RegulatorView is export-only.
/// </summary>
public sealed class SentinelDashboardService
{
    private readonly ILogger<SentinelDashboardService> _logger;
    private readonly SentinelDbContext _dbContext;
    private readonly IArtifactStorageService _storageService;
    private readonly DashboardSchemaConfig _dashboardSchema;
    private readonly TimeSpan _signedUrlExpiry = TimeSpan.FromMinutes(15);

    public SentinelDashboardService(
        ILogger<SentinelDashboardService> logger,
        SentinelDbContext dbContext,
        IArtifactStorageService storageService,
        SentinelConfigBundle config)
    {
        _logger = logger;
        _dbContext = dbContext;
        _storageService = storageService;
        _dashboardSchema = config.DashboardSchema;
    }

    /// <summary>
    /// Get dashboard view data.
    /// RegulatorView returns empty rows (export-only).
    /// </summary>
    public async Task<DashboardViewResponseDto> GetViewAsync(
        string viewName,
        int page,
        int pageSize,
        Dictionary<string, object>? filters = null,
        CancellationToken cancellationToken = default)
    {
        if (!_dashboardSchema.Views.TryGetValue(viewName, out var viewDef))
        {
            throw new ArgumentException($"Unknown view: {viewName}");
        }

        // RegulatorView is export-only - return empty rows
        if (viewDef.ExportOnly)
        {
            _logger.LogInformation("RegulatorView is export-only, returning empty rows");
            return new DashboardViewResponseDto
            {
                ViewName = viewName,
                Page = page,
                PageSize = pageSize,
                Total = 0,
                Rows = new List<DashboardRowDto>()
            };
        }

        return viewName switch
        {
            "OpsCockpit" => await GetOpsCockpitAsync(page, pageSize, filters, cancellationToken),
            "BoardView" => await GetBoardViewAsync(page, pageSize, filters, cancellationToken),
            _ => throw new ArgumentException($"Unknown view: {viewName}")
        };
    }

    /// <summary>
    /// Export dashboard view to PDF or CSV.
    /// </summary>
    public async Task<ExportResponseDto> ExportViewAsync(
        string viewName,
        ExportFormat format,
        Dictionary<string, object>? filters = null,
        CancellationToken cancellationToken = default)
    {
        if (!_dashboardSchema.Views.TryGetValue(viewName, out var viewDef))
        {
            throw new ArgumentException($"Unknown view: {viewName}");
        }

        _logger.LogInformation("Exporting {ViewName} as {Format}", viewName, format);

        // Get all data for export (no pagination)
        var data = viewName switch
        {
            "OpsCockpit" => await GetOpsCockpitDataAsync(filters, cancellationToken),
            "BoardView" => await GetBoardViewDataAsync(filters, cancellationToken),
            "RegulatorView" => await GetRegulatorViewDataAsync(filters, cancellationToken),
            _ => throw new ArgumentException($"Unknown view: {viewName}")
        };

        // Generate export file
        byte[] exportBytes;
        string contentType;
        string extension;

        if (format == ExportFormat.PDF)
        {
            exportBytes = GeneratePdfExport(viewName, data);
            contentType = "application/pdf";
            extension = "pdf";
        }
        else
        {
            exportBytes = GenerateCsvExport(viewName, data);
            contentType = "text/csv";
            extension = "csv";
        }

        // Compute hash
        var hash = ComputeSha256Hash(exportBytes);

        // Store export
        var timestamp = DateTimeOffset.UtcNow.ToString("yyyyMMddHHmmss");
        var fileName = $"exports/{viewName}_{timestamp}.{extension}";
        var uri = await _storageService.StoreArtifactAsync(fileName, exportBytes, contentType, cancellationToken);

        // Generate signed URL
        var signedUri = await _storageService.GenerateSignedUrlAsync(uri, _signedUrlExpiry, cancellationToken);

        return new ExportResponseDto
        {
            ExportId = $"EXP-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            ViewName = viewName,
            Format = format,
            Uri = signedUri,
            Sha256 = hash
        };
    }

    private async Task<DashboardViewResponseDto> GetOpsCockpitAsync(
        int page,
        int pageSize,
        Dictionary<string, object>? filters,
        CancellationToken cancellationToken)
    {
        var baseQuery = _dbContext.Cases
            .Where(c => !c.IsTerminal);
        
        baseQuery = ApplyFilters(baseQuery, filters);
        
        var query = baseQuery
            .OrderByDescending(c => c.CurrentTier)
            .ThenBy(c => c.SlaDeadlineAtUtc);

        var total = await query.CountAsync(cancellationToken);
        var cases = await query
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        var rows = cases.Select(c => new DashboardRowDto
        {
            Properties = new Dictionary<string, object?>
            {
                ["kore_id"] = c.KoreId,
                ["bank"] = c.Bank,
                ["amount"] = c.Amount,
                ["currency"] = c.Currency,
                ["current_tier"] = c.CurrentTier,
                ["current_state"] = c.CurrentState.ToString(),
                ["sla_deadline_utc"] = c.SlaDeadlineAtUtc.ToString("O"),
                ["sla_remaining_hours"] = Math.Max(0, (c.SlaDeadlineAtUtc - DateTimeOffset.UtcNow).TotalHours),
                ["is_overdue"] = c.SlaDeadlineAtUtc < DateTimeOffset.UtcNow,
                ["tier_entered_utc"] = c.TierEnteredAtUtc.ToString("O"),
                ["ack_status"] = c.AckStatus.ToString(),
                ["materiality"] = c.Materiality.ToString(),
                ["next_action"] = c.NextAction
            }
        }).ToList();

        return new DashboardViewResponseDto
        {
            ViewName = "OpsCockpit",
            Page = page,
            PageSize = pageSize,
            Total = total,
            Rows = rows
        };
    }

    private async Task<DashboardViewResponseDto> GetBoardViewAsync(
        int page,
        int pageSize,
        Dictionary<string, object>? filters,
        CancellationToken cancellationToken)
    {
        // Board view shows aggregated metrics and high-tier cases
        var baseQuery = _dbContext.Cases
            .Where(c => c.CurrentTier >= 3 || c.Materiality == Materiality.HIGH);
        
        baseQuery = ApplyFilters(baseQuery, filters);
        
        var query = baseQuery
            .OrderByDescending(c => c.CurrentTier)
            .ThenByDescending(c => c.Amount);

        var total = await query.CountAsync(cancellationToken);
        var cases = await query
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        var rows = cases.Select(c => new DashboardRowDto
        {
            Properties = new Dictionary<string, object?>
            {
                ["kore_id"] = c.KoreId,
                ["bank"] = c.Bank,
                ["exposure"] = $"{c.Currency} {c.Amount:N2}",
                ["tier"] = c.CurrentTier,
                ["state"] = c.CurrentState.ToString(),
                ["days_open"] = (DateTimeOffset.UtcNow - c.CreatedAtUtc).Days,
                ["materiality"] = c.Materiality.ToString(),
                ["risk_flags"] = c.RiskFlagsJson,
                ["last_response"] = c.LastResponseClassification?.ToString() ?? "NONE"
            }
        }).ToList();

        return new DashboardViewResponseDto
        {
            ViewName = "BoardView",
            Page = page,
            PageSize = pageSize,
            Total = total,
            Rows = rows
        };
    }

    private async Task<List<Dictionary<string, object?>>> GetOpsCockpitDataAsync(
        Dictionary<string, object>? filters,
        CancellationToken cancellationToken)
    {
        var baseQuery = _dbContext.Cases
            .Where(c => !c.IsTerminal);
        
        baseQuery = ApplyFilters(baseQuery, filters);
        
        var query = baseQuery
            .OrderByDescending(c => c.CurrentTier)
            .ThenBy(c => c.SlaDeadlineAtUtc);

        var cases = await query.ToListAsync(cancellationToken);

        return cases.Select(c => new Dictionary<string, object?>
        {
            ["kore_id"] = c.KoreId,
            ["correlation_id"] = c.CorrelationId,
            ["bank"] = c.Bank,
            ["swift_bic"] = c.SwiftBic,
            ["amount"] = c.Amount,
            ["currency"] = c.Currency,
            ["current_tier"] = c.CurrentTier,
            ["current_state"] = c.CurrentState.ToString(),
            ["sla_deadline_utc"] = c.SlaDeadlineAtUtc.ToString("O"),
            ["tier_entered_utc"] = c.TierEnteredAtUtc.ToString("O"),
            ["created_utc"] = c.CreatedAtUtc.ToString("O"),
            ["ack_status"] = c.AckStatus.ToString(),
            ["materiality"] = c.Materiality.ToString(),
            ["next_action"] = c.NextAction,
            ["ledger_hash"] = c.LedgerHashSha256
        }).ToList();
    }

    private async Task<List<Dictionary<string, object?>>> GetBoardViewDataAsync(
        Dictionary<string, object>? filters,
        CancellationToken cancellationToken)
    {
        var baseQuery = _dbContext.Cases
            .Where(c => c.CurrentTier >= 3 || c.Materiality == Materiality.HIGH);
        
        baseQuery = ApplyFilters(baseQuery, filters);
        
        var query = baseQuery
            .OrderByDescending(c => c.CurrentTier)
            .ThenByDescending(c => c.Amount);

        var cases = await query.ToListAsync(cancellationToken);

        return cases.Select(c => new Dictionary<string, object?>
        {
            ["kore_id"] = c.KoreId,
            ["bank"] = c.Bank,
            ["exposure_amount"] = c.Amount,
            ["exposure_currency"] = c.Currency,
            ["tier"] = c.CurrentTier,
            ["state"] = c.CurrentState.ToString(),
            ["days_open"] = (DateTimeOffset.UtcNow - c.CreatedAtUtc).Days,
            ["materiality"] = c.Materiality.ToString(),
            ["risk_flags"] = c.RiskFlagsJson,
            ["last_response"] = c.LastResponseClassification?.ToString()
        }).ToList();
    }

    private async Task<List<Dictionary<string, object?>>> GetRegulatorViewDataAsync(
        Dictionary<string, object>? filters,
        CancellationToken cancellationToken)
    {
        // Regulator view includes all cases at Tier 3+
        var query = _dbContext.Cases
            .Where(c => c.CurrentTier >= 3)
            .Include(c => c.Events)
            .OrderByDescending(c => c.CurrentTier)
            .ThenBy(c => c.CreatedAtUtc);

        var cases = await query.ToListAsync(cancellationToken);

        return cases.Select(c => new Dictionary<string, object?>
        {
            ["kore_id"] = c.KoreId,
            ["correlation_id"] = c.CorrelationId,
            ["uetr"] = c.Uetr,
            ["bank"] = c.Bank,
            ["swift_bic"] = c.SwiftBic,
            ["channel"] = c.Channel,
            ["amount"] = c.Amount,
            ["currency"] = c.Currency,
            ["value_date"] = c.ValueDate.ToString("yyyy-MM-dd"),
            ["posted_at_utc"] = c.PostedAtUtc.ToString("O"),
            ["ledger_hash_sha256"] = c.LedgerHashSha256,
            ["current_tier"] = c.CurrentTier,
            ["current_state"] = c.CurrentState.ToString(),
            ["tier_entered_utc"] = c.TierEnteredAtUtc.ToString("O"),
            ["sla_deadline_utc"] = c.SlaDeadlineAtUtc.ToString("O"),
            ["created_utc"] = c.CreatedAtUtc.ToString("O"),
            ["ack_status"] = c.AckStatus.ToString(),
            ["materiality"] = c.Materiality.ToString(),
            ["risk_flags"] = c.RiskFlagsJson,
            ["last_response_classification"] = c.LastResponseClassification?.ToString(),
            ["evidence_pack_uris"] = c.EvidencePackUrisJson,
            ["audit_hash_manifest_uri"] = c.AuditHashManifestUri,
            ["event_count"] = c.Events.Count,
            ["is_terminal"] = c.IsTerminal,
            ["closure_reason"] = c.ClosureReason
        }).ToList();
    }

    private static IQueryable<Data.Entities.SentinelCaseEntity> ApplyFilters(
        IQueryable<Data.Entities.SentinelCaseEntity> query,
        Dictionary<string, object>? filters)
    {
        if (filters == null || filters.Count == 0)
        {
            return query;
        }

        if (filters.TryGetValue("tier", out var tier) && tier is int tierValue)
        {
            query = query.Where(c => c.CurrentTier == tierValue);
        }

        if (filters.TryGetValue("bank", out var bank) && bank is string bankValue)
        {
            query = query.Where(c => c.Bank.Contains(bankValue));
        }

        if (filters.TryGetValue("currency", out var currency) && currency is string currencyValue)
        {
            query = query.Where(c => c.Currency == currencyValue);
        }

        if (filters.TryGetValue("materiality", out var materiality) && materiality is string materialityValue)
        {
            if (Enum.TryParse<Materiality>(materialityValue, out var mat))
            {
                query = query.Where(c => c.Materiality == mat);
            }
        }

        if (filters.TryGetValue("overdue", out var overdue) && overdue is bool overdueValue && overdueValue)
        {
            query = query.Where(c => c.SlaDeadlineAtUtc < DateTimeOffset.UtcNow);
        }

        return query;
    }

    private byte[] GeneratePdfExport(string viewName, List<Dictionary<string, object?>> data)
    {
        var document = QuestPDF.Fluent.Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(QuestPDF.Helpers.PageSizes.A4);
                page.PageColor(QuestPDF.Helpers.Colors.White);
                page.Margin(30);
                page.DefaultTextStyle(x => x.FontSize(8));

                page.Header().Column(column =>
                {
                    column.Item().Row(row =>
                    {
                        row.RelativeItem().Text("KORE COLLECTIVE").Bold().FontSize(14);
                        row.RelativeItem().AlignRight().Text($"Sentinel Dashboard Export - {viewName}").FontSize(10);
                    });
                    column.Item().Text($"Generated: {DateTimeOffset.UtcNow:yyyy-MM-dd HH:mm:ss UTC}").FontSize(8);
                    column.Item().PaddingVertical(5).LineHorizontal(1);
                });

                page.Content().Column(column =>
                {
                    column.Item().Text($"Total Records: {data.Count}").Bold();
                    column.Item().PaddingTop(10);

                    if (data.Count > 0)
                    {
                        var columns = data[0].Keys.ToList();

                        column.Item().Table(table =>
                        {
                            table.ColumnsDefinition(cols =>
                            {
                                foreach (var _ in columns)
                                {
                                    cols.RelativeColumn();
                                }
                            });

                            // Header row
                            foreach (var col in columns)
                            {
                                table.Cell().Border(0.5f).Background(QuestPDF.Helpers.Colors.Grey.Lighten3)
                                    .Padding(3).Text(col).Bold().FontSize(7);
                            }

                            // Data rows
                            foreach (var row in data.Take(500)) // Limit to 500 rows for PDF
                            {
                                foreach (var col in columns)
                                {
                                    var value = row.TryGetValue(col, out var v) ? v?.ToString() ?? "" : "";
                                    table.Cell().Border(0.5f).Padding(2).Text(value).FontSize(6);
                                }
                            }
                        });

                        if (data.Count > 500)
                        {
                            column.Item().PaddingTop(10).Text($"... and {data.Count - 500} more records (truncated for PDF)").Italic();
                        }
                    }
                });

                page.Footer().Row(row =>
                {
                    row.RelativeItem().Text($"View: {viewName}").FontSize(7);
                    row.RelativeItem().AlignCenter().Text(text =>
                    {
                        text.Span("Page ").FontSize(7);
                        text.CurrentPageNumber().FontSize(7);
                        text.Span(" of ").FontSize(7);
                        text.TotalPages().FontSize(7);
                    });
                    row.RelativeItem().AlignRight().Text("CONFIDENTIAL").FontSize(7);
                });
            });
        });

        return document.GeneratePdf();
    }

    private static byte[] GenerateCsvExport(string viewName, List<Dictionary<string, object?>> data)
    {
        if (data.Count == 0)
        {
            return System.Text.Encoding.UTF8.GetBytes("");
        }

        var sb = new System.Text.StringBuilder();
        var columns = data[0].Keys.ToList();

        // Header
        sb.AppendLine(string.Join(",", columns.Select(EscapeCsvField)));

        // Data rows
        foreach (var row in data)
        {
            var values = columns.Select(col =>
            {
                var value = row.TryGetValue(col, out var v) ? v?.ToString() ?? "" : "";
                return EscapeCsvField(value);
            });
            sb.AppendLine(string.Join(",", values));
        }

        return System.Text.Encoding.UTF8.GetBytes(sb.ToString());
    }

    private static string EscapeCsvField(string field)
    {
        if (field.Contains(',') || field.Contains('"') || field.Contains('\n'))
        {
            return $"\"{field.Replace("\"", "\"\"")}\"";
        }
        return field;
    }

    private static string ComputeSha256Hash(byte[] data)
    {
        var hash = System.Security.Cryptography.SHA256.HashData(data);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}
