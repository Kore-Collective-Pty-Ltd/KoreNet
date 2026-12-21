import type { Clock } from "../../src/core/ports";
import { LickSigner } from "../../src/security/lickSigner";

const clock: Clock = { nowIso: () => new Date().toISOString() };
const key = Buffer.from("test-lick-key-0123456789abcdef", "utf8");
const signer = new LickSigner(clock, {
  keyResolver: async () => key,
  nonceFactory: () => "nonce-1",
});

describe("LickSigner", () => {
  it("produces a verifiable seal for a body", async () => {
    const body = JSON.stringify({ entity: "settlement", op: "upsert" });
    const seal = await signer.sign("benjii-prime", body, "settlement");
    expect(seal.agentId).toBe("benjii-prime");
    expect(await signer.verify(body, seal)).toBe(true);
  });

  it("rejects a tampered body (fail-closed)", async () => {
    const seal = await signer.sign("benjii-prime", "original", "generic");
    expect(await signer.verify("tampered", seal)).toBe(false);
  });

  it("rejects a stale timestamp beyond max skew", async () => {
    const staleSigner = new LickSigner(clock, {
      maxSkewMs: 1,
      keyResolver: async () => key,
    });
    const seal = await staleSigner.sign("benjii-prime", "body", "generic");
    // Force a stale timestamp.
    const stale = { ...seal, timestamp: "2000-01-01T00:00:00.000Z" };
    expect(await staleSigner.verify("body", stale)).toBe(false);
  });
});
