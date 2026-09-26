import { randomUUID } from 'node:crypto';
import { z } from 'zod';

export const operatingMode = 'OMEGA_FULL';
export const integrationContract = Object.freeze({
  schema: 'korenet.kyc.integration/v1', mode: operatingMode, deliveryProfile: 'OMEGAFINAL',
  basePlatform: Object.freeze({ name: 'KoreVaults', service: 'vault-dashboard',
    source: 'services/vault-dashboard/app.py', entrypoint: '/kyc', descriptor: '/api/kyc-workspace',
    integrationState: 'SOURCE_IMPLEMENTED_DEPLOYMENT_UNVERIFIED',
    evidenceStorage: 'korekyc-encrypted-store', financialVaultMutation: false,
    authentication: 'independent-delegated-oidc' }),
  sharedContract: 'config/fleet/hybrid-shared-contract.option3.yaml',
  productFabric: 'services/shared/omegafinal_product_fabric.v1.json',
  eventSchema: 'config/fleet/eventbus-message-schema.v1.json',
  executionMode: 'human-rbac-and-bpm', automatedFinancialExecution: false,
  readEndpoint: '/api/operations', lifecycle: 'candidate',
  downstreamConsumers: ['teams', 'fabric', 'koremesh', 'm365-copilot', 'github-copilot', 'chat.korenet.cloud'],
});
const permittedTopics = ['operations-events', 'control-plane-events', 'global-mesh-events',
  'korenet-compliance-errors', 'korenet-infrastructure-errors', 'korenet-vault-errors',
  'korenet-kyc-decisions'];
const eventInput = z.object({ id: z.uuid(), eventType: z.string().min(3).max(128),
  correlationId: z.string().min(1).max(64), causationId: z.string().max(64).nullable().optional(),
  timestamp: z.iso.datetime(), severity: z.enum(['CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'INFO']),
  topic: z.string(), tenantId: z.string().max(128).nullable().optional(),
  caseId: z.string().nullable().optional(), code: z.string().nullable().optional(),
  decision: z.record(z.string(), z.unknown()).nullable().optional(),
});

export function fanOutTopics(value = '') {
  return [...new Set(value.split(',').map(item => item.trim()).filter(Boolean))].map(topic =>
    z.enum(['control-plane-events', 'global-mesh-events']).parse(topic));
}

export function eventMessages(event, topics, referenceHash) {
  const source = eventInput.parse(event);
  const primary = source.topic === 'korenet-kyc-events' ? 'operations-events' : z.enum(permittedTopics).parse(source.topic);
  const eventType = source.eventType.replaceAll('_', '-');
  if (!/^[a-z0-9]+(?:[.-][a-z0-9]+)*$/.test(eventType)) throw new Error('invalid_event_type');
  // Decision payloads carry reviewer-bound register records (owner identity,
  // outcome, evidence references). They are published to the decisions topic
  // only — never fanned out to the mesh or control plane.
  const targets = source.topic === 'korenet-kyc-decisions'
    ? [primary] : [...new Set([primary, ...fanOutTopics(topics.join(','))])];
  return targets.map(topic => ({
    topic, messageId: `${source.id}:${topic}`, correlationId: source.correlationId, subject: eventType,
    body: { schemaVersion: 1, eventType, correlationId: source.correlationId,
      causationId: source.causationId || source.correlationId, severity: source.severity,
      source: 'korekyc', timestamp: source.timestamp, topic, tenantId: source.tenantId || null,
      data: { eventId: source.id, mode: operatingMode, profile: 'OMEGAFINAL',
        caseRef: source.caseId ? referenceHash(source.caseId) : null, code: source.code || null,
        execution: 'audit-only',
        ...(source.decision ? { decision: source.decision } : {}) } },
  }));
}

export class Operations {
  #store;
  #publish;
  #topics;
  #now;
  #running = null;
  #lastSuccess = null;
  #lastFailure = null;
  #lastAuthentication = null;
  #error = null;
  #log;

  constructor({ store, publish, topics = [], now = Date.now, log = () => {} }) {
    this.#store = store; this.#publish = publish; this.#topics = fanOutTopics(topics.join(','));
    this.#now = now; this.#log = log;
  }

  status() {
    let database = this.#store ? 'UNKNOWN' : 'MISSING';
    let outbox = null;
    if (this.#store) {
      try { outbox = this.#store.outboxStatus(); database = 'PASS'; }
      catch { database = 'FAIL'; }
    }
    const fresh = this.#lastSuccess !== null && this.#now() - this.#lastSuccess < 120000;
    const delivery = !this.#publish ? 'MISSING' : this.#error ? 'FAIL' : fresh ? 'PASS' : 'UNKNOWN';
    const authentication = this.#lastAuthentication !== null && this.#now() - this.#lastAuthentication < 120000 ? 'PASS' : 'UNKNOWN';
    return { mode: operatingMode, database, delivery, authentication, outbox,
      lastDeliveryAt: this.#lastSuccess === null ? null : new Date(this.#lastSuccess).toISOString(),
      lastFailureAt: this.#lastFailure === null ? null : new Date(this.#lastFailure).toISOString(),
      failureCode: this.#error, fanOutTopics: this.#topics, running: Boolean(this.#running),
      downstreamConsumers: integrationContract.downstreamConsumers.map(name => ({ name, state: 'UNKNOWN' })),
    };
  }

  observeAuthentication() { this.#lastAuthentication = this.#now(); }

  runOnce() {
    if (this.#running) return this.#running;
    this.#running = this.#flush().finally(() => { this.#running = null; });
    return this.#running;
  }

  async #flush() {
    if (!this.#store) return;
    try {
      this.#store.purgeExpired();
      if (!this.#publish) return;
      if (!this.#store.outboxStatus().pending) this.#store.audit('kyc.service.heartbeat', null, randomUUID());
      for (const event of this.#store.pending()) {
        for (const message of eventMessages(event, this.#topics, value => this.#store.hash(value))) await this.#publish(message);
        this.#store.acknowledge(event.id);
        this.#lastSuccess = this.#now();
        this.#error = null;
      }
    } catch {
      const correlationId = randomUUID();
      this.#lastFailure = this.#now();
      const firstFailure = !this.#error;
      this.#error = 'audit_delivery_or_retention_failed';
      this.#log({ correlationId, timestamp: new Date(this.#now()).toISOString(), source: 'korekyc', severity: 'HIGH', code: this.#error });
      if (firstFailure) {
        try { this.#store.audit('kyc.worker.failed', null, correlationId, null, this.#error); }
        catch { this.#log({ correlationId, timestamp: new Date(this.#now()).toISOString(), source: 'korekyc', severity: 'CRITICAL', code: 'audit_persistence_failed' }); }
      }
    }
  }
}