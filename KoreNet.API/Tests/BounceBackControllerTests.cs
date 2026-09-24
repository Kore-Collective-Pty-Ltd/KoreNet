using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests
{
    /// <summary>
    /// Fast, isolated unit tests for BounceBackController. Each test wires a
    /// DefaultHttpContext by hand so we can exercise auth + payload handling
    /// without spinning up the full web host (KoreNet.API's DI graph is large
    /// and slow).
    /// </summary>
    public class BounceBackControllerTests
    {
        private const string TestLickKey = "test-lick-hmac-key-for-unit-tests";

        private static IConfiguration TestConfig()
        {
            return new ConfigurationBuilder()
                .AddInMemoryCollection(new System.Collections.Generic.Dictionary<string, string?>
                {
                    ["KORE_LICK_HMAC_KEY"] = TestLickKey,
                })
                .Build();
        }

        private static BounceBackController Build(
            string? lickSig = "__SIGN__",
            string? lickTs = null,
            string? bearer = null,
            byte[]? body = null)
        {
            var controller = new BounceBackController(NullLogger<BounceBackController>.Instance, TestConfig());
            var ctx = new DefaultHttpContext();
            body ??= Array.Empty<byte>();
            ctx.Request.Body = new MemoryStream(body) { Position = 0 };

            if (!string.IsNullOrEmpty(lickSig))
            {
                var ts = lickTs ?? DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                ctx.Request.Headers["X-KoreNet-LICK-Timestamp"] = ts;
                var sig = lickSig == "__SIGN__" ? ComputeLickSig(TestLickKey, ts, body) : lickSig;
                ctx.Request.Headers["X-KoreNet-LICK-Signature"] = sig;
            }
            if (!string.IsNullOrEmpty(bearer))
            {
                ctx.Request.Headers["Authorization"] = $"Bearer {bearer}";
            }
            controller.ControllerContext = new ControllerContext { HttpContext = ctx };
            return controller;
        }

        private static string ComputeLickSig(string key, string ts, byte[] body)
        {
            var tsBytes = Encoding.UTF8.GetBytes(ts);
            var msg = new byte[tsBytes.Length + 1 + body.Length];
            Buffer.BlockCopy(tsBytes, 0, msg, 0, tsBytes.Length);
            msg[tsBytes.Length] = (byte)'.';
            Buffer.BlockCopy(body, 0, msg, tsBytes.Length + 1, body.Length);
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(key));
            return Convert.ToHexString(hmac.ComputeHash(msg)).ToLowerInvariant();
        }

        private static (JsonElement element, byte[] bytes) PayloadWithBytes(object obj)
        {
            var bytes = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(obj));
            var element = JsonDocument.Parse(bytes).RootElement;
            return (element, bytes);
        }

        private static JsonElement Payload(object obj) =>
            JsonDocument.Parse(JsonSerializer.Serialize(obj)).RootElement;

        [Fact]
        public void Pacs004_WithLickHeaders_ReturnsDispatchedAccepted()
        {
            var c = Build();
            var result = c.DispatchPacs004(Payload(new
            {
                uetr = "9b600e87-8673-400f-9564-bbbd1fe7a20d",
                kore_id = "KORE-TXN-20251120-E52C6823",
                amount = "15000000000.00",
                currency = "USD",
            }));

            var accepted = Assert.IsType<AcceptedResult>(result);
            var body = Assert.IsAssignableFrom<System.Collections.Generic.IDictionary<string, object?>>(accepted.Value);
            Assert.Equal("DISPATCHED", body["status"]);
            Assert.Equal("swift_pacs004", body["handOff"]);
            Assert.Equal("9b600e87-8673-400f-9564-bbbd1fe7a20d", body["uetr"]);
            Assert.True((bool)body["http_ok"]!);
        }

        [Fact]
        public void Mt103_WithBearerOnly_ReturnsDispatched()
        {
            var c = Build(lickSig: null, bearer: "dummy.jwt.token");
            var result = c.DispatchMt103(Payload(new { uetr = "642f8608-88e9-4400-9d7d-2b6979ec4271" }));
            Assert.IsType<AcceptedResult>(result);
        }

        [Fact]
        public void Mt202_WithoutAuth_Returns401()
        {
            var c = Build(lickSig: null, bearer: null);
            var result = c.DispatchMt202(Payload(new { uetr = "x" }));
            Assert.IsType<UnauthorizedObjectResult>(result);
        }

        [Fact]
        public void Mt910_WithStaleLickTimestamp_Returns401()
        {
            var staleMs = (DateTimeOffset.UtcNow.AddMinutes(-10)).ToUnixTimeMilliseconds().ToString();
            var c = Build(lickSig: "sig-old", lickTs: staleMs);
            var result = c.DispatchMt910(Payload(new { uetr = "x" }));
            var unauthorized = Assert.IsType<UnauthorizedObjectResult>(result);
            Assert.Contains("window", unauthorized.Value?.ToString() ?? string.Empty, StringComparison.OrdinalIgnoreCase);
        }

        [Fact]
        public void Mt199_Mt202_PacsReturnsAreAllAccepted()
        {
            var c = Build();
            Assert.IsType<AcceptedResult>(c.DispatchMt199(Payload(new { uetr = "u1" })));
            Assert.IsType<AcceptedResult>(c.DispatchMt202(Payload(new { uetr = "u1" })));
            Assert.IsType<AcceptedResult>(c.DispatchMt910(Payload(new { uetr = "u1" })));
        }

        [Fact]
        public void BankConnectors_BothRoutes_Accept()
        {
            var c = Build();
            var r1 = c.HsbcHkReturn(Payload(new { uetr = "u1", bank = "HSBC_HK" }));
            var r2 = c.InvestecCreditReturn(Payload(new { uetr = "u1", bank = "INVESTEC" }));
            Assert.IsType<AcceptedResult>(r1);
            Assert.IsType<AcceptedResult>(r2);
        }

        [Fact]
        public void LedgerReversals_BothEndpoints_Accept()
        {
            var c = Build();
            Assert.IsType<AcceptedResult>(c.CoreLedgerReverse(Payload(new { uetr = "u2" })));
            Assert.IsType<AcceptedResult>(c.KoreLedgerReversal(Payload(new { uetr = "u2" })));
        }

        [Fact]
        public void ApoTransition_CapturesStage()
        {
            var c = Build();
            var result = c.ApoTransition(Payload(new { uetr = "u3", stage = "REVERSED" }));
            var accepted = Assert.IsType<AcceptedResult>(result);
            var body = (System.Collections.Generic.IDictionary<string, object?>)accepted.Value!;
            Assert.Equal("REVERSED", body["stage"]);
        }

        [Fact]
        public void ApoTransition_AcceptsTargetStateKey()
        {
            // Script-side payload uses "targetState" (camel case). Controller must
            // capture it as the canonical stage, otherwise the audit envelope
            // records "UNKNOWN" for every APO walk step.
            var c = Build();
            var result = c.ApoTransition(Payload(new { uetr = "u-target", targetState = "VISIBLE" }));
            var accepted = Assert.IsType<AcceptedResult>(result);
            var body = (System.Collections.Generic.IDictionary<string, object?>)accepted.Value!;
            Assert.Equal("VISIBLE", body["stage"]);
        }

        [Fact]
        public void LickAuth_AcceptsFullLengthLowercaseHeaders()
        {
            // submit_to_production_rail in the bounce script sends
            // x-lick-signature (full-word) for the signature and x-lick-ts
            // (abbreviated) for the timestamp. This test verifies the controller
            // also accepts x-lick-timestamp (full-word) as a fallback for the
            // timestamp header, preventing 401s if a caller uses the long form.
            var controller = new BounceBackController(NullLogger<BounceBackController>.Instance, TestConfig());
            var ctx = new DefaultHttpContext();
            ctx.Request.Body = new MemoryStream(Array.Empty<byte>()) { Position = 0 };
            var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            ctx.Request.Headers["x-lick-timestamp"] = ts;
            ctx.Request.Headers["x-lick-signature"] = ComputeLickSig(TestLickKey, ts, Array.Empty<byte>());
            controller.ControllerContext = new ControllerContext { HttpContext = ctx };

            var result = controller.PaymentsSettle(Payload(new { uetr = "u-rail" }));
            Assert.IsType<AcceptedResult>(result);
        }

        [Fact]
        public void LickAuth_AcceptsSecondsTimestamp()
        {
            // submit_to_production_rail emits the LICK timestamp as seconds
            // (int(time.time())) rather than milliseconds. The controller
            // must normalize so legs don't 401 on that path.
            var controller = new BounceBackController(NullLogger<BounceBackController>.Instance, TestConfig());
            var ctx = new DefaultHttpContext();
            ctx.Request.Body = new MemoryStream(Array.Empty<byte>()) { Position = 0 };
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            ctx.Request.Headers["x-lick-ts"] = ts;
            ctx.Request.Headers["x-lick-signature"] = ComputeLickSig(TestLickKey, ts, Array.Empty<byte>());
            controller.ControllerContext = new ControllerContext { HttpContext = ctx };

            var result = controller.PaymentsSettle(Payload(new { uetr = "u-rail-sec" }));
            Assert.IsType<AcceptedResult>(result);
        }

        [Fact]
        public void LickAuth_RejectsStaleSecondsTimestamp()
        {
            var controller = new BounceBackController(NullLogger<BounceBackController>.Instance, TestConfig());
            var ctx = new DefaultHttpContext();
            ctx.Request.Body = new MemoryStream(Array.Empty<byte>()) { Position = 0 };
            ctx.Request.Headers["x-lick-signature"] = "sig-stale-sec";
            ctx.Request.Headers["x-lick-ts"] =
                DateTimeOffset.UtcNow.AddMinutes(-10).ToUnixTimeSeconds().ToString();
            controller.ControllerContext = new ControllerContext { HttpContext = ctx };

            var result = controller.PaymentsSettle(Payload(new { uetr = "u-rail-stale" }));
            Assert.IsType<UnauthorizedObjectResult>(result);
        }

        [Fact]
        public void UvCreditBack_AndRailsync_Accept()
        {
            var c = Build();
            Assert.IsType<AcceptedResult>(
                c.UvCreditBack("u4", Payload(new { uetr = "u4" })));
            Assert.IsType<AcceptedResult>(
                c.RailSyncUvStatus("u4", Payload(new { uetr = "u4", status = "RETURNED" })));
        }

        [Fact]
        public void KipResync_Accepts()
        {
            var c = Build();
            Assert.IsType<AcceptedResult>(
                c.KipResync(Payload(new { uetr = "u5", action = "RESYNC_REVERSAL" })));
        }

        [Fact]
        public void GfoExecute_CountsOperations()
        {
            var c = Build();
            var ops = new object[3];
            for (int i = 0; i < 3; i++) ops[i] = new { op = $"OP_{i:D3}" };
            var result = c.GfoExecute(Payload(new { uetr = "u6", operations = ops }));
            var accepted = Assert.IsType<AcceptedResult>(result);
            var body = (System.Collections.Generic.IDictionary<string, object?>)accepted.Value!;
            Assert.Equal(3, (int)body["operation_count"]!);
            Assert.Equal("GFO-777", body["protocol"]);
        }

        [Fact]
        public void PaymentsSettle_CapturesDirection()
        {
            var c = Build();
            var result = c.PaymentsSettle(Payload(new { uetr = "u7", direction = "RETURN" }));
            var accepted = Assert.IsType<AcceptedResult>(result);
            var body = (System.Collections.Generic.IDictionary<string, object?>)accepted.Value!;
            Assert.Equal("RETURN", body["direction"]);
        }

        [Fact]
        public void Audit_ReadBack_ReturnsPreviouslyAcceptedHandOffs()
        {
            var c = Build();
            var uetr = Guid.NewGuid().ToString();
            c.DispatchPacs004(Payload(new { uetr }));
            c.DispatchMt103(Payload(new { uetr }));
            c.CoreLedgerReverse(Payload(new { uetr }));

            var audit = c.GetAudit(uetr);
            var ok = Assert.IsType<OkObjectResult>(audit);
            Assert.NotNull(ok.Value);
        }

        [Fact]
        public void Audit_UnknownUetr_Returns404()
        {
            var c = Build();
            var audit = c.GetAudit(Guid.NewGuid().ToString());
            Assert.IsType<NotFoundObjectResult>(audit);
        }

        [Fact]
        public void KoreLedgerReversal_EchoesSettlementTarget()
        {
            // Funds must settle to the nostro core ledger + beneficiary ledger,
            // NOT to the vault. The controller must echo toAccount and
            // settlementTarget so the audit trail records the correct target.
            var c = Build();
            var result = c.KoreLedgerReversal(Payload(new
            {
                uetr = "u-kl",
                toAccount = "50023258486",
                settlementTarget = "NOSTRO_CORE_LEDGER",
                beneficiaryLedgerCredit = true,
            }));
            var accepted = Assert.IsType<AcceptedResult>(result);
            var body = (System.Collections.Generic.IDictionary<string, object?>)accepted.Value!;
            Assert.Equal("50023258486", body["toAccount"]);
            Assert.Equal("NOSTRO_CORE_LEDGER", body["settlementTarget"]);
        }

        [Fact]
        public void CoreLedgerReverse_EchoesAccounts()
        {
            // Core ledger reversal must echo fromAccount + toAccount so the
            // audit trail confirms debit/credit landed on accounts, not vaults.
            var c = Build();
            var result = c.CoreLedgerReverse(Payload(new
            {
                uetr = "u-cl",
                fromAccount = "124410986388",
                toAccount = "50023258486",
            }));
            var accepted = Assert.IsType<AcceptedResult>(result);
            var body = (System.Collections.Generic.IDictionary<string, object?>)accepted.Value!;
            Assert.Equal("124410986388", body["fromAccount"]);
            Assert.Equal("50023258486", body["toAccount"]);
        }

        [Fact]
        public void InvestecCreditReturn_EchoesCreditedAccount()
        {
            // The Investec connector must echo the credited account number
            // to confirm funds land on the nostro account, not the vault.
            var c = Build();
            var result = c.InvestecCreditReturn(Payload(new
            {
                uetr = "u-inv",
                account = "50023258486",
            }));
            var accepted = Assert.IsType<AcceptedResult>(result);
            var body = (System.Collections.Generic.IDictionary<string, object?>)accepted.Value!;
            Assert.Equal("50023258486", body["creditedAccount"]);
        }

        [Fact]
        public void LickAuth_VerifiesHmacOverNonEmptyBody()
        {
            // Ensures the HMAC is computed over {ts}.{rawBody} — not an empty
            // body — so that the ReadBody() + EnableBuffering path is exercised.
            var (element, bytes) = PayloadWithBytes(new
            {
                uetr = "body-hmac-test",
                amount = "42000.00",
                currency = "ZAR",
            });
            var c = Build(body: bytes);
            var result = c.DispatchPacs004(element);
            Assert.IsType<AcceptedResult>(result);
        }

        [Fact]
        public void LickAuth_RejectsWrongSignatureForNonEmptyBody()
        {
            // A signature computed over an empty body must fail when the
            // actual body is non-empty.
            var (element, bytes) = PayloadWithBytes(new
            {
                uetr = "body-hmac-mismatch",
                amount = "100.00",
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            // Compute sig over empty body — mismatch with actual bytes
            var wrongSig = ComputeLickSig(TestLickKey, ts, Array.Empty<byte>());
            var c = Build(lickSig: wrongSig, lickTs: ts, body: bytes);
            var result = c.DispatchPacs004(element);
            Assert.IsType<UnauthorizedObjectResult>(result);
        }

        [Fact]
        public void PaymentsSettle_EchoesToAccount()
        {
            // Production rail settlement must echo the target account so
            // the audit trail confirms funds go to the nostro, not vault.
            var c = Build();
            var result = c.PaymentsSettle(Payload(new
            {
                uetr = "u-settle",
                direction = "RETURN",
                toAccount = "50023258486",
                toSwift = "IVESZAJJXXX",
            }));
            var accepted = Assert.IsType<AcceptedResult>(result);
            var body = (System.Collections.Generic.IDictionary<string, object?>)accepted.Value!;
            Assert.Equal("50023258486", body["toAccount"]);
            Assert.Equal("IVESZAJJXXX", body["toSwift"]);
        }
    }
}
