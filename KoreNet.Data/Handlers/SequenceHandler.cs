extern alias FabricDataProtos;
using System.Threading.Tasks;
using FabricDataProtos::Fabric.Data.Protos;
using FabricDataClient = FabricDataProtos::Fabric.Data.Protos.FabricData.FabricDataClient;

namespace KoreNet.Data.Handlers
{
    public interface ISequenceHandler
    {
        Task<int> NextAsync(string type, string monthYear);
    }
    public class SequenceHandler : ISequenceHandler
    {
        private readonly FabricDataClient _client;
        public SequenceHandler(FabricDataClient client) => _client = client;

        public async Task<int> NextAsync(string type, string monthYear)
        {
            var sequenceName = $"{type}_{monthYear}";
            var rsp = await _client.NextSeqAsync(new NextSeqRequest { SequenceName = sequenceName });
            return (int)rsp.NextValue;
        }
    }
}
