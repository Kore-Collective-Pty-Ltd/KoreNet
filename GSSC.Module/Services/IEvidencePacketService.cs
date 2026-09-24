using GSSC.Module.Models;

namespace GSSC.Module.Services;

public interface IEvidencePacketService
{
    Task<EvidencePacketRecord> GeneratePacketAsync(string packetType, string triggerEvent, Dictionary<string, object> content);
    Task<EvidencePacketRecord?> GetPacketAsync(string packetId);
    Task<List<EvidencePacketRecord>> GetPacketsByTypeAsync(string packetType, int limit);
}
