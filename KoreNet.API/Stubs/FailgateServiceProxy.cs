using System;
using System.Reflection;
using System.Threading.Tasks;

namespace KoreNet.API.Services;

public sealed class FailgateServiceProxy : DispatchProxy
{
    private string _serviceName = "UnknownService";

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
        var exception = new InvalidOperationException(
            $"FAILGATE: {_serviceName} is not available in this deployment.");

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