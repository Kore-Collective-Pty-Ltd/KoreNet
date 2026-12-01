/**
 * ComplianceEvidencePackService (compliance) — assembles an audit-ready,
 * LICK-signed evidence pack for a compliance case and anchors it in the
 * immutable evidence store.
 *
 * Reads are performed ONLY through sql-mcp ({@link McpReadPort}); the
 * assembled pack is signed ({@link LickSignerPort}) and appended to the WORM
 * store ({@link ImmutableEvidenceStoreAdapter}) so the pack itself is part of
 * the tamper-evident chain. Emits `evidence.pack.generated` semantics via the
 * returned record + the store append.
 *
 * Fail-closed: any read/sign/append failure surfaces as a `Result` error
 * routed to the compliance topic by the caller — never a partial pack.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import {
  ControlPlaneError,
  err,
  ok,
  type Result,
} from "../../core/contracts/errors";
import type { LickSignerPort, McpReadPort } from "../../core/ports";
import type { ImmutableEvidenceStoreAdapter } from "./immutableEvidenceStore";

export type Regime = "FICA" | "FAIS" | "POPIA" | "AML";

export interface EvidencePack {
  readonly packId: string;
  readonly caseRef: string;
  readonly regime: Regime;
  readonly artefacts: readonly unknown[];
  readonly sealHash: string;
  readonly generatedAt: string;
}

export interface ComplianceEvidencePackServiceConfig {
  /** LICK agent identity the pack is signed under. */
  readonly signerAgentId: string;
  /** Parameterized, SELECT-only query returning the case artefacts. */
  readonly artefactQuery?: string;
}

// T-SQL-native positional parameter (sql-mcp binds @p1 from params[0]).
const DEFAULT_ARTEFACT_QUERY =
  "select * from compliance.case_artefacts where case_ref = @p1";

export class ComplianceEvidencePackService {
  private readonly artefactQuery: string;

  constructor(
    private readonly read: McpReadPort,
    private readonly store: ImmutableEvidenceStoreAdapter,
    private readonly lick: LickSignerPort,
    private readonly clock: { nowIso(): string },
    private readonly cfg: ComplianceEvidencePackServiceConfig,
  ) {
    this.artefactQuery = cfg.artefactQuery ?? DEFAULT_ARTEFACT_QUERY;
  }

  async generate(
    ctx: CorrelationContext,
    caseRef: string,
    regime: Regime,
  ): Promise<Result<EvidencePack>> {
    try {
      const artefacts = await this.read.query<unknown>(ctx, this.artefactQuery, [
        caseRef,
      ]);
      const seal = await this.lick.sign(
        this.cfg.signerAgentId,
        JSON.stringify({ caseRef, regime, artefacts }),
        "compliance",
      );
      const record = await this.store.append(
        ctx,
        `evidence-pack:${regime}`,
        { caseRef, artefacts },
        seal,
      );
      return ok<EvidencePack>({
        packId: record.id,
        caseRef,
        regime,
        artefacts,
        sealHash: record.hash,
        generatedAt: this.clock.nowIso(),
      });
    } catch (e) {
      return err(
        new ControlPlaneError(
          `evidence pack generation failed: ${(e as Error).message}`,
          "EVIDENCE_PACK_FAILED",
          "compliance",
          "HIGH",
          ctx.correlationId,
          false,
          { caseRef, regime },
        ),
      );
    }
  }
}
