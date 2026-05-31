/**
 * Microsoft Graph subscription / webhook helpers for KoreNet.
 *
 * Pure (no side effects, no Graph/Service-Bus clients) so it can be unit
 * tested without a network. The index.ts entrypoint wires these helpers
 * into the express endpoint and the MCP tool registrations.
 *
 * Graph subscription webhook flow:
 *   1. POST /subscriptions to Graph with notificationUrl + clientState.
 *   2. Graph validates the URL by POSTing `?validationToken=<token>`; we
 *      must respond 200 OK with text/plain body = the URL-decoded token,
 *      within 10 seconds.
 *   3. Graph then POSTs notification batches as `{ value: ChangeNotification[] }`.
 *      Each notification carries the `clientState` we set at subscription
 *      time; if it doesn't match our pre-shared secret, reject the batch.
 *   4. Channel-message subscriptions max out at 60 minutes and must be
 *      renewed by PATCHing `/subscriptions/{id}` with a new
 *      `expirationDateTime` before they expire.
 *
 * Refs:
 *   https://learn.microsoft.com/en-us/graph/webhooks
 *   https://learn.microsoft.com/en-us/graph/api/resources/changenotification
 */

import { timingSafeEqual } from 'node:crypto';

// ---------------------------------------------------------------------------
// Types (subset of the Graph API surface we actually consume)
// ---------------------------------------------------------------------------

export interface ChangeNotification {
  subscriptionId: string;
  subscriptionExpirationDateTime: string;
  changeType: 'created' | 'updated' | 'deleted' | string;
  resource: string;
  resourceData?: Record<string, unknown>;
  clientState?: string;
  tenantId?: string;
  encryptedContent?: unknown;
}

export interface ChangeNotificationBatch {
  value: ChangeNotification[];
  validationTokens?: string[];
}

export interface BusEnvelope {
  correlationId: string;
  source: 'mcp-graph-server';
  topic: 'korenet-graph-events';
  timestamp: string;
  subscriptionId: string;
  changeType: string;
  resource: string;
  resourceData?: Record<string, unknown>;
  tenantId?: string;
  subscriptionExpirationDateTime: string;
}

// ---------------------------------------------------------------------------
// Validation token (challenge handshake)
// ---------------------------------------------------------------------------

/**
 * Pick the validationToken query parameter from an express-style `req.query`
 * object, tolerating arrays / unknown shapes. Returns `null` if no string token
 * is present (in which case the request is a real notification batch, not a
 * challenge).
 */
export function extractValidationToken(
  query: Record<string, unknown> | undefined
): string | null {
  if (!query) return null;
  const raw = query['validationToken'];
  if (typeof raw === 'string' && raw.length > 0) {
    return raw;
  }
  if (Array.isArray(raw) && raw.length > 0 && typeof raw[0] === 'string' && raw[0].length > 0) {
    return raw[0];
  }
  return null;
}

// ---------------------------------------------------------------------------
// Client-state verification
// ---------------------------------------------------------------------------

/**
 * Constant-time compare of two clientState strings. Anything other than an
 * exact match returns false; in particular missing or empty actual states
 * always fail.
 */
export function clientStateMatches(actual: string | undefined, expected: string): boolean {
  if (typeof actual !== 'string' || actual.length === 0) return false;
  const a = Buffer.from(actual, 'utf8');
  const b = Buffer.from(expected, 'utf8');
  if (a.length !== b.length) {
    // timingSafeEqual rejects unequal-length buffers; short-circuit but pay a
    // comparable cost so we don't leak length via timing.
    timingSafeEqual(a, a);
    return false;
  }
  return timingSafeEqual(a, b);
}

export interface NotificationClassification {
  accepted: ChangeNotification[];
  rejected: Array<{ index: number; reason: string }>;
}

/**
 * Split a notification batch into the subset whose `clientState` matches the
 * pre-shared secret and the subset that did not match (rejection reasons are
 * preserved for logging — they MUST be logged, not silently dropped).
 */
export function classifyBatch(
  batch: ChangeNotificationBatch,
  expectedClientState: string
): NotificationClassification {
  const accepted: ChangeNotification[] = [];
  const rejected: Array<{ index: number; reason: string }> = [];
  if (!batch || !Array.isArray(batch.value)) {
    return { accepted, rejected: [{ index: -1, reason: 'no value[] in payload' }] };
  }
  batch.value.forEach((n, i) => {
    if (!n || typeof n.subscriptionId !== 'string') {
      rejected.push({ index: i, reason: 'missing subscriptionId' });
      return;
    }
    if (typeof n.resource !== 'string') {
      rejected.push({ index: i, reason: 'missing resource' });
      return;
    }
    if (!clientStateMatches(n.clientState, expectedClientState)) {
      rejected.push({ index: i, reason: 'clientState mismatch' });
      return;
    }
    accepted.push(n);
  });
  return { accepted, rejected };
}

// ---------------------------------------------------------------------------
// Bus envelope construction
// ---------------------------------------------------------------------------

export function buildBusEnvelope(
  notification: ChangeNotification,
  correlationId: string,
  now: Date = new Date()
): BusEnvelope {
  return {
    correlationId,
    source: 'mcp-graph-server',
    topic: 'korenet-graph-events',
    timestamp: now.toISOString(),
    subscriptionId: notification.subscriptionId,
    changeType: notification.changeType,
    resource: notification.resource,
    resourceData: notification.resourceData,
    tenantId: notification.tenantId,
    subscriptionExpirationDateTime: notification.subscriptionExpirationDateTime,
  };
}

// ---------------------------------------------------------------------------
// Subscription request bodies (for the MCP tools)
// ---------------------------------------------------------------------------

/**
 * Default lifetime for a channel-message subscription. Microsoft Graph caps
 * channel/chat-message subscriptions at 60 minutes; we use 55 to leave a
 * comfortable renewal window so we don't race the broker.
 */
export const CHANNEL_SUBSCRIPTION_LIFETIME_MINUTES = 55;
export const CHANNEL_SUBSCRIPTION_MAX_LIFETIME_MINUTES = 60;
export const MAIL_SUBSCRIPTION_LIFETIME_MINUTES = 4_200;
export const MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES = 4_230;

export type GraphSubscriptionResourceType = 'channel' | 'mail';

export interface CreateChannelSubscriptionInput {
  teamId: string;
  channelId: string;
  notificationUrl: string;
  clientState: string;
  expirationMinutes?: number;
  changeType?: string;
  now?: Date;
}

export interface CreateChannelSubscriptionRequest {
  changeType: string;
  notificationUrl: string;
  resource: string;
  expirationDateTime: string;
  clientState: string;
}

export interface CreateMailSubscriptionInput {
  mailboxUpn: string;
  notificationUrl: string;
  clientState: string;
  expirationMinutes?: number;
  changeType?: string;
  now?: Date;
}

export interface CreateMailSubscriptionRequest {
  changeType: string;
  notificationUrl: string;
  resource: string;
  expirationDateTime: string;
  clientState: string;
}

/**
 * Validate a Microsoft Graph subscription ID. Graph returns these as GUIDs
 * (RFC 4122). Reject anything that would be unsafe to interpolate into the
 * `/subscriptions/{id}` Graph URL \u2014 in particular path separators, `..`,
 * whitespace.
 */
const GRAPH_SUBSCRIPTION_ID_REGEX =
  /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;

export function isValidGraphSubscriptionId(id: unknown): id is string {
  return typeof id === 'string' && GRAPH_SUBSCRIPTION_ID_REGEX.test(id);
}

export function assertValidGraphSubscriptionId(id: unknown): void {
  if (!isValidGraphSubscriptionId(id)) {
    throw new Error(
      `subscriptionId must be a Graph GUID (RFC 4122) \u2014 path-traversal-shaped values are rejected`
    );
  }
}

function assertGraphNotificationTarget(notificationUrl: string, clientState: string): void {
  if (!/^https:\/\//.test(notificationUrl)) {
    throw new Error(
      `notificationUrl must be https:// — Graph rejects http endpoints (got '${notificationUrl}')`
    );
  }
  if (typeof clientState !== 'string' || clientState.length < 16) {
    throw new Error(
      `clientState must be at least 16 chars (got length=${clientState?.length ?? 0})`
    );
  }
}

export function buildCreateChannelSubscriptionRequest(
  input: CreateChannelSubscriptionInput
): CreateChannelSubscriptionRequest {
  // Teams team IDs are GUID-shaped; channel IDs look like
  // `19:b8d3b6fb-aa92-4ee4-9c0e-78aaeec0debf@thread.tacv2`. Allow alnum, `:`,
  // `.`, `-`, `_`, `@`. Reject path separators / whitespace.
  if (!/^[A-Za-z0-9_:.@-]+$/.test(input.teamId)) {
    throw new Error(`invalid teamId '${input.teamId}'`);
  }
  if (!/^[A-Za-z0-9_:.@-]+$/.test(input.channelId)) {
    throw new Error(`invalid channelId '${input.channelId}'`);
  }
  assertGraphNotificationTarget(input.notificationUrl, input.clientState);
  const minutes = input.expirationMinutes ?? CHANNEL_SUBSCRIPTION_LIFETIME_MINUTES;
  if (minutes < 1 || minutes > CHANNEL_SUBSCRIPTION_MAX_LIFETIME_MINUTES) {
    throw new Error(
      `expirationMinutes must be in [1, ${CHANNEL_SUBSCRIPTION_MAX_LIFETIME_MINUTES}] for channel subscriptions (got ${minutes})`
    );
  }
  const now = input.now ?? new Date();
  const expirationDateTime = new Date(now.getTime() + minutes * 60_000).toISOString();
  return {
    changeType: input.changeType ?? 'created,updated',
    notificationUrl: input.notificationUrl,
    resource: `/teams/${input.teamId}/channels/${input.channelId}/messages`,
    expirationDateTime,
    clientState: input.clientState,
  };
}


export function buildCreateMailSubscriptionRequest(
  input: CreateMailSubscriptionInput
): CreateMailSubscriptionRequest {
  if (!/^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/.test(input.mailboxUpn)) {
    throw new Error(`invalid mailboxUpn '${input.mailboxUpn}'`);
  }
  assertGraphNotificationTarget(input.notificationUrl, input.clientState);
  const minutes = input.expirationMinutes ?? MAIL_SUBSCRIPTION_LIFETIME_MINUTES;
  if (minutes < 1 || minutes > MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES) {
    throw new Error(
      `expirationMinutes must be in [1, ${MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES}] for mail subscriptions (got ${minutes})`
    );
  }
  const now = input.now ?? new Date();
  const expirationDateTime = new Date(now.getTime() + minutes * 60_000).toISOString();
  return {
    changeType: input.changeType ?? 'created',
    notificationUrl: input.notificationUrl,
    resource: `/users/${input.mailboxUpn}/mailFolders('Inbox')/messages`,
    expirationDateTime,
    clientState: input.clientState,
  };
}

export interface RenewSubscriptionInput {
  expirationMinutes?: number;
  resourceType?: GraphSubscriptionResourceType;
  now?: Date;
}

export interface RenewSubscriptionRequest {
  expirationDateTime: string;
}

export function buildRenewSubscriptionRequest(
  input: RenewSubscriptionInput = {}
): RenewSubscriptionRequest {
  const resourceType = input.resourceType ?? 'channel';
  const maxMinutes =
    resourceType === 'mail'
      ? MAIL_SUBSCRIPTION_MAX_LIFETIME_MINUTES
      : CHANNEL_SUBSCRIPTION_MAX_LIFETIME_MINUTES;
  const defaultMinutes =
    resourceType === 'mail'
      ? MAIL_SUBSCRIPTION_LIFETIME_MINUTES
      : CHANNEL_SUBSCRIPTION_LIFETIME_MINUTES;
  const minutes = input.expirationMinutes ?? defaultMinutes;
  if (minutes < 1 || minutes > maxMinutes) {
    throw new Error(
      `expirationMinutes must be in [1, ${maxMinutes}] for ${resourceType} subscriptions (got ${minutes})`
    );
  }
  const now = input.now ?? new Date();
  return {
    expirationDateTime: new Date(now.getTime() + minutes * 60_000).toISOString(),
  };
}
