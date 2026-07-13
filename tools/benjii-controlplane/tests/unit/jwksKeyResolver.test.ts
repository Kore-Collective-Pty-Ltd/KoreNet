/**
 * JwksKeyResolver unit tests — offline. A real RSA keypair is generated, its
 * public half exported as a JWK and served by a stub fetch. Verifies:
 *  - kid resolves to an SPKI PEM usable by node:crypto,
 *  - issuer discovery is used when no explicit jwksUri is given,
 *  - unknown kid fails closed,
 *  - non-2xx responses fail closed.
 */

import {
  generateKeyPairSync,
  createPublicKey,
  createSign,
  createVerify,
} from "node:crypto";

import { JwksKeyResolver, JwksResolutionError } from "../../src/infrastructure/auth/jwksKeyResolver";

function rsaJwk(kid: string): { jwk: Record<string, unknown>; privatePem: string } {
  const { publicKey, privateKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
  const jwk = publicKey.export({ format: "jwk" }) as Record<string, unknown>;
  jwk["kid"] = kid;
  jwk["use"] = "sig";
  jwk["alg"] = "RS256";
  return { jwk, privatePem: privateKey.export({ type: "pkcs8", format: "pem" }).toString() };
}

function jsonResponse(body: unknown, ok = true, status = 200): Response {
  return { ok, status, json: async () => body } as unknown as Response;
}

describe("JwksKeyResolver", () => {
  it("resolves a kid to a usable SPKI PEM (explicit jwksUri)", async () => {
    const { jwk, privatePem } = rsaJwk("kid-1");
    const fetchImpl = jest.fn(async () => jsonResponse({ keys: [jwk] }));
    const resolver = new JwksKeyResolver({
      issuer: "https://issuer.example/v2.0",
      jwksUri: "https://issuer.example/keys",
      fetchImpl: fetchImpl as unknown as typeof fetch,
    });

    const pem = await resolver.resolve("kid-1");
    // Round-trip: sign with private key, verify with resolved public PEM.
    const data = Buffer.from("payload");
    const sig = createSign("RSA-SHA256").update(data).sign(privatePem);
    const ok = createVerify("RSA-SHA256").update(data).verify(createPublicKey(pem), sig);
    expect(ok).toBe(true);
    // Explicit jwksUri => no discovery call, exactly one fetch.
    expect(fetchImpl).toHaveBeenCalledTimes(1);
    expect(fetchImpl).toHaveBeenCalledWith(
      "https://issuer.example/keys",
      expect.anything(),
    );
  });

  it("discovers jwks_uri from the issuer when none is given", async () => {
    const { jwk } = rsaJwk("kid-2");
    const fetchImpl = jest.fn(async (url: string) => {
      if (url.endsWith("/.well-known/openid-configuration")) {
        return jsonResponse({ jwks_uri: "https://issuer.example/discovered" });
      }
      return jsonResponse({ keys: [jwk] });
    });
    const resolver = new JwksKeyResolver({
      issuer: "https://issuer.example/v2.0",
      fetchImpl: fetchImpl as unknown as typeof fetch,
    });

    await expect(resolver.resolve("kid-2")).resolves.toContain("BEGIN PUBLIC KEY");
    expect(fetchImpl).toHaveBeenCalledWith(
      "https://issuer.example/v2.0/.well-known/openid-configuration",
      expect.anything(),
    );
    expect(fetchImpl).toHaveBeenCalledWith(
      "https://issuer.example/discovered",
      expect.anything(),
    );
  });

  it("fails closed on unknown kid", async () => {
    const { jwk } = rsaJwk("kid-present");
    const resolver = new JwksKeyResolver({
      issuer: "https://issuer.example/v2.0",
      jwksUri: "https://issuer.example/keys",
      fetchImpl: (async () => jsonResponse({ keys: [jwk] })) as unknown as typeof fetch,
    });
    await expect(resolver.resolve("kid-absent")).rejects.toBeInstanceOf(JwksResolutionError);
  });

  it("fails closed on a non-2xx JWKS response", async () => {
    const resolver = new JwksKeyResolver({
      issuer: "https://issuer.example/v2.0",
      jwksUri: "https://issuer.example/keys",
      fetchImpl: (async () => jsonResponse({}, false, 503)) as unknown as typeof fetch,
    });
    await expect(resolver.resolve("kid-x")).rejects.toBeInstanceOf(JwksResolutionError);
  });
});
