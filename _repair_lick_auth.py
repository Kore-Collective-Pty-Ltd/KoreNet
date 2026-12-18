"""Byte-exact repair of the LICK authentication surface.

The file uses corrupted CRCRLF ("\r\r\n") line endings with no BOM, so every
inserted fragment reuses the separator captured from the surrounding text
instead of assuming "\n".
"""

import re
import sys

PATH = r"C:\Code\KoreNet-LickTruth\KoreNet.API\Controllers\LickAuthController.cs"

raw = open(PATH, "rb").read()
assert not raw.startswith(b"\xef\xbb\xbf"), "unexpected BOM"
text = raw.decode("utf-8")
original = text

# The 31 uniform "*/authenticate" endpoints, keyed by method name -> variant label.
AUTH_METHODS = [
    ("Authenticate", "standard"),
    ("UvAuthenticate", "uv"),
    ("OmniViewAuthenticate", "omni-view"),
    ("OmegaCelestialAuthenticate", "omega-celestial"),
    ("OmegaUltraSovereignAuthenticate", "omega-ultra-sovereign"),
    ("QuantumSovereignAuthenticate", "quantum-sovereign"),
    ("PrimeInfinityAuthenticate", "prime-infinity"),
    ("PrimevalGrandmasterAuthenticate", "primeval-grandmaster"),
    ("GenesisAuthenticate", "genesis"),
    ("TranscendentalAuthenticate", "transcendental"),
    ("MilitaryAuthenticate", "military"),
    ("GlobalAuditAuthenticate", "global-audit"),
    ("PassportAuthenticate", "passport"),
    ("NoVisionAuthenticate", "novision"),
    ("WorldExpertAuthenticate", "world-expert"),
    ("SymbolicAuthenticate", "symbolic"),
    ("UltraAuthenticate", "ultra"),
    ("SovereignAuthenticate", "sovereign"),
    ("QuantumAuthenticate", "quantum"),
    ("AuditAuthenticate", "audit"),
    ("InfinityAuthenticate", "infinity"),
    ("InfiniteAuthenticate", "infinite"),
    ("CelestialAuthenticate", "celestial"),
    ("OmegaAuthenticate", "omega"),
    ("PrimeAuthenticate", "prime"),
    ("CelestialQuantumSovereignAuthenticate", "celestial-quantum-sovereign"),
    ("WorldExpertPrimevalGrandmasterMilitaryAuthenticate",
     "world-expert-primeval-grandmaster-military"),
    ("OmegaPrimeInfinityCelestialTranscendentalAuthenticate",
     "omega-prime-infinity-celestial-transcendental"),
    ("ApexAuthenticate", "apex"),
    ("GlobalAuthenticate", "global"),
    ("FullSpectrumAuthenticate", "full-spectrum"),
]

HELPER = '''
        /// <summary>
        /// Validates the LICK proof presented by the caller.
        /// </summary>
        /// <param name="signerId">The claimed signer identity.</param>
        /// <param name="payload">The payload the caller signed.</param>
        /// <param name="signature">The LICK signature over <paramref name="payload"/>.</param>
        /// <param name="variant">The LICK variant being requested.</param>
        /// <returns>
        /// <c>null</c> when the presented proof is cryptographically valid; otherwise the
        /// error result to return to the caller. Authentication is never asserted without
        /// a verified signature.
        /// </returns>
        private async Task<IActionResult?> ValidateLickProofAsync(string? signerId, string? payload, string? signature, string variant)
        {
            if (string.IsNullOrWhiteSpace(signerId) ||
                string.IsNullOrWhiteSpace(payload) ||
                string.IsNullOrWhiteSpace(signature))
            {
                return BadRequest(new
                {
                    success = false,
                    authenticated = false,
                    variant,
                    error = "lick_proof_required",
                    message = "SignerId, payload, and signature are required to authenticate."
                });
            }

            if (_lickService is null)
            {
                return StatusCode(503, new
                {
                    success = false,
                    authenticated = false,
                    variant,
                    error = "lick_service_unavailable",
                    message = "LICK signature validation is not configured; authentication cannot be established."
                });
            }

            var validation = await _lickService.ValidateLickSignatureAsync(
                payload!,
                signature!,
                signerId!,
                HttpContext.RequestAborted);

            if (!validation.IsValid)
            {
                _logger.LogWarning("LICK authentication rejected for signer {SignerId} on variant {Variant}", signerId, variant);
                return Unauthorized(new
                {
                    success = false,
                    authenticated = false,
                    variant,
                    signerId,
                    error = "invalid_lick_signature",
                    message = "The presented LICK signature could not be verified."
                });
            }

            return null;
        }
'''


def rejoin(block: str, sep: str) -> str:
    """Render a helper block using the file's own line separator."""
    return sep.join(block.split("\n"))


# ---------------------------------------------------------------- helper
ctor = re.compile(
    r"(            _lickService = lickService;(\r\r?\n)        \}(\r\r?\n))")
m = ctor.search(text)
if not m:
    sys.exit("FAIL: constructor anchor not found")
sep = m.group(2)
text = text[:m.end()] + rejoin(HELPER, sep) + text[m.end():]

# ---------------------------------------------------------------- 31 guards
guarded = 0
for name, variant in AUTH_METHODS:
    pat = re.compile(
        r"(public async Task<IActionResult> " + re.escape(name) +
        r"\(\[FromBody\] LickAuthRequest request\)(\r\r?\n)        \{(\r\r?\n))")
    mm = pat.search(text)
    if not mm:
        sys.exit(f"FAIL: guard anchor not found for {name}")
    s2 = mm.group(2)
    guard = rejoin(
        '            var lickProofFailure = await ValidateLickProofAsync(\n'
        '                request?.SignerId, request?.Payload, request?.Signature, "' + variant + '");\n'
        '            if (lickProofFailure is not null)\n'
        '            {\n'
        '                return lickProofFailure;\n'
        '            }\n'
        '\n', s2)
    text = text[:mm.end()] + guard + text[mm.end():]
    guarded += 1

# ------------------------------------------------- MultiVariantAuthRequest DTO
dto = re.compile(
    r"(        public string\[\] Variants \{ get; set; \} = Array\.Empty<string>\(\);(\r\r?\n)"
    r"        public string SignerId \{ get; set; \} = string\.Empty;(\r\r?\n))")
md = dto.search(text)
if not md:
    sys.exit("FAIL: MultiVariantAuthRequest anchor not found")
s3 = md.group(2)
text = text[:md.end()] + rejoin(
    '        public string? Payload { get; set; }\n'
    '        public string? Signature { get; set; }\n', s3) + text[md.end():]

# ------------------------------------------------------------ MultiVariantAuth
mv_old = re.compile(
    r"        public async Task<IActionResult> MultiVariantAuth\(\[FromBody\] MultiVariantAuthRequest request\)(\r\r?\n)"
    r"        \{(\r\r?\n)"
    r"            var results = new List<object>\(\);(\r\r?\n)")
mv = mv_old.search(text)
if not mv:
    sys.exit("FAIL: MultiVariantAuth anchor not found")
s4 = mv.group(1)
insert = rejoin(
    '            var lickProofFailure = await ValidateLickProofAsync(\n'
    '                request?.SignerId, request?.Payload, request?.Signature, "multi-variant");\n'
    '            if (lickProofFailure is not null)\n'
    '            {\n'
    '                return lickProofFailure;\n'
    '            }\n'
    '\n', s4)
# insert immediately after the opening brace line, before "var results"
brace_end = mv.start(3)
text = text[:brace_end] + insert + text[brace_end:]

# ------------------------------------------------------------ LickAuthenticate
la_old_pat = re.compile(
    r"        public async Task<IActionResult> LickAuthenticate\(\[FromBody\] object request, CancellationToken ct = default\)(\r\r?\n)"
    r"        \{(\r\r?\n)"
    r"            var payload = System\.Text\.Json\.JsonSerializer\.Serialize\(request \?\? new \{ \}\);(\r\r?\n)"
    r"            var lickResult = await _lickService\.GenerateLickSignatureAsync\(payload, \"LickAuth-sovereign\", ct\);(\r\r?\n)"
    r"            var keyRotation = await _lickService\.RotateLickKeysAsync\(\"LickAuth\", ct\);(\r\r?\n)"
    r"            return Ok\(new(\r\r?\n)"
    r"            \{(\r\r?\n)"
    r"                authenticated = true,(\r\r?\n)"
    r"                variants = global::Common\.Fabric\.Services\.UniversalLickService\.SupportedVariants\.Count,(\r\r?\n)"
    r"                signature = lickResult\.Signature,(\r\r?\n)"
    r"                signerId = lickResult\.SignerId,(\r\r?\n)"
    r"                algorithm = lickResult\.SignatureAlgorithm,(\r\r?\n)"
    r"                keyRotated = keyRotation\.Success,(\r\r?\n)"
    r"                service = \"LickAuth\",(\r\r?\n)"
    r"                timestamp = DateTime\.UtcNow(\r\r?\n)"
    r"            \}\);(\r\r?\n)"
    r"        \}(\r\r?\n)")
la = la_old_pat.search(text)
if not la:
    sys.exit("FAIL: LickAuthenticate anchor not found")
s5 = la.group(1)
la_new = rejoin(
    '        public async Task<IActionResult> LickAuthenticate([FromBody] LickAuthRequest request, CancellationToken ct = default)\n'
    '        {\n'
    '            var lickProofFailure = await ValidateLickProofAsync(\n'
    '                request?.SignerId, request?.Payload, request?.Signature, request?.Variant ?? "sovereign");\n'
    '            if (lickProofFailure is not null)\n'
    '            {\n'
    '                return lickProofFailure;\n'
    '            }\n'
    '\n'
    '            return Ok(new\n'
    '            {\n'
    '                authenticated = true,\n'
    '                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,\n'
    '                signerId = request!.SignerId,\n'
    '                service = "LickAuth",\n'
    '                timestamp = DateTime.UtcNow\n'
    '            });\n'
    '        }\n', s5)
text = text[:la.start()] + la_new + text[la.end():]

assert guarded == 31, guarded
assert text != original
open(PATH, "wb").write(text.encode("utf-8"))
print(f"OK guards={guarded} bytes {len(original.encode('utf-8'))} -> {len(text.encode('utf-8'))}")
