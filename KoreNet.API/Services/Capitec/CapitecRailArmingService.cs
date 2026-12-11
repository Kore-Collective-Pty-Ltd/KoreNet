using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using global::Common.Fabric.Audit;
using KoreNet.API.Services;

namespace KoreNet.API.Services.Capitec;

public sealed class CapitecRailArmingService : ICapitecRailArmingService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<CapitecRailArmingService> _logger;
    private readonly IAuditTrail _auditTrail;

    public CapitecRailArmingService(
        IConfiguration configuration,
        ILogger<CapitecRailArmingService> logger,
        IAuditTrail auditTrail)
    {
        _configuration = configuration;
        _logger = logger;
        _auditTrail = auditTrail;
    }

    private static readonly Dictionary<CapitecRail, string> RailHosts = new()
    {
        [CapitecRail.Production] = "capitec.bank.korenet.cloud",
        [CapitecRail.Sandbox] = "sandbox.capitec.bank.korenet.cloud",
        [CapitecRail.H2H] = "capitec.bank.korenet.cloud",
    };

    /// <summary>Exact phrase required to ARM the production or H2H rail.</summary>
    public static string ArmConfirmationPhrase(CapitecRail rail) =>
        $"CONFIRM ARM CAPITEC {rail.ToString().ToUpperInvariant()} RAIL";

    public Task<CapitecRailArmingStatus> GetStatusAsync(CancellationToken cancellationToken = default) =>
        Task.FromResult(BuildStatus());

    private CapitecRailArmingStatus BuildStatus()
    {
        var rails = new List<CapitecRailState>();
        foreach (var rail in new[] { CapitecRail.Production, CapitecRail.Sandbox, CapitecRail.H2H })
        {
            rails.Add(new CapitecRailState
            {
                Rail = rail.ToString().ToLowerInvariant(),
                Host = RailHosts[rail],
                Configured = CapitecApiCredentialResolver.IsRailConfigured(_configuration, rail),
                Armed = CapitecApiCredentialResolver.ResolveRailArmed(_configuration, rail),
            });
        }

        return new CapitecRailArmingStatus
        {
            KeyVaultName = ResolveKeyVaultName(),
            Rails = rails.ToArray(),
        };
    }

    public async Task<CapitecRailArmingResult> SetArmedAsync(
        string rail,
        bool armed,
        string? confirmationPhrase,
        string? operatorEmail,
        string? correlationId,
        CancellationToken cancellationToken = default)
    {
        var cid = string.IsNullOrWhiteSpace(correlationId)
            ? $"CAP-ARM-{Guid.NewGuid():N}"[..24]
            : correlationId.Trim();

        if (!TryParseRail(rail, out var parsedRail))
        {
            return Fail(cid, rail, armed, "rail must be one of: production, sandbox, h2h.");
        }

        // Arming production/H2H is gated: exact phrase + credentials must be captured.
        if (armed && parsedRail != CapitecRail.Sandbox)
        {
            var required = ArmConfirmationPhrase(parsedRail);
            if (!string.Equals(confirmationPhrase?.Trim(), required, StringComparison.Ordinal))
            {
                await AuditAsync("CAPITEC_RAIL_ARM_REJECTED", cid, parsedRail, armed, operatorEmail, "bad-confirmation-phrase");
                return Fail(cid, parsedRail.ToString().ToLowerInvariant(), armed,
                    $"Arming the {parsedRail.ToString().ToLowerInvariant()} rail requires the exact confirmation phrase: {required}");
            }

            if (!CapitecApiCredentialResolver.IsRailConfigured(_configuration, parsedRail))
            {
                await AuditAsync("CAPITEC_RAIL_ARM_REJECTED", cid, parsedRail, armed, operatorEmail, "credentials-not-captured");
                return Fail(cid, parsedRail.ToString().ToLowerInvariant(), armed,
                    $"Cannot arm the {parsedRail.ToString().ToLowerInvariant()} rail: credentials are not captured (fail-closed).");
            }
        }

        var vaultName = ResolveKeyVaultName();
        var vaultUrl = _configuration["Azure:KeyVault:Url"] ?? $"https://{vaultName}.vault.azure.net";
        var secretName = $"{CapitecApiCredentialResolver.AliasPrefix(parsedRail)}-ARMED";

        try
        {
            var client = new SecretClient(new Uri(vaultUrl), global::Common.Fabric.Security.AzureCredentialFactory.Create());
            await client.SetSecretAsync(secretName, armed ? "true" : "false", cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Capitec rail arm-state write failed. CorrelationId={CorrelationId} Rail={Rail} Armed={Armed} Vault={Vault}",
                cid, parsedRail, armed, vaultName);
            return Fail(cid, parsedRail.ToString().ToLowerInvariant(), armed,
                "Failed to persist arm state to Key Vault. Check API managed identity RBAC on koreconfigsa.");
        }

        await AuditAsync("CAPITEC_RAIL_ARM_STATE_CHANGED", cid, parsedRail, armed, operatorEmail, armed ? "armed" : "disarmed");

        return new CapitecRailArmingResult
        {
            Success = true,
            CorrelationId = cid,
            Rail = parsedRail.ToString().ToLowerInvariant(),
            Armed = armed,
            Message = $"Capitec {parsedRail.ToString().ToLowerInvariant()} rail is now {(armed ? "ARMED" : "DISARMED")}.",
            Status = BuildStatus(),
        };
    }

    private async Task AuditAsync(string eventType, string cid, CapitecRail rail, bool armed, string? operatorEmail, string detail) =>
        await _auditTrail.LogAsync(eventType, new
        {
            correlationId = cid,
            rail = rail.ToString().ToLowerInvariant(),
            armed,
            detail,
            operatorEmail = operatorEmail ?? "portal",
            timestamp = DateTime.UtcNow,
        });

    private static CapitecRailArmingResult Fail(string cid, string rail, bool armed, string message) => new()
    {
        Success = false,
        CorrelationId = cid,
        Rail = rail,
        Armed = armed,
        Message = message,
    };

    private static bool TryParseRail(string? rail, out CapitecRail parsed)
    {
        switch (rail?.Trim().ToLowerInvariant())
        {
            case "production" or "prod": parsed = CapitecRail.Production; return true;
            case "sandbox" or "sbx": parsed = CapitecRail.Sandbox; return true;
            case "h2h" or "hosttohost" or "host-to-host": parsed = CapitecRail.H2H; return true;
            default: parsed = CapitecRail.Production; return false;
        }
    }

    private string ResolveKeyVaultName() =>
        _configuration["Azure:KeyVault:Name"]
        ?? _configuration["KeyVault:Name"]
        ?? "koreconfigsa";
}
