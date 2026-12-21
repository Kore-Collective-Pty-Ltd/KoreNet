using System;
using System.Reflection;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services;

public sealed class FailgateServiceProxy : DispatchProxy
{
    private string _serviceName = "UnknownService";

    // NullLogger used intentionally — FailgateServiceProxy is a last-resort catch-all.
    // Prefer registering concrete Failgate* implementations (IntegrationServiceStubs.cs) which inject a real ILogger.
    private static readonly ILogger _log = Microsoft.Extensions.Logging.Abstractions.NullLogger.Instance;

    public static T Create<T>() where T : class
    {
        var proxy = Create<T, FailgateServiceProxy>();
        if (proxy is FailgateServiceProxy typedProxy)
        {
            typedProxy._serviceName = typeof(T).Name;
        }

        return proxy;
    }

    protected override object? Invoke(MethodInfo? targetMethod, object?[]? args)
    {
        var methodName = targetMethod?.Name ?? "UnknownMethod";
        _log.LogCritical("[FAILGATE] {ServiceName}.{MethodName} called but no concrete failgate implementation is registered. Service is not available in this deployment.",
            _serviceName, methodName);

        var exception = new InvalidOperationException(
            $"FAILGATE: {_serviceName}.{methodName} is not available in this deployment. Register a concrete Failgate* implementation in Program.cs.");

        var returnType = targetMethod?.ReturnType ?? typeof(void);

        if (returnType == typeof(void))
        {
            throw exception;
        }

        if (returnType == typeof(Task))
        {
            return Task.FromException(exception);
        }

        if (returnType.IsGenericType && returnType.GetGenericTypeDefinition() == typeof(Task<>))
        {
            var genericResultType = returnType.GetGenericArguments()[0];
            var fromExceptionMethod = typeof(Task)
                .GetMethod(nameof(Task.FromException), BindingFlags.Public | BindingFlags.Static, new[] { typeof(Exception) })
                ?.MakeGenericMethod(genericResultType);

            if (fromExceptionMethod is not null)
            {
                return fromExceptionMethod.Invoke(null, new object?[] { exception });
            }
        }

        if (returnType == typeof(ValueTask))
        {
            return new ValueTask(Task.FromException(exception));
        }

        if (returnType.IsGenericType && returnType.GetGenericTypeDefinition() == typeof(ValueTask<>))
        {
            var genericResultType = returnType.GetGenericArguments()[0];
            var fromExceptionMethod = typeof(Task)
                .GetMethod(nameof(Task.FromException), BindingFlags.Public | BindingFlags.Static, new[] { typeof(Exception) })
                ?.MakeGenericMethod(genericResultType);

            if (fromExceptionMethod is not null)
            {
                var failedTask = fromExceptionMethod.Invoke(null, new object?[] { exception });
                return Activator.CreateInstance(returnType, failedTask);
            }
        }

        throw exception;
    }
}