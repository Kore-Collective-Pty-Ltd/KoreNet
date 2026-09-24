/**
 * VectorMeshMemoryClient — MemoryPort implementation fronting the live
 * `services/benjii-prime` VectorMesh HTTP surface (`/api/v1/mesh|memory/*`).
 *
 *  - `retrieve` is READ-ONLY (rank-fusion / metadata filter / tenant scope handled
 *    server-side); it carries the correlationId.
 *  - `writeSigned` REQUIRES a LICK seal and routes through the signed/fabric-
 *    approved store path; it is fail-closed (non-2xx -> { ok: false }).
 *
 * The transport is injected (default: global fetch) so it is testable offline.
 * Base URL + bearer come from config (Key Vault / Workload Identity), never inline.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import { CorrelationHeaders } from "../../core/contracts/correlation";
import type { LickSeal } from "../../core/contracts/events";
import type {
  MemoryPort,
  MemoryQuery,
  MemoryRecord,
  MemoryWrite,
} from "../../core/ports";

export interface MemoryHttpResponse {
  readonly status: number;
  readonly body: unknown;
}

export interface MemoryTransport {
  post(
    url: string,
    headers: Record<string, string>,
    body: unknown,
  ): Promise<MemoryHttpResponse>;
}

export interface VectorMeshMemoryConfig {
  readonly baseUrl: string;
  readonly tokenProvider: () => Promise<string>;
  readonly transport?: MemoryTransport;
  readonly timeoutMs?: number;
}

const defaultTransport = (timeoutMs: number): MemoryTransport => ({
  async post(url, headers, body): Promise<MemoryHttpResponse> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(url, {
        method: "POST",
        signal: controller.signal,
        headers: { "content-type": "application/json", ...headers },
        body: JSON.stringify(body),
      });
      const parsed: unknown = await res.json().catch(() => ({}));
      return { status: res.status, body: parsed };
    } finally {
      clearTimeout(timer);
    }
  },
});

export class VectorMeshMemoryClient implements MemoryPort {
  private readonly transport: MemoryTransport;

  constructor(private readonly cfg: VectorMeshMemoryConfig) {
    this.transport = cfg.transport ?? defaultTransport(cfg.timeoutMs ?? 8000);
  }

  async retrieve(
    ctx: CorrelationContext,
    query: MemoryQuery,
  ): Promise<readonly MemoryRecord[]> {
    try {
      const res = await this.transport.post(
        `${this.cfg.baseUrl}/api/v1/mesh/search`,
        await this.headers(ctx),
        {
          text: query.text,
          layers: query.layers,
          topK: query.topK,
          ...(query.tenantId ? { tenantId: query.tenantId } : {}),
          ...(query.metadataFilter ? { metadataFilter: query.metadataFilter } : {}),
        },
      );
      if (res.status < 200 || res.status >= 300) {
        // Read failure is surfaced as empty (caller may treat as a miss + alert),
        // never a fabricated record.
        return [];
      }
      const records = (res.body as { records?: unknown }).records;
      return Array.isArray(records) ? (records as MemoryRecord[]) : [];
    } catch {
      // Fail-closed: a token/transport/parse error surfaces as an empty recall
      // (caller may treat as a miss + alert) — never a fabricated record and
      // never a thrown error that could crash the host request loop.
      return [];
    }
  }

  async writeSigned(
    ctx: CorrelationContext,
    record: MemoryWrite,
    seal: LickSeal,
  ): Promise<{ ok: boolean; id?: string }> {
    try {
      const res = await this.transport.post(
        `${this.cfg.baseUrl}/api/v1/mesh/store`,
        {
          ...(await this.headers(ctx)),
          [CorrelationHeaders.agentId]: seal.agentId,
          [CorrelationHeaders.lickSignature]: seal.signature,
          [CorrelationHeaders.lickTimestamp]: seal.timestamp,
          [CorrelationHeaders.lickNonce]: seal.nonce,
        },
        {
          layer: record.layer,
          text: record.text,
          metadata: record.metadata,
          koreId: record.koreId,
        },
      );
      if (res.status < 200 || res.status >= 300) {
        return { ok: false };
      }
      const id = (res.body as { id?: string }).id;
      return { ok: true, ...(id ? { id } : {}) };
    } catch {
      // Fail-closed: a signed write never throws out of the client; a
      // token/transport error is reported as a non-committed write.
      return { ok: false };
    }
  }

  private async headers(ctx: CorrelationContext): Promise<Record<string, string>> {
    const token = (await this.cfg.tokenProvider()).trim();
    return {
      // Omit the bearer entirely when no token is provisioned so benjii-prime
      // sees an unauthenticated in-cluster call (and decides) rather than a
      // malformed `Bearer ` header.
      ...(token ? { authorization: `Bearer ${token}` } : {}),
      [CorrelationHeaders.correlationId]: ctx.correlationId,
      ...(ctx.causationId
        ? { [CorrelationHeaders.causationId]: ctx.causationId }
        : {}),
    };
  }
}
