/**
 * Pure helpers for the KoreNet Teams Inbound Responder.
 *
 * This service consumes the `korenet-graph-events` Service Bus topic (the
 * inbound leg produced by mcp-graph-server's Graph webhook), reads the Teams
 * channel message that triggered the notification, asks a reply backend to
 * generate a response, and posts that response back into the originating
 * channel thread.
 *
 * Everything network-facing lives in index.ts; this module is pure (no Graph /
 * Service-Bus / HTTP clients) so the parsing + loop-guard logic is unit
 * testable without a live environment.
 *
 * The bus envelope shape is produced by mcp-graph-server/src/subscriptions.ts
 * `buildBusEnvelope` — it carries the Graph `resource` path + `resourceData`
 * (message id) but NOT the message body, so this service must GET the message
 * from Graph to read its text.
 */

export interface GraphBusEnvelope {
  correlationId?: string;
  source?: string;
  topic?: string;
  timestamp?: string;
  subscriptionId?: string;
  changeType?: string;
  resource?: string;
  resourceData?: Record<string, unknown>;
  tenantId?: string;
  subscriptionExpirationDateTime?: string;
}

export interface ChannelMessageRef {
  kind: 'channel';
  teamId: string;
  channelId: string;
  messageId: string;
}

export interface MailMessageRef {
  kind: 'mail';
}

export interface UnknownRef {
  kind: 'unknown';
  reason: string;
}

export type ResourceRef = ChannelMessageRef | MailMessageRef | UnknownRef;

/**
 * Pull the id following a Graph resource key. Handles both the
 * `teams('<id>')` (OData function) and `teams/<id>` (path) encodings. The id
 * character class deliberately excludes the delimiters `' " ( ) /` — Teams
 * channel ids such as `19:abc@thread.tacv2` contain none of those, and message
 * ids are numeric, so this is safe.
 */
export function extractSegment(resource: string, key: string): string | undefined {
  // Accept either the OData-function delimiter `teams('<id>')` or the path
  // delimiter `teams/<id>` — require at least one of ( ' " / between the key
  // and the captured id. Teams channel ids (19:...@thread.tacv2) and numeric
  // message ids contain none of those delimiters, so the capture is safe.
  const m = resource.match(new RegExp(`${key}[('"/]+([^'"()/]+)`, 'i'));
  return m ? m[1] : undefined;
}

/**
 * Classify the Graph `resource` path from a bus envelope into a concrete
 * reference we know how to act on. Only Teams channel messages are actionable
 * in v1; mail notifications are recognised but not answered.
 */
export function parseResource(resource: string | undefined): ResourceRef {
  if (!resource || typeof resource !== 'string') {
    return { kind: 'unknown', reason: 'missing resource' };
  }
  const lower = resource.toLowerCase();
  if (lower.includes('teams') && lower.includes('channels') && lower.includes('messages')) {
    const teamId = extractSegment(resource, 'teams');
    const channelId = extractSegment(resource, 'channels');
    const messageId = extractSegment(resource, 'messages');
    if (teamId && channelId && messageId) {
      return { kind: 'channel', teamId, channelId, messageId };
    }
    return { kind: 'unknown', reason: 'channel resource missing team/channel/message id' };
  }
  if (lower.includes('messages') && (lower.includes('users') || lower.includes('mailfolders'))) {
    return { kind: 'mail' };
  }
  return { kind: 'unknown', reason: 'unrecognised resource shape' };
}

/** Minimal subset of a Graph chatMessage we depend on. */
export interface GraphChatMessage {
  id?: string;
  messageType?: string;
  createdDateTime?: string;
  body?: { contentType?: string; content?: string };
  from?: {
    user?: { id?: string; displayName?: string } | null;
    application?: { id?: string; displayName?: string } | null;
  } | null;
  deletedDateTime?: string | null;
}

export interface ReplyDecision {
  reply: boolean;
  reason: string;
}

export interface ShouldReplyOptions {
  /** If false (default), messages authored by an application (a bot — including
   * this responder's own replies) are skipped. This is the primary loop guard. */
  respondToApplications: boolean;
  /** Application (bot) id of this responder / mcp-graph app. Messages authored
   * by this id are always skipped even if respondToApplications is true. */
  selfApplicationId?: string;
  /** Backlog guard: if set, messages older than this many minutes are skipped
   * (drained but not answered). Critical on first enable so the responder does
   * NOT reply to the queued backlog of historical notifications. */
  maxAgeMinutes?: number;
  /** Injectable clock (epoch ms) for tests; defaults to Date.now(). */
  nowMs?: number;
}

/**
 * Decide whether an inbound channel message warrants a reply. Fail-closed:
 * anything ambiguous returns reply=false so we never loop or spam.
 */
export function shouldReply(
  message: GraphChatMessage | undefined,
  opts: ShouldReplyOptions
): ReplyDecision {
  if (!message) return { reply: false, reason: 'no message' };
  if (message.deletedDateTime) return { reply: false, reason: 'deleted message' };
  // Only ordinary chat messages — skip systemEventMessage / typing / etc.
  if (message.messageType && message.messageType !== 'message') {
    return { reply: false, reason: `messageType=${message.messageType}` };
  }
  const app = message.from?.application ?? null;
  if (app) {
    if (opts.selfApplicationId && app.id === opts.selfApplicationId) {
      return { reply: false, reason: 'self-authored (loop guard)' };
    }
    if (!opts.respondToApplications) {
      return { reply: false, reason: 'application-authored (loop guard)' };
    }
  }
  if (opts.maxAgeMinutes && opts.maxAgeMinutes > 0 && message.createdDateTime) {
    const created = Date.parse(message.createdDateTime);
    if (!Number.isNaN(created)) {
      const nowMs = opts.nowMs ?? Date.now();
      const ageMinutes = (nowMs - created) / 60_000;
      if (ageMinutes > opts.maxAgeMinutes) {
        return { reply: false, reason: `stale ${Math.round(ageMinutes)}m (backlog guard)` };
      }
    }
  }
  const text = htmlToText(message.body?.content);
  if (!text) return { reply: false, reason: 'empty body' };
  return { reply: true, reason: 'ok' };
}

/** Strip HTML tags + decode a small set of entities to plain text. */
export function htmlToText(html: string | undefined): string {
  if (!html || typeof html !== 'string') return '';
  return html
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/<\/(p|div)>/gi, '\n')
    .replace(/<[^>]+>/g, '')
    .replace(/&nbsp;/gi, ' ')
    .replace(/&amp;/gi, '&')
    .replace(/&lt;/gi, '<')
    .replace(/&gt;/gi, '>')
    .replace(/&quot;/gi, '"')
    .replace(/&#39;/gi, "'")
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

/**
 * Classify a failure while processing a message. Permanent failures (bad
 * envelope, unparseable resource) should be dead-lettered so they don't loop;
 * transient failures (network, 5xx from Graph / backend) should be abandoned
 * for redelivery.
 */
export function isTransientError(err: unknown): boolean {
  const msg = (err instanceof Error ? err.message : String(err)).toLowerCase();
  if (/(429|500|502|503|504|timeout|timed out|econnreset|econnrefused|enotfound|socket hang up|network)/.test(msg)) {
    return true;
  }
  // Graph SDK surfaces statusCode on the error object.
  const status = (err as { statusCode?: number } | undefined)?.statusCode;
  if (typeof status === 'number') {
    return status === 429 || status >= 500;
  }
  return false;
}

// ---------------------------------------------------------------------------
// Per-channel routing
// ---------------------------------------------------------------------------

/**
 * How a subscribed channel is handled:
 *   ai-reply  — benjii-prime answers in-thread via the reply backend.
 *   crm-desk  — inbound message opens a CRM incident on a manned desk.
 *   off       — subscribed but not acted on (drain only).
 */
export type ChannelMode = 'ai-reply' | 'crm-desk' | 'off';

export interface ChannelRoute {
  mode: ChannelMode;
  /** CRM desk code for crm-desk mode (OPS|TREASURY_OPS|SUPPORT|DEV|GBCC). */
  desk?: string;
  /** Optional CRM category tag (e.g. SENTINEL). */
  category?: string;
  /** Optional human-friendly label for logs + ack messages. */
  label?: string;
}

const VALID_CHANNEL_MODES: ReadonlySet<string> = new Set<string>(['ai-reply', 'crm-desk', 'off']);

/**
 * Parse the CHANNEL_ROUTES env var: a JSON object mapping Teams channelId ->
 * { mode, desk?, category?, label? }. Malformed/invalid entries are skipped
 * (fail-closed); a channel absent from the returned map is treated as 'off' by
 * the caller, so the responder never acts on an unconfigured channel.
 */
export function parseChannelRoutes(json: string | undefined): Map<string, ChannelRoute> {
  const map = new Map<string, ChannelRoute>();
  if (!json || !json.trim()) return map;
  let obj: unknown;
  try {
    obj = JSON.parse(json);
  } catch {
    return map; // malformed config -> no routes (fail-closed)
  }
  if (!obj || typeof obj !== 'object') return map;
  for (const [channelId, raw] of Object.entries(obj as Record<string, unknown>)) {
    if (!channelId || typeof raw !== 'object' || raw === null) continue;
    const r = raw as Record<string, unknown>;
    const mode = typeof r['mode'] === 'string' ? (r['mode'] as string).trim() : '';
    if (!VALID_CHANNEL_MODES.has(mode)) continue;
    const route: ChannelRoute = { mode: mode as ChannelMode };
    if (typeof r['desk'] === 'string') route.desk = (r['desk'] as string).trim().toUpperCase();
    if (typeof r['category'] === 'string') route.category = (r['category'] as string).trim().toUpperCase();
    if (typeof r['label'] === 'string') route.label = r['label'] as string;
    // crm-desk requires a desk code, otherwise the incident cannot be routed.
    if (route.mode === 'crm-desk' && !route.desk) continue;
    map.set(channelId, route);
  }
  return map;
}
