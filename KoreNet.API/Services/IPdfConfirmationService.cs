using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IPdfConfirmationService
    {
        Task<string> GenerateMt103PdfAsync(Mt103Document doc, string refId, DateTime utcNow);
    }
}
