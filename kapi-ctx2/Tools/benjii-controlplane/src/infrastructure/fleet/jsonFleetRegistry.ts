/**
 * JsonFleetRegistry — a FleetRegistryPort backed by the canonical fleet registry
 * (infra/agent-registry/agents.yaml -> generated fleet-registry.json). Maps
 * registry entries to AgentDescriptors. Flexible mapper tolerates the fields the
 * generator emits; missing capabilities default to a single route capability so
 * discovery always returns a usable descriptor.
 */

import type {
  AgentCapability,
  AgentDescriptor,
} from "../../core/contracts/agent";
import type { CorrelationContext } from "../../core/contracts/correlation";
import type { FleetRegistryPort } from "../../core/ports";

/** Loose shape of a registry agent entry (generator output varies by version). */
export interface RegistryAgentEntry {
  readonly id?: string;
  readonly agentId?: string;
  readonly slug?: string;
  readonly name?: string;
  readonly displayName?: string;
  readonly persona?: string;
  readonly endpointRef?: string;
  readonly commandModelBinding?: readonly string[];
  readonly capabilities?: readonly {
    name: string;
    domains?: readonly string[];
    weight?: number;
  }[];
  readonly domains?: readonly string[];
}

export interface RegistryDoc {
  readonly agents: readonly RegistryAgentEntry[];
}

export function agentDescriptorsFromRegistry(
  doc: RegistryDoc,
): AgentDescriptor[] {
  return doc.agents.map((a) => {
    const agentId = a.agentId ?? a.id ?? a.slug ?? "unknown";
    const slug = a.slug ?? agentId;
    const capabilities: AgentCapability[] =
      a.capabilities && a.capabilities.length > 0
        ? a.capabilities.map((c) => ({
            name: c.name,
            domains: c.domains ?? a.domains ?? ["general"],
            weight: c.weight ?? 1,
          }))
        : [{ name: "route", domains: a.domains ?? ["general"], weight: 1 }];
    return {
      agentId,
      slug,
      displayName: a.displayName ?? a.name ?? slug,
      persona: a.persona ?? slug,
      endpointRef: a.endpointRef ?? `registry:${slug}`,
      commandModelBinding: a.commandModelBinding ?? ["operator"],
      capabilities,
    };
  });
}

export class JsonFleetRegistry implements FleetRegistryPort {
  private readonly agents: readonly AgentDescriptor[];

  constructor(descriptors: readonly AgentDescriptor[]) {
    this.agents = descriptors;
  }

  static fromRegistry(doc: RegistryDoc): JsonFleetRegistry {
    return new JsonFleetRegistry(agentDescriptorsFromRegistry(doc));
  }

  async queryFleet(_ctx: CorrelationContext): Promise<readonly AgentDescriptor[]> {
    return this.agents;
  }

  async getAgent(
    _ctx: CorrelationContext,
    agentId: string,
  ): Promise<AgentDescriptor | undefined> {
    return this.agents.find((a) => a.agentId === agentId);
  }
}
