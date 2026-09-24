using System.Threading.Tasks;

namespace KoreNet.Services
{
    public interface ILickSignatureService
    {
        Task<string> GenerateLickSignature(string data, string authorizedBy);
        Task<bool> VerifyLickSignature(string signature, string authorizedBy);
    }
}
