using System.Collections.Concurrent;
using System.Net;
using System.Text;

namespace KoreNet.Workspace.Host.Tests.TestInfrastructure;

internal sealed class LocalHttpCaptureServer : IAsyncDisposable
{
    private readonly HttpListener _listener;
    private readonly CancellationTokenSource _cts = new();
    private readonly Task _pumpTask;
    private readonly Func<HttpListenerRequest, (int StatusCode, string Body, string ContentType)> _responder;
    private readonly ConcurrentQueue<string> _capturedBodies = new();

    public LocalHttpCaptureServer(Func<HttpListenerRequest, (int StatusCode, string Body, string ContentType)> responder)
    {
        _responder = responder;

        var port = GetFreeTcpPort();
        BaseAddress = new Uri($"http://127.0.0.1:{port}/", UriKind.Absolute);

        _listener = new HttpListener();
        _listener.Prefixes.Add(BaseAddress.ToString());
        _listener.Start();

        _pumpTask = Task.Run(PumpAsync);
    }

    public Uri BaseAddress { get; }

    public IReadOnlyList<string> CapturedBodies => _capturedBodies.ToArray();

    private async Task PumpAsync()
    {
        while (!_cts.IsCancellationRequested)
        {
            HttpListenerContext context;
            try
            {
                context = await _listener.GetContextAsync();
            }
            catch (HttpListenerException)
            {
                break;
            }
            catch (ObjectDisposedException)
            {
                break;
            }

            try
            {
                using var reader = new StreamReader(context.Request.InputStream, context.Request.ContentEncoding ?? Encoding.UTF8);
                var requestBody = await reader.ReadToEndAsync();
                _capturedBodies.Enqueue(requestBody);

                var responseSpec = _responder(context.Request);
                var buffer = Encoding.UTF8.GetBytes(responseSpec.Body);

                context.Response.StatusCode = responseSpec.StatusCode;
                context.Response.ContentType = responseSpec.ContentType;
                context.Response.ContentLength64 = buffer.Length;
                await context.Response.OutputStream.WriteAsync(buffer, 0, buffer.Length);
                context.Response.Close();
            }
            catch
            {
                // Intentionally swallow within test server to avoid hanging tests;
                // assertions are performed by callers on captured requests/responses.
            }
        }
    }

    public async ValueTask DisposeAsync()
    {
        _cts.Cancel();
        _listener.Stop();
        _listener.Close();

        try
        {
            await _pumpTask;
        }
        catch
        {
            // Ignore teardown exceptions in tests.
        }

        _cts.Dispose();
    }

    private static int GetFreeTcpPort()
    {
        var listener = new System.Net.Sockets.TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        try
        {
            return ((IPEndPoint)listener.LocalEndpoint).Port;
        }
        finally
        {
            listener.Stop();
        }
    }
}