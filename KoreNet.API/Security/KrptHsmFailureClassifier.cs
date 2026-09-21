using System.IO;
using System.Net.Http;
using System.Net.Sockets;
using KoreNet.Common.Krpt;

namespace KoreNet.API.Security;

/// <summary>
/// Attributes a failed in-process HSM operation to what the evidence actually shows.
///
/// Reaching the module is a precondition of using it, so "could not reach it" and "it failed"
/// are different claims, and only the second justifies KRPT.CRYPTO.HSM_FAILURE - a CRITICAL
/// trigger in a SECURITY-classified domain. korenet-api holds no access policy on the premium
/// vault today, so the overwhelmingly likely first production failure is a 403. Classifying that
/// as a hardware fault would be a fabricated signal, and the on-call response to a fabricated
/// hardware fault is to go looking for hardware that is fine.
///
/// HTTP 500 is therefore the ONLY status mapped to <see cref="KrptHsmFailureClass.ModuleFailure"/>:
/// the request was authenticated, routed and accepted, and the service failed while executing the
/// cryptographic operation. Everything else names something we got wrong or could not reach.
///
/// Deliberately free of Azure types. The evidence is a status code or a transport fault, and
/// keeping it that way lets the test project verify the attribution rule without taking on the
/// SDK - a caller holding a RequestFailedException passes its Status to
/// <see cref="TryClassifyResponse"/>, and an SDK credential failure is an authorization failure
/// the caller states directly.
/// </summary>
public static class KrptHsmFailureClassifier
{
    /// <summary>Returns false when the status is not attributable, so nothing is asserted from it.</summary>
    public static bool TryClassifyResponse(int status, out KrptHsmFailureClass failureClass, out string failureCode)
    {
        (failureClass, failureCode) = status switch
        {
            401 => (KrptHsmFailureClass.Authorization, "HSM_UNAUTHENTICATED"),
            403 => (KrptHsmFailureClass.Authorization, "HSM_FORBIDDEN"),

            400 => (KrptHsmFailureClass.Configuration, "HSM_BAD_REQUEST"),
            404 => (KrptHsmFailureClass.Configuration, "HSM_KEY_NOT_FOUND"),
            409 => (KrptHsmFailureClass.Configuration, "HSM_KEY_STATE_CONFLICT"),

            408 => (KrptHsmFailureClass.Connectivity, "HSM_REQUEST_TIMEOUT"),
            429 => (KrptHsmFailureClass.Connectivity, "HSM_THROTTLED"),
            502 or 503 or 504 => (KrptHsmFailureClass.Connectivity, "HSM_UNAVAILABLE"),

            // The SDK leaves Status at 0 when no response was ever received.
            0 => (KrptHsmFailureClass.Connectivity, "HSM_TRANSPORT_FAILURE"),

            500 => (KrptHsmFailureClass.ModuleFailure, "HSM_INTERNAL_ERROR"),

            _ => (KrptHsmFailureClass.None, string.Empty),
        };

        return failureClass != KrptHsmFailureClass.None;
    }

    /// <summary>
    /// Cancellation is the caller giving up rather than the module failing, so it stays
    /// unclassified and propagates as cancellation.
    /// </summary>
    public static bool TryClassifyTransport(Exception error, out KrptHsmFailureClass failureClass, out string failureCode)
    {
        ArgumentNullException.ThrowIfNull(error);

        (failureClass, failureCode) = error switch
        {
            OperationCanceledException => (KrptHsmFailureClass.None, string.Empty),
            HttpRequestException or SocketException or IOException or TimeoutException =>
                (KrptHsmFailureClass.Connectivity, "HSM_TRANSPORT_FAILURE"),
            _ => (KrptHsmFailureClass.None, string.Empty),
        };

        return failureClass != KrptHsmFailureClass.None;
    }
}
