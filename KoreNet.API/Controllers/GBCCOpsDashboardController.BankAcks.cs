using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

public partial class GBCCOpsDashboardController
{
    [HttpGet("bank-acks/pending")]
    [AllowAnonymous]
    public IActionResult GetPendingBankAcks()
    {
        var moduleEndpoint = ResolveGbccModuleEndpoint();
        var pending = new List<object>();
        var captured = new List<object>();

        var envAck = Environment.GetEnvironmentVariable("PAYROLL_STATUTORY_BANK_ACK");
        if (!string.IsNullOrWhiteSpace(envAck))
        {
            captured.Add(new
            {
                reference = envAck.Trim(),
                status = "ACK_CAPTURED",
                source = "ENV:PAYROLL_STATUTORY_BANK_ACK",
                acknowledgedBy = Environment.GetEnvironmentVariable("PAYROLL_STATUTORY_BANK_ACK_BY") ?? "OPERATOR"
            });
        }
        else
        {
            foreach (var path in StatutoryExecutionEvidencePaths())
            {
                if (!System.IO.File.Exists(path))
                    continue;

                try
                {
                    using var doc = JsonDocument.Parse(System.IO.File.ReadAllText(path));
                    var root = doc.RootElement;
                    if (!string.Equals(root.GetProperty("status").GetString(), "EXECUTED_LIVE_DISPATCH", StringComparison.OrdinalIgnoreCase))
                        continue;

                    var dispatch = root.TryGetProperty("dispatch", out var dispatchEl) ? dispatchEl : default;
                    var sars = dispatch.ValueKind == JsonValueKind.Object && dispatch.TryGetProperty("sars", out var sarsEl)
                        ? sarsEl
                        : default;
                    var reference = sars.ValueKind == JsonValueKind.Object && sars.TryGetProperty("reference", out var refEl)
                        ? refEl.GetString()
                        : root.TryGetProperty("correlationId", out var corrEl) ? corrEl.GetString() : path;

                    pending.Add(new
                    {
                        reference,
                        status = "PENDING_BANK_ACK",
                        amount = sars.ValueKind == JsonValueKind.Object && sars.TryGetProperty("amount", out var amtEl)
                            ? amtEl.GetString()
                            : null,
                        currency = "ZAR",
                        executionEvidence = path,
                        channel = "STANDARD_BANK_STATUTORY_EFT"
                    });
                }
                catch
                {
                    // skip malformed evidence
                }
            }
        }

        var status = captured.Count > 0 ? "BANK_ACK_CAPTURED"
            : pending.Count > 0 ? "PENDING_BANK_ACK"
            : "NO_PENDING_ACKS";

        return Ok(new
        {
            success = true,
            service = "GBCCOpsDashboard",
            status,
            pendingCount = pending.Count,
            pending = pending.Take(25),
            captured = captured.Take(25),
            moduleEndpoint = moduleEndpoint ?? "missing",
            timestamp = DateTime.UtcNow
        });
    }

    private static IEnumerable<string> StatutoryExecutionEvidencePaths()
    {
        var dataRoot = Environment.GetEnvironmentVariable("KORENET_DATA_PATH")
            ?? Path.Combine(Directory.GetCurrentDirectory());
        yield return Path.Combine(dataRoot, "evidence", "payroll-statutory-remittance", "execution-fleet-25.json");
        yield return Path.Combine(dataRoot, "evidence", "payroll-statutory-remittance", "execution-fleet-250.json");
    }

    private string? ResolveGbccModuleEndpoint()
    {
        foreach (var key in new[] { "GBCCOPSDASHBOARD_ENDPOINT", "GBCC_OPS_DASHBOARD_ENDPOINT", "GBCC_ENDPOINT" })
        {
            var value = Environment.GetEnvironmentVariable(key);
            if (!string.IsNullOrWhiteSpace(value))
                return value;
        }
        return null;
    }
}
