using System;
using System.Security.Cryptography;
using Common.Fabric.Audit;
using KoreNow.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreNow.Module.Controllers;

/// <summary>
/// v8 KoreID test wallet generator — produces TEST-only wallet artifacts per
/// koreid-test-wallet.v8.yaml. Every generated wallet is stamped
/// environment:"test" and validForSettlement:false — it must never be
/// accepted by a live rail service.
/// </summary>
[ApiController]
[Route("v8/koreid")]
public sealed class V8KoreIdController : ControllerBase
{
    private const string Spec = "korenow/koreid-test-wallet.v8";

    private readonly IKoreNowSpecProvider _specs;
    private readonly IAuditTrail _audit;

    public V8KoreIdController(IKoreNowSpecProvider specs, IAuditTrail audit)
    {
        _specs = specs;
        _audit = audit;
    }

    /// <summary>Declared wallet shape spec.</summary>
    [HttpGet("test-wallet/spec")]
    public IActionResult GetSpec()
    {
        var node = _specs.GetSpec(Spec);
        if (node == null) return V8Envelope.SpecUnavailable(Spec);
        return Ok(V8Envelope.Ok(node, V8Envelope.SourceDeclared, "KOREID-TEST-WALLET-001", Request));
    }

    /// <summary>
    /// Generate a test KoreID wallet — crypto-random addresses and a SHA-256
    /// binding hash, stamped test-only. Audited on every generation.
    /// </summary>
    [HttpPost("test-wallet")]
    public async Task<IActionResult> Generate()
    {
        var specNode = _specs.GetSpec(Spec);
        if (specNode == null) return V8Envelope.SpecUnavailable(Spec);

        var seq = Convert.ToHexString(RandomNumberGenerator.GetBytes(4));
        var main = $"0x{Convert.ToHexString(RandomNumberGenerator.GetBytes(20)).ToLowerInvariant()}";
        var compliance = $"0x{Convert.ToHexString(RandomNumberGenerator.GetBytes(20)).ToLowerInvariant()}";
        var koreId = $"KORE-TEST-{seq[..4]}-{seq[4..]}-TEST-DEVNODE";

        var payload = $"{koreId}|{main}|{compliance}|{DateTime.UtcNow:O}";
        var binding = Convert.ToHexString(SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(payload))).ToLowerInvariant();

        var wallet = new
        {
            KoreID = koreId,
            Jurisdiction = "Test (Sovereign Mesh Compliant — declared)",
            Wallets = new
            {
                Main = main,
                ComplianceNode = compliance,
                ExecutionID = $"TEST-{seq}-ENVAPI"
            },
            BindingHash = $"ZKX::{binding[..8]}...{binding[^6..]}",
            environment = "test",
            validForSettlement = false,
            generatedAt = DateTime.UtcNow
        };

        await _audit.LogAsync("KoreNow.V8TestWalletGenerated", new
        {
            koreId,
            correlationId = V8Envelope.CorrelationId(Request)
        });

        return Ok(V8Envelope.Ok(wallet, V8Envelope.SourceLive, "KOREID-TEST-WALLET-001", Request));
    }
}
