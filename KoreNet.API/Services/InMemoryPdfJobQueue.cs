using System.Collections.Concurrent;

namespace KoreNet.API.Services
{
    public class InMemoryPdfJobQueue : IPdfJobQueue
    {
        private readonly ConcurrentQueue<string> _queue = new ConcurrentQueue<string>();
        private readonly ConcurrentDictionary<string, byte> _set = new ConcurrentDictionary<string, byte>();

        public void Enqueue(string transferId)
        {
            if (_set.TryAdd(transferId, 1))
            {
                _queue.Enqueue(transferId);
            }
        }

        public bool TryDequeue(out string transferId)
        {
            if (_queue.TryDequeue(out transferId))
            {
                _set.TryRemove(transferId, out _);
                return true;
            }
            transferId = string.Empty;
            return false;
        }

        public bool IsQueued(string transferId)
        {
            return _set.ContainsKey(transferId);
        }
    }
}
