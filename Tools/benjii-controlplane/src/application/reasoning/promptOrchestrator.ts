/**
 * PromptOrchestrator — assembles a governed prompt for an agent from retrieved
 * VectorMesh memory + the task, with two safety controls:
 *   - Prompt-injection sanitisation of untrusted memory text.
 *   - Role-aware scoping: operator/joint_operator get a bounded number of
 *     records; commander gets full visibility (least-context by default).
 * Returns the prompt AND its provenance (record ids + layers) for auditability.
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import type { MemoryRecord } from "../../core/ports";

export interface OrchestratedPrompt {
  readonly prompt: string;
  readonly provenance: readonly { id: string; layer: string; score: number }[];
  readonly usedRecordCount: number;
}

// Common prompt-injection markers stripped from untrusted memory text.
const INJECTION = /(?:^|\n)\s*(ignore (?:all|previous)|system:|assistant:|<\|.*?\|>)/gi;

const ROLE_LIMITS: Record<string, number> = {
  operator: 5,
  joint_operator: 5,
  agent: 5,
  treasurer: 10,
  system: 10,
  commander: Number.MAX_SAFE_INTEGER,
};

export class PromptOrchestrator {
  compose(
    ctx: CorrelationContext,
    task: string,
    memory: readonly MemoryRecord[],
  ): OrchestratedPrompt {
    const limit = ROLE_LIMITS[ctx.actorRole] ?? 5;
    const scoped = [...memory]
      .sort((a, b) => b.score - a.score)
      .slice(0, limit);

    const contextBlock = scoped
      .map((r, i) => `[[${i + 1}] ${r.layer}] ${this.sanitize(r.text)}`)
      .join("\n");

    const prompt = [
      `# Task\n${this.sanitize(task)}`,
      scoped.length ? `# Retrieved context (read-only, provenance-tagged)\n${contextBlock}` : "",
      `# Correlation\ncorrelationId: ${ctx.correlationId}`,
    ]
      .filter(Boolean)
      .join("\n\n");

    return {
      prompt,
      provenance: scoped.map((r) => ({ id: r.id, layer: r.layer, score: r.score })),
      usedRecordCount: scoped.length,
    };
  }

  /** Neutralise injection markers in untrusted text (does not alter meaning). */
  private sanitize(text: string): string {
    return text.replace(INJECTION, (m) => m.replace(/\S/g, "\u2022"));
  }
}
