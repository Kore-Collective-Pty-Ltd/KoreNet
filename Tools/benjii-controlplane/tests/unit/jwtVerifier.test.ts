import { generateKeyPairSync, sign as cryptoSign, createHmac } from "node:crypto";

import type { Clock } from "../../src/core/ports";
import { JwtVerifier, JwtVerificationError } from "../../src/security/jwtVerifier";

const NOW = "2026-07-13T00:00:00.000Z";
const clock: Clock = { nowIso: () => NOW };
const nowSec = Math.floor(Date.parse(NOW) / 1000);

const { publicKey, privateKey } = generateKeyPairSync("rsa", {
  modulusLength: 2048,
});
const pubPem = publicKey.export({ type: "spki", format: "pem" }).toString();

function b64url(s: string): string {
  return Buffer.from(s).toString("base64url");
}

function mint(
  payload: Record<string, unknown>,
  opts: { alg?: string; kid?: string } = {},
): string {
  const header = { alg: opts.alg ?? "RS256", kid: opts.kid ?? "k1", typ: "JWT" };
  const data = `${b64url(JSON.stringify(header))}.${b64url(JSON.stringify(payload))}`;
  const sig = cryptoSign("RSA-SHA256", Buffer.from(data), privateKey).toString(
    "base64url",
  );
  return `${data}.${sig}`;
}

const verifier = new JwtVerifier(clock, {
  issuer: "https://auth.korenet.cloud",
  audience: "korenet-fleet",
  keyResolver: async () => pubPem,
});

const base = {
  sub: "benjii-prime",
  iss: "https://auth.korenet.cloud",
  aud: "korenet-fleet",
  exp: nowSec + 3600,
  scp: "fleet.route fleet.read",
};

describe("JwtVerifier", () => {
  it("verifies a valid RS256 token and returns subject + scopes", async () => {
    const res = await verifier.verify(mint(base));
    expect(res.subject).toBe("benjii-prime");
    expect(res.scopes).toEqual(["fleet.route", "fleet.read"]);
  });

  it("rejects a wrong issuer", async () => {
    await expect(
      verifier.verify(mint({ ...base, iss: "https://evil" })),
    ).rejects.toThrow(JwtVerificationError);
  });

  it("rejects a wrong audience", async () => {
    await expect(
      verifier.verify(mint({ ...base, aud: "someone-else" })),
    ).rejects.toThrow(/audience/);
  });

  it("rejects an expired token", async () => {
    await expect(
      verifier.verify(mint({ ...base, exp: nowSec - 3600 })),
    ).rejects.toThrow(/expired/);
  });

  it("rejects an unsupported algorithm (alg confusion)", async () => {
    await expect(verifier.verify(mint(base, { alg: "HS256" }))).rejects.toThrow(
      /unsupported alg/,
    );
  });

  it("rejects a tampered signature", async () => {
    const t = mint(base);
    const tampered = `${t.slice(0, -4)}AAAA`;
    await expect(verifier.verify(tampered)).rejects.toThrow(JwtVerificationError);
  });
});

describe("JwtVerifier — opt-in HS256 mode", () => {
  const secret = Buffer.from("korenet-hs256-shared-secret-for-tests-only");

  function mintHs(
    payload: Record<string, unknown>,
    opts: { alg?: string } = {},
  ): string {
    const header = { alg: opts.alg ?? "HS256", typ: "JWT" };
    const data = `${b64url(JSON.stringify(header))}.${b64url(JSON.stringify(payload))}`;
    const sig = createHmac("sha256", secret)
      .update(data)
      .digest("base64url");
    return `${data}.${sig}`;
  }

  const hsVerifier = new JwtVerifier(clock, {
    issuer: "https://auth.korenet.cloud",
    audience: "korenet-fleet",
    keyResolver: async () => pubPem, // present but unused for HS256
    algorithms: ["HS256"],
    hmacKeyResolver: async () => secret,
  });

  it("verifies a valid HS256 token when explicitly enabled", async () => {
    const res = await hsVerifier.verify(mintHs(base));
    expect(res.subject).toBe("benjii-prime");
    expect(res.scopes).toEqual(["fleet.route", "fleet.read"]);
  });

  it("rejects an HS256 token with a bad signature", async () => {
    const t = mintHs(base);
    const tampered = `${t.slice(0, -4)}AAAA`;
    await expect(hsVerifier.verify(tampered)).rejects.toThrow(/bad signature/);
  });

  it("rejects RS256 when only HS256 is allowed (alg confusion both ways)", async () => {
    await expect(hsVerifier.verify(mint(base))).rejects.toThrow(
      /unsupported alg/,
    );
  });

  it("fails closed on HS256 when no hmacKeyResolver is configured", async () => {
    const misconfigured = new JwtVerifier(clock, {
      issuer: "https://auth.korenet.cloud",
      audience: "korenet-fleet",
      keyResolver: async () => pubPem,
      algorithms: ["HS256"],
    });
    await expect(misconfigured.verify(mintHs(base))).rejects.toThrow(
      /HS256 not configured/,
    );
  });
});
