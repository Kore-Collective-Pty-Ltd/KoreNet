"""Gate the LICK `validate/*` seals on a real verification result.

Each `validate/*` endpoint called ValidateLickSignatureAsync with an EMPTY
signature and then discarded the result, always returning status = "SEALED".
This makes the seal conditional on a verified signature and reports the
validation method the service actually used instead of a hardcoded claim.
"""

import re
import sys

PATH = r"C:\Code\KoreNet-LickSeal\KoreNet.API\Controllers\LickAuthController.cs"

VARIANTS = [
    "core", "advanced", "professional", "enterprise", "regulatory",
    "forensic", "omniversal", "universal", "master", "supreme",
]

raw = open(PATH, "rb").read()
assert not raw.startswith(b"\xef\xbb\xbf"), "unexpected BOM"
text = raw.decode("utf-8")
original = text


def rejoin(block: str, sep: str) -> str:
    return sep.join(block.split("\n"))


# ------------------------------------------------------------------ helper
# Replace the whole helper block with a detailed implementation plus a thin
# wrapper, so the 33 existing call sites keep their exact contract.
helper_pat = re.compile(
    r"        /// <summary>(\r\r?\n)"
    r"        /// Validates the LICK proof presented by the caller\.[\s\S]*?"
    r"            return null;\r?\r?\n        \}(\r\r?\n)")
hm = helper_pat.search(text)
if not hm:
    sys.exit("FAIL: helper block not found")
sep = hm.group(1)

NEW_HELPER = '''        /// <summary>
        /// Validates the LICK proof presented by the caller and returns the verification result.
        /// </summary>
        /// <param name="signerId">The claimed signer identity.</param>
        /// <param name="payload">The payload the caller signed.</param>
        /// <param name="signature">The LICK signature over <paramref name="payload"/>.</param>
        /// <param name="variant">The LICK variant being requested.</param>
        /// <returns>
        /// <c>Failure</c> is <c>null</c> and <c>Validation</c> is populated when the presented
        /// proof is cryptographically valid; otherwise <c>Failure</c> carries the error result.
        /// Authentication is never asserted without a verified signature.
        /// </returns>
        private async Task<(IActionResult? Failure, global::Common.Fabric.Services.LickValidationResult? Validation)> ValidateLickProofDetailedAsync(string? signerId, string? payload, string? signature, string variant)
        {
            if (string.IsNullOrWhiteSpace(signerId) ||
                string.IsNullOrWhiteSpace(payload) ||
                string.IsNullOrWhiteSpace(signature))
            {
                return (BadRequest(new
                {
                    success = false,
                    authenticated = false,
                    variant,
                    error = "lick_proof_required",
                    message = "SignerId, payload, and signature are required to authenticate."
                }), null);
            }

            if (_lickService is null)
            {
                return (StatusCode(503, new
                {
                    success = false,
                    authenticated = false,
                    variant,
                    error = "lick_service_unavailable",
                    message = "LICK signature validation is not configured; authentication cannot be established."
                }), null);
            }

            var validation = await _lickService.ValidateLickSignatureAsync(
                payload!,
                signature!,
                signerId!,
                HttpContext.RequestAborted);

            if (!validation.IsValid)
            {
                _logger.LogWarning("LICK authentication rejected for signer {SignerId} on variant {Variant}", signerId, variant);
                return (Unauthorized(new
                {
                    success = false,
                    authenticated = false,
                    variant,
                    signerId,
                    error = "invalid_lick_signature",
                    message = "The presented LICK signature could not be verified."
                }), null);
            }

            return (null, validation);
        }

        /// <summary>
        /// Validates the LICK proof presented by the caller.
        /// </summary>
        /// <param name="signerId">The claimed signer identity.</param>
        /// <param name="payload">The payload the caller signed.</param>
        /// <param name="signature">The LICK signature over <paramref name="payload"/>.</param>
        /// <param name="variant">The LICK variant being requested.</param>
        /// <returns>
        /// <c>null</c> when the presented proof is cryptographically valid; otherwise the
        /// error result to return to the caller.
        /// </returns>
        private async Task<IActionResult?> ValidateLickProofAsync(string? signerId, string? payload, string? signature, string variant)
        {
            var (failure, _) = await ValidateLickProofDetailedAsync(signerId, payload, signature, variant);
            return failure;
        }
'''

text = text[:hm.start()] + rejoin(NEW_HELPER, sep) + text[hm.end():]

# ------------------------------------------------------------ validate/* seals
replaced = 0
for v in VARIANTS:
    pat = re.compile(
        r"        public async Task<IActionResult> Validate_" + re.escape(v) +
        r"\(\[FromBody\] object request, CancellationToken ct\)(\r\r?\n)"
        r"        \{(\r\r?\n)"
        r"        var result = await _lickService\.ValidateLickSignatureAsync\(request\?\.ToString\(\) \?\? \"\", \"\", \""
        + re.escape(v) + r"\", ct\);(\r\r?\n)"
        r"        return Ok\(new \{ variant = \"" + re.escape(v) +
        r"\", status = \"SEALED\", hmac = \"SHA256\", timestamp = DateTime\.UtcNow \}\);(\r\r?\n)"
        r"        \}(\r\r?\n)")
    mm = pat.search(text)
    if not mm:
        sys.exit(f"FAIL: validate anchor not found for {v}")
    s = mm.group(1)
    new = rejoin(
        '        public async Task<IActionResult> Validate_' + v + '([FromBody] LickAuthRequest request, CancellationToken ct)\n'
        '        {\n'
        '            var (failure, validation) = await ValidateLickProofDetailedAsync(\n'
        '                request?.SignerId, request?.Payload, request?.Signature, "' + v + '");\n'
        '            if (failure is not null)\n'
        '            {\n'
        '                return failure;\n'
        '            }\n'
        '\n'
        '            return Ok(new\n'
        '            {\n'
        '                variant = "' + v + '",\n'
        '                status = "SEALED",\n'
        '                signerId = validation!.SignerId,\n'
        '                validationMethod = validation.ValidationMethod,\n'
        '                complianceLevel = validation.ComplianceLevel,\n'
        '                sealedAt = validation.ValidatedAt,\n'
        '                timestamp = DateTime.UtcNow\n'
        '            });\n'
        '        }\n', s)
    text = text[:mm.start()] + new + text[mm.end():]
    replaced += 1

assert replaced == 10, replaced
assert text != original
open(PATH, "wb").write(text.encode("utf-8"))
print(f"OK seals={replaced} bytes {len(original.encode('utf-8'))} -> {len(text.encode('utf-8'))}")
