using System.Collections.Concurrent;

namespace KoreNet.API.Services
{
    public interface IPdfJobQueue
    {
        void Enqueue(string transferId);
        bool TryDequeue(out string transferId);
        bool IsQueued(string transferId);
    }
}
