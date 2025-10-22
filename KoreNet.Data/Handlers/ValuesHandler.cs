using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using static Fabric.Data.Protos.FabricData;

namespace KoreNet.Data.Handlers
{
    public interface IValuesHandler
    {
        Task SetValueAsync(string key, string value, string owner);
        Task<string> GetValueAsync(string key, string owner);
    }
    public class ValuesHandler : IValuesHandler
    {
        private readonly FabricDataClient _client;
        public ValuesHandler(FabricDataClient client) => _client = client;

        public async Task SetValueAsync(string key, string value, string owner)
        {
            await _client.SetValueAsync(new SetValueRequest { Key = key, Value = value, Owner = owner });
        }
        public async Task<string> GetValueAsync(string key, string owner)
        {
            var rsp = await _client.GetValueAsync(new GetValueRequest { Key = key, Owner = owner });
            if (!rsp.Found) throw new KeyNotFoundException();
            return rsp.Value;
        }
    }
}
