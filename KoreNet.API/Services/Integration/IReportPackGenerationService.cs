using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public interface IReportPackGenerationService
{
    Task<KIPReportPackResponse> GenerateKIPReportPackAsync(KIPReportPackRequest request, CancellationToken ct = default);
}
