/**
 * Secret access abstraction — the ONLY way the control plane reads a secret.
 *
 *  - `KeyVaultSecretProvider`: Azure Key Vault via Workload Identity
 *    (DefaultAzureCredential). Never inline secrets.
 *  - `CachingSecretProvider`: TTL cache around any provider (reduces vault calls;
 *    respects rotation via expiry).
 *  - `InMemorySecretProvider`: tests only.
 *
 * A resolver failure is surfaced (throws) — a missing secret must fail closed,
 * never fall back to a default.
 */

import { DefaultAzureCredential, type TokenCredential } from "@azure/identity";
import { SecretClient } from "@azure/keyvault-secrets";

export interface SecretProvider {
  get(name: string): Promise<string>;
}

export class SecretNotFoundError extends Error {
  constructor(readonly secretName: string) {
    super(`secret not found: ${secretName}`);
    this.name = "SecretNotFoundError";
  }
}

export class KeyVaultSecretProvider implements SecretProvider {
  private readonly client: SecretClient;

  constructor(vaultUrl: string, credential?: TokenCredential) {
    this.client = new SecretClient(
      vaultUrl,
      credential ?? new DefaultAzureCredential(),
    );
  }

  async get(name: string): Promise<string> {
    const secret = await this.client.getSecret(name);
    if (!secret.value) throw new SecretNotFoundError(name);
    return secret.value;
  }
}

export class InMemorySecretProvider implements SecretProvider {
  constructor(private readonly secrets: Readonly<Record<string, string>>) {}
  async get(name: string): Promise<string> {
    const value = this.secrets[name];
    if (value === undefined) throw new SecretNotFoundError(name);
    return value;
  }
}

export interface Clockish {
  now(): number;
}

export class CachingSecretProvider implements SecretProvider {
  private readonly cache = new Map<string, { value: string; at: number }>();

  constructor(
    private readonly inner: SecretProvider,
    private readonly ttlMs = 300_000,
    private readonly clock: Clockish = { now: () => Date.now() },
  ) {}

  async get(name: string): Promise<string> {
    const hit = this.cache.get(name);
    const now = this.clock.now();
    if (hit && now - hit.at < this.ttlMs) return hit.value;
    const value = await this.inner.get(name);
    this.cache.set(name, { value, at: now });
    return value;
  }
}
