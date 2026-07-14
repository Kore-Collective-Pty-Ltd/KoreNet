import {
  ImmutableEvidenceStoreAdapter,
  InMemoryWormBackend,
} from "../../src/compliance/evidence/immutableEvidenceStore";
import { ComplianceEvidencePackService } from "../../src/compliance/evidence/complianceEvidencePackService";
import { GovernanceViolation } from "../../src/core/contracts/errors";
import type { CorrelationContext } from "../../src/core/contracts/correlation";
import type { LickSeal } from "../../src/core/contracts/events";
import type { LickSignerPort, McpReadPort } from "../../src/core/ports";

const clock = { nowIso: () => "2026-07-14T00:00:00.000Z" };

const ctx = (over: Partial<CorrelationContext> = {}): CorrelationContext => ({
  correlationId: "corr-1",
  actorRole: "operator",
  initiatedAt: "2026-07-14T00:00:00.000Z",
  ...over,
});

const seal = (over: Partial<LickSeal> = {}): LickSeal => ({
  agentId: "copilot-prime",
  signature: "c2ln",
  timestamp: "2026-07-14T00:00:00.000Z",
  nonce: "n1",
  ...over,
});

describe("ImmutableEvidenceStoreAdapter", () => {
  it("appends a chained record and verifies the chain intact", async () => {
    const backend = new InMemoryWormBackend();
    const store = new ImmutableEvidenceStoreAdapter(backend, clock);

    const r1 = await store.append(ctx(), "kyc-check", { pass: true }, seal());
    const r2 = await store.append(ctx(), "aml-screen", { hits: 0 }, seal());

    expect(r2.prevHash).toBe(r1.hash);
    await expect(store.verifyChain()).resolves.toEqual({ valid: true });
  });

  it("rejects an unsigned append (fail-closed)", async () => {
    const store = new ImmutableEvidenceStoreAdapter(new InMemoryWormBackend(), clock);
    await expect(
      store.append(ctx(), "kyc-check", {}, seal({ signature: "" })),
    ).rejects.toBeInstanceOf(GovernanceViolation);
  });

  it("detects tampering as a broken chain", async () => {
    const backend = new InMemoryWormBackend();
    const store = new ImmutableEvidenceStoreAdapter(backend, clock);
    await store.append(ctx(), "kyc-check", { pass: true }, seal());
    const list = await backend.list();
    const first = list[0]!;
    // Mutate a record's payload in place to simulate tampering.
    (first as { payload: unknown }).payload = { pass: false };
    const result = await store.verifyChain();
    expect(result.valid).toBe(false);
    expect(result.brokenAt).toBe(first.id);
  });
});

describe("ComplianceEvidencePackService", () => {
  const read: McpReadPort = {
    query: async <T,>() =>
      [{ artefact: "mt103" }, { artefact: "sanctions-clear" }] as unknown as readonly T[],
    listTables: async () => [],
  };
  const lick: LickSignerPort = {
    sign: async () => seal(),
    verify: async () => true,
  };

  it("generates a signed, chain-anchored evidence pack", async () => {
    const store = new ImmutableEvidenceStoreAdapter(new InMemoryWormBackend(), clock);
    const svc = new ComplianceEvidencePackService(read, store, lick, clock, {
      signerAgentId: "copilot-prime",
    });
    const result = await svc.generate(ctx(), "CASE-1", "AML");
    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.value.caseRef).toBe("CASE-1");
      expect(result.value.regime).toBe("AML");
      expect(result.value.artefacts).toHaveLength(2);
      expect(result.value.sealHash).toHaveLength(64);
    }
  });

  it("returns a compliance-category error when the read fails (fail-closed)", async () => {
    const failingRead: McpReadPort = {
      query: async () => {
        throw new Error("pg-mcp unreachable");
      },
      listTables: async () => [],
    };
    const store = new ImmutableEvidenceStoreAdapter(new InMemoryWormBackend(), clock);
    const svc = new ComplianceEvidencePackService(failingRead, store, lick, clock, {
      signerAgentId: "copilot-prime",
    });
    const result = await svc.generate(ctx(), "CASE-2", "FICA");
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.error.code).toBe("EVIDENCE_PACK_FAILED");
      expect(result.error.category).toBe("compliance");
    }
  });
});
