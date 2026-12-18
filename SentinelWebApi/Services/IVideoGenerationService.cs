using System.Threading.Tasks;

namespace SentinelWebApi.Services;

public interface IVideoGenerationService
{
    Task<string> GeneratePersonaIntroVideoAsync(string jobId);
    Task<bool> IsVideoReadyAsync(string jobId);
    Task<string> GetVideoUrlAsync(string jobId);
}
