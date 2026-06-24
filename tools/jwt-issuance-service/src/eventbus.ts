/**
 * EventBus error routing.
 *
 * Per KoreNet doctrine, every caught error is logged AND published to its mapped
 * Service Bus topic. Auth/token errors route to `korenet-vault-errors`; service
 * infrastructure errors route to `korenet-infrastructure-errors`.
 *
 * Publishing is best-effort and MUST NOT mask the original failure. If the bus
 * is unreachable, we log that fact (never silently drop it) and continue.
 */

import { ServiceBusClient } from "@azure/service-bus";
import { DefaultAzureCredential } from "@azure/identity";
import { logger, type Severity } from "./logger";

export type ErrorTopic = "korenet-vault-errors" | "korenet-infrastructure-errors";

interface ErrorEventInput {
  correlationId: string;
  severity: Severity;
  topic: ErrorTopic;
  code: string;
  message: string;
  category: string;
  context?: Record<string, unknown>;
}

let client: ServiceBusClient | null = null;

function getClient(): ServiceBusClient | null {
  if (client) {
    return client;
  }
  const namespace = process.env.SERVICE_BUS_NAMESPACE;
  if (!namespace) {
    return null; // No bus configured (e.g. local dev) — caller logs instead.
  }
  client = new ServiceBusClient(namespace, new DefaultAzureCredential());
  return client;
}

export async function publishErrorEvent(input: ErrorEventInput): Promise<void> {
  const payload = {
    correlationId: input.correlationId,
    severity: input.severity,
    topic: input.topic,
    source: "jwt-issuance-service",
    timestamp: new Date().toISOString(),
    error: { code: input.code, message: input.message, category: input.category },
    context: input.context ?? {},
  };

  const bus = getClient();
  if (!bus) {
    logger.warn("EventBus not configured; error event logged locally only", {
      correlationId: input.correlationId,
      severity: input.severity,
      eventPayload: payload,
    });
    return;
  }

  const sender = bus.createSender(input.topic);
  try {
    await sender.sendMessages({ body: payload, contentType: "application/json" });
  } catch (busError) {
    // Never let a bus failure mask the original error — surface it explicitly.
    logger.error("Failed to publish error event to EventBus", {
      correlationId: input.correlationId,
      severity: "HIGH",
      topic: input.topic,
      busError: busError instanceof Error ? busError.message : String(busError),
    });
  } finally {
    await sender.close();
  }
}
