using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;

namespace KoreNet.API.Services.AbnAmro;

public interface IAbnAmroMtlsTransport
{
    Task<HttpResponseMessage> SendAsync(
        AbnAmroRail rail,
        AbnAmroCredentialSnapshot credentials,
        HttpRequestMessage request,
        CancellationToken cancellationToken = default);
}

public sealed class AbnAmroMtlsTransport : IAbnAmroMtlsTransport, IDisposable
{
    private readonly ConcurrentDictionary<string, ClientEntry> _clients = new(StringComparer.Ordinal);

    public Task<HttpResponseMessage> SendAsync(
        AbnAmroRail rail,
        AbnAmroCredentialSnapshot credentials,
        HttpRequestMessage request,
        CancellationToken cancellationToken = default)
    {
        var fingerprint = Convert.ToHexString(SHA256.HashData(
            Encoding.UTF8.GetBytes(credentials.TransportCertificateBase64?.Trim() ?? string.Empty)));
        var cacheKey = $"{rail}:{fingerprint}";
        var client = _clients.GetOrAdd(cacheKey, _ => CreateClient(credentials));
        return client.HttpClient.SendAsync(
            request,
            HttpCompletionOption.ResponseHeadersRead,
            cancellationToken);
    }

    public void Dispose()
    {
        foreach (var client in _clients.Values)
        {
            client.Dispose();
        }

        _clients.Clear();
    }

    private static ClientEntry CreateClient(AbnAmroCredentialSnapshot credentials)
    {
        var certificate = credentials.LoadTransportCertificate();
        var handler = new HttpClientHandler
        {
            CheckCertificateRevocationList = true,
            ClientCertificateOptions = ClientCertificateOption.Manual,
        };
        handler.ClientCertificates.Add(certificate);

        return new ClientEntry(
            new HttpClient(handler, disposeHandler: true)
            {
                Timeout = TimeSpan.FromSeconds(60),
            },
            certificate);
    }

    private sealed record ClientEntry(HttpClient HttpClient, X509Certificate2 Certificate) : IDisposable
    {
        public void Dispose()
        {
            HttpClient.Dispose();
            Certificate.Dispose();
        }
    }
}