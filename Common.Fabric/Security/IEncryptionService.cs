using System.Threading.Tasks;

namespace Common.Fabric.Security
{
    public interface IEncryptionService
    {
        Task<string> EncryptAsync(string plaintext);
        Task<string> DecryptAsync(string ciphertext);
        Task<bool> ValidateSignatureAsync(string signature);
        Task<string> GenerateHashAsync(string input);
        Task<string> CreateMerkleRootAsync(string[] transactions);
    }
}
