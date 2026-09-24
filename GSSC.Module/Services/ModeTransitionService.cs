using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using GSSC.Module.Data;
using GSSC.Module.Entities;
using GSSC.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace GSSC.Module.Services;

public sealed class ModeTransitionService : IModeTransitionService
{
    private readonly GSSCDbContext _db;
    private readonly IEvidencePacketService _evidence;
    private readonly ISimulationContext _simCtx;
    private readonly ILogger<ModeTransitionService> _logger;

    public ModeTransitionService(GSSCDbContext db, IEvidencePacketService evidence, ISimulationContext simCtx, ILogger<ModeTransitionService> logger)
    {
        _db = db;
        _evidence = evidence;
        _simCtx = simCtx;
        _logger = logger;
    }

    public async Task<ModeSnapshot> GetCurrentModeAsync()
    {
        var isSimulation = _simCtx.IsSimulation;
        var latest = await _db.SystemicModes
            .Where(m => m.IsSimulation == isSimulation)
            .OrderByDescending(m => m.TransitionedAt)
            .FirstOrDefaultAsync();

        if (latest is null)
        {
            return new ModeSnapshot(
                "GSSC-MODE-INIT", "NORMAL", "", "System initialization",
                0, "SYSTEM", DateTime.UtcNow);
        }

        return new ModeSnapshot(
            latest.ModeId, latest.Mode, latest.PreviousMode,
            latest.TriggerReason, latest.SriAtTransition,
            latest.AuthorizedBy, latest.TransitionedAt);
    }

    public async Task<ModeSnapshot> TransitionModeAsync(StabilityMode targetMode, string reason, string authorizedBy, double currentSRI)
    {
        var current = await GetCurrentModeAsync();
        var targetModeStr = targetMode.ToString();

        if (current.Mode == targetModeStr)
            return current;

        var prefix = _simCtx.IsSimulation ? "SIM-MODE" : "GSSC-MODE";
        var modeId = $"{prefix}-{Guid.NewGuid():N}"[..30];
        var signature = ComputeSignature(modeId, targetModeStr, current.Mode, currentSRI);

        var evidenceContent = new Dictionary<string, object>
        {
            ["mode_transition"] = new { from = current.Mode, to = targetModeStr },
            ["sri_at_transition"] = currentSRI,
            ["reason"] = reason,
            ["authorized_by"] = authorizedBy,
            ["timestamp"] = DateTime.UtcNow.ToString("O")
        };

        var evidencePacket = await _evidence.GeneratePacketAsync(
            "MODE_TRANSITION", $"Mode change: {current.Mode} -> {targetModeStr}", evidenceContent);

        var notifications = new List<string> { "ops", "treasury", "compliance", "security" };

        var modeEntity = new SystemicMode
        {
            ModeId = modeId,
            Mode = targetModeStr,
            PreviousMode = current.Mode,
            TriggerReason = reason,
            SriAtTransition = currentSRI,
            AuthorizedBy = authorizedBy,
            Signature = signature,
            EvidencePacketId = evidencePacket.PacketId,
            NotificationsJson = JsonSerializer.Serialize(notifications),
            IsSimulation = _simCtx.IsSimulation,
            TransitionedAt = DateTime.UtcNow
        };

        _db.SystemicModes.Add(modeEntity);
        await _db.SaveChangesAsync();

        _logger.LogWarning("GSSC Mode transition: {From} -> {To} (SRI={SRI}, reason={Reason})",
            current.Mode, targetModeStr, currentSRI, reason);

        return new ModeSnapshot(
            modeId, targetModeStr, current.Mode, reason,
            currentSRI, authorizedBy, DateTime.UtcNow);
    }

    public async Task<ModeSnapshot> EvaluateAndTransitionAsync(double currentSRI)
    {
        var targetMode = DetermineTargetMode(currentSRI);
        var current = await GetCurrentModeAsync();

        if (current.Mode == targetMode.ToString())
            return current;

        return await TransitionModeAsync(
            targetMode,
            $"Automatic transition based on SRI={currentSRI:F2}",
            "GSSC_AUTO",
            currentSRI);
    }

    public async Task<List<ModeSnapshot>> GetModeHistoryAsync(int limit)
    {
        var modes = await _db.SystemicModes
            .Where(m => !m.IsSimulation)
            .OrderByDescending(m => m.TransitionedAt)
            .Take(limit)
            .ToListAsync();

        return modes.Select(m => new ModeSnapshot(
            m.ModeId, m.Mode, m.PreviousMode, m.TriggerReason,
            m.SriAtTransition, m.AuthorizedBy, m.TransitionedAt)).ToList();
    }

    public StabilityMode DetermineTargetMode(double sri) => sri switch
    {
        <= 30 => StabilityMode.NORMAL,
        <= 55 => StabilityMode.ELEVATED,
        <= 75 => StabilityMode.HIGH,
        _ => StabilityMode.CRITICAL
    };

    private static string ComputeSignature(string modeId, string targetMode, string previousMode, double sri)
    {
        var data = $"{modeId}:{targetMode}:{previousMode}:{sri}:{DateTime.UtcNow:O}";
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexStringLower(bytes);
    }
}
