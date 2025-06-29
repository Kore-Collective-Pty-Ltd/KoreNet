using System.Threading.Tasks;
using Fabric.Data.Protos;
namespace KoreNet.Data.Handlers
{
    public interface ISequenceHandler
    {
        Task<int> NextAsync(string type, string monthYear);
    }
    public class SequenceHandler : ISequenceHandler
    {
        private readonly FabricData.FabricDataClient _client;
        public SequenceHandler(FabricData.FabricDataClient client) => _client = client;

        public async Task<int> NextAsync(string type, string monthYear)
        {
            var rsp = await _client.NextSequenceAsync(new NextSeqRequest { Type = type, MonthYear = monthYear });
            return rsp.NextId;
        }
    }
}
