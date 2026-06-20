using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using GSSC.Module.Data;
using GSSC.Module.Entities;
using GSSC.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace GSSC.Module.Services;

public sealed class EvidencePacketService : IEvidencePacketService
{
    private readonly GSSCDbContext _db;
    private readonly ISimulationContext _simCtx;
    private readonly ILogger<EvidencePacketService> _logger;

    public EvidencePacketService(GSSCDbContext db, ISimulationContext simCtx, ILogger<EvidencePacketService> logger)
    {
        _db = db;
        _simCtx = simCtx;
        _logger = logger;
    }

    public async Task<EvidencePacketRecord> GeneratePacketAsync(string packetType, string triggerEvent, Dictionary<string, object> content)
    {
        var prefix = "GSSC-EVD";
        var packetId = $"{prefix}-{Guid.NewGuid():N}"[..30];
        var contentJson = JsonSerializer.Serialize(content);
        var contentHash = ComputeHash(contentJson);
        var signature = ComputeSignature(packetId, contentHash);

        var latestMode = await _db.SystemicModes
            .OrderByDescending(m => m.TransitionedAt)
            .FirstOrDefaultAsync();

        var latestSRI = await _db.SystemicIndices
            .OrderByDescending(i => i.ComputedAt)
            .FirstOrDefaultAsync();

        var packet = new SystemicEvidencePacket
        {
            PacketId = packetId,
            PacketType = packetType,
            TriggerEvent = triggerEvent,
            ContentJson = contentJson,
            ContentHash = contentHash,
            Signature = signature,
            ModeAtGeneration = latestMode?.Mode ?? "NORMAL",
            SriAtGeneration = latestSRI?.OverallScore ?? 0,
            GeneratedAt = DateTime.UtcNow,
            IsSimulation = false,
            RetainUntil = DateTime.UtcNow.AddDays(2555)
        };

        _db.SystemicEvidencePackets.Add(packet);
        await _db.SaveChangesAsync();

        _logger.LogInformation("Generated evidence packet {PacketId} type={Type} trigger={Trigger}",
            packetId, packetType, triggerEvent);

        return new EvidencePacketRecord(
            packetId, packetType, triggerEvent,
            packet.ModeAtGeneration, packet.SriAtGeneration, packet.GeneratedAt);
    }

    public async Task<EvidencePacketRecord?> GetPacketAsync(string packetId)
    {
        var packet = await _db.SystemicEvidencePackets
            .FirstOrDefaultAsync(p => p.PacketId == packetId);

        if (packet is null) return null;

        return new EvidencePacketRecord(
            packet.PacketId, packet.PacketType, packet.TriggerEvent,
            packet.ModeAtGeneration, packet.SriAtGeneration, packet.GeneratedAt);
    }

    public async Task<List<EvidencePacketRecord>> GetPacketsByTypeAsync(string packetType, int limit)
    {
        var packets = await _db.SystemicEvidencePackets
            .Where(p => p.PacketType == packetType && !p.IsSimulation)
            .OrderByDescending(p => p.GeneratedAt)
            .Take(limit)
            .ToListAsync();

        return packets.Select(p => new EvidencePacketRecord(
            p.PacketId, p.PacketType, p.TriggerEvent,
            p.ModeAtGeneration, p.SriAtGeneration, p.GeneratedAt)).ToList();
    }

    private static string ComputeHash(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexStringLower(bytes);
    }

    private static string ComputeSignature(string packetId, string contentHash)
    {
        var data = $"{packetId}:{contentHash}:{DateTime.UtcNow:O}";
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexStringLower(bytes);
    }
}
